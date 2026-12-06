#!/usr/bin/env python3
"""프로젝트 1 구성도 생성기 (AWS 아키텍처 다이어그램 형식, AWS 공식 아이콘).

실행: python3 docs/projects/architecture/generate.py
  → docs/projects/arch-{simple,detail}-{attacker,defender}.svg + .png(헤드리스 Chrome)
  → docs/projects/architecture.pptx (python-pptx·ImageMagick이 있으면, 네 장을 PowerPoint 도형으로 — 고쳐 쓸 수 있음)

네 장:
  simple-attacker  간단 · 공격자에게 보이는 모습(디코이도 평범한 서버, 감시·설비 없음)
  simple-defender  간단 · 방어자가 아는 모습(디코이·투영·트랩·경보 흐름)
  detail-attacker  상세 · 공격자가 서버마다 보게 되는 포트·프로세스·파일
  detail-defender  상세 · 서버마다 도는 프로세스와 흐름 1~12(부록 2절 표와 같은 번호)
아이콘: icons/ (AWS Architecture Icons, Asset Package 2025-02-07)
"""
import base64
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ICON_DIR = HERE / "icons"
FONT = "'Noto Sans KR','NanumSquare','NanumGothic','Malgun Gothic',sans-serif"

ICON = {
    "cloud": "AWS-Cloud-logo_32", "region": "Region_32", "vpc": "Virtual-private-cloud-VPC_32",
    "public": "Public-subnet_32", "private": "Private-subnet_32", "ec2c": "EC2-instance-contents_32",
    "server_c": "Server-contents_32", "corp": "Corporate-data-center_32",
    "ec2": "Res_Amazon-EC2_Instance_48", "ec2svc": "Arch_Amazon-EC2_48", "eip": "Res_Amazon-EC2_Elastic-IP-Address_48",
    "igw": "Res_Amazon-VPC_Internet-Gateway_48", "nat": "Res_Amazon-VPC_NAT-Gateway_48",
    "eni": "Res_Amazon-VPC_Elastic-Network-Interface_48", "vpce": "Res_Amazon-VPC_Endpoints_48",
    "vpn": "Res_Amazon-VPC_VPN-Connection_48",
    "bucket": "Res_Amazon-Simple-Storage-Service_Bucket_48", "s3": "Arch_Amazon-Simple-Storage-Service_48",
    "iam": "Arch_AWS-Identity-and-Access-Management_48", "key": "Res_AWS-Identity-Access-Management_Long-Term-Security-Credential_48",
    "role": "Res_AWS-Identity-Access-Management_Role_48",
    "trail": "Arch_AWS-CloudTrail_48", "eb": "Arch_Amazon-EventBridge_48", "lambda": "Arch_AWS-Lambda_48",
    "cw": "Arch_Amazon-CloudWatch_48", "cwlogs": "Res_Amazon-CloudWatch_Logs_48", "ssm": "Arch_AWS-Systems-Manager_48",
    "container": "Res_Amazon-Elastic-Container-Service_Container-1_48",
    "user": "Res_User_48_Light", "client": "Res_Client_48_Light", "internet": "Res_Internet_48_Light",
    "server": "Res_Server_48_Light", "doc": "Res_Document_48_Light", "cred": "Res_Credentials_48_Light",
    "alert": "Res_Alert_48_Light", "logs": "Res_Logs_48_Light",
}
_cache = {}
def icon_uri(name):
    if name not in _cache:
        data = (ICON_DIR / f"{ICON[name]}.svg").read_bytes()
        _cache[name] = "data:image/svg+xml;base64," + base64.b64encode(data).decode()
    return _cache[name]

# AWS 그룹 색
C_CLOUD, C_REGION, C_VPC = "#232F3E", "#00A4A6", "#8C4FFF"
C_PUB, C_PUB_BG, C_PRIV, C_PRIV_BG = "#7AA116", "#F2F6E8", "#00A4A6", "#E6F6F7"
C_EC2, C_GRAY, C_TEXT, C_SUB = "#ED7100", "#7D8998", "#232F3E", "#545B64"
# 흐름 색
FLOW = {"normal": "#232F3E", "attack": "#D13212", "decep": "#ED7100", "alert": "#2F6FD1",
        "mgmt": "#3B8A2E", "recon": "#8A8F98"}
# 꼬리표 색 (방어자 그림)
TAG = {"디코이": "#D13212", "미끼": "#B7791F", "트랩": "#ED7100", "투영": "#ED7100",
       "디셉션 설비": "#6B40BF", "감시": "#2F6FD1"}


class Svg:
    """그림 하나. SVG 문자열(o, top)과 PowerPoint로 옮길 도형 목록(p, ptop)을 함께 쌓는다."""
    def __init__(self, w, h):
        self.w, self.h, self.o, self.top, self.p, self.ptop = w, h, [], [], [], []

    def rect(self, x, y, w, h, fill="#fff", stroke=C_TEXT, sw=1.5, dash="", rx=0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="{sw}"{d}/>')
        self.p.append(dict(t="rect", x=x, y=y, w=w, h=h, fill=fill, stroke=stroke, sw=sw, dash=dash, rx=rx))

    def text(self, x, y, s, size=15, color=C_TEXT, bold=False, anchor="start", top=False):
        b = ' font-weight="700"' if bold else ""
        (self.top if top else self.o).append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{b}>{escape(s)}</text>')
        (self.ptop if top else self.p).append(
            dict(t="text", x=x, y=y, s=s, size=size, color=color, bold=bold, anchor=anchor))

    def icon(self, name, x, y, size=48):
        self.o.append(f'<image href="{icon_uri(name)}" x="{x}" y="{y}" width="{size}" height="{size}"/>')
        self.p.append(dict(t="img", name=name, x=x, y=y, size=size))

    def group(self, x, y, w, h, ico, title, stroke, fill="none", dash="", sub="", tcolor=None):
        """AWS 그룹: 네모 테두리, 왼쪽 위 모서리에 32px 아이콘, 그 오른쪽에 제목."""
        self.rect(x, y, w, h, fill, stroke, 1.6, dash)
        self.icon(ico, x, y, 32)
        self.text(x + 42, y + 22, title, 16, tcolor or stroke, True)
        if sub:
            self.text(x + 42 + 9.2 * len(title) + 24, y + 22, sub, 13.5, C_SUB)

    def node(self, cx, y, ico, label, sub=(), size=56, tags=(), color=C_TEXT):
        """아이콘 + 아래 가운데 라벨. 라벨 아래 끝의 y를 돌려준다(화살표 시작점)."""
        self.icon(ico, cx - size / 2, y, size)
        ty = y + size + 20
        self.text(cx, ty, label, 15.5, color, True, "middle")
        for s in sub:
            ty += 19
            self.text(cx, ty, s, 13, C_SUB, anchor="middle")
        if tags:
            self.tags(cx, ty + 10, tags, center=True)
            ty += 32
        return ty + 10

    def tags(self, x, y, names, center=False):
        widths = [len(n) * 13 + 18 for n in names]
        total = sum(widths) + 6 * (len(names) - 1)
        cx = x - total / 2 if center else x
        for n, wd in zip(names, widths):
            c = TAG.get(n.split()[0], TAG.get(n, C_GRAY))
            self.o.append(f'<rect x="{cx}" y="{y}" width="{wd}" height="22" rx="11" fill="{c}"/>')
            self.o.append(f'<text x="{cx + wd / 2}" y="{y + 16}" font-size="12.5" fill="#fff" text-anchor="middle" '
                          f'font-weight="700">{escape(n)}</text>')
            self.p.append(dict(t="pill", x=cx, y=y, w=wd, h=22, fill=c, s=n, size=12.5))
            cx += wd + 6

    def card(self, x, y, w, h, title, sub, sections, ico="ec2c", stroke=C_EC2, fill="#fff", dash="",
             tags=(), size=14.5, lh=20):
        """EC2 instance contents 그룹 모양의 카드. sections = [(제목, 색, [줄...])]."""
        self.rect(x, y, w, h, fill, stroke, 1.8, dash)
        self.icon(ico, x, y, 32)
        self.text(x + 42, y + 23, title, 18, C_TEXT, True)
        if tags:
            self.tags(x + 54 + _w(title, 18), y + 6, tags)
        cy = y + 50
        if sub:
            self.text(x + 14, cy, sub, 13, C_SUB)
            cy += 26
        for head, col, lines in sections:
            self.text(x + 14, cy, head, 13.5, col, True)
            cy += lh
            for ln in lines:
                self.text(x + 22, cy, ln, size)
                cy += lh
            cy += 7
        assert cy <= y + h + 12, (title, cy, y + h)

    def line(self, pts, color, dash="", head=True, width=2.4):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{x},{y}" for x, y in pts)
        kind = next(k for k, c in FLOW.items() if c == color)
        me = f' marker-end="url(#e-{kind})"' if head else ""
        self.o.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}" '
                      f'stroke-linejoin="round"{me}{d}/>')
        self.p.append(dict(t="poly", pts=pts, color=color, dash=dash, head=head, width=width))

    def arrow(self, pts, kind, num=None, at=None, dash=None, label=None, lab_at=None, lab_anchor="middle",
              head=True):
        c = FLOW[kind]
        if dash is None:
            dash = "7 5" if kind in ("decep", "recon") else ""
        self.line(pts, c, dash, head)
        if num is not None:
            x, y = at
            self.top.append(f'<circle cx="{x}" cy="{y}" r="14" fill="{c}" stroke="#fff" stroke-width="2.5"/>')
            self.top.append(f'<text x="{x}" y="{y + 5.5}" font-size="14.5" fill="#fff" text-anchor="middle" '
                            f'font-weight="700">{num}</text>')
            self.ptop.append(dict(t="badge", x=x, y=y, r=14, fill=c, s=str(num)))
        if label:
            lx, ly = lab_at
            self.text(lx, ly, label, 13, c, True, lab_anchor, top=True)

    def legend(self, x, y, items, title="범례"):
        self.text(x, y, title, 14, C_TEXT, True)
        y += 14
        for kind, name in items:
            c = FLOW[kind]
            self.line([(x, y + 10), (x + 44, y + 10)], c, "7 5" if kind in ("decep", "recon") else "", width=2.6)
            self.text(x + 56, y + 15, name, 13.5)
            y += 26
        return y

    def note(self, x, y, w, lines, title=None, color=C_SUB):
        h = 22 * len(lines) + (34 if title else 14) + 6
        self.rect(x, y, w, h, "#FAFAFA", "#D5DBDB", 1.2, rx=4)
        cy = y + 24
        if title:
            self.text(x + 14, cy, title, 14.5, C_TEXT, True)
            cy += 24
        for ln in lines:
            self.text(x + 14, cy, ln, 13.5, color)
            cy += 22
        return y + h

    def save(self, name, title, subtitle):
        self.name, self.title = name, title
        head = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">', "<defs>"]
        for k, c in FLOW.items():
            head.append(f'<marker id="e-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
        head.append("</defs>")
        head.append(f'<rect width="{self.w}" height="{self.h}" fill="#fff"/>')
        head.append(f'<text x="32" y="46" font-size="27" font-weight="700" fill="{C_TEXT}">{escape(title)}</text>')
        head.append(f'<text x="32" y="74" font-size="15" fill="{C_SUB}">{escape(subtitle)}</text>')
        self.p[:0] = [dict(t="text", x=32, y=46, s=title, size=27, color=C_TEXT, bold=True, anchor="start"),
                      dict(t="text", x=32, y=74, s=subtitle, size=15, color=C_SUB, bold=False, anchor="start")]
        svg = "\n".join(head + self.o + self.top + ["</svg>"])
        self.path = OUT / f"{name}.svg"
        self.path.write_text(svg, encoding="utf-8")
        return self


# ───────────────────────── 공통 틀 ─────────────────────────
def frame(s, x, y, w, h, region_note="ap-northeast-2 (서울)"):
    s.group(x, y, w, h, "cloud", "AWS Cloud", C_CLOUD)
    s.group(x + 20, y + 46, w - 40, h - 66, "region", "Region", C_REGION, dash="6 4", sub=region_note)


def igw(s, x, cy):
    """VPC 왼쪽 테두리 위의 인터넷 게이트웨이."""
    s.icon("igw", x - 22, cy - 22, 44)
    s.text(x, cy - 28, "IGW", 12.5, C_SUB, anchor="middle")


def entry(s, ax, cy, gx, tx):
    """공격자 → IGW → 대상(같은 높이의 직선 두 개)."""
    s.arrow([(ax, cy), (gx - 24, cy)], "attack", 1, ((ax + gx - 24) / 2, cy))
    s.arrow([(gx + 24, cy), (tx, cy)], "attack")


# ───────────────────────── 1. 간단 · 공격자 ─────────────────────────
def simple_attacker():
    s = Svg(1640, 1020)
    frame(s, 230, 110, 1380, 800)
    s.group(280, 200, 960, 680, "vpc", "VPC", C_VPC, sub="10.0.0.0/16 · 모아예약")
    s.group(310, 250, 900, 270, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(310, 550, 900, 300, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")

    s.node(105, 290, "user", "공격자", ["인터넷"], color=FLOW["attack"])
    igw(s, 280, 318)
    s.node(640, 290, "ec2", "web-01", ["모아예약 웹", "공인 IP · 80"])
    s.node(890, 290, "ec2", "stg-01", ["스테이징", "22 · 80"])
    s.node(1130, 290, "nat", "NAT gateway", ["바깥으로 나가는 길"])
    s.node(640, 600, "ec2", "app-01", ["운영 DB", "22 · 5432 · 6379"])
    s.node(890, 600, "ec2", "db-backup-01", ["옛 백업 서버", "22 · 5432"])
    s.node(1130, 600, "ec2", "dev-01", ["개발 서버", "22 · 5432"])

    s.node(1430, 270, "s3", "Amazon S3", ["DB 백업 버킷"])
    s.node(1430, 600, "iam", "AWS API", ["IAM 액세스 키로 호출"])

    entry(s, 150, 318, 280, 608)
    s.arrow([(676, 318), (858, 318)], "recon", 3, (767, 318))
    s.arrow([(625, 420), (625, 596)], "recon")
    s.arrow([(665, 420), (665, 470), (1130, 470), (1130, 596)], "recon")
    s.arrow([(645, 420), (645, 500), (890, 500), (890, 596)], "attack", 2, (770, 500))
    s.arrow([(676, 640), (740, 640), (740, 830), (1265, 830), (1265, 628), (1398, 628)], "attack", 4, (1000, 830))

    s.legend(1300, 760, [("attack", "공격자가 따라갈 길"), ("recon", "둘러보면 보이는 서버")])
    s.note(40, 930, 1570, [
        "① 웹으로 web-01에 들어온다(초기 침투는 전제)   ② web-01의 설정 파일·SSH 키·명령 기록·DB 연결이 db-backup-01을 가리킨다",
        "③ 내부를 둘러보면 이웃 서버(stg-01·app-01·dev-01)의 열린 포트가 보인다   ④ app-01에서 찾은 AWS 키로 AWS API를 부른다",
    ])
    return s.save("arch-simple-attacker", "구성도 · 간단 · 공격자 시점",
                  "공격자 눈에 보이는 모아예약. 모든 서버가 평범한 회사 서버로 보이고, 디코이·투영·감시 장치는 보이지 않는다")


# ───────────────────────── 2. 간단 · 방어자 ─────────────────────────
def simple_defender():
    s = Svg(1900, 1230)
    frame(s, 230, 110, 1390, 1010)
    s.group(280, 200, 930, 890, "vpc", "VPC", C_VPC, sub="10.0.0.0/16")
    s.group(310, 250, 870, 250, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(310, 530, 870, 290, "private", "Private subnet · internal", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")
    s.group(310, 850, 870, 210, "private", "Private subnet · farm", C_PRIV, C_PRIV_BG, sub="10.0.3.0/24 · 회사 망에서 직접 못 감")

    s.node(105, 280, "user", "공격자", ["인터넷"], color=FLOW["attack"])
    igw(s, 280, 300)
    s.node(450, 280, "ec2", "web-01", ["모아예약 웹"], tags=("미끼", "트랩"))
    s.node(770, 280, "eni", "stg-01 주소", ["센서의 ENI"], tags=("투영",))
    s.node(1070, 280, "nat", "NAT gateway", [])
    s.node(450, 570, "ec2", "app-01", ["운영 DB"], tags=("미끼", "트랩"))
    s.node(770, 570, "ec2", "db-backup-01", ["옛 백업 서버, 실제 OS"], tags=("디코이",))
    s.node(1070, 570, "ec2", "sensor", ["투영 ENI · dev-01 주소"], tags=("디셉션 설비",))
    s.node(770, 880, "ec2svc", "farm", ["KVM VM stg-01·dev-01, 트랩 서비스"], tags=("디코이", "디셉션 설비"))

    X = 1420
    b1 = s.node(X, 190, "trail", "CloudTrail", ["미끼 AWS 키 사용"])
    b2 = s.node(X, 360, "eb", "EventBridge", [])
    b3 = s.node(X, 510, "lambda", "Lambda", ["경보 받기(함수 URL)"])
    b4 = s.node(X, 690, "cwlogs", "CloudWatch Logs", ["경보·로그 모음"])
    s.node(X, 880, "ssm", "Systems Manager", ["관리 접속·배치"])
    s.node(1770, 690, "client", "관리 PC", ["거르기·묶기·추적"], color=FLOW["mgmt"])

    entry(s, 150, 300, 280, 418)
    s.arrow([(486, 308), (738, 308)], "attack", 2, (610, 308))
    s.arrow([(450, 450), (450, 480), (770, 480), (770, 566)], "attack", label="미끼를 따라감",
            lab_at=(610, 472))
    s.arrow([(806, 290), (980, 290), (980, 470), (1070, 470), (1070, 566)], "decep")
    s.arrow([(1070, 740), (1070, 770), (810, 770), (810, 876)], "decep", 3, (940, 770))
    s.arrow([(414, 332), (296, 332), (296, 920), (733, 920)], "decep", 4, (296, 760))
    s.arrow([(414, 600), (296, 600)], "decep", head=False)
    s.arrow([(1212, 538), (1385, 538)], "alert", 5, (1300, 538))
    s.arrow([(X, b1), (X, 356)], "alert", 6, (X, (b1 + 356) / 2))
    s.arrow([(X, b2), (X, 506)], "alert")
    s.arrow([(X, b3), (X, 686)], "alert")
    s.arrow([(1458, 718), (1733, 718)], "mgmt", 7, (1600, 718))
    s.arrow([(1770, b4), (1770, 908), (1458, 908)], "mgmt")
    s.arrow([(1385, 908), (1212, 908)], "mgmt")

    s.legend(1665, 960, [("attack", "공격자가 따라갈 길"), ("decep", "디셉션 중계"),
                         ("alert", "경보·로그"), ("mgmt", "관리")])
    s.note(40, 1140, 1820, [
        "① 공격자는 web-01로 들어와 미끼를 따라 디코이로 간다   ② 이웃처럼 보이는 stg-01·dev-01은 센서가 차지한 주소일 뿐이다   ③ 센서는 연결을 출발지 그대로 farm의 VM으로 넘긴다",
        "④ web-01·app-01의 빈 포트·닫힌 포트는 farm의 트랩으로 넘어간다   ⑤ 모든 서버의 경보는 Lambda로   ⑥ 미끼 AWS 키 사용은 CloudTrail로   ⑦ 관리 PC가 경보를 거르고 묶고, SSM으로 쫓는다",
    ])
    return s.save("arch-simple-defender", "구성도 · 간단 · 방어자 시점",
                  "같은 회사를 방어자가 보면: 디코이, 투영 주소, 트랩, 경보가 모이는 길")


# ───────────────────────── 3. 상세 · 공격자 ─────────────────────────
def detail_attacker():
    s = Svg(2300, 1240)
    frame(s, 250, 110, 2020, 1020)
    s.group(300, 200, 1560, 900, "vpc", "VPC", C_VPC, sub="10.0.0.0/16 · 모아예약")
    s.group(330, 250, 1500, 400, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(330, 700, 1500, 380, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")

    s.node(115, 300, "user", "공격자", ["인터넷"], color=FLOW["attack"])
    igw(s, 300, 328)

    A, B, G = "#B0471D", "#3B5998", "#5A6B7B"   # 섹션 머리 색
    s.card(360, 290, 680, 330, "web-01", "모아예약 웹 · t3.small · 공인 IP(EIP)", [
        ("열린 포트", B, ["80 nginx(모아예약)", "8080 nginx — 401 Unauthorized (VPC 안에서만)"]),
        ("ps · ss로 보이는 것", B, ["nginx → gunicorn(Flask, 계정 deploy)",
                                   "report-sync.service — 꺼진 기능, db-backup-01:5432 연결 유지",
                                   "잊힌 tmux 세션 + ssh-agent(키 1개 올라가 있음)"]),
        ("눈에 띄는 파일", A, ["/srv/app/.env  REPORT_DB_URL=…@db-backup-01:5432",
                              "~deploy/.ssh/config + 키 (Host db-backup-01, User backup)",
                              "~deploy/.bash_history  ssh backup@db-backup-01 …"]),
    ])
    s.card(1090, 290, 330, 200, "stg-01", "옛 스테이징 · 10.0.1.x", [
        ("열린 포트", B, ["22 sshd", "80 nginx → gunicorn", "5432 PostgreSQL"]),
        ("흔적", A, ["2025-05 배포에서 멈춤"]),
    ])
    s.node(1640, 280, "nat", "NAT gateway", ["internal의 바깥 길"])
    s.card(1460, 410, 350, 210, "모든 서버에 같은 것", "운영 에이전트(디코이도 같음)", [
        ("프로세스", G, ["auditd, ClamAV(매일 03:17 검사)", "amazon-cloudwatch-agent",
                        "amazon-ssm-agent", "moa-notify(사내 알림 데몬)", "unattended-upgrades, cron"]),
    ], ico="server_c", stroke=C_GRAY)

    s.card(360, 750, 560, 290, "app-01", "운영 DB · t3.small", [
        ("열린 포트", B, ["22 sshd", "5432 PostgreSQL 16 (운영 DB)", "6379 redis"]),
        ("ps · cron", B, ["postgres, 03:15 pg_dump → S3(IAM 역할)"]),
        ("눈에 띄는 파일", A, ["~postgres/.aws/credentials [backup-legacy]", "주석 처리된 옛 rsync 백업 스크립트"]),
    ])
    s.card(960, 750, 430, 290, "db-backup-01", "옛 백업 서버", [
        ("열린 포트", B, ["22 sshd", "5432 PostgreSQL 16"]),
        ("흔적", A, ["계정 backup(키 2개 등록), rsync", "/backup/dumps — 2025-09에서 멈춤",
                    "S3로 옮긴 뒤 정리 안 됨"]),
    ])
    s.card(1430, 750, 370, 290, "dev-01", "옛 개발 서버 · 10.0.2.x", [
        ("열린 포트", B, ["22 sshd", "5432 PostgreSQL"]),
        ("흔적", A, ["개발자 2명의 홈", "바깥으로 나가는 길 없음"]),
    ])

    s.node(2060, 280, "bucket", "S3 버킷", ["moayeyak-db-backup-xxxxxx"])
    kb = s.node(2060, 500, "key", "IAM 액세스 키", ["backup-legacy", "권한은 불러 봐야 앎"])
    s.node(2060, 760, "iam", "AWS API", ["sts get-caller-identity 등"])

    entry(s, 160, 328, 300, 358)
    s.arrow([(1040, 390), (1088, 390)], "recon", 3, (1064, 390))
    s.arrow([(505, 622), (505, 748)], "recon")
    s.arrow([(1000, 622), (1000, 662), (1615, 662), (1615, 748)], "recon")
    s.arrow([(700, 622), (700, 680), (1100, 680), (1100, 748)], "attack", 2, (900, 680))
    s.arrow([(640, 1040), (640, 1062), (1885, 1062), (1885, 788), (2028, 788)], "attack", 4, (1400, 1062),
            label="app-01에서 찾은 키로 호출", lab_at=(1600, 1054))
    s.arrow([(2060, kb), (2060, 756)], "recon", dash="3 4")

    s.legend(1960, 930, [("attack", "공격자가 따라갈 길"), ("recon", "둘러보면 보이는 것")])
    s.note(30, 1150, 2240, [
        "① 웹으로 들어온다(초기 침투는 전제)   ② web-01 안의 단서 네 가지(DB URL·SSH 키·명령 기록·DB 연결)가 모두 db-backup-01을 가리킨다   ③ 이웃 서버와 열린 포트가 보인다   ④ app-01의 AWS 키로 AWS API를 부른다",
    ])
    return s.save("arch-detail-attacker", "구성도 · 상세 · 공격자 시점",
                  "공격자가 서버마다 보게 되는 포트·프로세스·파일. 어느 것이 디코이인지, 무엇이 감시인지는 표시하지 않았다")


# ───────────────────────── 4. 상세 · 방어자 ─────────────────────────
def detail_defender():
    s = Svg(2760, 1640)
    frame(s, 250, 110, 2100, 1450)
    s.group(300, 200, 1610, 1330, "vpc", "VPC", C_VPC, sub="10.0.0.0/16 · 가상 회사 모아예약")
    s.group(330, 250, 1550, 370, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(330, 650, 1550, 410, "private", "Private subnet · internal", C_PRIV, C_PRIV_BG,
            sub="10.0.2.0/24")
    s.group(330, 1090, 1550, 420, "private", "Private subnet · farm", C_PRIV, C_PRIV_BG,
            sub="10.0.3.0/24")

    s.node(115, 300, "user", "공격자", ["인터넷", "평소 80은 내 IP만"], color=FLOW["attack"])
    igw(s, 300, 328)

    P, A, M, D = "#3B5998", "#B7791F", "#2F6FD1", "#C7511F"  # 프로세스·미끼·감시·디셉션 머리 색
    s.card(360, 290, 680, 300, "web-01", "모아예약 웹 · t3.small · EIP · 인바운드 80/443(관리자 IP), 8080(VPC)", [
        ("서비스 프로세스", P, ["nginx :80 → gunicorn 127.0.0.1:8000 (Flask, /srv/app, 계정 deploy)",
                             "report-sync.service (T5): 꺼진 기능, DB 연결만 잡고 있음",
                             "잊힌 tmux + ssh-agent (미끼 키 B = T4, 메모리에만)"]),
        ("미끼 파일", A, ["/srv/app/.env REPORT_DB_URL (T1) · ~deploy/.ssh/config + 키 A (T2)",
                        "~deploy/.bash_history (T3)"]),
        ("감시·운영", M, ["moa-notify: audit(자격증명 열람·지속성) + ports(8080, 닫힌 포트)",
                       "wg0(트랩 터널) · auditd · ClamAV 03:17 · CloudWatch/SSM 에이전트"]),
    ], tags=("미끼", "트랩"))
    s.node(1200, 290, "nat", "NAT gateway", ["internal·farm의 바깥 길", "(패치·경보·SSM)"])
    s.card(1400, 290, 450, 220, "stg-01 투영 주소", "10.0.1.x · 센서의 ENI(ens6)", [
        ("겉모습", D, ["web-01의 이웃 서버 한 대", "22 · 80 이 열려 있음", "실체는 farm의 VM"]),
    ], fill="#FFF6EC", dash="8 5", tags=("투영",))

    s.card(360, 690, 500, 340, "app-01", "운영 DB · t3.small · 인바운드 22, 5432, 6379(VPC)", [
        ("서비스 프로세스", P, ["PostgreSQL 16 :5432 (auth_delay 3초)", "sshd :22",
                             "cron(postgres) 03:15 pg_dump → S3", "  IAM 역할 backup-writer, 키 파일 없음"]),
        ("미끼·옛 흔적", A, ["~postgres/.aws/credentials", "  [backup-legacy] (T6, 권한 없는 키)",
                          "주석 처리된 옛 rsync 백업 스크립트"]),
        ("감시·운영", M, ["moa-notify: audit + ports(6379, 닫힌 포트)", "wg0(트랩 터널) · auditd · ClamAV · 에이전트"]),
    ], tags=("미끼", "트랩"))
    s.card(890, 690, 480, 340, "db-backup-01", "옛 백업 서버 · 실제 OS · 인바운드 VPC 전체", [
        ("서비스 프로세스", P, ["sshd :22 (LogLevel VERBOSE)", "PostgreSQL 16 :5432, 미끼 계정은 없음",
                             "앞에 moa-notify 관문(TPROXY → 127.0.0.1:15432)"]),
        ("남은 흔적", A, ["계정 backup(미끼 키 A·B 등록, rsync)", "/backup/dumps 옛 덤프(2025-09에서 멈춤)"]),
        ("감시·운영", M, ["moa-notify: sshd · postgresql · 관문", "  · audit · sessions(명령·만든 파일)",
                       "auditd · ClamAV · CloudWatch/SSM 에이전트"]),
    ], fill="#FFF6EC", tags=("디코이",))
    s.card(1400, 690, 450, 340, "sensor", "투영 센서 · ENI 3개 · 관리 ENI는 인바운드 없음", [
        ("투영 ENI", D, ["ens6 → stg-01 주소(public)", "ens7 → dev-01 주소(internal)", "인바운드: VPC 전체"]),
        ("동작", D, ["서비스 프로세스 없음", "wg 'relay' 10.200.0.1 → farm:51820",
                   "정책 라우팅 pref 51, proxy ARP", "TTL +1 로 중계 홉을 숨김", "출발지 주소를 바꾸지 않음"]),
    ], tags=("디셉션 설비",))

    # farm
    s.rect(360, 1130, 1490, 350, "#fff", C_EC2, 1.8)
    s.icon("ec2c", 360, 1130, 32)
    s.text(402, 1153, "farm", 18, C_TEXT, True)
    s.text(460, 1153, "m8i.large(중첩 가상화) · 인바운드 UDP 51820(센서), 51821·51822(app-01·web-01)", 13.5, C_SUB)
    s.tags(1290, 1136, ("디코이", "디셉션 설비"))
    s.card(380, 1180, 470, 280, "중계·감시", "호스트 프로세스", [
        ("터널", D, ["relay 10.200.0.2 (:51820)", "edh1 :51821 · edh2 :51822"]),
        ("프로세스", D, ["relay-notify: 투영 접속 경보,", "  VM 디스크를 밖에서 읽어 행동 기록",
                       "relay-mirror: 시점 고정 apt 미러", "meta: IMDSv2·DHCP 흉내", "tar-pit: SYN+ACK 2초 지연(tc)"]),
    ], ico="server_c", stroke=C_GRAY)
    s.card(870, 1180, 230, 280, "stg-01", "KVM VM · 옛 스테이징", [
        ("서비스", P, ["sshd :22", "nginx :80", "→ gunicorn", "PostgreSQL"]),
        ("특징", A, ["2025-05 배포에서", "멈춤", "바깥 길 없음"]),
    ], ico="server_c", fill="#FFF6EC")
    s.card(1115, 1180, 230, 280, "dev-01", "KVM VM · 옛 개발", [
        ("서비스", P, ["sshd :22", "PostgreSQL :5432"]),
        ("특징", A, ["개발자 2명의", "흔적", "바깥 길 없음"]),
    ], ico="server_c", fill="#FFF6EC")
    s.card(1360, 1180, 230, 150, "trap-app-01", "nspawn 컨테이너", [
        ("서비스", P, ["redis :6379", "app-01 주소를 가짐"]),
    ], ico="server_c", fill="#FFF6EC")
    s.card(1605, 1180, 230, 150, "trap-web-01", "nspawn 컨테이너", [
        ("서비스", P, ["nginx :8080 (401)", "web-01 주소를 가짐"]),
    ], ico="server_c", fill="#FFF6EC")

    # AWS 관리 서비스 (Region 안, VPC 밖)
    X = 2130
    b0 = s.node(X, 200, "iam", "IAM", ["backup-writer(현재 역할)", "backup-legacy(미끼, 권한 없음)"])
    b1 = s.node(X, 370, "trail", "CloudTrail", ["서울 단일 리전"])
    b2 = s.node(X, 530, "eb", "EventBridge", ["미끼 키 사용 규칙"])
    b3 = s.node(X, 690, "lambda", "Lambda", ["함수 URL(moayeyak-notify)", "경보 받기"])
    s.node(X, 860, "cwlogs", "CloudWatch Logs", ["auth · audit · postgresql", "경보 로그"])
    s.node(X, 1045 - 28, "s3", "Amazon S3", ["백업 버킷"])
    s.node(X, 1270, "ssm", "Systems Manager", ["Session Manager(22를 밖에 열지 않음)", "Instance Connect 60초 키"])
    s.icon("vpce", 1888, 1023, 44)
    s.text(1910, 1085, "S3 엔드포인트", 12.5, C_SUB, anchor="middle")

    # 관리 PC (AWS 밖)
    s.card(2390, 740, 350, 410, "관리 PC", "서버에 올라가지 않는 쪽", [
        ("받기", FLOW["mgmt"], ["alerts_pull.py: CloudWatch", "  → webhook.jsonl", "suppress.yml: 오탐 억제(여기만)"]),
        ("판단", FLOW["mgmt"], ["correlate.py: 출발 서버에", "  collect.py를 보내 접속한", "  프로세스를 찾고 300초 추적",
                             "chain.py: 경보를 공격 경로로"]),
        ("배치·운영", FLOW["mgmt"], ["baits/engine.py: 수집→계획→", "  배치→교체→회수, 기술 스위치",
                                 "infra/: Terraform, up.sh/down.sh"]),
        ("검사", FLOW["mgmt"], ["infra/checks · validation/"]),
    ], ico="corp", stroke=C_GRAY, size=14)

    # 흐름 1~12 (부록 2절 표와 같은 번호)
    entry(s, 160, 328, 300, 358)
    s.arrow([(780, 592), (780, 688)], "normal", 2, (780, 640))
    s.arrow([(600, 1032), (600, 1045), (1886, 1045)], "normal")
    s.arrow([(1934, 1045), (2092, 1045)], "normal", 3, (2010, 1045))
    s.arrow([(930, 592), (930, 688)], "recon", 4, (930, 640))
    s.arrow([(1010, 592), (1010, 688)], "attack", 5, (1010, 640))
    s.arrow([(358, 560), (315, 560), (315, 1320), (378, 1320)], "decep", 6, (315, 1060))
    s.arrow([(358, 960), (315, 960)], "decep", head=False)
    s.arrow([(1040, 460), (1398, 460)], "attack", 7, (1300, 460))
    s.arrow([(1620, 512), (1620, 688)], "decep", 8, (1620, 600))
    s.arrow([(1620, 1032), (1620, 1075), (780, 1075), (780, 1178)], "decep", 9, (1200, 1075))
    s.arrow([(1912, 718), (2092, 718)], "alert", 10, (2000, 718))
    s.arrow([(X, b0), (X, 366)], "alert", label="키 사용 기록", lab_at=(X + 12, (b0 + 366) / 2 + 5), lab_anchor="start")
    s.arrow([(X, b1), (X, 526)], "alert")
    s.arrow([(X, b2), (X, 686)], "alert")
    s.arrow([(X, b3), (X, 856)], "alert")
    s.arrow([(2168, 888), (2300, 888), (2300, 800), (2388, 800)], "mgmt", 11, (2300, 844))
    s.arrow([(2388, 1100), (2300, 1100), (2300, 1298), (2168, 1298)], "mgmt", 12, (2300, 1200))
    s.arrow([(2092, 1298), (1912, 1298)], "mgmt")

    s.legend(2390, 1200, [("normal", "정상 업무"), ("attack", "공격자가 따라갈 길"), ("recon", "디코이로 잡아 둔 연결"),
                          ("decep", "디셉션 중계"), ("alert", "경보·로그"), ("mgmt", "관리")])
    s.text(2390, 1385, "꼬리표", 14, C_TEXT, True)
    s.tags(2390, 1397, ("디코이", "미끼", "트랩"))
    s.tags(2390, 1427, ("투영", "디셉션 설비"))
    return s.save("arch-detail-defender", "구성도 · 상세 · 방어자 시점",
                  "의도한 상태(AWS 서울 리전). 서버마다 도는 프로세스와 흐름 1~12 — 번호는 부록 2절 '네트워크 흐름' 표와 같다")


def _w(s, size):
    """글자 폭 어림(px): 한글은 1em, 나머지는 0.58em."""
    return sum(size * (1.0 if ord(ch) > 0x2E80 else 0.58) for ch in s)


def to_pptx(figs, path):
    """그림을 PowerPoint 도형(사각형·글상자·선·아이콘 그림)으로 옮긴다. 슬라이드 하나에 그림 하나."""
    try:
        from pptx import Presentation
        from pptx.util import Emu, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
        from pptx.oxml.ns import qn
        from lxml import etree
    except ImportError:
        print("python-pptx 없음: PPTX는 건너뜀 (pip install python-pptx)")
        return
    import shutil, subprocess, tempfile
    if not shutil.which("convert"):
        print("ImageMagick 없음: PPTX는 건너뜀")
        return

    SW, SH = 30.0, 30.0 * 9 / 16          # 슬라이드 크기(인치)
    KFONT = "맑은 고딕"
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(int(SW * 914400)), Emu(int(SH * 914400))
    blank = prs.slide_layouts[6]
    tmp = Path(tempfile.mkdtemp())
    pngs = {}

    def png(name):
        if name not in pngs:
            out = tmp / f"{name}.png"
            subprocess.run(["convert", "-background", "none", "-density", "600", str(ICON_DIR / f"{ICON[name]}.svg"),
                            "-resize", "256x256", str(out)], check=True)
            pngs[name] = out
        return pngs[name]

    def rgb(c):
        return RGBColor.from_string(c.lstrip("#").upper() if len(c) == 7 else "FFFFFF")

    for f in figs:
        k = min(SW / f.w, SH / f.h)                    # 인치/px
        ox, oy = (SW - f.w * k) / 2, (SH - f.h * k) / 2
        E = lambda v: Emu(int(v * k * 914400))
        X = lambda v: Emu(int((ox + v * k) * 914400))
        Y = lambda v: Emu(int((oy + v * k) * 914400))
        P = lambda px: Pt(px * k * 72)                 # 글자 크기
        sl = prs.slides.add_slide(blank)
        sl.name = f.title
        sh = sl.shapes

        def style_line(ln, color, width, dash):
            ln.color.rgb = rgb(color)
            ln.width = Pt(width * k * 72)
            if dash:
                prst = etree.SubElement(ln._get_or_add_ln(), qn("a:prstDash"))
                prst.set("val", "sysDash" if dash.startswith("7") else "sysDot")

        def font(run, size, color, bold):
            run.font.size = P(size)
            run.font.bold = bold
            run.font.color.rgb = rgb(color)
            rpr = run._r.get_or_add_rPr()
            for tag in ("a:latin", "a:ea", "a:cs"):
                e = rpr.find(qn(tag))
                if e is None:
                    e = etree.SubElement(rpr, qn(tag))
                e.set("typeface", KFONT)

        def textbox(x, y, w, h, s, size, color, bold, align, anchor=MSO_ANCHOR.TOP):
            tb = sh.add_textbox(X(x), Y(y), E(w), E(h))
            tf = tb.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.word_wrap = False
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.vertical_anchor = anchor
            para = tf.paragraphs[0]
            para.alignment = align
            r = para.add_run()
            r.text = s
            font(r, size, color, bold)
            return tb

        for d in f.p + f.ptop:
            t = d["t"]
            if t == "rect":
                shp = sh.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if d["rx"] else MSO_SHAPE.RECTANGLE,
                                   X(d["x"]), Y(d["y"]), E(d["w"]), E(d["h"]))
                if d["rx"]:
                    shp.adjustments[0] = min(0.5, d["rx"] / min(d["w"], d["h"]))
                if d["fill"] in ("none", None):
                    shp.fill.background()
                else:
                    shp.fill.solid(); shp.fill.fore_color.rgb = rgb(d["fill"])
                style_line(shp.line, d["stroke"], d["sw"], d["dash"])
                shp.shadow.inherit = False
            elif t == "text":
                size, w = d["size"], _w(d["s"], d["size"]) * 1.08 + 4
                x = d["x"] - w / 2 if d["anchor"] == "middle" else d["x"]
                textbox(x, d["y"] - size * 0.95, w, size * 1.3, d["s"], size, d["color"], d["bold"],
                        PP_ALIGN.CENTER if d["anchor"] == "middle" else PP_ALIGN.LEFT)
            elif t == "img":
                sh.add_picture(str(png(d["name"])), X(d["x"]), Y(d["y"]), E(d["size"]), E(d["size"]))
            elif t == "pill":
                shp = sh.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, X(d["x"]), Y(d["y"]), E(d["w"]), E(d["h"]))
                shp.adjustments[0] = 0.5
                shp.fill.solid(); shp.fill.fore_color.rgb = rgb(d["fill"])
                shp.line.fill.background(); shp.shadow.inherit = False
                tf = shp.text_frame
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.word_wrap = False; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf.paragraphs[0].alignment = PP_ALIGN.CENTER
                r = tf.paragraphs[0].add_run(); r.text = d["s"]; font(r, d["size"], "#FFFFFF", True)
            elif t == "badge":
                r0 = d["r"]
                shp = sh.add_shape(MSO_SHAPE.OVAL, X(d["x"] - r0), Y(d["y"] - r0), E(2 * r0), E(2 * r0))
                shp.fill.solid(); shp.fill.fore_color.rgb = rgb(d["fill"])
                shp.line.color.rgb = RGBColor(0xFF, 0xFF, 0xFF); shp.line.width = Pt(2.5 * k * 72)
                shp.shadow.inherit = False
                tf = shp.text_frame
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.word_wrap = False; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf.paragraphs[0].alignment = PP_ALIGN.CENTER
                r = tf.paragraphs[0].add_run(); r.text = d["s"]; font(r, 14.5, "#FFFFFF", True)
            elif t == "poly":
                pts = d["pts"]
                fb = sh.build_freeform(X(pts[0][0]), Y(pts[0][1]), scale=1.0)
                fb.add_line_segments([(X(px), Y(py)) for px, py in pts[1:]], close=False)
                shp = fb.convert_to_shape()
                shp.fill.background(); shp.shadow.inherit = False
                style_line(shp.line, d["color"], d["width"], d["dash"])
                ln = shp.line._get_or_add_ln()
                ln.append(etree.fromstring('<a:round xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/>'))
                if d["head"]:
                    tail = etree.SubElement(ln, qn("a:tailEnd"))
                    tail.set("type", "triangle"); tail.set("w", "med"); tail.set("len", "med")
    prs.save(str(path))
    shutil.rmtree(tmp)
    return path


def to_png(paths):
    """PNG: 헤드리스 Chrome(Playwright가 받아 둔 것)으로 SVG를 찍는다."""
    import glob, shutil, subprocess, tempfile
    cands = sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
    exe = (cands[-1] if cands else None) or shutil.which("chromium") or shutil.which("google-chrome")
    if not exe:
        print("헤드리스 Chrome 없음: PNG는 건너뜀")
        return
    for path in [f.path for f in paths]:
        svg = path.read_text(encoding="utf-8")
        w = int(svg.split('width="', 1)[1].split('"', 1)[0])
        h = int(svg.split('height="', 1)[1].split('"', 1)[0])
        scale = 2 if w < 2000 else 1.5
        with tempfile.TemporaryDirectory() as td:
            html = Path(td) / "a.html"
            html.write_text(f'<html><body style="margin:0">{svg}</body></html>', encoding="utf-8")
            subprocess.run([exe, "--headless", "--no-sandbox", "--hide-scrollbars", f"--force-device-scale-factor={scale}",
                            f"--window-size={w},{h}", f"--screenshot={path.with_suffix('.png')}", html.as_uri()],
                           check=True, capture_output=True)

if __name__ == "__main__":
    figs = [simple_attacker(), simple_defender(), detail_attacker(), detail_defender()]
    for f in figs:
        print(f.path.relative_to(OUT.parent.parent))
    to_png(figs)
    deck = to_pptx(figs, OUT / "architecture.pptx")
    if deck:
        print(deck.relative_to(OUT.parent.parent))
