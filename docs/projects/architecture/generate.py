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


# 글자 색 (상세 그림 카드의 줄): 미끼·디셉션 설비·감시
K_BAIT, K_DECEP, K_MON = TAG["미끼"], TAG["디셉션 설비"], TAG["감시"]

# 크기
F_GROUP, F_LABEL, F_SUB, F_ITEM, F_CARD, F_TAG, F_LEG = 20, 20, 17, 18, 22, 15, 17
ICON_NODE, ICON_SVC, ICON_GROUP, BADGE_R, LINE_W = 72, 64, 40, 18, 3


class Svg:
    """그림 하나. SVG 문자열(o, top)과 PowerPoint로 옮길 도형 목록(p, ptop)을 함께 쌓는다.
    그림 안에는 설명을 넣지 않는다: 이름·포트·프로세스·파일과 번호·범례만."""
    def __init__(self, w, h):
        self.w, self.h, self.o, self.top, self.p, self.ptop = w, h, [], [], [], []

    def rect(self, x, y, w, h, fill="#fff", stroke=C_TEXT, sw=1.5, dash="", rx=0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="{sw}"{d}/>')
        self.p.append(dict(t="rect", x=x, y=y, w=w, h=h, fill=fill, stroke=stroke, sw=sw, dash=dash, rx=rx))

    def text(self, x, y, s, size=F_ITEM, color=C_TEXT, bold=False, anchor="start", top=False):
        b = ' font-weight="700"' if bold else ""
        (self.top if top else self.o).append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{b}>{escape(s)}</text>')
        (self.ptop if top else self.p).append(
            dict(t="text", x=x, y=y, s=s, size=size, color=color, bold=bold, anchor=anchor))

    def icon(self, name, x, y, size=48):
        self.o.append(f'<image href="{icon_uri(name)}" x="{x}" y="{y}" width="{size}" height="{size}"/>')
        self.p.append(dict(t="img", name=name, x=x, y=y, size=size))

    def group(self, x, y, w, h, ico, title, stroke, fill="none", dash="", sub=""):
        """AWS 그룹: 네모 테두리, 왼쪽 위 모서리에 아이콘, 그 오른쪽에 제목(과 CIDR 같은 덧붙임)."""
        self.rect(x, y, w, h, fill, stroke, 2, dash)
        self.icon(ico, x, y, ICON_GROUP)
        self.text(x + 50, y + 27, title, F_GROUP, stroke, True)
        if sub:
            self.text(x + 50 + _w(title, F_GROUP) + 22, y + 27, sub, F_SUB, C_SUB)

    def node(self, cx, y, ico, label, sub=(), size=ICON_NODE, tags=(), color=C_TEXT):
        """아이콘 + 아래 가운데 라벨. 맨 아래 끝의 y를 돌려준다(화살표 시작점)."""
        self.icon(ico, cx - size / 2, y, size)
        ty = y + size + 26
        self.text(cx, ty, label, F_LABEL, color, True, "middle")
        for s in sub:
            ty += 23
            self.text(cx, ty, s, F_SUB, C_SUB, anchor="middle")
        if tags:
            self.tags(cx, ty + 10, tags, center=True)
            ty += 38
        return ty + 10

    def tags(self, x, y, names, center=False):
        widths = [_w(n, F_TAG) + 24 for n in names]
        total = sum(widths) + 7 * (len(names) - 1)
        cx = x - total / 2 if center else x
        for n, wd in zip(names, widths):
            c = TAG[n]
            self.o.append(f'<rect x="{cx}" y="{y}" width="{wd}" height="27" rx="13.5" fill="{c}"/>')
            self.o.append(f'<text x="{cx + wd / 2}" y="{y + 19.5}" font-size="{F_TAG}" fill="#fff" '
                          f'text-anchor="middle" font-weight="700">{escape(n)}</text>')
            self.p.append(dict(t="pill", x=cx, y=y, w=wd, h=27, fill=c, s=n, size=F_TAG))
            cx += wd + 7

    @staticmethod
    def card_h(n):
        return 64 + 27 * n

    def card(self, x, y, w, title, items, ico="ec2c", stroke=C_EC2, fill="#fff", dash="", tags=(), h=None,
             title_size=F_CARD):
        """EC2 instance contents 그룹 모양의 카드. items = ["줄", ("줄", 색), ...]."""
        h = h or self.card_h(len(items))
        self.rect(x, y, w, h, fill, stroke, 2, dash)
        self.icon(ico, x, y, ICON_GROUP)
        self.text(x + 50, y + 28, title, title_size, C_TEXT, True)
        if tags:
            self.tags(x + 50 + _w(title, title_size) + 14, y + 7, tags)
        cy = y + 72
        for it in items:
            s, c = (it, C_TEXT) if isinstance(it, str) else it
            assert _w(s, F_ITEM) + 18 <= w, (title, s)
            self.text(x + 16, cy, s, F_ITEM, c)
            cy += 27
        assert cy - 27 + 12 <= y + h, (title, cy, y + h)
        return y + h

    def line(self, pts, color, dash="", head=True, width=LINE_W):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{x},{y}" for x, y in pts)
        kind = next(k for k, c in FLOW.items() if c == color)
        me = f' marker-end="url(#e-{kind})"' if head else ""
        self.o.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}" '
                      f'stroke-linejoin="round"{me}{d}/>')
        self.p.append(dict(t="poly", pts=pts, color=color, dash=dash, head=head, width=width))

    def arrow(self, pts, kind, num=None, at=None, head=True):
        c = FLOW[kind]
        self.line(pts, c, "8 6" if kind in ("decep", "recon") else "", head)
        if num is not None:
            x, y = at
            r = BADGE_R
            self.top.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#fff" stroke-width="3"/>')
            self.top.append(f'<text x="{x}" y="{y + 6.5}" font-size="18" fill="#fff" text-anchor="middle" '
                            f'font-weight="700">{num}</text>')
            self.ptop.append(dict(t="badge", x=x, y=y, r=r, fill=c, s=str(num), size=18))

    def legend(self, x, y, items, tags=()):
        for kind, name in items:
            c = FLOW[kind]
            self.line([(x, y), (x + 52, y)], c, "8 6" if kind in ("decep", "recon") else "")
            self.text(x + 66, y + 6, name, F_LEG)
            y += 32
        row = []
        for n in tags:
            row.append(n)
            if len(row) == 3:
                self.tags(x, y - 10, row); y += 36; row = []
        if row:
            self.tags(x, y - 10, row); y += 36
        return y

    def save(self, name, title):
        self.name, self.title = name, title
        head = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">', f"<title>{escape(title)}</title>", "<defs>"]
        for k, c in FLOW.items():
            head.append(f'<marker id="e-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" '
                        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
        head.append("</defs>")
        head.append(f'<rect width="{self.w}" height="{self.h}" fill="#fff"/>')
        svg = "\n".join(head + self.o + self.top + ["</svg>"])
        self.path = OUT / f"{name}.svg"
        self.path.write_text(svg, encoding="utf-8")
        return self


# ───────────────────────── 공통 틀 ─────────────────────────
def frame(s, x, y, w, h):
    s.group(x, y, w, h, "cloud", "AWS Cloud", C_CLOUD)
    s.group(x + 20, y + 54, w - 40, h - 74, "region", "Region", C_REGION, dash="7 5", sub="ap-northeast-2 (서울)")


def igw(s, x, cy):
    """VPC 왼쪽 테두리 위의 인터넷 게이트웨이."""
    s.icon("igw", x - 26, cy - 26, 52)


def egress(s, from_x, nat_cx, y, gx, gcy):
    """사설 서브넷 → NAT → IGW: NAT를 IGW 바로 옆(공용 서브넷 맨 위)에 두고 한 줄로 잇는다."""
    s.arrow([(from_x, y), (nat_cx + 38, y)], "normal")
    s.arrow([(nat_cx - 38, y), (gx, y), (gx, gcy - 28)], "normal")


def entry(s, ax, cy, gx, tx):
    """공격자 → IGW → 대상(같은 높이의 직선 두 개)."""
    s.arrow([(ax, cy), (gx - 28, cy)], "attack", 1, ((ax + gx - 28) / 2, cy))
    s.arrow([(gx + 28, cy), (tx, cy)], "attack")


# ───────────────────────── 1. 간단 · 공격자 ─────────────────────────
def simple_attacker():
    s = Svg(1500, 1080)
    frame(s, 190, 20, 1290, 1040)
    s.group(250, 135, 980, 875, "vpc", "VPC", C_VPC, sub="10.0.0.0/16")
    s.group(360, 195, 340, 785, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(750, 195, 430, 785, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")

    R0, R1, R2, R3 = 250, 440, 630, 820
    C1, C2, GX = 530, 965, 305
    m = 36
    s.node(95, R1, "user", "공격자", color=FLOW["attack"])
    igw(s, GX, R1 + m)
    s.node(C1, R0, "nat", "NAT gateway")
    b_web = s.node(C1, R1, "ec2", "web-01", [":80"])
    s.node(C1, R2, "ec2", "stg-01", [":22 · :80"])
    s.node(C2, R1, "ec2", "app-01", [":22 · :5432 · :6379"])
    s.node(C2, R2, "ec2", "db-backup-01", [":22 · :5432"])
    s.node(C2, R3, "ec2", "dev-01", [":22 · :5432"])
    s.node(1355, R1, "bucket", "S3 버킷")
    s.node(1355, R2 + 40, "iam", "AWS API")

    entry(s, 140, R1 + m, GX, C1 - 40)
    egress(s, 750, C1, R0 + m, GX, R1 + m)
    s.arrow([(C1 + 40, R1 + m), (C2 - 40, R1 + m)], "recon", 3, (725, R1 + m))
    s.arrow([(C1, b_web), (C1, R2 - 4)], "recon")
    s.arrow([(C1 + 40, R1 + 56), (725, R1 + 56), (725, R2 + m), (C2 - 40, R2 + m)], "attack", 2,
            (725, (R1 + R2) / 2 + 40))
    s.arrow([(C1 + 40, R1 + 66), (710, R1 + 66), (710, R3 + m), (C2 - 40, R3 + m)], "recon")
    s.arrow([(C2 + 40, R1 + 56), (1205, R1 + 56), (1205, R2 + 72), (1313, R2 + 72)], "attack", 4,
            (1205, (R1 + R2) / 2 + 60))
    s.legend(1270, 860, [("normal", "정상 업무"), ("attack", "공격 경로"), ("recon", "정찰")])
    return s.save("arch-simple-attacker", "구성도 · 간단 · 공격자 시점")


# ───────────────────────── 2. 간단 · 방어자 ─────────────────────────
def simple_defender():
    s = Svg(2120, 1170)
    frame(s, 190, 20, 1610, 1130)
    s.group(250, 135, 1250, 965, "vpc", "VPC", C_VPC, sub="10.0.0.0/16")
    s.group(360, 195, 320, 875, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(720, 195, 350, 875, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")
    s.group(1110, 195, 360, 875, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.3.0/24")

    R0, R1, R2, R3 = 250, 460, 670, 880
    C1, C2, C3, GX = 520, 895, 1290, 305
    m = 36
    s.node(95, R1, "user", "공격자", color=FLOW["attack"])
    igw(s, GX, R1 + m)
    s.node(C1, R0, "nat", "NAT gateway")
    b_web = s.node(C1, R1, "ec2", "web-01", tags=("미끼", "트랩"))
    s.node(C1, R2, "eni", "stg-01", tags=("투영",))
    s.node(C2, R1, "ec2", "app-01", tags=("미끼", "트랩"))
    s.node(C2, R2, "ec2", "db-backup-01", tags=("디코이",))
    s.node(C2, R3, "ec2", "sensor", tags=("디셉션 설비",))
    s.node(C3, R2, "ec2svc", "farm", tags=("디코이", "디셉션 설비"))

    X = 1650
    YS = [200, 390, 580, 770, 960]
    b_ct = s.node(X, YS[0], "trail", "CloudTrail", size=ICON_SVC)
    b_eb = s.node(X, YS[1], "eb", "EventBridge", size=ICON_SVC)
    b_la = s.node(X, YS[2], "lambda", "Lambda", size=ICON_SVC)
    s.node(X, YS[3], "cwlogs", "CloudWatch Logs", size=ICON_SVC)
    s.node(X, YS[4], "ssm", "Systems Manager", size=ICON_SVC)
    b_pc = s.node(1960, YS[3], "client", "관리 PC", size=ICON_SVC, color=FLOW["mgmt"])
    c = ICON_SVC / 2

    entry(s, 140, R1 + m, GX, C1 - 40)
    egress(s, 1110, C1, R0 + m, GX, R1 + m)
    # 공격자가 따라갈 길
    s.arrow([(C1 + 40, R1 + 56), (700, R1 + 56), (700, R2 + m), (C2 - 40, R2 + m)], "attack", 2,
            (700, (R1 + R2) / 2 + 40))
    s.arrow([(C1, b_web), (C1, R2 - 4)], "attack", 3, (C1, (b_web + R2) / 2))
    # 투영: stg-01 주소 → sensor → farm
    s.arrow([(C1 + 40, R2 + 56), (640, R2 + 56), (640, R3 + m), (C2 - 40, R3 + m)], "decep", 4,
            (640, (R2 + R3) / 2 + 40))
    s.arrow([(C2 + 40, R3 + m), (1090, R3 + m), (1090, R2 + 50), (C3 - 40, R2 + 50)], "decep")
    # 트랩: web-01·app-01 → farm
    s.arrow([(C1, R1 - 4), (C1, R1 - 40), (1090, R1 - 40), (1090, R2 + 22), (C3 - 40, R2 + 22)], "decep", 5,
            (1090, (R1 + R2) / 2 + 20))
    s.arrow([(C2 + 40, R1 + m), (1090, R1 + m)], "decep", head=False)
    # 경보
    s.arrow([(1502, YS[2] + c), (X - 36, YS[2] + c)], "alert", 6, (1555, YS[2] + c))
    s.arrow([(X, b_ct), (X, YS[1] - 4)], "alert", 7, (X, (b_ct + YS[1]) / 2))
    s.arrow([(X, b_eb), (X, YS[2] - 4)], "alert")
    s.arrow([(X, b_la), (X, YS[3] - 4)], "alert")
    s.arrow([(X + 40, YS[3] + c), (1920, YS[3] + c)], "mgmt", 8, (1825, YS[3] + c))
    s.arrow([(1960, b_pc), (1960, YS[4] + c), (X + 40, YS[4] + c)], "mgmt")
    s.arrow([(X - 40, YS[4] + c), (1504, YS[4] + c)], "mgmt")
    s.legend(1850, 175, [("normal", "정상 업무"), ("attack", "공격 경로"), ("decep", "디셉션 중계"),
                         ("alert", "경보·로그"), ("mgmt", "관리")])
    return s.save("arch-simple-defender", "구성도 · 간단 · 방어자 시점")


# ───────────────────────── 3. 상세 · 공격자 ─────────────────────────
def detail_attacker():
    s = Svg(2040, 1110)
    frame(s, 190, 20, 1830, 1070)
    s.group(250, 135, 1430, 905, "vpc", "VPC", C_VPC, sub="10.0.0.0/16")
    s.group(360, 195, 420, 815, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(830, 195, 420, 815, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")

    X1, X2, W, GX, TOP = 390, 860, 360, 305, 400
    s.node(95, TOP, "user", "공격자", color=FLOW["attack"])
    igw(s, GX, TOP + 40)
    s.node(X1 + W / 2, 250, "nat", "NAT gateway")
    web_b = s.card(X1, TOP, W, "web-01", ["nginx :80", "nginx :8080", "gunicorn", "report-sync", "ssh-agent",
                                          "/srv/app/.env", "~/.ssh/config", "~/.bash_history"])
    s.card(X1, web_b + 40, W, "stg-01", ["sshd :22", "nginx :80", "PostgreSQL :5432"])
    app_b = s.card(X2, TOP, W, "app-01", ["sshd :22", "PostgreSQL :5432", "redis :6379", "cron pg_dump → S3",
                                          "~/.aws/credentials", "rsync 스크립트"])
    db_y = app_b + 30
    db_b = s.card(X2, db_y, W, "db-backup-01", ["sshd :22", "PostgreSQL :5432", "backup 계정", "/backup/dumps"])
    dev_y = db_b + 30
    s.card(X2, dev_y, W, "dev-01", ["sshd :22", "PostgreSQL :5432"])
    s.card(1290, 250, 360, "공통", ["auditd", "ClamAV", "amazon-cloudwatch-agent", "amazon-ssm-agent",
                                     "moa-notify", "unattended-upgrades"], ico="server_c", stroke=C_GRAY)

    XS = 1850
    s.node(XS, 250, "bucket", "S3 버킷", size=ICON_SVC)
    kb = s.node(XS, 470, "key", "IAM 액세스 키", size=ICON_SVC)
    s.node(XS, 690, "iam", "AWS API", size=ICON_SVC)

    entry(s, 140, TOP + 40, GX, X1)
    egress(s, 830, X1 + W / 2, 286, GX, TOP + 40)
    s.arrow([(X1 + W, TOP + 50), (X2, TOP + 50)], "recon", 3, (805, TOP + 50))
    s.arrow([(X1 + W, TOP + 190), (805, TOP + 190), (805, db_y + 40), (X2, db_y + 40)], "attack", 2,
            (805, (TOP + 190 + db_y) / 2 + 20))
    s.arrow([(X1 + W, TOP + 230), (790, TOP + 230), (790, dev_y + 40), (X2, dev_y + 40)], "recon")
    s.arrow([(X1 + W / 2, web_b), (X1 + W / 2, web_b + 38)], "recon")
    s.arrow([(X2 + W, app_b - 40), (1270, app_b - 40), (1270, 722), (XS - 34, 722)], "attack", 4, (1480, 722))
    s.arrow([(XS, kb), (XS, 686)], "recon")
    s.legend(1290, 860, [("normal", "정상 업무"), ("attack", "공격 경로"), ("recon", "정찰")])
    return s.save("arch-detail-attacker", "구성도 · 상세 · 공격자 시점")


# ───────────────────────── 4. 상세 · 방어자 ─────────────────────────
def detail_defender():
    s = Svg(2560, 1190)
    frame(s, 190, 20, 2040, 1150)
    s.group(250, 135, 1600, 985, "vpc", "VPC", C_VPC, sub="10.0.0.0/16")
    s.group(360, 195, 400, 895, "public", "Public subnet", C_PUB, C_PUB_BG, sub="10.0.1.0/24")
    s.group(800, 195, 400, 895, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.2.0/24")
    s.group(1250, 195, 570, 895, "private", "Private subnet", C_PRIV, C_PRIV_BG, sub="10.0.3.0/24")

    X1, X2, W, GX, TOP = 380, 820, 360, 305, 400
    B, D, M = K_BAIT, K_DECEP, K_MON
    s.node(95, TOP, "user", "공격자", color=FLOW["attack"])
    igw(s, GX, TOP + 40)
    s.node(X1 + W / 2, 250, "nat", "NAT gateway")
    web_b = s.card(X1, TOP, W, "web-01", ["nginx :80 → gunicorn", ("report-sync  T5", B), ("ssh-agent  T4", B),
                                          ("/srv/app/.env  T1", B), ("~/.ssh/config  T2", B),
                                          ("~/.bash_history  T3", B), ("moa-notify", M), ("wg0", D)],
                   tags=("미끼", "트랩"))
    stg_y = web_b + 50
    stg_b = s.card(X1, stg_y, W, "stg-01", [("sensor ens6", D), ":22 · :80"], fill="#FFF6EC", dash="9 6",
                   tags=("투영",))

    app_b = s.card(X2, TOP, W, "app-01", ["PostgreSQL :5432", "sshd :22", "cron pg_dump → S3",
                                          ("~/.aws/credentials  T6", B), ("moa-notify", M), ("wg0", D)],
                   tags=("미끼", "트랩"))
    db_y = app_b + 30
    db_b = s.card(X2, db_y, W, "db-backup-01", ["sshd :22", "PostgreSQL :5432", ("moa-notify 관문 :15432", D),
                                                 "backup 계정 (키 A·B)", ("moa-notify sessions", M)],
                  fill="#FFF6EC", tags=("디코이",))
    sen_y = db_b + 30
    s.card(X2, sen_y, W, "sensor", [("ens6 → stg-01", D), ("ens7 → dev-01", D), ("wg relay → farm", D),
                                    ("정책 라우팅 · proxy ARP", D)], tags=("디셉션 설비",))

    # farm
    FX, FY, FW = 1270, TOP, 530
    fb = FY + 60 + Svg.card_h(4) + 20 + Svg.card_h(1) + 20 + Svg.card_h(1) + 24
    s.rect(FX, FY, FW, fb - FY, "#fff", C_EC2, 2)
    s.icon("ec2c", FX, FY, ICON_GROUP)
    s.text(FX + 50, FY + 28, "farm", F_CARD, C_TEXT, True)
    s.tags(FX + 50 + _w("farm", F_CARD) + 14, FY + 7, ("디코이", "디셉션 설비"))
    SW = 245
    r_b = s.card(FX + 15, FY + 60, SW, "relay", [("relay-notify", D), ("relay-mirror", D), ("meta", D),
                                                ("tar-pit", D)], ico="server_c", stroke=C_GRAY)
    t1_b = s.card(FX + 15, r_b + 20, SW, "trap-app-01", ["redis :6379"], ico="server_c", fill="#FFF6EC",
                  title_size=20)
    s.card(FX + 15, t1_b + 20, SW, "trap-web-01", ["nginx :8080"], ico="server_c", fill="#FFF6EC", title_size=20)
    v1_b = s.card(FX + 270, FY + 60, SW, "stg-01", ["sshd :22", "nginx → gunicorn", "PostgreSQL"],
                  ico="server_c", fill="#FFF6EC")
    s.card(FX + 270, v1_b + 20, SW, "dev-01", ["sshd :22", "PostgreSQL :5432"], ico="server_c", fill="#FFF6EC")

    # AWS 관리 서비스
    XA, XB = 1960, 2130
    YS = [340 - ICON_SVC / 2, 440, 585, 730, 875, 1010]
    c = ICON_SVC / 2
    s.node(XA, YS[0], "s3", "Amazon S3", size=ICON_SVC)
    b_ct = s.node(XA, YS[1], "trail", "CloudTrail", size=ICON_SVC)
    b_eb = s.node(XA, YS[2], "eb", "EventBridge", size=ICON_SVC)
    b_la = s.node(XA, YS[3], "lambda", "Lambda", size=ICON_SVC)
    s.node(XA, YS[4], "cwlogs", "CloudWatch Logs", size=ICON_SVC)
    s.node(XA, YS[5], "ssm", "Systems Manager", size=ICON_SVC)
    s.node(XB, YS[1], "iam", "IAM", ["backup-writer", "backup-legacy"], size=ICON_SVC)
    s.icon("vpce", 1850 - 24, 340 - 24, 48)

    PCX, PCY = 2270, 700
    pc_b = s.card(PCX, PCY, 270, "관리 PC", ["alerts_pull", "suppress.yml", "correlate", "collect", "chain",
                                           "baits/engine"], ico="corp", stroke=C_GRAY)

    # 흐름 1~12 (부록 2절 표와 같은 번호)
    entry(s, 140, TOP + 40, GX, X1)
    egress(s, 1250, X1 + W / 2, 286, GX, TOP + 40)
    s.arrow([(X1 + W, TOP + 60), (X2, TOP + 60)], "normal", 2, (780, TOP + 60))
    s.arrow([(X2 + W - 40, TOP - 2), (X2 + W - 40, 340), (XA - 34, 340)], "normal", 3, (1560, 340))
    s.arrow([(X1 + W, db_y + 40), (X2, db_y + 40)], "recon", 4, (780, db_y + 40))
    s.arrow([(X1 + W, db_y + 85), (X2, db_y + 85)], "attack", 5, (780, db_y + 85))
    s.arrow([(X2 + W, TOP + 70), (FX - 2, TOP + 70)], "decep", 6, (1225, TOP + 70))
    s.arrow([(X1 + W, app_b + 15), (FX - 2, app_b + 15)], "decep")
    s.arrow([(X1 + W / 2, web_b), (X1 + W / 2, stg_y - 2)], "attack", 7, (X1 + W / 2, (web_b + stg_y) / 2))
    s.arrow([(X1 + W, stg_b - 30), (780, stg_b - 30), (780, sen_y + 40), (X2, sen_y + 40)], "decep", 8,
            (780, (stg_b + sen_y) / 2))
    s.arrow([(X2 + W, sen_y + 60), (1225, sen_y + 60), (1225, fb - 40), (FX - 2, fb - 40)], "decep", 9,
            (1225, (sen_y + 60 + fb - 40) / 2))
    s.arrow([(1852, YS[3] + c), (XA - 34, YS[3] + c)], "alert", 10, (1895, YS[3] + c))
    s.arrow([(XB - 34, YS[1] + c), (XA + 34, YS[1] + c)], "alert")
    s.arrow([(XA, b_ct), (XA, YS[2] - 4)], "alert")
    s.arrow([(XA, b_eb), (XA, YS[3] - 4)], "alert")
    s.arrow([(XA, b_la), (XA, YS[4] - 4)], "alert")
    s.arrow([(XA + 40, YS[4] + c), (PCX - 2, YS[4] + c)], "mgmt", 11, (2200, YS[4] + c))
    s.arrow([(PCX + 135, pc_b), (PCX + 135, YS[5] + c), (XA + 40, YS[5] + c)], "mgmt", 12, (2330, YS[5] + c))
    s.arrow([(XA - 40, YS[5] + c), (1852, YS[5] + c)], "mgmt")
    s.legend(2270, 150, [("normal", "정상 업무"), ("attack", "공격 경로"), ("recon", "디코이로 잡아 둔 연결"),
                         ("decep", "디셉션 중계"), ("alert", "경보·로그"), ("mgmt", "관리")],
             tags=("디코이", "미끼", "트랩", "투영", "디셉션 설비", "감시"))
    return s.save("arch-detail-defender", "구성도 · 상세 · 방어자 시점")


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
                prst.set("val", "dash" if dash.startswith(("8", "9")) else "sysDash")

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
                shp.line.color.rgb = RGBColor(0xFF, 0xFF, 0xFF); shp.line.width = Pt(3 * k * 72)
                shp.shadow.inherit = False
                tf = shp.text_frame
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.word_wrap = False; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf.paragraphs[0].alignment = PP_ALIGN.CENTER
                r = tf.paragraphs[0].add_run(); r.text = d["s"]; font(r, d["size"], "#FFFFFF", True)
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
