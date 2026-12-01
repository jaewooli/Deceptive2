#!/usr/bin/env python3
"""게스트마다 EC2 인스턴스 메타데이터(IMDSv2)와 VPC DHCP를 답한다(EC2 모양 게스트, GUEST_HW=aws). 표준 라이브러리만.
  /etc/guest/<이름>.meta.json: {"addr","mac","gw","prefix","dns","domain","hostname","mtu","tree":{경로: 값}}
  /etc/guest/<이름>.user-data: 있으면 /latest/user-data로 준다(첫 부팅 빌드 동안만 — 끝나면 지움 → 404, 이웃과 같음)
HTTP: 0.0.0.0:8169 — 게스트의 169.254.169.254:80을 guest-up의 nft가 여기로 돌린다. 어느 게스트인지는 출발 주소로.
  진짜 IMDS와 같게: 토큰 없는 GET 401(IMDSv2 필수), PUT /latest/api/token, 헤더 Server: EC2ws·Content-Type text/plain·Accept-Ranges none·Last-Modified
DHCP: UDP 67, 요청이 온 탭으로 답한다. 서버 식별자 = 게이트웨이(VPC는 .1), 임대 1시간·T1 30분·T2 52분 30초, MTU, DNS, 도메인, 호스트 이름(이웃 임대 파일 실측 12/1)
"""
import glob
import json
import os
import secrets
import socket
import struct
import threading
import time
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ETC = os.environ.get("META_ETC", "/etc/guest")
# 진짜 IMDS는 모든 API 버전 경로에 같은 값을 준다(cloud-init은 /2009-04-04/·/2021-03-23/ 등으로 묻는다 — 12/1 첫 빌드에서 막힘)
VERSIONS = ["1.0", "2007-01-19", "2007-03-01", "2007-08-29", "2007-10-10", "2007-12-15", "2008-02-01", "2008-09-01", "2009-04-04",
            "2011-01-01", "2011-05-01", "2012-01-12", "2014-02-25", "2014-11-05", "2015-10-20", "2016-04-19", "2016-06-30",
            "2016-09-02", "2018-03-28", "2018-08-17", "2018-09-24", "2019-10-01", "2020-10-27", "2021-01-03", "2021-03-23",
            "2021-07-15", "2022-09-24", "2023-09-23", "latest"]
PORT = int(os.environ.get("META_PORT", "8169"))
STARTED = formatdate(time.time(), usegmt=True)
TOKENS = {}   # 토큰 → (게스트 주소, 만료)


def guests():
    out = {}
    for f in glob.glob(f"{ETC}/*.meta.json"):
        try:
            g = json.load(open(f))
        except (OSError, ValueError):
            continue
        g["name"] = os.path.basename(f)[:-len(".meta.json")]
        out[g["addr"]] = g
    return out


class H(BaseHTTPRequestHandler):
    server_version = "EC2ws"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, code, body=b"", extra=()):
        self.send_response_only(code)
        for k, v in extra:   # 진짜 IMDS 헤더 순서: TTL → Content-Type → Accept-Ranges → Last-Modified → …(12/1 실측)
            self.send_header(k, v)
        self.send_header("Content-Type", "text/plain")
        if code == 200:
            self.send_header("Accept-Ranges", "none")
            self.send_header("Last-Modified", STARTED)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Date", formatdate(time.time(), usegmt=True))
        self.send_header("Server", "EC2ws")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        g = guests().get(self.client_address[0])
        if not g or self.path.rstrip("/") != "/latest/api/token":
            return self.send(404 if g else 403)
        try:
            ttl = int(self.headers.get("X-aws-ec2-metadata-token-ttl-seconds", ""))
        except ValueError:
            return self.send(400)
        if not 1 <= ttl <= 21600:
            return self.send(400)
        t = secrets.token_urlsafe(42)[:56] + "=="
        TOKENS[t] = (self.client_address[0], time.time() + ttl)
        self.send(200, t.encode(), [("X-Aws-Ec2-Metadata-Token-Ttl-Seconds", str(ttl))])

    def do_GET(self):
        ip = self.client_address[0]
        g = guests().get(ip)
        if not g:
            return self.send(403)
        tok = TOKENS.get(self.headers.get("X-aws-ec2-metadata-token", ""))
        if not tok or tok[0] != ip or tok[1] < time.time():
            return self.send(401)
        ttl = str(int(tok[1] - time.time()))
        p = self.path.split("?")[0]
        if p == "/":
            return self.send(200, "\n".join(VERSIONS).encode(), [("X-Aws-Ec2-Metadata-Token-Ttl-Seconds", ttl)])
        seg = p.split("/")
        if len(seg) > 1 and seg[1] in VERSIONS:
            p = "/latest/" + "/".join(seg[2:])
        if p in ("/latest/", "/latest"):
            kids = ["dynamic", "meta-data"] + (["user-data"] if os.path.exists(f"{ETC}/{g['name']}.user-data") else [])
            return self.send(200, "\n".join(kids).encode(), [("X-Aws-Ec2-Metadata-Token-Ttl-Seconds", ttl)])
        if p in ("/latest/user-data", "/latest/user-data/"):
            f = f"{ETC}/{g['name']}.user-data"
            return self.send(200, open(f, "rb").read(), [("X-Aws-Ec2-Metadata-Token-Ttl-Seconds", ttl)]) if os.path.exists(f) else self.send(404)
        tree = g["tree"]
        v = tree.get(p)
        if v is None and not p.endswith("/"):
            v = tree.get(p + "/")
        if v is None:
            return self.send(404)
        self.send(200, v.encode(), [("X-Aws-Ec2-Metadata-Token-Ttl-Seconds", ttl)])


# ---------------------------------------------------------------- DHCP
MAGIC = b"\x63\x82\x53\x63"


def opt(code, data):
    return bytes([code, len(data)]) + data


def ip4(a):
    return socket.inet_aton(a)


def dhcp_reply(req, g, kind):
    xid, flags, chaddr = req[4:8], req[10:12], req[28:44]
    mask = (0xffffffff << (32 - int(g["prefix"]))) & 0xffffffff
    hdr = struct.pack("!BBBB", 2, 1, 6, 0) + xid + b"\x00\x00" + flags + b"\x00" * 4 + ip4(g["addr"]) + b"\x00" * 4 + b"\x00" * 4 + chaddr
    hdr += b"\x00" * 64 + b"\x00" * 128
    o = opt(53, bytes([kind])) + opt(54, ip4(g["gw"])) + opt(51, struct.pack("!I", 3600)) + opt(58, struct.pack("!I", 1800)) + \
        opt(59, struct.pack("!I", 3150)) + opt(1, struct.pack("!I", mask)) + opt(28, ip4(g.get("broadcast") or g["addr"].rsplit(".", 1)[0] + ".255")) + \
        opt(3, ip4(g["gw"])) + opt(6, b"".join(ip4(d) for d in g["dns"])) + opt(15, g["domain"].encode()) + \
        opt(12, g["hostname"].encode()) + opt(26, struct.pack("!H", int(g["mtu"])))
    return hdr + MAGIC + o + b"\xff"


def parse_opts(p):
    out, i = {}, 240
    while i < len(p) and p[i] != 255:
        if p[i] == 0:
            i += 1
            continue
        out[p[i]] = p[i + 2:i + 2 + p[i + 1]]
        i += 2 + p[i + 1]
    return out


def dhcp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_PKTINFO, 1)
    s.bind(("0.0.0.0", 67))
    while True:
        data, anc, _, _ = s.recvmsg(4096, socket.CMSG_SPACE(12))
        if len(data) < 240 or data[0] != 1 or data[236:240] != MAGIC:
            continue
        ifindex = next((struct.unpack("I", d[:4])[0] for lvl, typ, d in anc if lvl == socket.IPPROTO_IP and typ == socket.IP_PKTINFO), 0)
        mac = ":".join(f"{b:02x}" for b in data[28:34])
        g = next((x for x in guests().values() if x["mac"].lower() == mac), None)
        if not g or not ifindex:
            continue
        t = parse_opts(data).get(53, b"\x00")[0]
        kind = {1: 2, 3: 5}.get(t)   # DISCOVER → OFFER, REQUEST → ACK
        if not kind:
            continue
        pkt = struct.pack("I4s4s", ifindex, b"\x00" * 4, b"\x00" * 4)
        try:
            s.sendmsg([dhcp_reply(data, g, kind)], [(socket.IPPROTO_IP, socket.IP_PKTINFO, pkt)], 0, ("255.255.255.255", 68))
        except OSError:
            pass


def main():
    threading.Thread(target=dhcp, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()


if __name__ == "__main__":
    main()
