#!/usr/bin/env python3
"""노출 제거(Illusive Attack Surface Manager 대응, 변경 F·11/27 결정 "자동 탐색") — 회사 서버에 실제로 남은 자격증명·연결을 찾는다.
  python3 forensics/exposure.py scan [서버…]     # 기본: 회사 서버 전부. 결과 out/exposure/<시각>.json + 표
미끼(레지스트리 배치)와 실제 노출을 나눈다: 미끼 = 남겨야 할 것, 실제 노출 = 원청이라면 먼저 없앨 것(위생이 디셉션과 경쟁 — plan-wbs 2절 6번).
수집기는 표준입력으로 보내 실행 뒤 남지 않는다(출발지 포렌식 수집기와 같은 방식). 수집기 자신의 감사 경보는 collectors.jsonl로 체인·억제에서 거른다.
찾는 것(Illusive ASM 범주를 리눅스 서버로): SSH 개인키(암호 없음 여부), AWS 자격증명 파일·키 문자열, .pgpass·.netrc·.git-credentials,
  평문 비밀번호가 든 설정(.env·*.conf·*.ini·*.yml의 password/secret/token=값), 셸 기록 속 비밀번호·키, 프로세스 환경변수의 비밀값,
  known_hosts·ssh config가 가리키는 다른 서버(연결 노출)
값은 관리 쪽으로 가져오지 않는다(위치·종류·지문/앞 4글자만).
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "infra" / "checks"))
sys.path.insert(0, str(HERE))

COLLECT = r'''
import os, re, json, glob, hashlib, pwd, subprocess
print(json.dumps({"pid": os.getpid()}), flush=True)
F = []
def add(kind, where, detail, owner=None):
    F.append({"kind": kind, "where": where, "detail": detail, "owner": owner})
def own(p):
    try: return pwd.getpwuid(os.stat(p).st_uid).pw_name
    except Exception: return None
def read(p, n=200000):
    try:
        with open(p, "rb") as f: return f.read(n).decode("utf-8", "replace")
    except Exception: return ""
# 패키지가 깐 그대로의 파일은 노출이 아니다(배포판 예시 설정의 "passwd=files" 등) — dpkg md5와 같으면 건너뜀
PKG = {}
for mf in glob.glob("/var/lib/dpkg/info/*.md5sums"):
    for l in read(mf, 10**7).splitlines():
        if "  " in l:
            m, f = l.split("  ", 1); PKG["/" + f] = m
st = read("/var/lib/dpkg/status", 10**8)
for m in re.finditer(r"^ (/\S+) ([0-9a-f]{32})", st, re.M):
    PKG[m.group(1)] = m.group(2)
def pristine(p):
    m = PKG.get(p)
    if not m: return False
    try: return hashlib.md5(open(p, "rb").read()).hexdigest() == m
    except Exception: return False
homes = sorted({u.pw_dir for u in pwd.getpwall() if os.path.isdir(u.pw_dir) and u.pw_dir not in ("/", "/nonexistent", "/bin", "/usr/sbin", "/dev")})
SECRET = re.compile(r"(?i)\b([A-Z0-9_]*(?:PASSWORD|PASSWD|PASS|SECRET|TOKEN|API_KEY|PRIVATE_KEY)[A-Z0-9_]*)\s*[:=]\s*['\"]?([^'\"\s#]{4,})")
URLPW = re.compile(r"[a-z][a-z0-9+.-]*://([^:/\s@]+):([^@\s/]{3,})@([^/\s:]+)")
AKID = re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b")
for h in homes:
    for p in glob.glob(h + "/.ssh/*"):
        t = read(p, 4096)
        if "PRIVATE KEY" in t:
            enc = "ENCRYPTED" in t or "bcrypt" in read(p)
            add("ssh_private_key", p, "암호 있음" if enc else "암호 없음", own(p))
        if os.path.basename(p) in ("known_hosts",):
            add("known_hosts", p, f"{sum(1 for l in t.splitlines() if l and not l.startswith('#'))}개 항목", own(p))
        if os.path.basename(p) == "config":
            hosts = re.findall(r"(?im)^\s*HostName\s+(\S+)", read(p))
            add("ssh_config", p, "→ " + ",".join(hosts), own(p))
    for name, kind in ((".aws/credentials", "aws_credentials"), (".pgpass", "pgpass"), (".netrc", "netrc"), (".git-credentials", "git_credentials"), (".my.cnf", "mysql_cnf")):
        p = os.path.join(h, name)
        if os.path.isfile(p):
            t = read(p)
            ids = sorted({m.group(0)[:8] + "…" for m in AKID.finditer(t)})
            add(kind, p, (" ".join(ids) or f"{len(t.splitlines())}줄") + ("" if kind != "aws_credentials" else " 프로필 " + ",".join(re.findall(r"^\[([^\]]+)\]", t, re.M))), own(p))
    for hist in (".bash_history", ".psql_history", ".mysql_history", ".python_history"):
        p = os.path.join(h, hist)
        t = read(p)
        hits = [l[:60] for l in t.splitlines() if SECRET.search(l) or URLPW.search(l) or AKID.search(l) or re.search(r"(?i)(PGPASSWORD=|-p\S{3,}|sshpass)", l)]
        if hits:
            add("history_secret", p, f"{len(hits)}줄", own(p))
for top in ["/srv", "/opt", "/etc", "/var/www"] + homes:
    for dp, dn, fn in os.walk(top):
        dn[:] = [d for d in dn if d not in (".git", "node_modules", ".venv", "__pycache__", "site-packages", "ssl", "pki", "proc")]
        for f in fn:
            if not re.search(r"(?i)(\.env$|\.conf$|\.cnf$|\.ini$|\.ya?ml$|\.json$|\.properties$|\.service$|settings\.py$|config\.py$)", f):
                continue
            p = os.path.join(dp, f)
            if os.path.islink(p) or pristine(p): continue
            try:
                if os.path.getsize(p) > 200000: continue
            except OSError: continue
            t = read(p)
            for m in SECRET.finditer(t):
                v = m.group(2)
                if re.fullmatch(r"(?i)passwd|shadow|password_encryption|pass(prompt)?_regex|passprompt_regex", m.group(1)): continue   # 설정 이름일 뿐(nsswitch·postgresql.conf)
                if v.lower() in ("none", "null", "false", "true", "changeme", "xxx", "******") or v.startswith(("$", "{", "%", "<", "os.", "env")) or "(" in v: continue
                add("plaintext_secret", p, f"{m.group(1)}={v[:2]}…", own(p))
            for m in URLPW.finditer(t):
                add("url_password", p, f"{m.group(1)}:…@{m.group(3)}", own(p))
for d in glob.glob("/proc/[0-9]*"):
    try:
        env = open(d + "/environ", "rb").read().split(b"\0")
        comm = open(d + "/comm").read().strip()
    except Exception: continue
    unit = (re.findall(r"/([^/]+\.service)", read(d + "/cgroup")) or [""])[-1]
    keys = []
    for e in env:
        e = e.decode("utf-8", "replace")
        k = e.split("=", 1)[0]
        if k.startswith("SNAP"): continue   # snap 실행 환경(비밀 아님)
        if re.search(r"(?i)(PASSWORD|SECRET|TOKEN|_KEY$|DATABASE_URL|_DB_URL)", k) or URLPW.search(e):
            keys.append(k)
    for k in sorted(set(keys)):
        add("process_env", unit or f"{comm}[{os.path.basename(d)}]", k, None)
seen = set(); U = []
for f in F:
    k = (f["kind"], f["where"], f["detail"])
    if k not in seen: seen.add(k); U.append(f)
print(json.dumps({"findings": U}))
'''


def scan(hosts):
    import paths
    import yaml
    from chain import Ctx
    v, dest = paths.variables()
    ctx = Ctx.load()
    bait_paths = {p: pid for p, pids in ctx.bait_files.items() for pid in pids}
    bait_vals = {}
    for pid, p in ctx.reg["placements"].items():
        if p["status"] in ("active", "paused"):
            val = str(p.get("ident", {}).get("value") or "")
            if val:
                bait_vals[val] = pid
    inv = yaml.safe_load((ROOT / "out" / "baits" / "inventory.yml").read_text())["all"]["children"]
    hosts = hosts or sorted(inv.get("company", {}).get("hosts", {}))
    out = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "hosts": {}}
    import subprocess
    for h in hosts:
        paths.VARS = v
        tpl = (dest.get("access") or {}).get("run_py")   # 출발지 포렌식 수집기와 같은 통로(표준입력 python3 -)
        r = subprocess.run(tpl.format(host=h, root=ROOT), shell=True, input=COLLECT,
                           capture_output=True, text=True, timeout=300)
        lines = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
        if not lines:
            print(f"{h}: 수집 실패 {r.stderr[-300:]}")
            continue
        with open(ROOT / "out" / "forensics" / "collectors.jsonl", "a") as cf:   # 수집기 자신의 감사 경보를 체인·억제가 거르게
            cf.write(json.dumps({"host": h, "pid": str(lines[0]["pid"]), "what": "exposure", "at": out["at"]}) + "\n")
        fs = lines[-1]["findings"]
        live = {b: p for b, p in ctx.reg["placements"].items() if p["status"] in ("active", "paused") and p["host"] == h}
        decoys = set(inv.get("decoys", {}).get("hosts", {})) | {p["anchor"]["name"] for p in ctx.reg["placements"].values()
                                                                if p["type"] == "projection" and p["status"] == "active"}
        def key_bait(k):   # 변수 이름이 미끼 자리 이름에 있으면(REPORT_DB_URL 등) 그 미끼
            return next((b for b, p in live.items() if k and (":" + k) in p["anchor_key"]), None)
        for f in fs:
            k = f["detail"].split("=")[0]
            if f["kind"] == "url_password":   # 사용자·호스트로: 미끼 DB 계정이거나 디코이를 가리키면 미끼
                user, host = f["detail"].split(":")[0], f["detail"].split("@")[-1]
                pid = next((b for val, b in bait_vals.items() if val == user), None) or \
                    (next((b for b, p in live.items() if p["type"] in ("env_db_url", "sync_service") and bait_paths.get(f["where"]) == b), None)
                     if host in decoys else None)
            elif f["kind"] == "plaintext_secret":
                pid = key_bait(k)
            elif f["kind"] == "process_env":
                unit = f["where"].removesuffix(".service")
                pid = key_bait(k) or next((b for b, p in live.items() if p["anchor_key"].endswith(":" + unit)), None)
            else:
                pid = bait_paths.get(f["where"])
            if not pid and f["where"] == "/srv/app/public/.env" and (ROOT / "out" / "experiment" / "state.json").exists():
                pid = "T7-experiment"   # 공개 노출 실험의 T7(레지스트리 밖 — infra/aws/experiment.sh가 둠)
            f["bait"] = pid
            f["bait_type"] = ("T7 실험" if pid == "T7-experiment" else ctx.reg["placements"][pid]["type"]) if pid else None
        out["hosts"][h] = fs
    d = ROOT / "out" / "exposure"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
    f.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for h, fs in out["hosts"].items():
        print(f"\n== {h}: 실제 노출 {sum(1 for x in fs if not x['bait'])}건 / 미끼 {sum(1 for x in fs if x['bait'])}건")
        for x in sorted(fs, key=lambda x: (bool(x["bait"]), x["kind"])):
            tag = f"미끼({x['bait_type']})" if x["bait"] else "실제"
            print(f"   {tag:22} {x['kind']:17} {x['where'][:60]:60} {x['detail'][:50]} {x['owner'] or ''}")
    print(f"\n결과: {f}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("hosts", nargs="*")
    a = ap.parse_args()
    scan(a.hosts)


if __name__ == "__main__":
    main()
