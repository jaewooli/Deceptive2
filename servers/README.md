# servers — 서버에 올라가는 것

| 폴더 | web-01 | app-01 | db-backup-01 |
|---|---|---|---|
| `base/` 공통(한 벌, 변경 A) | ✓ | ✓ | ✓ |
| `hosts/<호스트>/` 역할 | — | PostgreSQL, 백업 cron | sshd, rsync, `backup` 계정, 옛 덤프, DB 5432 |
| `webapp/` (`deploy/` 포함) | 앱, nginx, systemd | — | — |
| (미끼는 `../baits/` 엔진이 규칙으로 배치 — 서버에 올리는 폴더 아님, 11/22) | | | |
| `detection/` 호스트 쪽 탐지 룰 | ✓ | ✓ | ✓ |

- 세 서버는 같은 베이스에서 출발하고 **차이는 역할에서만** 둔다(`docs/design.md` A부 2절). 공통 설정을 `hosts/`에 복사하지 않는다(사본이 어긋나면 디코이 전용 흔적)
- web-01 역할은 회사 코드의 일부라 `hosts/`가 아니라 `webapp/deploy/`에 둔다
- AWS 쪽 탐지 룰(CloudTrail→EventBridge→Lambda)은 서버에 올라가지 않으므로 루트 `detection/`에 있다. T6은 두 곳에 걸친다

## 투영 (11/22) — 회사 서버가 아닌 것
| 폴더 | 올라가는 곳 | 하는 일 |
|---|---|---|
| `hosts/sensor/` | sensor | 투영 주소로 온 연결을 출발지 그대로 WireGuard로 farm에(정책 라우팅, 서비스 없음) |
| `hosts/farm/` | farm | WireGuard 끝점 + 디코이 망(`install.sh`) |
| `hosts/farm/guest/` | farm | 디코이 KVM VM 만들기·켜기(11/23부터, 이전의 nspawn 컨테이너 대체) |
| `hosts/farm/roles/` | farm 안 VM | 디코이 역할 — `stg`(옛 스테이징)·`dev`(옛 개발 서버) |
| `hosts/farm/trap/` | farm 안 컨테이너 | 트랩(Illusive US10404747) — EDH마다 하나, EDH 주소·hostname, 공식 클라우드 이미지 + 진짜 서비스, EDH별 WireGuard |
| `detection/edh-tunnel.sh` | web-01·app-01(EDH) | 안 쓰는 포트를 farm 트랩으로 넘기는 터널 인터페이스(어느 포트인지는 moa-notify `ports` 감시가 정책 규칙으로) |
- `base/`(공통 에이전트)는 sensor·farm에도 깐다(AWS 관리·로그). stg-01 안에 무엇이 같고 다른지는 진정성 검증 세트로 잰다

---

# base — 공통 베이스 (옛 servers/base/README.md)
<!-- 옛 servers/base/README.md (12/6 문서 통합) -->

web-01·app-01·db-backup-01에 **같은 파일 한 벌**을 배포한다. 호스트별 사본을 만들지 않는다.
어긋난 사본이 곧 "디코이 전용 감시 흔적"(T1518.001 단서)이 되기 때문.

- `install.sh audit`: audit 규칙만 다시(계정·서비스가 바뀐 뒤). 끝에 `audit/check.sh`
- `install.sh base`: 시간대 Asia/Seoul, auditd·clamav(clamd 없음, freshclam + 매일 전체 검사 cron)·unattended-upgrades·logrotate·cron, audit 규칙
- `clamav/`(11/21): `/etc/cron.d/clamav-scan` 매일 03:17 `clamscan -r -i /`(nice 19·ionice idle, 감염 파일만 `/var/log/clamav/clamscan.log`) + logrotate(주 1회, 4주). 백신을 깔아 두고 검사를 안 하는 서버는 앞뒤가 안 맞음. 이 검사가 매일 미끼 파일을 열므로 기준선의 실제 오탐원이 됨. 1GiB에서 OOM → web·app t3.small
- `install.sh postgresql`: PG가 있는 서버(app-01, db-backup-01)에서 같은 PG 설정 — `postgresql/50-logging.conf`(접속·종료 기록, CIS PostgreSQL Benchmark 권고), `50-listen.conf` + `pg_hba` 내부망(10.0.0.0/16, scram-sha-256), `50-auth.conf`(auth_delay 3초 — 인증 실패 응답 지연. 무차별 대입 완화이자 출발지 포렌식의 tar-pit: 실패한 로그인이 수집기 도착(0.6~1.2초) 전에 끝나던 것을 붙잡음, 11/24 사용자 결정. 디코이만이 아니라 PG가 있는 서버 모두 같게). 내용이 같은 파일은 다시 쓰지 않음(시각 보존)
- `install.sh agents`(base 끝에서 자동): SSM 에이전트(snap — Ubuntu EC2 AMI 기본, 없을 때만 설치), CloudWatch 에이전트(서울 리전 버킷 deb, AWS 서명 키 지문 `9376 16F3 … 3B78 9C72` 확인 후 설치) + `cloudwatch/agent.json`
- `cloudwatch/agent.json`(세 서버 같은 파일, 11/21): `/var/log/auth.log` → `/moayeyak/auth`, `/var/log/audit/audit.log` → `/moayeyak/audit`, PG 로그 → `/moayeyak/postgresql`, 스트림 `{instance_id}`. 지표 수집 없음(사용자 지표는 과금). PG 경로는 web-01에 파일이 없어도 그대로 둔다(설정이 서버마다 달라지지 않게). PG 로그를 밖으로 보내는 이유 = 사용자명 → T1/T5 대응을 서버 밖에서 하기로 한 11/20 결정
- 시간대 변경 뒤 `rsyslog` 재시작: 안 하면 rsyslog가 시작할 때의 UTC로 계속 써서 auth.log에 `+00:00`과 `+09:00`이 섞인다(로컬 VM 확인). EC2에서도 같다(시간대를 base가 바꾸므로)
- 근거: `docs/archive/plan-wbs.md` 3절 기능 1(감시 흔적 동일화 원칙), `docs/design.md` A부 2절
- 디코이 전용으로 허용되는 것: 목적지 탐지에 필요한 DB 리스너뿐(성공 기준). 11/20 진짜 PG로 결정해서 이것도 공통이 됨 → 디코이 전용 0개가 목표

## audit 규칙 (11/20)
| 파일 | 출처 | 이유 |
|---|---|---|
| `10-base-config.rules` | Ubuntu auditd 3.1.2 예제(`/usr/share/doc/auditd/examples/rules/`) | 버퍼·실패 모드 |
| `12-ignore-error.rules` | 같은 예제 | `30-stig`의 `/etc/NetworkManager/` 규칙이 Ubuntu 서버(디렉터리 없음)에서 로드 오류를 내고, **그 뒤 규칙을 전부 건너뜀**(로컬 VM에서 41줄 중 16줄만 로드됨 확인) |
| `30-stig.rules` | 같은 예제 | "보안 가이드를 따라 켜 둔 회사" 모습 |
| `43-module-load.rules` | 같은 예제 | 커널 모듈 적재 |
| `50-user-cmd.rules` | 이 저장소 | 로그인 세션 명령(execve, `auid!=unset`). 디코이 세션 명령 첨부(plan-wbs 77행)를 디코이 전용 규칙 없이 |
| `60-persistence.rules` | 이 저장소(11/23, 원래 11/26) | 결과 기반 감시 P0: `/etc/ld.so.preload`, `/etc/cron.d`, 사용자 crontab(`/var/spool/cron/crontabs`, 사용자 추가) 쓰기·속성 변경 → `persistence` |
| `61-account-files.rules` | `audit/account-rules.sh`가 이 서버에서 생성 | 로그인 셸 계정의 `~/.ssh`·`~/.aws` 안 파일 열람·서비스 필수 `EnvironmentFile` 열람 → `secret-files`, `authorized_keys(2)`·`~/.ssh` 만들기 → `persistence`. 미끼만 지목하지 않는 일반 규칙(미끼별 규칙은 `auditctl -l`로 미끼 위치가 드러남). 계정·서비스가 바뀌면 `install.sh audit` 다시 |

- **`audit/check.sh`**: 올라간 규칙 수(`auditctl -l`)가 `rules.d`의 규칙 줄 수와 같은지 검사. 서버에 없는 디렉터리를 대상으로 한 규칙(`-F dir=…`, 지금은 `/etc/NetworkManager/` 1줄)만 빼고 센다. `12-ignore-error` 때문에 다른 로드 오류가 조용히 넘어가는 것을 막으려는 것. `install.sh`가 로드 직후 실행하고, 다르면 설치 실패(VM: 기대 41 = 실제 41, 틀린 규칙을 넣으면 실패 확인)
- 예제 파일은 서버에 설치된 auditd 패키지에서 바로 복사한다(저장소에 사본 없음 → 패키지 버전과 어긋나지 않음)
- 패키지 기본 `rules.d/audit.rules`는 지운다(이름순으로 맨 뒤에 읽혀 `-D`로 앞 규칙을 지움)
- `99-finalize`(-e 2, 불변)는 쓰지 않음: 미끼·규칙을 SSM으로 교체(변경 C)할 때마다 재부팅이 필요해짐
- **알게 된 것**: `30-stig`는 전부 `auid>=1000` 조건. Ubuntu에는 시스템 계정 `backup`(uid 34)이 원래 있어서 미끼 계정 `backup`의 행동은 STIG 규칙에 안 잡힘 → 명령 기록은 `50-user-cmd`(auid 하한 없음)가 담당
- 확인할 것(11/21, 계정): SSM Session Manager 셸의 auid가 설정되는지(안 되면 관리자 SSM 작업이 `user-cmd`에 안 남음) → AWS 관리 접속은 SSM 위 SSH라 `auid`가 설정됨(12/3~4 감사 경보에서 확인)

## 알고 있는 빈틈 (11/20 정리)
| 빈틈 | 영향 | 대응 |
|---|---|---|
| `backup`(uid 34)이 30-stig(`auid>=1000`)에 안 잡힘 | 미끼 계정의 권한 변경·삭제가 STIG 쪽에 안 남음 | 명령은 `50-user-cmd`, P0 경로 감시(11/28)는 uid와 무관. 세 서버 동일이라 디코이 전용 단서 아님 |
| `12-ignore-error`가 다른 로드 오류도 숨김 | 규칙을 고치다 틀리면 조용히 빠짐 | `audit/check.sh`(설치 시 자동) + 진정성 검증 세트에서 세 서버 결과 비교 |
| 웹 셸(gunicorn 하위)은 auid 없음 | web-01 초기 침투 명령이 `user-cmd`에 안 남음 | 초기 침투(T1190)는 탐지 대상 아님(design.md A부 5절). 디코이 접속부터 잡음 |
| SSM 세션의 auid 미확인 | 관리자 SSM 작업이 기록에서 빠질 수 있음 | 11/21 계정으로 확인 |

## 로컬 확인 (11/20~21, `infra/local-vm/`, 부하 테스트는 `infra/loadtest/`)
- Ubuntu 24.04.5 클라우드 이미지 VM에서 `install.sh base` → 규칙 41줄 로드, 서비스 모두 active


---

# detection — 호스트 쪽 탐지 (옛 servers/detection/README.md)
<!-- 옛 servers/detection/README.md (12/6 문서 통합) -->

- 결과 기반 감시 P0: `authorized_keys`, `/etc/ld.so.preload`, `/etc/cron.d`(+ 사용자 crontab) auditd 감시 — ✅ 11/23(규칙은 `servers/base/audit/`, 경보는 moa-notify `audit`)
- 미끼 열람 감시: 자격증명 위치 일반 규칙(`~/.ssh`·`~/.aws`·서비스 환경 파일) — T1·T2·T6 1차 ✅ 11/23, 0.6~0.9초
- db-backup-01 목적지 탐지: sshd 로그인(미끼 키 지문 A·B, T2·T4), DB 5432 접속(`report_ro`·`sync_svc`, T1·T5) — 11/25
- 디코이 세션 명령 기록(execve, 미끼 계정 auid) — 11/27
- 경보 송신(웹훅 URL은 배포 시 주입) — 11/27

## moa-notify (11/20) — 세 서버 공통 데몬
- `moa-notify/`: Python 표준 라이브러리만, `/opt/moa-notify` + `moa-notify.service`, 설정 `/etc/moa-notify/config.json`(root 0600, 서버마다 켜는 감시 항목만 다름, 저장소에는 `config.example.json`만)
- **서버에 올라가는 코드라 이름·주석에 프로젝트 용어를 쓰지 않는다**(`servers/webapp/`과 같은 규칙)
- 지금 있는 감시: `postgresql` — PG 서버 로그에서 접속 하나를 알림 하나로 묶음(접속 출처, 사용자, DB, 결과). **모든 접속**에 알림, 미끼 계정 이름 목록 없음(11/20 결정). T1/T5 대응은 루트 `detection/`에서
- `sshd`(디코이만 켬, 11/23), `audit`(모든 서버, 11/23 — `secret-files`·`persistence` 키, 프로세스·부모·auid·명령줄 포함), `ports`·`gate`(트랩·관문), `projection`(팜)
- 테스트: `python3 -m unittest discover -s servers/detection/moa-notify/tests` (서버에 올리지 않음). `tests/fixtures/`는 로컬 VM의 실제 PG16 로그

### 로컬 VM에서 확인한 것 (11/20)
| 접속 | PG 로그에 남은 것 | 알림 |
|---|---|---|
| `report_ro` 틀린 비밀번호 | `password authentication failed for user "report_ro"` + `Role does not exist` | user=report_ro, 비밀번호 인증 실패. libpq 기본(sslmode=prefer)은 **재시도해서 2건** |
| `sync_svc` 비밀번호 없이(`psql -w`) | `connection received` **한 줄뿐** | user 없음(결과 기록 없음) — 사용자명을 잃음 |
| TCP 연결 후 바로 끊기 | `connection received`만 | user 없음 |
| SSL 요청 후 끊기 | `could not accept SSL connection: EOF detected` | user 없음 |
| 로컬 `postgres` | `connection authorized` | 접속 성공 |
- 지연: 로그 시각 → 웹훅 수신 약 1.5~3.5초(TCG VM, 묶음 대기 3초 포함). 60초 기준 안
- logrotate(copytruncate), 데몬 재시작, 데몬이 멈춰 있던 동안의 접속 모두 놓치지 않음
- `base/`의 auditd 규칙은 세 서버 공통 기본 규칙, 여기는 탐지 목적 규칙. 여기 규칙이 디코이에만 깔리면 디코이 전용 흔적이 되므로 진정성 검증 세트에서 측정(변경 A)

## 회귀 테스트
AWS 쪽 룰은 루트 `detection/`에 있다. **두 곳에 걸친 미끼: T6**(호스트 1차 여기 / CloudTrail 2차 `detection/`). 어느 쪽을 고쳐도 시나리오 재실행.

## 12/1~2 고친 것·더한 것
- `gate`: 데몬이 재시작하는 몇 초 동안 nftables tproxy가 fail-open(받을 소켓이 없으면 규칙을 건너뜀)이라 연결이 PG에 바로 닿았음 → 같은 포트 drop(fail-closed, 클라이언트 SYN 재전송이 새 관문에 닿음). AWS 기준선에서 needrestart가 moa-notify를 재시작하며 드러남
- `sshd`: 끝 줄(Disconnected/Received disconnect)에서도 출발 주소, 시작을 못 본 접속은 "접속 끝(시작은 감시 전)"
- `ports`: `forward_closed`(관리 쪽 이름은 Attivo Deflect, 스위치 `deflect`) — 트랩 터널이 있는 서버에서 닫힌 TCP 포트 전부의 새 연결을 같은 터널로, 한 번 LISTEN한 포트는 영구 제외, 출발지별 묶음 경보(source "전환"). 서버 코드·설정·로그 접두어(IN-FWC)엔 벤더 이름·"디코이"를 안 씀(정적 검사)


---

# hosts (옛 servers/hosts/README.md)
<!-- 옛 servers/hosts/README.md (12/6 문서 통합) -->

역할 구성만 둔다. 공통은 `servers/base/`, web-01 역할은 `servers/webapp/deploy/`, 미끼는 `baits/`.


---

# hosts/app-01 (옛 README)
<!-- 옛 servers/hosts/app-01/README.md (12/6 문서 통합) -->

- PostgreSQL 16: 운영 DB, 더미 매장·예약 데이터, web-01 → 5432 접속 허용(10.0.0.0/16)
- `pg_dump` → S3 cron: IAM 역할 `backup-writer`(IMDSv2, 키 파일 없음), 버킷 `moayeyak-db-backup-<난수6>`
- awscli
- 일정: 11/21 생성·PostgreSQL, 11/28 S3 백업 cron(실제 동작, AWS)
- `[backup-legacy]` 미끼와 전환 흔적은 `baits/`(T6)
- 근거: `docs/design.md` A부 2·4절


---

# hosts/db-backup-01 (옛 README)
<!-- 옛 servers/hosts/db-backup-01/README.md (12/6 문서 통합) -->

- 진짜 OpenSSH(주소 1개 — 11/22 다중 주소는 투영(`../sensor`·`../farm`)으로 대체)
- rsync 수신 설정(중단된 상태), `backup` 계정, `/backup/dumps` 옛 덤프(S3 전환 시점까지)
- 복원 검증용 DB 5432 — **진짜 PostgreSQL 16**(11/20 결정). 미끼 계정(`report_ro`·`sync_svc`)은 만들지 않아 로그인 실패. 접속 기록은 공통 PG 설정(`../../base/postgresql/`, app-01과 같은 파일)으로 남기고 `moa-notify`가 읽음(`../../detection/moa-notify/`)
- 설치 순서(11/22): 공통 `base/install.sh base` → `install.sh`(PostgreSQL) → `base/install.sh postgresql` → `carryover/make_carryover.py --app-ip <app-01 IP>`(**app-01의 지금 사설 IP — 손으로 치지 말고 수집된 맥락에서**. 11/23: 구간 분리 뒤에도 옛 값 `10.0.2.20`이 `from=`에 남아 있었음)(옮겨 온 데이터, 한 번만, 실행 뒤 디렉터리 삭제) → `base/install.sh hostkeys "2024-06-12 14:21:37"`
- **배포 파일은 서버에 남기지 않는다**(임시 경로에 풀고 실행 뒤 삭제 — 11/22 로컬 VM에 `~/servers`가 남아 README의 프로젝트 용어가 걸림)
- 사용 흔적은 S3 전환 시점까지만 쌓이고 그 뒤 멈춘 모습
- 일정: 11/24 사용 흔적 보완·다중 주소(로컬 VM), 11/28 AWS 생성
- 근거: `docs/design.md` A부 2·4절, `docs/archive/plan-wbs.md` 3절 기능 1


---

# webapp-history (옛 README)
<!-- 옛 servers/webapp-history/README.md (12/6 문서 통합) -->

`servers/webapp`을 회사 서사에 맞는 git 이력과 함께 디렉터리로 만든다. **배포하는 것은 결과 디렉터리(.git 포함)뿐**이고, 이 도구와 이 저장소의 `.git`은 올리지 않는다(README "servers/webapp 주의").

```sh
python3 servers/webapp-history/build_history.py --out /tmp/srv-app
```

- 시간표: 개발 시작 2024-03 → 서버 구축·운영 시작 2024-06 → S3 전환 2025-09 → 서버 재구축 2026-11(`docs/design.md` A부 4절). 2024-06 전 커밋은 출시 전 개발. 재구축 때 `/srv/app`은 `rsync -a`로 옮겨 파일 시각 유지. 커밋 15개, 작성자 가상 2명(`@moayeyak.example`)
- 2024-07 월간 리포트가 백업 서버 DB 사본(`report_ro@db-backup-01`)을 읽도록 추가 → 2025-09 S3 전환으로 끔. T1(`/srv/app/.env`의 남은 `REPORT_DB_URL`, 11/26)의 맥락. T1 실제 값의 계정·DB 이름을 이 이력과 맞출 것
- 의존성: 커밋 날짜 이전에 PyPI에 나온 최신 정식 버전(`pypi-release-dates.json`, 2026-11-20 조회 스냅숏). 현재 고정 버전 중 SQLAlchemy 2.1.9가 2026-11-16 배포라 마지막 의존성 커밋은 2026-11-18. 고정 버전을 바꾸면 스냅숏 갱신 필요(도구가 날짜를 검사해 실패함)
- **`receipt.py`는 실행 시점 내용 그대로** 2024-05-13 커밋에 들어간다. `build_receipt_pdf()`를 작성한 뒤 다시 실행하고, 새 패키지를 쓰면 `requirements.txt`·스냅숏에 추가
- `servers/webapp` 코드를 고치면 이 도구의 중간 단계 변환이 깨질 수 있다 → 실패 메시지대로 단계를 고친다. 마지막 트리가 `servers/webapp`과 다르면 도구가 실패한다

## 확인한 것 (11/20)
- 마지막 커밋 트리 = `servers/webapp` (도구가 검사)
- 15개 커밋마다 앱 생성·`/`·`/stores`·`/admin/login`·예약 폼 응답 확인(현재 의존성 venv, sqlite)
- reflog 시각 = 커밋 시각(`GIT_COMMITTER_DATE`), 작업 트리 파일 시각 = 그 파일을 마지막으로 바꾼 커밋 시각

## 남는 단서 (한계로 기록)
- `.git` 내부 파일(objects, index, COMMIT_EDITMSG)의 시각은 만든 날. 서버에 복사할 때 유지되지 않으면 배포 날짜가 됨
- 작성자 메일 도메인 `.example`은 예약 도메인이라 가상임을 알 수 있음(11/20 결정의 대가)
