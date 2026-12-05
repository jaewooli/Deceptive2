#!/usr/bin/env python3
"""기술 스위치 조합별 아키텍처 그림 생성기(12/2).
  python3 docs/architecture/generate.py          # docs/architecture/arch-<BTCPEFD>.svg 96장 + index.html(스위치를 눌러 보는 보기) + ../architecture.svg(전부 켬)
스위치 = 미끼 엔진의 벤더 기술 단위(baits/engine.py FEATURES — 끄면 그 기술의 방식이 환경에서 전부 사라짐).
  B breadcrumbs  Illusive 맥락 기반 미끼(T1~T6) — T6(AWS 키)의 CloudTrail 감시 포함
  T trap         Illusive 트랩 서버 중계(빈 포트 → 팜 트랩, cache_hint)
  C conntable    Attivo 연결 테이블 미끼(report-sync 대기 연결 + 디코이 페이로드 관문)
  P projection   Acalvio 투영(센서 → 팜 디코이 VM)
  E engagement   Attivo 디코이 행동 기록(세션 명령·파일)
  F forensics    Illusive 출발지 포렌식(+ 투영 tar-pit)
  D deflect      Attivo Deflect(닫힌 포트 전부 → 트랩) — 트랩 터널 위에서만 동작 → 트랩이 꺼지면 효과 없음(그림도 같음)
항상 있는 것(자체 설계): web-01·app-01·db-backup-01(실제 OS 디코이)·경보 수신기·억제·침투 체인·차단 판정(response.mode)·미끼 엔진
파일 이름의 비트 순서 = BTCPEFD (예: arch-1111111.svg = 전부 켬, arch-0000000.svg = 전부 끔)
"""
import itertools
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLAGS = [("B", "breadcrumbs", "맥락 기반 미끼", "Illusive"), ("T", "trap", "트랩 중계", "Illusive"),
         ("C", "conntable", "연결 테이블 미끼", "Attivo"), ("P", "projection", "투영", "Acalvio"),
         ("E", "engagement", "행동 기록", "Attivo"), ("F", "forensics", "출발지 포렌식", "Illusive"),
         ("D", "deflect", "Deflect", "Attivo")]
W, H = 1600, 960
DY = 60   # 스위치 줄만큼 아래로


def tw(text, ko=14.5, en=8.6):
    """글자 폭 어림(굵은 14px): 한글 ≈ 14.5px, 그 밖 ≈ 8.6px"""
    return sum(ko if ord(c) > 0x1100 else en for c in text)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self):
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def box(self, x, y, w, h, title, sub="", fill="#fff", stroke="#37474f", dash=False, center=False, tsize=21):
        y += DY
        d = ' stroke-dasharray="9 5"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="2.5"{d}/>')
        if center:
            self.add(f'<text x="{x + w / 2}" y="{y + h / 2 - 4}" text-anchor="middle" style="font-size:{tsize}px;font-weight:700" fill="#1a1a1a">{esc(title)}</text>')
            if sub:
                self.add(f'<text x="{x + w / 2}" y="{y + h / 2 + 22}" text-anchor="middle" class="sub">{esc(sub)}</text>')
        else:
            self.add(f'<text x="{x + 20}" y="{y + 37}" style="font-size:{tsize}px;font-weight:700" fill="#1a1a1a">{esc(title)}</text>')
            if sub:
                self.add(f'<text x="{x + 20}" y="{y + 64}" class="sub">{esc(sub)}</text>')

    def chip(self, x, y, w, text, color="#e65100", fill="#fff3e0"):
        y += DY
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="15" fill="{fill}" stroke="{color}"/>'
                 f'<text x="{x + w / 2}" y="{y + 21}" text-anchor="middle" style="font-size:14px;font-weight:700" fill="{color}">{esc(text)}</text>')

    def line(self, pts, color, marker, dash=False, width=4):
        d = "M" + " L".join(f"{x},{y + DY}" for x, y in pts)
        da = ' stroke-dasharray="10 6"' if dash else ""
        m = f' marker-end="url(#{marker})"' if marker else ""
        self.add(f'<path d="{d}" stroke="{color}" stroke-width="{width}" fill="none"{da}{m}/>')

    def label(self, x, y, text, color, anchor="start", size=16):
        self.add(f'<text x="{x}" y="{y + DY}" text-anchor="{anchor}" style="font-size:{size}px;font-weight:700" fill="{color}">{esc(text)}</text>')

    def num(self, x, y, n, color="#d32f2f"):
        self.add(f'<circle cx="{x}" cy="{y + DY}" r="14" fill="{color}"/>'
                 f'<text x="{x}" y="{y + DY + 6}" text-anchor="middle" style="font-size:17px;font-weight:700" fill="#fff">{n}</text>')


def render(on):
    B, T, C, P, E, F, D = (on[k] for k, *_ in FLAGS)
    D = D and T   # Deflect는 트랩 터널 위에서만
    s = Svg()
    n_on = sum(on[k] for k, *_ in FLAGS if not (k == "D" and not T))
    s.add(f'<text x="30" y="46" style="font-size:28px;font-weight:700" fill="#1a1a1a">Deceptive-2 아키텍처</text>')
    s.add(f'<text x="32" y="76" class="sub">켠 기술 {n_on}/7 · 공격자가 미끼·디코이에 닿는 순간 경보 → 경로를 하나로 묶음</text>')
    # 스위치 줄
    x = 30
    for k, name, ko, vendor in FLAGS:
        st = on[k] and not (k == "D" and not T)
        w = int(tw(("● " if st else "○ ") + f"{ko} · {vendor}") + 26)
        fill, stroke, col = ("#e8f5e9", "#43a047", "#1b5e20") if st else ("#f5f5f5", "#bdbdbd", "#9e9e9e")
        s.add(f'<rect x="{x}" y="92" width="{w}" height="34" rx="17" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>'
              f'<text x="{x + w / 2}" y="114" text-anchor="middle" style="font-size:14px;font-weight:700" fill="{col}">'
              f'{"● " if st else "○ "}{esc(ko)} · {vendor}</text>')
        x += w + 10
    if on["D"] and not T:
        s.add(f'<text x="{x}" y="114" class="sub" fill="#9e9e9e">Deflect는 트랩 위에서만 동작</text>')

    # 범례
    s.add(f'<g transform="translate(30,{690 + DY})"><text x="0" y="0" style="font-size:16px;font-weight:700" fill="#333">범례</text>'
          '<line x1="0" y1="26" x2="46" y2="26" stroke="#d32f2f" stroke-width="4" marker-end="url(#r)"/><text x="58" y="32" class="sub">공격 경로</text>'
          '<line x1="0" y1="62" x2="46" y2="62" stroke="#ef6c00" stroke-width="4" stroke-dasharray="8 5" marker-end="url(#o)"/><text x="58" y="68" class="sub">디셉션 중계</text>'
          '<line x1="0" y1="98" x2="46" y2="98" stroke="#1e88e5" stroke-width="4" marker-end="url(#b)"/><text x="58" y="104" class="sub">경보</text></g>')

    # 공격자
    s.box(30, 185, 160, 110, "공격자", "인터넷", fill="#ffebee", stroke="#d32f2f", center=True)
    # VPC
    s.add(f'<rect x="220" y="{100 + DY}" width="930" height="770" rx="18" fill="#f7f9fc" stroke="#90a4ae" stroke-width="2"/>')
    s.label(244, 132, "AWS VPC · 가상 회사 '모아예약'", "#455a64", size=17)
    s.label(380, 172, "회사 서버(진짜)", "#37474f", "middle", 17)
    s.label(770, 172, "디코이(가짜)", "#e65100", "middle", 17)

    # 회사 서버
    s.box(250, 185, 260, 130, "web-01", "웹 서비스 · 첫 침투 지점")
    cx = 270
    if B:
        s.chip(cx, 266, 118, "미끼 T1~T5"); cx += 126
    if C:
        s.chip(cx, 266, 104, "대기 연결", "#6d4c41", "#efebe9")
    s.box(250, 430, 260, 130, "app-01", "운영 DB · S3 백업")
    cx = 270
    if B:
        s.chip(cx, 511, 150, "미끼 T6 AWS 키"); cx += 158
    if B:
        s.box(250, 650, 260, 90, "CloudTrail", "미끼 AWS 키 사용 감지", fill="#e3f2fd", stroke="#1e88e5")

    # 디코이
    s.box(640, 185, 260, 110, "db-backup-01", "옛 백업 서버 · 실제 OS", fill="#fff3e0", stroke="#ef6c00")
    bx = 660
    for show, text in ((C, "페이로드 관문"), (E, "세션 기록")):
        if show:
            w = 14 * len(text) + 22
            s.chip(bx, 255, w, text, "#6d4c41" if text == "페이로드 관문" else "#6a1b9a", "#efebe9" if text == "페이로드 관문" else "#f3e5f5")
            bx += w + 8
    if P:
        s.box(640, 315, 260, 110, "stg-01 · dev-01", "투영 디코이(주소만 VPC에)", fill="#fff3e0", stroke="#ef6c00", dash=True)
    if T:
        s.box(640, 445, 260, 110, "트랩 포트", "빈·닫힌 포트 → 가짜 서비스" if D else "빈 포트 → 가짜 서비스",
              fill="#fff3e0", stroke="#ef6c00", dash=True)

    # 디셉션 인프라(팜·센서) — 투영이나 트랩이 있을 때만
    if P or T:
        s.add(f'<rect x="580" y="{640 + DY}" width="545" height="200" rx="16" fill="#f3e5f5" stroke="#8e24aa" stroke-width="2" stroke-dasharray="10 6"/>')
        s.label(600, 670, "디셉션 인프라 · 회사 망에서 직접 오는 길 없음", "#6a1b9a", size=17)
        farm_sub = " · ".join(x for x, ok in (("디코이 VM", P), ("트랩", T)) if ok)
        s.box(880, 690, 225, 120, "팜", farm_sub, stroke="#8e24aa", center=True)
        if P:
            s.box(600, 690, 200, 120, "센서", "투영 주소 수신", stroke="#8e24aa", center=True)
            s.line([(800, 750), (874, 750)], "#8e24aa", "p", width=3)
            s.label(837, 738, "터널", "#6a1b9a", "middle", 13)
        if E and P:
            s.label(992, 800, "디스크 밖에서 세션 기록", "#6a1b9a", "middle", 12)

    # 관리 쪽
    s.add(f'<rect x="1190" y="{100 + DY}" width="380" height="770" rx="18" fill="#f1f8e9" stroke="#7cb342" stroke-width="2"/>')
    s.label(1214, 132, "관리 쪽 · 탐지와 대응", "#33691e", size=17)
    mg = [("경보 수신기", "오탐 억제 규칙 적용", "#1e88e5"), ("침투 체인", "경보를 공격자 한 명의 경로로", "#558b2f")]
    if F:
        mg.append(("출발지 포렌식", "출발 서버의 접속 프로세스 특정" + (" · tar-pit" if P else ""), "#558b2f"))
    mg += [("자동 격리", "미끼를 쓴 출발 서버만(차단 모드)", "#d32f2f"), ("미끼 엔진", "배치 · 교체 · 회수 · 기술 스위치", "#558b2f")]
    y, step = 160, (130 if len(mg) == 5 else 160)
    tops = []
    for t, sub, col in mg:
        s.box(1215, y, 330, 100, t, sub, stroke=col)
        tops.append(y)
        y += step
    for a in range(len(mg) - 2):   # 수신기 → 체인 → (포렌식) → 격리 (엔진은 따로)
        s.line([(1380, tops[a] + 100), (1380, tops[a + 1] - 6)], "#1e88e5", "b")

    # 공격 경로
    s.line([(190, 240), (244, 240)], "#d32f2f", "r"); s.num(214, 212, 1)
    s.line([(380, 315), (380, 424)], "#d32f2f", "r", dash=True); s.num(380, 370, 2)
    s.label(404, 376, "미끼 발견" if B else "내부 정찰", "#c62828")
    s.line([(510, 235), (634, 235)], "#d32f2f", "r"); s.num(572, 235, 3)
    s.label(528, 212, "미끼로 접속" if B else "정찰로 접촉", "#c62828")
    if C:
        s.line([(510, 290), (634, 278)], "#6d4c41", None, dash=True, width=3)
        s.label(560, 305, "대기 연결", "#6d4c41", size=13)
    if P:
        s.line([(510, 300), (634, 360)], "#d32f2f", "r")
    if T:
        s.line([(510, 495), (634, 495)], "#d32f2f", "r")
    if B:
        s.line([(380, 560), (380, 644)], "#d32f2f", "r")

    # 디셉션 중계
    if P:
        s.line([(900, 370), (1000, 370), (1000, 684)], "#ef6c00", "o", dash=True)
    if T:
        s.line([(900, 500), (1000, 500)] + ([] if P else [(1000, 684)]), "#ef6c00", None if P else "o", dash=True)
    if P or T:
        s.label(992, 590, "실체는 팜", "#e65100", "end")

    # 경보
    s.line([(900, 240), (1165, 240)], "#1e88e5", None)
    bottom = 240
    if P or T:
        s.line([(1105, 750), (1165, 750)], "#1e88e5", None); bottom = 750
    if B:
        s.line([(510, 695), (560, 695), (560, 615), (1165, 615)], "#1e88e5", None); bottom = max(bottom, 615)
    s.line([(1165, 240), (1165, bottom)], "#1e88e5", None)
    s.line([(1165, 215), (1165, 240)], "#1e88e5", None)
    s.line([(1165, 215), (1209, 215)], "#1e88e5", "b")
    s.label(1040, 230, "경보", "#1565c0")
    s.num(1110, 240, 4, "#1e88e5")

    s.add(f'<text x="30" y="{H - 14}" style="font-size:13px" fill="#888">스위치: python3 baits/engine.py feature &lt;이름&gt; on|off · 차단 모드는 forensics/config.yml response.mode(기본 탐지) · 생성기 docs/architecture/generate.py</text>')

    defs = ('<defs>'
            + "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
                      f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
                      for i, c in (("r", "#d32f2f"), ("o", "#ef6c00"), ("b", "#1e88e5"), ("p", "#8e24aa")))
            + '<style>.sub{font-size:15px;fill:#555}</style></defs>')
    title = "Deceptive-2 아키텍처 — " + (", ".join(name for k, name, *_ in FLAGS if on[k] and not (k == "D" and not T)) or "기술 전부 끔")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'font-family="\'Noto Sans KR\',\'Malgun Gothic\',\'NanumGothic\',\'Apple SD Gothic Neo\',sans-serif">'
            f'<title>{esc(title)}</title>{defs}<rect width="{W}" height="{H}" fill="#ffffff"/>' + "".join(s.parts) + "</svg>\n")


def key(on):
    return "".join("1" if on[k] else "0" for k, *_ in FLAGS)


INDEX = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Deceptive-2 아키텍처 — 기술 스위치 조합</title>
<style>
:root{--bg:#fafafa;--fg:#1a1a1a;--muted:#666;--on:#2e7d32;--line:#ddd}
body{margin:0;background:var(--bg);color:var(--fg);font-family:'Noto Sans KR','Malgun Gothic',sans-serif}
main{max-width:1640px;margin:0 auto;padding:16px}
h1{font-size:22px;margin:8px 0}
p{color:var(--muted);margin:4px 0 12px}
.flags{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
label{display:flex;align-items:center;gap:6px;border:1.5px solid var(--line);border-radius:999px;padding:6px 12px;cursor:pointer;background:#fff;font-size:14px}
label.on{border-color:var(--on);background:#e8f5e9}
.btns button{margin-right:6px;padding:6px 12px;border-radius:8px;border:1px solid #bbb;background:#fff;cursor:pointer}
img{width:100%;height:auto;border:1px solid var(--line);border-radius:8px;background:#fff}
code{font-size:13px}
</style></head><body><main>
<h1>Deceptive-2 아키텍처 — 기술 스위치 조합</h1>
<p>미끼 엔진의 벤더 기술 스위치(<code>baits/engine.py feature</code>)를 켜고 끄면 그 조합의 아키텍처가 보입니다. 서로 다른 그림 <b>96가지</b>(2⁷ = 128, Deflect는 트랩 위에서만 동작).</p>
<div class="flags" id="flags"></div>
<div class="btns"><button id="all">전부 켬</button><button id="none">전부 끔</button> <code id="file"></code></div>
<p id="note"></p>
<img id="img" alt="">
</main>
<script>
const F = __FLAGS__;
const state = {}; F.forEach(f => state[f[0]] = true);
const box = document.getElementById('flags');
F.forEach(([k, name, ko, vendor]) => {
  const l = document.createElement('label'); const c = document.createElement('input');
  c.type = 'checkbox'; c.checked = true; c.dataset.k = k;
  c.onchange = () => { state[k] = c.checked; draw(); };
  l.append(c, document.createTextNode(`${ko} · ${vendor} (${name})`)); box.append(l);
});
function draw() {
  const eff = Object.assign({}, state); if (!eff.T) eff.D = false;
  const bits = F.map(f => eff[f[0]] ? '1' : '0').join('');
  document.getElementById('img').src = `arch-${bits}.svg`;
  document.getElementById('file').textContent = `arch-${bits}.svg`;
  document.getElementById('note').textContent = (state.D && !state.T) ? 'Deflect는 트랩 터널 위에서만 동작 — 트랩이 꺼져 있어 Deflect를 끈 그림과 같습니다.' : '';
  box.querySelectorAll('label').forEach(l => l.classList.toggle('on', l.querySelector('input').checked));
}
function setAll(v) { box.querySelectorAll('input').forEach(c => { c.checked = v; state[c.dataset.k] = v; }); draw(); }
document.getElementById('all').onclick = () => setAll(true);
document.getElementById('none').onclick = () => setAll(false);
draw();
</script></body></html>
"""


def main():
    n = 0
    for bits in itertools.product([0, 1], repeat=len(FLAGS)):
        on = {k: bool(b) for (k, *_), b in zip(FLAGS, bits)}
        if on["D"] and not on["T"]:
            continue   # 트랩 없는 Deflect = Deflect 끈 그림과 같음
        (HERE / f"arch-{key(on)}.svg").write_text(render(on), encoding="utf-8")
        n += 1
    (HERE / "index.html").write_text(INDEX.replace("__FLAGS__", json.dumps(FLAGS, ensure_ascii=False)), encoding="utf-8")
    (HERE.parent / "architecture.svg").write_text(render({k: True for k, *_ in FLAGS}), encoding="utf-8")
    print(f"그림 {n}장 + index.html + docs/architecture.svg(전부 켬)")


if __name__ == "__main__":
    main()
