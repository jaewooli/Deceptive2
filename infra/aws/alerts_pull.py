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


def fetch(start_ms):
    args = ["aws", "logs", "filter-log-events", "--log-group-name", GROUP, "--start-time", str(start_ms),
            "--filter-pattern", '"received_at"', "--output", "json"]
    ev, token = [], None
    while True:
        r = json.loads(subprocess.run(args + (["--next-token", token] if token else []), check=True,
                                      capture_output=True, text=True).stdout)
        ev += r.get("events", [])
        token = r.get("nextToken")
        if not token:
            return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=10, help="처음 시작할 때 몇 분 전부터")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    seen = set(SEEN.read_text().split()) if SEEN.exists() else set()
    start = int((time.time() - a.since * 60) * 1000)
    while True:
        new = 0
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
