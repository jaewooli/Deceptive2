#!/usr/bin/env python3
"""경보 억제(관리 쪽, 12/1) — 규칙은 forensics/suppress.yml. 체인(chain.py)·포렌식(correlate.py)·시나리오 판정(scenarios/run.sh)이 같이 쓴다.
  python3 forensics/suppress.py report --from-line N [--to-line M]   # 수신기 구간의 경보를 "경보 / 억제(규칙)"로 + 미끼 유형별 집계
  python3 forensics/suppress.py report --since 2026-12-01T14:00 [--until …]
원자료(webhook.jsonl)는 바꾸지 않는다 — 억제는 읽는 쪽의 판단이다(무엇을 왜 억제했는지 언제든 다시 셀 수 있게).
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
RULES_FILE = HERE / "suppress.yml"
SINK = Path("~/.cache/deceptive2-vm/webhook.jsonl").expanduser()
ADDR = re.compile(r"(\d+\.\d+\.\d+\.\d+)")
UNSET = {"unset", "4294967295", "-1"}
DECOY_SOURCES = {"sshd", "postgresql", "터널", "포트", "관문", "전환"}   # 전환 = Attivo Deflect(닫힌 포트 → 트랩), 12/1


def load_rules(path=RULES_FILE):
    return (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("rules") or []


RULES = load_rules()


def _one_of(want, got):
    return got in want if isinstance(want, list) else got == want


def _hit(m, alert, ip2host):
    a = alert.get("audit") or {}
    for k, want in m.items():
        if k == "host" and not _one_of(want, alert.get("host")):
            return False
        if k == "source" and not _one_of(want, alert.get("source")):
            return False
        if k in ("exe", "cmd") and not re.search(want, a.get(k) or ""):
            return False
        if k in ("result", "client") and not re.search(want, alert.get(k) or ""):
            return False
        if k == "uid" and str(a.get("uid")) != str(want):
            return False
        if k == "auid":
            got = str(a.get("auid")) if a.get("auid") is not None else None
            if got is None or (want == "unset") != (got in UNSET) or (want != "unset" and got != want):
                return False
        if k == "paths":
            ps = a.get("paths") or []
            if not ps or not all(re.search(want, p) for p in ps):
                return False
        if k == "from":
            mm = ADDR.search(alert.get("client") or "")
            if not mm or not _one_of(want, ip2host.get(mm.group(1))):
                return False
        if k == "user" and alert.get("user") != want:
            return False
    return True


def match(alert, ip2host=None, rules=None):
    """억제 규칙에 맞으면 그 규칙(dict), 아니면 None. 체인·포렌식 자기 경보는 억제 대상이 아님"""
    if alert.get("source") in (None, "체인", "포렌식"):
        return None
    for r in RULES if rules is None else rules:
        if _hit(r.get("match") or {}, alert, ip2host or {}):
            return r
    return None


def bait_kind(alert, bait_files, reg):
    """경보 → 미끼 유형 이름(판정표의 행). 감사 = 경로가 미끼 파일이면 그 유형, 아니면 "미끼 아닌 자격증명 파일"·"지속성"
    디코이 접촉 = "디코이 <source>"(투영·트랩은 레지스트리 유형 이름 그대로가 아니라 접촉한 서비스로)"""
    src = alert.get("source")
    if src == "감사":
        a = alert.get("audit") or {}
        types = sorted({reg["placements"][p]["type"] for path in a.get("paths") or [] for p in bait_files.get(path, [])})
        if types:
            return "/".join(types)
        return "지속성 경로(P0)" if a.get("key") == "persistence" else "미끼 아닌 자격증명 파일"
    if src in DECOY_SOURCES:
        return f"디코이 {src}({alert.get('host')})"
    return src or "?"


def _rows(a):
    lines = Path(a.sink).read_text(encoding="utf-8").splitlines()
    for n, line in enumerate(lines, 1):
        if a.from_line and n < a.from_line or a.to_line and n > a.to_line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        t = rec.get("received_at", "")
        if a.since and t < a.since or a.until and t > a.until:
            continue
        body = rec.get("body") or {}
        if "host" not in body and "source" not in body:
            continue   # 수신기 시험(probe)
        yield n, t, body


def cmd_report(a):
    sys.path.insert(0, str(HERE))
    from chain import Ctx   # 레지스트리(미끼 파일 경로)·회사 서버 주소
    ctx = Ctx.load()
    per_kind = defaultdict(Counter)
    per_rule = Counter()
    for n, t, al in _rows(a):
        r = match(al, ctx.ip2host)
        kind = bait_kind(al, ctx.bait_files, ctx.reg)
        per_kind[kind]["억제" if r else "경보"] += 1
        if r:
            per_rule[r["id"]] += 1
        au = al.get("audit") or {}
        who = f"{au.get('exe')} auid={au.get('auid')}" if au else (al.get("client") or "")
        if a.verbose or not r:
            print(f"{n:6} {t[11:19]} {'억제 ' + r['id'] if r else '경보':32} {al.get('host')}/{al.get('source')} "
                  f"{(al.get('result') or '')[:70]} — {who}")
    print("\n미끼 유형별(경보 = 억제 후에도 사람에게 가는 것):")
    for k, c in sorted(per_kind.items()):
        print(f"   {k:40} 경보 {c['경보']:3}  억제 {c['억제']:3}")
    print("규칙별 억제:", dict(per_rule) or "없음")
    return sum(c["경보"] for c in per_kind.values())


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--sink", default=str(SINK))
    r.add_argument("--from-line", type=int)
    r.add_argument("--to-line", type=int)
    r.add_argument("--since", help="received_at ISO(앞부분만 비교, 예 2026-12-01T14:00)")
    r.add_argument("--until")
    r.add_argument("-v", "--verbose", action="store_true", help="억제된 것도 한 줄씩")
    a = ap.parse_args()
    if a.cmd == "report":
        cmd_report(a)


if __name__ == "__main__":
    main()
