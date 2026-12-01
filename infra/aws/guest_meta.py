#!/usr/bin/env python3
"""EC2 모양 투영 디코이(GUEST_HW=aws)의 인스턴스 메타데이터 — 같은 구간의 진짜 이웃 서버 IMDS를 그대로 긁어 와 디코이 값으로 바꾼다(12/1).
  python3 infra/aws/guest_meta.py <이름> <주소/접두> <게이트웨이> <MAC> <역할 템플릿>   → 표준출력 JSON(팜 /etc/guest/<이름>.meta.json)
바꾸는 것: 인스턴스 ID·예약 ID·UUID·볼륨 ID(새로), MAC·ENI·서브넷·VPC(= 센서의 실제 투영 ENI), 사설 주소·호스트 이름(ip-a-b-c-d), 보안 그룹(서사 이름)
빼는 것(이웃엔 있음 — 한계): 공인 IPv4(투영 ENI엔 공인 IP 없음), IAM 역할 자격증명(진짜 자격증명을 디코이에 줄 수 없음),
  EC2 Instance Connect 키·identity-credentials, 서명된 인스턴스 신원 문서(signature·pkcs7 — 위조 불가)
"""
import ipaddress
import json
import secrets
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CRAWL = r'''
import urllib.request, json
B="http://169.254.169.254"
t=urllib.request.urlopen(urllib.request.Request(B+"/latest/api/token",method="PUT",headers={"X-aws-ec2-metadata-token-ttl-seconds":"60"})).read().decode()
def get(p):
    try: return urllib.request.urlopen(urllib.request.Request(B+p,headers={"X-aws-ec2-metadata-token":t})).read().decode()
    except Exception: return None
out={}
def walk(p):
    v=get(p)
    if v is None: return
    if p.endswith("/"):
        for line in v.splitlines():
            if line.endswith("/"): walk(p+line)
            else: out[p+line.split("=")[0]]=None if "credentials" in p or "managed-ssh-keys" in p else get(p+line.split("=")[0])
    else: out[p]=v
walk("/latest/meta-data/")
out["/latest/dynamic/instance-identity/document"]=get("/latest/dynamic/instance-identity/document")
print(json.dumps(out))
'''
DROP = ("/iam/", "/identity-credentials/", "/managed-ssh-keys/", "public-ipv4", "public-hostname", "ipv4-associations", "/public-keys/")


def aws(*a):
    return json.loads(subprocess.run(["aws", *a, "--output", "json"], capture_output=True, text=True, check=True).stdout)


def main():
    name, addr, gw, mac, template = sys.argv[1:6]
    env = yaml.safe_load((ROOT / "infra" / "env" / "aws.yml").read_text())
    net = ipaddress.ip_interface(addr)
    ip = str(net.ip)
    # 같은 구간의 회사 서버(이웃) — 서사상 같은 회사 같은 계정
    seg = {"10.0.1.0/24": "web-01", "10.0.2.0/24": "app-01"}.get(str(net.network), "app-01")
    leaf = json.loads(subprocess.run([str(ROOT / "infra/aws/ssh.sh"), seg, "python3 -"], input=CRAWL, capture_output=True,
                                     text=True, check=True).stdout)
    nmac = next(k.split("/macs/")[1].split("/")[0] for k in leaf if "/macs/" in k)
    old_ip = leaf["/latest/meta-data/local-ipv4"]
    eni = aws("ec2", "describe-network-interfaces", "--filters", f"Name=mac-address,Values={mac}")["NetworkInterfaces"][0]
    iid = "i-0" + secrets.token_hex(8)
    host = "ip-" + ip.replace(".", "-")
    fqdn = f"{host}.{leaf['/latest/meta-data/placement/region']}.compute.internal"
    sg_name = f"moayeyak-{template}-sg"
    sg_id = eni["Groups"][0]["GroupId"]
    tree = {}
    for k, v in leaf.items():
        if v is None or any(d in k for d in DROP):
            continue
        k = k.replace(nmac, mac)
        if k.endswith("/instance-id"):
            v = iid
        elif k.endswith("/reservation-id"):
            v = "r-0" + secrets.token_hex(8)
        elif k.endswith(("/local-ipv4", "/local-ipv4s")):
            v = ip
        elif k.endswith(("/local-hostname", "/hostname")):
            v = fqdn
        elif k.endswith("/mac"):
            v = mac
        elif k.endswith("/interface-id"):
            v = eni["NetworkInterfaceId"]
        elif k.endswith("/subnet-id"):
            v = eni["SubnetId"]
        elif k.endswith("/subnet-ipv4-cidr-block"):
            v = str(net.network)
        elif k.endswith("/security-group-ids"):
            v = sg_id
        elif k.endswith("/security-groups"):
            v = sg_name
        elif k.endswith("/instance-identity/document"):
            d = json.loads(v)
            d.update(instanceId=iid, privateIp=ip, pendingTime=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            v = json.dumps(d, indent=2).replace('": ', '" : ')
        tree[k] = v.replace(old_ip, ip) if isinstance(v, str) else v
    # 디렉터리 목록을 남은 잎으로 다시 만든다(진짜 IMDS처럼 하위 디렉터리는 "이름/")
    dirs = {}
    for k in list(tree):
        parts = k.split("/")
        for i in range(2, len(parts)):
            parent = "/".join(parts[:i]) + "/"
            child = parts[i] + ("/" if i < len(parts) - 1 else "")
            dirs.setdefault(parent, [])
            if child not in dirs[parent]:
                dirs[parent].append(child)
    for d, kids in dirs.items():
        tree.setdefault(d, "\n".join(kids))
    print(json.dumps({"addr": ip, "prefix": net.network.prefixlen, "gw": gw, "mac": mac, "dns": ["10.0.0.2"],
                      "domain": f"{leaf['/latest/meta-data/placement/region']}.compute.internal", "hostname": host, "mtu": 9001,
                      "instance_id": iid, "instance_type": leaf["/latest/meta-data/instance-type"],
                      "uuid": "ec2" + str(uuid.uuid4())[3:], "vol_id": "vol0" + secrets.token_hex(8), "tree": tree}, ensure_ascii=False))


if __name__ == "__main__":
    main()
