# Deceptive-2

시중 디셉션 솔루션의 주요 기능을 AWS 위 가상 회사(모아예약)에 직접 구현하고, 실제 공격자 앞에서 작동하는지 검증하는 프로젝트. 원래 마감 2026-12-04.
통합 보고서 구성: **전반부(진짜 같은 기만 환경 구축)** — 인프라·디코이·벤더 메커니즘 구현 / **후반부(기만 환경 운영과 실전 검증)** — 운영·공개 노출 실험·AI 자율 공격 ARTEX·제거 비교 실험.
직전 프로젝트: [Cowrie SSH 허니팟 shell/proxy 비교](https://deceptive.ddyoru.cloud/analysis/)

- 시작점: `docs/guide.md`(작업 기준서) · 설계 `docs/design.md` · 벤더 `docs/design.md(D·E부)` · 운영 `docs/guide.md(운영)`
- 보고서 `docs/projects/deceptive-2-report.md`(환경 구축 + 실전 검증 + 부록 통합본) · 학습 로그 `docs/04-learning-log.md` · 옛 계획·인수인계 `docs/archive/`

## 폴더

**서버에 올라가는 것은 전부 `servers/` 안에 있다.** 그 밖의 폴더는 AWS·로컬에서 실행하는 코드이거나 문서·저장소 설정이다.

| 폴더 | 내용 | 일정 |
|---|---|---|
| `servers/base/` | 세 서버 공통 베이스(auditd 규칙, CloudWatch 에이전트) — 한 벌만(변경 A) | 11/21~22 |
| `baits/` | 미끼 배포 엔진(맥락 규칙으로 배치) | 11/22~ |
| `servers/hosts/` | 호스트별 역할 구성(web-01, app-01, db-backup-01, sensor, farm). 공통은 `servers/base/` | 11/21, 11/24, 11/28 |
| `servers/webapp/` | 모아예약 웹 앱 + web-01 역할(nginx·systemd) → web-01 `/srv/app` | 11/21 |
| `servers/webapp-history/` | `/srv/app` 서사용 커밋 이력 생성 도구 — **도구는 올리지 않고 결과 디렉터리만** | 11/20(도구), 11/21 배포 |
| `servers/detection/` | 호스트 쪽 탐지 룰(auditd 감시, sshd·DB 접속 감시, 경보 스크립트) | 11/25~27 |
| `infra/` | VPC·보안 그룹·인스턴스·CloudTrail (AWS API) | 11/21~22 |
| `validation/` | 진정성 검증 세트 (서버에 대고 실행, 설치 안 함) | 11/22~24, 11/29 |
| `detection/` | AWS 쪽 탐지 룰(CloudTrail→EventBridge→Lambda), 상관분석, 억제 규칙. T6은 `servers/detection/`과 걸침 | 11/27~12/1 (AWS 쪽 11/28) |
| `forensics/` | 출발지 포렌식 스냅샷 (SSM으로 실행) | 11/27, 11/29 |
| `scenarios/` | 시나리오 1~3, 기준선 정상 작업 | 11/29~12/2 |

### `servers/webapp/` 주의
- 이 폴더는 **가상 회사의 코드**로서 서버에 그대로 올라간다. 이 프로젝트의 용어(미끼·함정·디코이·탐지 등)를 파일·주석에 쓰지 않는다
- 배포는 파일만 복사하고 이 저장소의 `.git`은 올리지 않는다. `/srv/app`의 커밋 이력은 회사 서사에 맞춰 따로 만든다(이 저장소 이력이 올라가면 그 자체가 구별 단서)
- `servers/webapp/moayeyak/receipt.py`의 `build_receipt_pdf()`(예약 확인서 PDF, 의도적 취약점)는 직접 작성한다
- 로컬 확인: `DATABASE_URL=sqlite:///…`로 실행 가능(월간 리포트는 PostgreSQL 전용, 꺼짐 상태)

## 비밀값
- AWS 키·웹훅 URL·미끼 실제 값은 커밋 금지. 미끼 키(`backup-legacy`, T7)는 **실제 IAM 사용자의 실제 키**라 유출되면 봇이 사용 → 기준선·시나리오 오염
- `.gitignore` + gitleaks 커밋 전 훅(`.githooks/pre-commit`, gitleaks가 없으면 커밋 차단). 미끼 템플릿의 `{{ 자리표시자 }}`는 `.gitleaks.toml`에서 허용

### 처음 클론했을 때
```sh
git config core.hooksPath .githooks
# gitleaks: https://github.com/gitleaks/gitleaks/releases 에서 linux_x64 받아 checksums 확인 후 ~/.local/bin
```

---

# 구성도 생성기 (옛 docs/architecture/README.md)
<!-- 옛 docs/architecture/README.md (12/6 문서 통합) -->

미끼 엔진의 벤더 기술 스위치(`python3 baits/engine.py feature <이름> on|off` — 끄면 그 기술의 방식이 환경에서 전부 사라짐)마다 구성이 달라진다.
스위치 7개 → 2⁷ = 128 조합, Deflect는 트랩 터널 위에서만 동작해 **서로 다른 그림 96장**.

- 보기: `index.html`(브라우저로 열어 스위치를 눌러 봄)
- 파일: `arch-<BTCPEFD>.svg` — 비트 순서 B breadcrumbs · T trap · C conntable · P projection · E engagement · F forensics · D deflect (예: `arch-1111111.svg` 전부 켬, `arch-0000000.svg` 전부 끔)
- 다시 만들기: `python3 docs/architecture/generate.py`(`../architecture.svg`도 전부 켬 그림으로 갱신)

| 스위치 | 그림에 더해지는 것 |
|---|---|
| breadcrumbs(Illusive 맥락 기반 미끼) | web-01 미끼 T1~T5, app-01 미끼 T6(AWS 키) + CloudTrail 감시, 흐름 "미끼 발견·미끼로 접속"(끄면 "내부 정찰·정찰로 접촉") |
| trap(Illusive 트랩 중계) | 트랩 포트(빈 포트 → 가짜 서비스), 팜 |
| deflect(Attivo Deflect) | 트랩 포트가 "빈·닫힌 포트"로 — 트랩이 있어야 |
| conntable(Attivo 연결 테이블 미끼) | web-01 대기 연결(report-sync) + db-backup-01 페이로드 관문 |
| projection(Acalvio 투영) | 투영 디코이 stg-01·dev-01, 센서 → 팜 디코이 VM |
| engagement(Attivo 행동 기록) | db-backup-01 세션 기록, 팜이 디코이 디스크 밖에서 세션 기록 |
| forensics(Illusive 출발지 포렌식) | 관리 쪽 출발지 포렌식(투영이 있으면 tar-pit) |
| 항상(자체 설계) | web-01·app-01·db-backup-01(실제 OS 디코이)·경보 수신기·억제·침투 체인·미끼 엔진 |
