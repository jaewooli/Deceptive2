#!/usr/bin/env python3
"""차단 모드(plan-wbs 3절 5번, 변경 D) — 확정 경보의 출발 회사 서버를 AWS 보안 그룹으로 격리한다. 관리 쪽에서만.
  python3 forensics/respond.py watch               # 수신기를 따라가며 판정 → config.yml response.mode가 block일 때만 격리(detect = 기록만)
  python3 forensics/respond.py isolate <서버> --why "…"   # 손으로(시험·사람 판단)
  python3 forensics/respond.py release <서버>      # 원래 보안 그룹으로 되돌림(태그에 적어 둔 것)
  python3 forensics/respond.py status

무엇에 거나(12/1 기준선 판정, scenarios/baseline/fp-analysis.md 7절): 기준선 오탐 0건이었던 "미끼 값의 사용"만
  - 디코이 sshd 로그인 시도에 미끼 키 지문(T2 ssh_config 키 A, T4 agent_session 키 B)
  - 디코이 PG 접속에 미끼 DB 계정(T1 env_db_url report_ro, T5 sync_service sync_svc)
  - backup-legacy 키 사용(T6 aws_profile — CloudTrail/EventBridge, 출발 공인 IP가 회사 서버일 때)
  미끼 파일 열람·디코이 단순 접촉은 경보만(오탐 있음). 억제 규칙(suppress.yml)에 맞으면 걸지 않음. 출발이 회사 서버가 아니면(관리 망·외부) 기록만.
어떻게(AWS 보안 사고 대응 가이드 "Source containment" 순서):
  ① 원래 보안 그룹을 인스턴스 태그에 적음 ② 포렌식 스냅숏이 올 때까지 잠깐 기다림(격리하면 SSM 관리 채널도 끊김 — EDR과 달리 채널을 남길 수 없다)
  ③ 전부 허용 그룹(ir-flush)으로 바꿔 기존 연결을 추적 해제 ④ 규칙 없는 그룹(ir-isolation)으로 바꿈 → 기존·새 연결 모두 끊김
  ⑤ 루트 EBS 스냅숏(사후 분석) ⑥ 수신기에 source "대응" 경보 + out/response/<시각>-<서버>.json
"""
import argparse
import functools
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

print = functools.partial(print, flush=True)   # run.sh가 로그 파일로 받음 — 끝날 때 죽여도 판정이 남게
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import yaml  # noqa: E402

import suppress  # noqa: E402

OUT = ROOT / "out" / "response"
SINK = Path(os.path.expanduser("~/.cache/deceptive2-vm/webhook.jsonl"))
CONF = (yaml.safe_load((HERE / "config.yml").read_text(encoding="utf-8")) or {}).get("response", {})
if os.environ.get("RESPONSE_MODE"):   # 시나리오 4만: 설정 파일을 안 바꾸고 이 실행에서만 block
    CONF["mode"] = os.environ["RESPONSE_MODE"]
AUTO_TYPES = {"ssh_config", "agent_session", "env_db_url", "sync_service", "aws_profile"}
DECOY_SOURCES = {"sshd", "postgresql"}
ADDR = re.compile(r"(\d+\.\d+\.\d+\.\d+)")
TAG_ORIG = "ir:original-security-groups"
TAG_AT = "ir:isolated-at"


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def aws(*args):
    r = subprocess.run(["aws", *args, "--output", "json"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"aws {' '.join(args[:2])}: {r.stderr.strip()}")
    return json.loads(r.stdout) if r.stdout.strip() else {}


def tf_out(name):
    r = subprocess.run(["terraform", f"-chdir={ROOT / 'infra' / 'terraform'}", "output", "-json", name],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def profile():
    d = yaml.safe_load((ROOT / "out" / "baits" / "destinations.yml").read_text())
    return yaml.safe_load((ROOT / d["profile"]).read_text()), d


def deflect_script(on, decoy_ip, keep):
    """Attivo Deflect 격리(데이터시트: "모든 아웃바운드를 포트와 무관하게 디코이 IP로만 — 디코이 환경에 가둠").
    새 연결만 디코이로(이미 열린 연결·이 서버로 들어온 관리 접속의 응답은 그대로). 경보 수신기·팜은 제외 — EDR이 관리 채널을 남기듯"""
    if not on:
        return "nft delete table ip out_policy 2>/dev/null; true\n"
    return ("nft -f - <<'EOF'\ntable ip out_policy\ndelete table ip out_policy\ntable ip out_policy {\n"
            "  chain out { type nat hook output priority -100; policy accept;\n"
            "    oifname \"lo\" accept\n"
            f"    ip daddr {{ {', '.join(sorted(keep))} }} accept\n"
            f"    ct state new dnat to {decoy_ip}\n  }}\n}}\nEOF\n")


def run_on(host, script):
    sys.path.insert(0, str(ROOT / "infra" / "checks"))
    import paths
    v, dest = paths.variables()
    paths.VARS = v
    r = subprocess.run(paths.transport(host, dest), shell=True, input="set -e\n" + script, capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(f"{host}: {r.stderr.strip()[-300:]}")


def isolate_deflect(host, why, alert=None, wait=0):
    """로컬(환경 프로필 response.method = deflect)"""
    import urllib.parse
    t0, since = time.time(), now()
    prof, d = profile()
    decoy = d[prof["response"]["decoy"]]["ip"]
    keep = {urllib.parse.urlsplit(u).hostname for u in (prof["notify"].get("webhook_url"), prof["notify"].get("collector_url")) if u}
    keep.add(str(d.get("farm", {}).get("ip") or ""))
    keep.discard("")
    rec = {"host": host, "method": "deflect", "why": why, "alert": alert, "started": since, "decoy": decoy, "keep": sorted(keep), "steps": []}
    step = lambda name: rec["steps"].append({"step": name, "t": round(time.time() - t0, 2)}) or print(f"  {rec['steps'][-1]['t']:6}s {name}")
    if wait:
        lookback = alert_since(alert, t0)
        rec["forensics_case"] = wait_forensics(host, lookback, wait)
        step(f"포렌식 스냅숏 {'도착 ' + rec['forensics_case'] if rec['forensics_case'] else '없음(대기 끝)'}")
    run_on(host, deflect_script(True, decoy, keep))
    step(f"Deflect 격리: 새 아웃바운드 전부 → 디코이 {decoy}(제외 {', '.join(sorted(keep))})")
    rec["isolated_seconds"] = round(time.time() - t0, 2)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{since[:19].replace(':', '')}-{host}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    post({"host": host, "source": "대응", "client": None, "user": None, "database": None,
          "result": f"격리(Deflect) — {why} ({rec['isolated_seconds']}초, 새 아웃바운드 → 디코이 {decoy})", "log_ts": since, "lines": []})
    return rec


def company_instances():
    """회사 서버 이름 → {id, private, public} (공인 IP는 재시작마다 바뀌어 매번 조회)"""
    env = yaml.safe_load((ROOT / "infra" / "env" / "aws.yml").read_text(encoding="utf-8"))
    ids = {h: v["instance_id"] for h, v in env["hosts"].items() if v.get("group") == "company" and v.get("instance_id")}
    res = aws("ec2", "describe-instances", "--instance-ids", *ids.values())
    by_id = {i["InstanceId"]: i for r in res["Reservations"] for i in r["Instances"]}
    return {h: {"id": i, "private": by_id[i].get("PrivateIpAddress"), "public": by_id[i].get("PublicIpAddress"),
                "sgs": [g["GroupId"] for g in by_id[i]["SecurityGroups"]],
                "root": next((m["Ebs"]["VolumeId"] for m in by_id[i].get("BlockDeviceMappings", [])
                              if m["DeviceName"] == by_id[i].get("RootDeviceName")), None),
                "tags": {t["Key"]: t["Value"] for t in by_id[i].get("Tags", [])}} for h, i in ids.items()}


def decide(alert, reg, ip2host):
    """확정 경보면 (출발 IP, 미끼 배치들, 이유), 아니면 (None, None, 이유)"""
    from correlate import bait_of
    if alert.get("source") in ("대응", "체인", "포렌식"):
        return None, None, "자기·파생 경보"
    r = suppress.match(alert, ip2host)
    if r:
        return None, None, f"억제 규칙 {r['id']}"
    text = alert.get("content") or ""
    if text.startswith("[AWS]"):   # CloudTrail → EventBridge → 수신기(11/28 handler.py 형식)
        m = re.search(r"출발 (\S+)", text)
        hits = bait_of({"result": text}, reg)
        return (m.group(1) if m else None), hits, "backup-legacy 키 사용"
    if alert.get("source") not in DECOY_SOURCES:
        return None, None, "미끼 사용 경로가 아님(열람·접촉은 경보만)"
    hits = [h for h in bait_of(alert, reg) if h["type"] in AUTO_TYPES]
    if not hits:
        return None, None, "미끼 값이 실리지 않은 디코이 접촉(경보만)"
    m = ADDR.search(alert.get("client") or "")
    return (m.group(1) if m else None), hits, "디코이에서 미끼 값 사용"


def post(body):
    url = None
    d = ROOT / "out" / "baits" / "destinations.yml"
    if d.exists():
        url = ((yaml.safe_load(d.read_text()) or {}).get("notify") or {}).get("collector_url")
    if not url:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(url, json.dumps(body, ensure_ascii=False).encode(),
                                                      {"Content-Type": "application/json"}), timeout=10)
    except OSError as e:
        print("  대응 경보 전송 실패:", e)


def wait_forensics(host, since, limit):
    """출발지 포렌식(correlate.py)이 이 서버의 스냅숏을 받을 때까지(최대 limit초) — 격리하면 관리 채널이 끊긴다"""
    end = time.time() + limit
    fdir = ROOT / "out" / "forensics"
    while time.time() < end:
        for c in sorted(fdir.glob(f"*-{host}/case.json"), reverse=True)[:5]:
            try:
                case = json.loads(c.read_text())
            except (OSError, ValueError):
                continue
            # P 특정(또는 복원) 결과가 사건에 적혔으면 스냅숏이 들어온 것(snapshot_took은 비어 있을 수 있음 — 12/1 시나리오 4)
            if case.get("started", "") >= since and (case.get("alert_to_p_seconds") is not None or case.get("summary")):
                return c.parent.name
        time.sleep(0.5)
    return None


SG = {}


def alert_since(alert, t0):
    """포렌식 사건을 고를 기준 = 그 경보의 시각 − 5초(12/2: "지금 − 60초"로 했더니 44초 전 다른 시나리오의 사건을 집었음)"""
    try:
        return datetime.fromtimestamp(datetime.fromisoformat((alert or {}).get("log_ts", "")).timestamp() - 5).astimezone().isoformat(timespec="milliseconds")
    except (TypeError, ValueError):
        return datetime.fromtimestamp(t0 - 20).astimezone().isoformat(timespec="milliseconds")


def isolate(host, why, alert=None, wait=0, inst=None):
    if profile()[0].get("response", {}).get("method") == "deflect":
        return isolate_deflect(host, why, alert, wait)
    t0 = time.time()
    since = now()
    inst = inst or company_instances()[host]
    sg = SG or SG.update(tf_out("ir_security_groups")) or SG
    rec = {"host": host, "instance": inst["id"], "why": why, "alert": alert, "started": since, "steps": []}
    if TAG_AT in inst["tags"]:
        print(f"  {host}는 이미 격리됨({inst['tags'][TAG_AT]})")
        return None
    step = lambda name: rec["steps"].append({"step": name, "t": round(time.time() - t0, 2)}) or print(f"  {rec['steps'][-1]['t']:6}s {name}")
    aws("ec2", "create-tags", "--resources", inst["id"], "--tags",
        f"Key={TAG_ORIG},Value={','.join(inst['sgs'])}", f"Key={TAG_AT},Value={since}")
    step("원래 보안 그룹 태그 " + ",".join(inst["sgs"]))
    if wait:
        lookback = alert_since(alert, t0)   # 포렌식은 경보 순간 이미 시작됨
        rec["forensics_case"] = wait_forensics(host, lookback, wait)
        step(f"포렌식 스냅숏 {'도착 ' + rec['forensics_case'] if rec['forensics_case'] else '없음(대기 끝)'}")
    aws("ec2", "modify-instance-attribute", "--instance-id", inst["id"], "--groups", sg["flush"])
    step("① ir-flush(전부 허용 — 연결 추적 해제)")
    time.sleep(float(CONF.get("flush_seconds", 2)))
    aws("ec2", "modify-instance-attribute", "--instance-id", inst["id"], "--groups", sg["isolation"])
    step("② ir-isolation(규칙 없음 — 격리)")
    rec["isolated_seconds"] = round(time.time() - t0, 2)
    if inst["root"]:
        s = aws("ec2", "create-snapshot", "--volume-id", inst["root"], "--description", f"ir {host} {since}",
                "--tag-specifications", f"ResourceType=snapshot,Tags=[{{Key=ir:host,Value={host}}}]")
        rec["snapshot"] = s.get("SnapshotId")
        step("③ 루트 EBS 스냅숏 " + str(rec["snapshot"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{since[:19].replace(':', '')}-{host}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    post({"host": host, "source": "대응", "client": inst["private"], "user": None, "database": None,
          "result": f"격리 — {why} ({rec['isolated_seconds']}초, 보안 그룹 {inst['sgs']} → ir-isolation, 스냅숏 {rec.get('snapshot')})",
          "log_ts": since, "lines": []})
    return rec


def release(host):
    prof, d = profile()
    if prof.get("response", {}).get("method") == "deflect":
        run_on(host, deflect_script(False, None, set()))
        print(f"{host}: Deflect 격리 해제")
        post({"host": host, "source": "대응", "client": None, "user": None, "database": None,
              "result": "격리 해제(Deflect)", "log_ts": now(), "lines": []})
        return
    inst = company_instances()[host]
    orig = inst["tags"].get(TAG_ORIG)
    if not orig:
        print(f"{host}: 격리 태그 없음")
        return
    aws("ec2", "modify-instance-attribute", "--instance-id", inst["id"], "--groups", *orig.split(","))
    aws("ec2", "delete-tags", "--resources", inst["id"], "--tags", f"Key={TAG_ORIG}", f"Key={TAG_AT}")
    print(f"{host}: 보안 그룹 되돌림 → {orig}")
    post({"host": host, "source": "대응", "client": inst["private"], "user": None, "database": None,
          "result": f"격리 해제 — 보안 그룹 {orig}", "log_ts": now(), "lines": []})


def cmd_watch(a):
    from chain import Ctx
    mode = CONF.get("mode", "detect")
    print(f"차단 모드 감시: {SINK} (mode={mode} — block일 때만 격리)")
    done = set()
    with open(SINK, encoding="utf-8") as f:
        f.seek(0, 2)
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.2)
                continue
            try:
                alert = json.loads(line).get("body") or {}
            except ValueError:
                continue
            ctx = Ctx.load()
            ip, hits, why = decide(alert, ctx.reg, ctx.ip2host)
            if not ip:
                continue
            if profile()[0].get("response", {}).get("method") == "deflect":   # 로컬: 회사 서버 주소는 레지스트리·인벤토리(사설 IP)
                inst = {h: {} for h in set(ctx.ip2host.values())}
                host = ctx.ip2host.get(ip)
            else:
                inst = company_instances()
                SG or SG.update(tf_out("ir_security_groups"))
                host = next((h for h, v in inst.items() if ip in (v["private"], v["public"])), None)
            label = f"{why} — 미끼 {[h['placement'] + '/' + h['type'] for h in hits or []]} 출발 {ip}"
            if not host:
                print(f"[{now()}] 기록만: {label} (회사 서버 아님)")
                continue
            if host in done:
                continue
            print(f"[{now()}] {'격리' if mode == 'block' else '격리 대상(detect 모드 — 안 함)'}: {host} ← {label}")
            if mode == "block":
                done.add(host)
                isolate(host, label, alert, wait=float(CONF.get("wait_forensics_seconds", 15)), inst=inst[host] or None)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("watch")
    i = sub.add_parser("isolate")
    i.add_argument("host")
    i.add_argument("--why", default="손으로 격리")
    r = sub.add_parser("release")
    r.add_argument("host")
    sub.add_parser("status")
    a = ap.parse_args()
    if a.cmd == "watch":
        cmd_watch(a)
    elif a.cmd == "isolate":
        isolate(a.host, a.why)
    elif a.cmd == "release":
        release(a.host)
    else:
        for h, v in company_instances().items():
            print(h, v["id"], v["sgs"], v["tags"].get(TAG_AT, "정상"))


if __name__ == "__main__":
    main()
