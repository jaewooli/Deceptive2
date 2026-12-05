"""가용성 감시·자동 복구(12/5, modules/uptime/main.tf 설명 참고). 표준 라이브러리 + boto3(런타임 기본)만.
1분마다: web-01 HTTP 확인 → 실패하면 15초 간격으로 2분 더 확인 → 계속 실패면 경보 + (원래 설정 파일이 있으면) SSM으로 복구.
경보는 서버 경보와 같은 수신기로(source "가용성") — 관리 쪽 alerts_pull.py가 같은 jsonl로 받는다."""
import base64
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import boto3

KST = timezone(timedelta(hours=9))
CONFIRM_SEC = 120
STEP_SEC = 15


def now():
    return datetime.now(KST).isoformat(timespec="seconds")


def check():
    """(정상 여부, 상태 문자열). 2xx·3xx = 정상."""
    req = urllib.request.Request(os.environ["TARGET"], headers={"User-Agent": "health-check"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # 연결 거부·시간 초과
        return False, type(e).__name__
    return 200 <= code < 400, str(code)


def notify(result, **extra):
    body = {"host": "web-01", "source": "가용성", "result": result, "log_ts": now(), **extra}
    print(json.dumps(body, ensure_ascii=False))
    url = os.environ.get("NOTIFY_URL")
    if not url:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode(),
                                                      headers={"Content-Type": "application/json"}), timeout=5)
    except Exception as e:
        print(f"경보 전송 실패: {e}")


RESTORE = r"""set -u
ts=$(date +%Y%m%d-%H%M%S); d=/var/backups/incident-$ts; install -d -m 0700 "$d"
ls -la /srv/app > "$d/ls-srv-app.txt" 2>&1
stat /srv/app/.env > "$d/stat-env.txt" 2>&1
cp -a /srv/app/.env "$d/env.found" 2>/dev/null || true
[ -L /srv/app/.env ] && cp -L /srv/app/.env "$d/env.target" 2>/dev/null || true
journalctl -u moayeyak -n 300 --no-pager > "$d/journal-moayeyak.txt" 2>&1
systemctl status moayeyak nginx --no-pager > "$d/status.txt" 2>&1
ps auxww > "$d/ps.txt" 2>&1
good=$(mktemp); printf %s '__GOOD__' | base64 -d > "$good"
if [ -f /srv/app/.env ] && [ ! -L /srv/app/.env ] && cmp -s "$good" /srv/app/.env; then
  echo "env: unchanged"
else
  rm -f /srv/app/.env; install -o deploy -g deploy -m 600 "$good" /srv/app/.env; touch -d '__MTIME__' /srv/app/.env; echo "env: restored"
fi
rm -f "$good"
systemctl restart moayeyak; sleep 8
echo "evidence: $d"
echo "http: $(curl -s -o /dev/null -m 5 -w '%{http_code}' http://127.0.0.1/)"
"""


def restore():
    good = os.environ.get("GOOD_ENV_B64", "")
    if not good:
        return "원래 설정 파일이 없어 복구 안 함(uptime.sh arm)"
    script = RESTORE.replace("__GOOD__", good).replace("__MTIME__", os.environ.get("GOOD_MTIME", "2025-09-15 18:33:50"))
    ssm = boto3.client("ssm")
    cid = ssm.send_command(InstanceIds=[os.environ["INSTANCE_ID"]], DocumentName="AWS-RunShellScript",
                           Parameters={"commands": [script]}, TimeoutSeconds=120,
                           Comment="restore app env")["Command"]["CommandId"]
    for _ in range(30):
        time.sleep(4)
        try:
            inv = ssm.get_command_invocation(CommandId=cid, InstanceId=os.environ["INSTANCE_ID"])
        except ssm.exceptions.InvocationDoesNotExist:
            continue
        if inv["Status"] not in ("Pending", "InProgress", "Delayed"):
            out = (inv.get("StandardOutputContent") or "").strip().replace("\n", " / ")
            return f"SSM {inv['Status']}: {out}"[:900]
    return f"SSM 결과 시간 초과({cid})"


def recent_restore():
    """4분 안에 다른 호출이 복구 명령을 보냈으면 True(겹친 호출이 같은 일을 두 번 하지 않게)."""
    after = (datetime.now(timezone.utc) - timedelta(minutes=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cs = boto3.client("ssm").list_commands(InstanceId=os.environ["INSTANCE_ID"],
                                           Filters=[{"key": "InvokedAfter", "value": after}])["Commands"]
    return any(c.get("Comment") == "restore app env" for c in cs)


def handler(event, context):
    if os.environ.get("ARMED") != "1":
        return
    ok, st = check()
    if ok:
        return
    first = now()
    seen = [st]
    t0 = time.time()
    while time.time() - t0 < CONFIRM_SEC:
        time.sleep(STEP_SEC)
        ok, st = check()
        if ok:
            print(json.dumps({"self_recovered": True, "first_fail": first, "seen": seen}))
            return
        seen.append(st)
    if recent_restore():
        print(json.dumps({"skip": "다른 호출이 복구 중", "first_fail": first}))
        return
    notify(f"웹 응답 없음 2분 이상({st}) — 복구 시도", first_fail=first, seen=seen[-6:])
    res = restore()
    ok, st = check()
    notify(f"복구 {'성공' if ok else '실패'}({st}) — {res}", first_fail=first, recovered_at=now() if ok else None)
