#!/usr/bin/env python3
"""프로젝트 1 상세 구성도 생성기. 실행: python3 docs/projects/architecture/generate.py → 01-architecture.svg"""
from pathlib import Path
from html import escape

W, H = 2400, 1720
o = []
def rect(x, y, w, h, fill="#fff", stroke="#37474f", dash="", rx=12, sw=2):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
def text(x, y, s, size=17, color="#263238", bold=False, anchor="start"):
    b = ' font-weight="700"' if bold else ""
    o.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{b}>{escape(s)}</text>')
def box(x, y, w, h, title, sub, groups, stroke="#37474f", fill="#fff", dash=""):
    rect(x, y, w, h, fill, stroke, dash, sw=3)
    text(x + 18, y + 34, title, 25, bold=True)
    text(x + 18, y + 58, sub, 15, "#607d8b")
    cy = y + 90
    for head, lines in groups:
        text(x + 18, cy, head, 15, stroke, True); cy += 23
        for ln in lines:
            text(x + 28, cy, ln, 15.5); cy += 22
        cy += 9
    assert cy <= y + h + 14, (title, cy, y + h)

COL = {"normal": "#546e7a", "attack": "#c62828", "decoy": "#ef6c00", "alert": "#1565c0", "mgmt": "#2e7d32"}
nums = []
def arrow(pts, kind, n, at, dash=""):
    c = COL[kind]
    d = f' stroke-dasharray="{dash}"' if dash else ""
    p = " ".join(f"{x},{y}" for x, y in pts)
    o.append(f'<polyline points="{p}" fill="none" stroke="{c}" stroke-width="3.5" marker-end="url(#{kind})"{d}/>')
    nums.append((at[0], at[1], n, c))

# ── 영역
text(36, 50, "Deceptive-2 · 프로젝트 1 상세 구성도", 34, bold=True)
text(36, 82, "의도한 상태(AWS 서울 리전). 번호는 문서의 '흐름' 표와 같다.", 17, "#546e7a")
rect(250, 105, 1580, 1590, "#f7f9fc", "#90a4ae"); text(270, 135, "AWS VPC 10.0.0.0/16 · 가상 회사 '모아예약'", 20, "#455a64", True)
rect(272, 150, 1536, 480, "#eef5fb", "#b0bec5", "8 6"); text(292, 176, "public 서브넷 10.0.1.0/24", 16, "#455a64", True)
rect(272, 648, 1536, 520, "#f4f1ea", "#b0bec5", "8 6"); text(292, 674, "internal 서브넷 10.0.2.0/24 (공인 IP 없음, 바깥은 NAT)", 16, "#455a64", True)
rect(272, 1186, 1536, 492, "#f3e9f6", "#8e24aa", "8 6"); text(292, 1212, "farm 서브넷 10.0.3.0/24 · 회사 망에서 직접 오는 길 없음", 16, "#6a1b9a", True)

rect(36, 250, 170, 120, "#ffebee", "#c62828", sw=3)
text(121, 298, "공격자", 24, bold=True, anchor="middle"); text(121, 328, "인터넷", 16, anchor="middle")
text(121, 350, "(평소 80/443은 내 IP만)", 12.5, anchor="middle")

box(300, 195, 660, 420, "web-01", "모아예약 웹 · t3.small · 공인 IP(EIP) · 인바운드 80/443(관리자 IP), 8080(VPC)", [
 ("서비스 프로세스", ["nginx :80 → gunicorn 127.0.0.1:8000 (Flask, /srv/app, 계정 deploy)", "report-sync.service(T5): 꺼진 기능, DB 연결만 잡고 있음", "잊힌 tmux + ssh-agent (미끼 키 B = T4, 메모리에만)"]),
 ("미끼 파일", ["/srv/app/.env REPORT_DB_URL (T1) · ~deploy/.ssh/config+키 A (T2)", "~deploy/.bash_history (T3)"]),
 ("감시·운영", ["moa-notify: audit(자격증명 열람·지속성) + ports(8080, 닫힌 포트)", "wg0(트랩 터널) · auditd · ClamAV 03:17 · CloudWatch/SSM 에이전트"])])

rect(1010, 195, 330, 120, "#fff", "#546e7a"); text(1028, 230, "NAT 게이트웨이", 21, bold=True)
text(1028, 258, "internal·farm의 바깥 길", 15); text(1028, 282, "(패치·경보·SSM)", 15)
box(1380, 195, 405, 220, "stg-01 투영 주소", "10.0.1.x · 센서의 ENI(ens6)", [
 ("겉모습", ["web-01의 이웃 서버 한 대", "22 · 80 이 열려 있음", "실체는 farm의 VM"])], "#ef6c00", "#fff3e0", "10 6")

box(300, 690, 480, 460, "app-01", "운영 DB · t3.small · 인바운드 22, 5432, 6379(VPC)", [
 ("서비스 프로세스", ["PostgreSQL 16 :5432 (auth_delay 3초)", "sshd :22", "cron(postgres) 03:15 pg_dump → S3", "  IAM 역할 backup-writer, 키 파일 없음"]),
 ("미끼·옛 흔적", ["~postgres/.aws/credentials", "  [backup-legacy] (T6, 권한 없는 키)", "주석 처리된 옛 rsync 백업 스크립트"]),
 ("감시·운영", ["moa-notify: audit + ports(6379, 닫힌 포트)", "wg0(트랩 터널) · auditd · ClamAV", "CloudWatch/SSM 에이전트"])])
box(810, 690, 520, 460, "db-backup-01 (디코이)", "옛 백업 서버, 실제 OS · 인바운드: VPC 전체", [
 ("서비스 프로세스", ["sshd :22 (LogLevel VERBOSE)", "PostgreSQL 16 :5432, 미끼 계정은 없음", "  앞에 moa-notify 관문(TPROXY→127.0.0.1:15432)"]),
 ("남은 흔적", ["계정 backup(미끼 키 A·B 등록, rrsync)", "/backup/dumps 옛 덤프(2025-09에서 멈춤)"]),
 ("감시·운영", ["moa-notify: sshd · postgresql · 관문", "  · audit · sessions(명령·만든 파일)", "auditd · ClamAV · CloudWatch/SSM 에이전트"])], "#ef6c00", "#fff8f0")
box(1360, 690, 425, 460, "sensor", "투영 센서 · ENI 3개 · 관리 ENI는 인바운드 없음", [
 ("투영 ENI", ["ens6 → stg-01 주소(public)", "ens7 → dev-01 주소(internal)", "인바운드: VPC 전체"]),
 ("동작", ["서비스 프로세스 없음", "wg 'relay' 10.200.0.1 → farm:51820", "정책 라우팅 pref 51, proxy ARP", "TTL +1 로 중계 홉을 숨김", "출발지 주소를 바꾸지 않음"])], "#8e24aa", "#fff")

rect(300, 1228, 1485, 430, "#fff", "#8e24aa", sw=3); text(318, 1262, "farm", 25, bold=True)
text(390, 1262, "m8i.large(중첩 가상화) · 인바운드 UDP 51820(센서), 51821·51822(app-01·web-01)", 15, "#607d8b")
box(318, 1282, 430, 358, "중계·감시", "호스트 프로세스", [
 ("터널", ["relay 10.200.0.2 (:51820)", "edh1 :51821 · edh2 :51822"]),
 ("프로세스", ["relay-notify: 투영 접속 경보,", "  VM 디스크를 밖에서 읽어 행동 기록", "relay-mirror: 시점 고정 apt 미러", "meta: IMDSv2·DHCP 흉내", "tar-pit: SYN+ACK 2초 지연(tc)"])], "#8e24aa", "#faf5fc")
box(768, 1282, 245, 358, "stg-01", "KVM VM · 옛 스테이징", [
 ("서비스", ["sshd :22", "nginx :80", "→ gunicorn", "PostgreSQL"]), ("특징", ["2025-05 배포에서", "멈춤", "바깥 길 없음"])], "#ef6c00", "#fff3e0")
box(1030, 1282, 245, 358, "dev-01", "KVM VM · 옛 개발", [
 ("서비스", ["sshd :22", "PostgreSQL :5432"]), ("특징", ["개발자 2명의", "흔적", "바깥 길 없음"])], "#ef6c00", "#fff3e0")
box(1292, 1282, 230, 170, "trap-app-01", "nspawn 컨테이너", [("서비스", ["redis :6379", "app-01 주소를 가짐"])], "#ef6c00", "#fff3e0")
box(1540, 1282, 230, 170, "trap-web-01", "nspawn 컨테이너", [("서비스", ["nginx :8080 (401)", "web-01 주소를 가짐"])], "#ef6c00", "#fff3e0")

box(1870, 105, 495, 520, "AWS 관리 서비스", "VPC 밖", [
 ("저장·권한", ["S3 백업 버킷(게이트웨이 엔드포인트)", "IAM backup-writer(현재) · backup-legacy(미끼)"]),
 ("클라우드 키 탐지", ["CloudTrail(서울 단일 리전)", "→ EventBridge → Lambda"]),
 ("경보·로그", ["Lambda 함수 URL(moayeyak-notify): 경보 수신", "→ CloudWatch Logs", "CloudWatch 에이전트: auth · audit · postgresql"]),
 ("관리 접속", ["SSM Session Manager (22를 밖에 열지 않음)", "Instance Connect 60초 키"])], "#1565c0", "#f1f7fd")
box(1870, 690, 495, 760, "관리 PC", "서버에 올라가지 않는 쪽", [
 ("받기", ["alerts_pull.py: CloudWatch → webhook.jsonl", "suppress.yml: 오탐 억제(여기에만 둠)"]),
 ("판단", ["correlate.py: 출발 서버에 collect.py를 보내", "  접속한 프로세스를 찾고 300초 추적", "chain.py: 경보를 공격 경로 하나로 묶음", "respond.py: 기본 detect(기록만),", "  block이면 출발 서버 보안 그룹 교체"]),
 ("배치·운영", ["baits/engine.py: 수집→계획→배치→교체→회수", "  레지스트리 · 기술 스위치 · notify-config", "exposure.py: 남은 진짜 자격증명 탐색", "infra/: Terraform, up.sh / down.sh"]),
 ("검사", ["infra/checks: 정적·공격자 시점·탐지 10경로", "validation/: 진정성 비교 · scenarios/"])], "#2e7d32", "#f3f8f3")

# ── 흐름
arrow([(206, 310), (298, 310)], "attack", 1, (252, 310))
arrow([(390, 615), (390, 688)], "normal", 2, (390, 645))
arrow([(780, 760), (795, 760), (795, 640), (1345, 640), (1345, 465), (1850, 465), (1868, 465)], "normal", 3, (1600, 465))
arrow([(850, 615), (850, 688)], "normal", 4, (850, 645), "10 7")
arrow([(920, 615), (920, 688)], "attack", 5, (920, 645))
arrow([(298, 560), (284, 560), (284, 1440), (316, 1440)], "decoy", 6, (284, 1170), "12 7")
arrow([(298, 1000), (290, 1000), (290, 1400), (316, 1400)], "decoy", 6, (290, 1100), "12 7")
arrow([(960, 380), (1378, 380)], "attack", 7, (1180, 380))
arrow([(1785, 330), (1796, 330), (1796, 800), (1787, 800)], "decoy", 8, (1796, 610), "12 7")
arrow([(1570, 1150), (1570, 1176), (560, 1176), (560, 1280)], "decoy", 9, (1000, 1176))
arrow([(1808, 560), (1868, 560)], "alert", 10, (1838, 560))
arrow([(2115, 625), (2115, 688)], "alert", 11, (2115, 657))
arrow([(1868, 1050), (1810, 1050)], "mgmt", 12, (1839, 1050))

for x, y, n, c in nums:
    o.append(f'<circle cx="{x}" cy="{y}" r="17" fill="{c}" stroke="#fff" stroke-width="2"/>')
    text(x, y + 6, str(n), 17, "#fff", True, "middle")

# ── 범례
for i, (k, s) in enumerate([("normal", "정상 업무"), ("attack", "공격자가 따라올 길"), ("decoy", "디셉션 중계"), ("alert", "경보·로그"), ("mgmt", "관리")]):
    y = 1500 + i * 32
    o.append(f'<line x1="1875" y1="{y}" x2="1930" y2="{y}" stroke="{COL[k]}" stroke-width="5"/>'); text(1945, y + 6, s, 17)

defs = "".join(f'<marker id="{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for k, c in COL.items())
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="NanumGothic, \'Noto Sans KR\', sans-serif">'
       f'<defs>{defs}</defs><rect width="{W}" height="{H}" fill="#ffffff"/>' + "".join(o) + "</svg>")
Path(__file__).resolve().parent.parent.joinpath("01-architecture.svg").write_text(svg, encoding="utf-8")
