# db-backup-01 정상 작업 목록 (기준선 근거) — 디코이

작성 11/29 · 사용: 압축 기준선 `run-db-backup-01.sh` · 원칙은 `app-01.md`와 같다
- 서사(02-infra-design 4절): 2025-09-16 S3 전환 뒤 **아무도 쓰지 않는 옛 백업 서버**. 백업 cron은 주석, 사람 로그인 없음. 그래서 이 서버의 "정상 작업" = **사람이 없는 자동 작업뿐**이고, 사람의 로그인·DB 접속은 전부 경보 대상(디코이 설계 — 정상 업무에서 아무도 안 들어옴)
- 바깥에서 이 서버를 건드리는 정상 작업은 app-01 A10 내부망 nmap(그쪽 목록에서 셈)과 web-01 W13 report-sync 연결뿐
- 감시: 공통 감사 규칙 + moa-notify `audit`·`sshd`·`postgresql`·`gate`·`sessions`(디코이만 켬)

## 작업 목록

| # | 작업 | 누가·어떻게 | 실제 주기 → 기준선 횟수 | 건드리는 것 | 예상 오탐 | 근거 |
|---|---|---|---|---|---|---|
| D1 | unattended-upgrades(보안 업데이트) | 자동 | 하루 1회 → 2회 | 패키지 스크립트(PostgreSQL 보안 업데이트면 PG 재시작) | P0 `/etc/cron.d` 변경 시 오탐 가능. PG 재시작은 접속이 아니라 경보 없음이어야 함 | 공통 베이스, 서사 "보안 채널만 반영" |
| D2 | 로그 로테이트(auth·PG·audit) | `logrotate.timer` | 2회 | `/var/log/postgresql/*`(copytruncate) | 없음. moa-notify가 회전 뒤에도 PG 로그를 계속 읽는지 확인(놓치면 미탐 — 오탐보다 위험) | plan-wbs 5절 |
| D3 | **ClamAV 전체 검사**(공통 cron 03:17 `clamscan -r -i /`) | root cron(auid unset) | 하루 1회 → 2회 | `/backup/dumps` 45개(25MB)·`/backup/.ssh/authorized_keys`·`/backup/.bash_history` | **`secret-files`(backup 계정 `~/.ssh`) 열람 오탐 예상** — 미끼가 아니라 디코이 자체 파일 | 11/21 결정, `servers/base/clamav/clamav-scan.cron` |
| D4 | `updatedb` | `plocate-updatedb.timer`(있으면) | 2회 | 파일 이름 | 없음 예상(11/29 app-01 실측 0건) | plan-wbs 5절 |
| D5 | 관리자 SSM 접속(점검) | 관리자, SSM 세션(관리 SSH) | 서사상 거의 없음 → 1회 | sshd 로그인(관리 키), 셸 명령 | **sshd·세션 경보 오탐 확정** — 디코이 sshd 감시는 모든 로그인. 11/23 결정대로 11/30에 관리 접속 소음 억제(Instance Connect 키 지문·출발지) | HANDOFF 13절 11/23 밤 결정 "관리 접속 소음은 11/30" |
| D6 | SSM·CloudWatch 에이전트 상시 동작 | 상시 | 상시 | 에이전트 설정·자격증명(IMDS) | 로컬에선 SSM이 `/root/.aws/credentials`를 30초마다 읽음(onPremise 전용) → EC2에선 없어야 함(11/29 AWS 실측: 세 서버 경보 원자료에 `/root/.aws` 0건 — 로컬 전용 오탐 확인) | HANDOFF 16절 첫 오탐 |

## 빼는 것 (이유)
- `backup` 계정의 rsync 수신·덤프 정리 cron: 2025-09에 주석 처리 — 돌리면 서사가 깨짐
- 복원 검증 DB 접속(`psql`): 서사상 마지막 복원은 2025-09 — 지금 접속하는 사람은 없음
