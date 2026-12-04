#!/usr/bin/env python3
"""경보 수신기(Lambda → CloudWatch Logs)를 따라가며 로컬 수신기와 같은 jsonl로 쌓는다 → forensics/correlate.py·chain.py가 그대로 읽음.
  source infra/aws-env.sh; python3 infra/aws/alerts_pull.py [--since 분] [--once]
쓰는 곳: ~/.cache/deceptive2-vm/webhook.jsonl(로컬과 같은 경로 — 상관기 SINK). 이미 쓴 이벤트 ID는 건너뜀(재시작해도 중복 없음).
"""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path

OUT = Path(os.path.expanduser("~/.cache/deceptive2-vm/webhook.jsonl"))
SEEN = OUT.with_suffix(".aws-seen")
GROUP = "/aws/lambda/moayeyak-notify"


def fetch(start_ms, group=GROUP, pattern='"received_at"'):
    args = ["aws", "logs", "filter-log-events", "--log-group-name", group, "--start-time", str(start_ms),
            "--filter-pattern", pattern, "--output", "json"]
    ev, token = [], None
    while True:
        p = subprocess.run(args + (["--next-token", token] if token else []), capture_output=True, text=True)
        if p.returncode:   # 12/3: 일시적 API 오류 한 번에 수신기가 죽어 30분 공백 → 이번 회차만 건너뛰고 다음 회차에 같은 시각부터 다시
            print(time.strftime("%H:%M:%S"), "조회 실패(다음 회차에 다시):", p.stderr.strip()[-200:], flush=True)
            return []
        r = json.loads(p.stdout)
        ev += r.get("events", [])
        token = r.get("nextToken")
        if not token:
            return ev


HOME_REGION = os.environ.get("AWS_REGION", "ap-northeast-2")


def trail_alert(e, kst):
    """다중 리전 추적(CloudWatch Logs)의 이벤트 하나 → 수신기와 같은 모양의 경보 한 줄.
    서울 리전 호출은 EventBridge가 이미 몇 초 안에 보냄 → 여기선 서울 밖(전역 STS = us-east-1 포함)만(공개 노출 실험, 12/2)"""
    d = json.loads(e["message"])
    if d.get("awsRegion") == HOME_REGION:
        return None
    u = d.get("userIdentity") or {}
    text = (f"[AWS] {u.get('userName')} 키 사용: {d.get('eventSource')} {d.get('eventName')} (오류 {d.get('errorCode') or ''}) "
            f"출발 {d.get('sourceIPAddress')} 키 {u.get('accessKeyId')} 리전 {d.get('awsRegion')} 시각 {d.get('eventTime')} "
            f"UA {d.get('userAgent')} · 다중 리전 추적(지연)")
    from datetime import datetime
    return {"received_at": datetime.fromtimestamp(e["timestamp"] / 1000, kst).isoformat(timespec="milliseconds"),
            "body": {"content": text}, "from": "cloudtrail"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=10, help="처음 시작할 때 몇 분 전부터")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--trail", help="다중 리전 추적 로그 그룹(terraform output experiment.trail_log_group) — 감시 사용자의 서울 밖 호출도 경보로")
    ap.add_argument("--users", default="backup-legacy,receipt-uploader", help="--trail에서 볼 IAM 사용자")
    a = ap.parse_args()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    seen = set(SEEN.read_text().split()) if SEEN.exists() else set()
    start = int((time.time() - a.since * 60) * 1000)
    tstart = start
    from datetime import timedelta, timezone
    kst = timezone(timedelta(hours=9))
    tpat = "{ " + " || ".join(f'($.userIdentity.userName = "{u}")' for u in a.users.split(",")) + " }"
    while True:
        new = 0
        if a.trail:
            for e in sorted(fetch(tstart, a.trail, tpat), key=lambda e: e["timestamp"]):
                if e["eventId"] in seen:
                    continue
                rec = trail_alert(e, kst)
                seen.add(e["eventId"])
                with SEEN.open("a") as f:
                    f.write(e["eventId"] + "\n")
                tstart = max(tstart, e["timestamp"] - 600000)   # 추적 → CloudWatch Logs는 몇 분 늦음
                if rec:
                    with OUT.open("a") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    new += 1
        for e in sorted(fetch(start), key=lambda e: e["timestamp"]):
            if e["eventId"] in seen:
                continue
            msg = e["message"].strip()
            try:
                json.loads(msg)
            except ValueError:
                continue
            with OUT.open("a") as f:
                f.write(msg + "\n")
            with SEEN.open("a") as f:
                f.write(e["eventId"] + "\n")
            seen.add(e["eventId"]); new += 1
            start = max(start, e["timestamp"] - 60000)   # 로그 도착 지연 여유 1분(중복은 ID로 거름)
        if a.once:
            print(f"새 경보 {new}건 → {OUT}")
            return
        time.sleep(2)


if __name__ == "__main__":
    main()
