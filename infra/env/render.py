#!/usr/bin/env python3
"""환경 프로필(infra/env/<환경>.yml) → 미끼 엔진 입력(out/baits/inventory.yml·destinations.yml). 환경 차이는 프로필에만 둔다(docs/local-aws-parity.md).
  python3 infra/env/render.py local
레지스트리(out/baits/registry.json, 미끼 실제 값)는 건드리지 않는다. 디코이 호스트 키는 기존 값을 유지(없으면 서버에서 읽음).
"""
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__import__("os").environ.get("RENDER_OUT", ROOT / "out" / "baits"))


def main():
    env = sys.argv[1] if len(sys.argv) > 1 else "local"
    p = yaml.safe_load((ROOT / "infra/env" / f"{env}.yml").read_text())
    acc = p["access"]
    groups = {}
    for h, v in p["hosts"].items():
        if v.get("connection") == "local":
            hv = {"ansible_connection": "local", "ansible_python_interpreter": "/usr/bin/python3"}
        elif acc.get("transport") == "ssm":
            # SSH over SSM(infra/aws/proxy.sh) — aws_ssm 연결은 S3 버킷을 거쳐 파일을 옮기고 서버에 남김(11/29)
            hv = {"ansible_host": v.get("instance_id"),
                  "ansible_ssh_common_args": f"-o ProxyCommand='{ROOT}/infra/aws/proxy.sh %h %r' "
                                             "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"}
        else:
            hv = {"ansible_host": "127.0.0.1", "ansible_port": v["port"]}
        groups.setdefault(v["group"], {"hosts": {}})["hosts"][h] = hv
    inv = {"all": {"vars": {"ansible_user": acc["user"]}, "children": groups}}
    if acc.get("key"):
        inv["all"]["vars"]["ansible_ssh_private_key_file"] = str(Path(acc["key"]).expanduser())

    old = yaml.safe_load((OUT / "destinations.yml").read_text()) if (OUT / "destinations.yml").exists() else {}
    import hashlib
    prof = ROOT / "infra/env" / f"{env}.yml"
    # 렌더 뒤 프로필을 고치고 다시 렌더하지 않으면 엔진이 옛 값으로 돈다(11/23 실제로 일어남) → 해시를 남겨 엔진·검사가 비교
    dest = {"env": env, "profile": str(prof.relative_to(ROOT)), "profile_sha256": hashlib.sha256(prof.read_bytes()).hexdigest(),
            "lan_cidr": p["lan_cidr"]}
    for h, v in p["hosts"].items():
        if v["group"] == "decoys":
            key = (old.get(h) or {}).get("host_key")
            if not key and (v.get("port") or v.get("instance_id")):
                via = [str(ROOT / "infra/aws/ssh.sh"), h] if acc.get("transport") == "ssm" else [str(ROOT / "infra/local-vm/lab.sh"), "ssh", h]
                key = subprocess.run(via + ["cat /etc/ssh/ssh_host_ed25519_key.pub"],
                                     capture_output=True, text=True).stdout.split()[:2]
                key = " ".join(key)
            dest[h] = {"ip": v["ip"], "host_key": key}
    farm_host = next(h for h, v in p["hosts"].items() if v["group"] == "farms")
    f = p["farm"]
    dest["farm"] = {"host": farm_host, "ip": f["tunnel_endpoint"], "persist": f["persist"], "guest_cpus": f["guest"]["cpus"],
                    "guest": f["guest"]}
    sensor = next(h for h, v in p["hosts"].items() if v["group"] == "sensors")
    dest["sensor"] = {"host": sensor, "nics": {seg: s["sensor_nics"] for seg, s in p["segments"].items()}}
    dest["notify"] = dict(p.get("notify") or {})
    # 비밀값(웹훅 URL)은 프로필(커밋됨)에 안 두고 렌더 때 환경변수로(out/은 커밋 안 함 — 레지스트리와 같은 취급)
    for k, e in (("webhook_url", "NOTIFY_WEBHOOK_URL"), ("farm_webhook_url", "NOTIFY_FARM_WEBHOOK_URL")):
        if os.environ.get(e):
            dest["notify"][k] = os.environ[e]
    if acc.get("transport") == "ssm" and not dest["notify"].get("farm_webhook_url"):
        dest["notify"]["farm_webhook_url"] = dest["notify"].get("webhook_url")   # AWS 팜도 같은 수신기
        dest["notify"]["collector_url"] = dest["notify"].get("webhook_url")      # 포렌식·체인 경보도 같은 수신기(로컬은 config.yml sink_url)
    dest["access"] = {k: acc.get(k) for k in ("run", "run_local", "run_decoy", "run_py")}
    dest["access"]["key"] = str(Path(acc["key"]).expanduser()) if acc.get("key") else ""
    dest["access"]["local_hosts"] = [h for h, v in p["hosts"].items() if v.get("connection") == "local"]
    dest["segments"] = {seg: {"name": s["name"], "gw": s["gw"]} for seg, s in p["segments"].items()}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "inventory.yml").write_text(yaml.safe_dump(inv, allow_unicode=True, sort_keys=False))
    (OUT / "destinations.yml").write_text(yaml.safe_dump(dest, allow_unicode=True, sort_keys=False))
    print(f"{env}: inventory {sum(len(g['hosts']) for g in groups.values())}대, 구간 {len(p['segments'])}, 팜 {farm_host}({f['tunnel_endpoint']})")


if __name__ == "__main__":
    main()
