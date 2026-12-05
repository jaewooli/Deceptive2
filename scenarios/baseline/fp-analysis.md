# 기준선 오탐 원인 분석 (11/30분 — 12/1 작성)

근거: plan-wbs 5절 "오탐 튜닝"·"기준선(시간 압축 방식)". 예상은 `app-01.md`·`web-01.md`·`db-backup-01.md` 표의 "예상 오탐" 열.
원자료: `out/baseline/app-01.20261129-140844.log`(작업 시각) + `out/baseline/aws-2026-11-29.webhook.jsonl`(수신 경보) +
`out/aws-2026-11-29/cw-audit.json.gz`(원본 감사 기록 — 경로 확인용). 귀속 = 시각 + `audit.exe`(11/29 교훈).

**범위(11/30 기준): app-01 1회(배수 1, heavy)만.** 세 서버 기준선은 12/1 AWS에서 돌림(아래 4절~) → 아래 판정은 app-01 미끼 유형(aws_profile = T6)과
디코이 접속(db-backup-01 sshd)에만 근거가 있다. 나머지 유형은 "근거 없음"으로 남긴다.

## 1. 경보 목록 (기준선 14:08:44 ~ 14:10:12, 경보 13건)

| 작업 | 경보 수 | 경보 내용 | 실제로 연 파일(원본 감사 기록) | 미끼 유형 | 예상과 비교 |
|---|---|---|---|---|---|
| A1 상태 확인 ×4 | 0 | — | — | — | 예상대로(없음) |
| A5 S3 백업 ×2 | 2 | `cat ~postgres/.aws/credentials` | 미끼 파일 그대로 | **aws_profile(T6)** | 예상대로. 단 재현 방식 한계(3절 ①) |
| A6 `aws s3 ls` ×2 | 2 | 같음(root가 `cat`) | 같음 | **aws_profile(T6)** | 예상대로 |
| A7 홈 백업 tar ×2 | 2 | 경보 경로 `/home/ubuntu/authorized_keys`(잘못 찍힘) | `/home/ubuntu/.ssh/authorized_keys` — **관리자 실제 키, 미끼 아님** | 미끼 아님(일반 규칙) | **예상과 다름**: T6 오탐 예상했으나 postgres 홈은 `/var/lib/postgresql`이라 `/home` 백업에 안 들어감 |
| A8 updatedb ×2 | 0 | — | — | — | 예상대로(이름만 읽음 → 감사 읽기 감시 안 걸림, **실측 확인**) |
| A11 `grep -r password ~` | 4 | 경로 `/home/ubuntu/{credentials,config,known_hosts,session.db}`(잘못 찍힘) | `~postgres/.aws/{credentials,config,cli/cache/…}`, `~postgres/.ssh/known_hosts` 등 | **aws_profile(T6)** 1 + 미끼 아님 3 | 예상대로(T6). 미끼 아닌 파일 3건은 예상 밖 |
| A13 DB 관리 | 0 | — | — | — | 예상대로 |
| A9 clamscan | 1 | `/home/ubuntu/.ssh/authorized_keys` 열람 실패 | 같음 | 미끼 아님 | T6 예상했으나 검사 범위(`/home /etc /srv /opt`)에 postgres 홈 없음 → **예상과 다름** |
| A10 nmap | 2(접속 1건) | db-backup-01 sshd "접속 시작"·"결과 기록 없음" | — | **디코이 접속(sshd)** | 예상대로(sshd). **디코이 DB(5432) 경보 0** — 스크립트가 `--top-ports 50`으로 돌아 5432를 안 두드림(3절 ②) |

경로가 잘못 찍힌 원인: moa-notify가 `openat(dirfd, 이름)`의 이름에 cwd를 붙였음 → **11/29 오후 수정(inode로 진짜 파일)**. 이 분석은 원본 감사 기록으로 진짜 파일을 다시 찾아 귀속했다.

## 2. 미끼 유형별 정리

| 미끼 유형 | 기준선 오탐 | 원인(작업) | 억제 후보 |
|---|---|---|---|
| aws_profile(T6, app-01 `~postgres/.aws/credentials`) | **5건** | A5 백업 cron·A6 관리자 확인·A11 개발자 grep | A5: 백업 cron 프로그램 + 로그인 세션 없음(auid unset). A6·A11: **사람이 로그인 세션에서 연 것** — 공격자와 같은 모양이라 억제하면 탐지도 사라짐 |
| 디코이 sshd(db-backup-01) | 1건(경보 2줄) | A10 내부망 점검 nmap | 출발지 = 관리자가 정해 둔 점검 서버 + 인증 시도 없음(배너만) — 단 공격자의 정찰도 같은 모양 |
| 디코이 DB(db-backup-01 5432) | 0건 — **측정 안 됨** | nmap이 5432를 안 두드림 | 재실행 필요(3절 ②) |
| 미끼 아닌 자격증명 파일(일반 `secret-files` 규칙) | 7건 | tar·clamscan·grep이 `~/.ssh`·`~/.aws` 안 실제 파일을 엶 | 미끼 판정 대상은 아님. 다만 경보 소음 → 백업·검사 프로그램 + auid unset |
| env_db_url·ssh_config·history·agent_session·sync_service·cache_hint(web-01), decoy_port, projection | **근거 없음** | web-01·팜 기준선 안 돌림 | — |

## 3. 이 원자료의 한계(재실행 때 고칠 것)
1. **cron 작업을 로그인 세션 안에서 돌렸다.** 기준선 스크립트는 모든 작업을 `lab.sh ssh` → `sudo -u …`로 실행 → A5(cron)·A7(root cron)·A9(cron)도 `auid=ubuntu`로 기록.
   실제 cron은 `auid=unset`. 억제 규칙의 핵심 구분(사람 세션 vs 자동 작업)을 이 원자료로는 검증할 수 없다. 또 A5는 실제 `aws` 대신 `cat`으로 흉내냄(실제 백업 cron은 AWS에 있음)
2. **A10 nmap이 `app-01.md`와 다르게 돌았다**: 표는 `nmap -sV 10.0.2.0/24`(기본 상위 1000 포트 — 5432 포함), 스크립트는 `--top-ports 50`(5432·873 없음) → 디코이 DB 경보 오탐을 측정 못 함
3. A2(관리자 SSH)·A3(apt)·A4(logrotate)·A12(미끼 배포·교체) 미실행 → `/etc/cron.d` 패키지 변경 오탐(P0)·배포 채널 오탐은 근거 없음

---

# 12/1 AWS 세 서버 기준선 → 억제 → 재실행

원자료: `out/baseline/aws-2026-12-01.webhook.jsonl`(수신기 177줄부터 = 이 파일 1줄부터) + 작업 시각 `out/baseline/{web-01,app-01,db-backup-01}.20261201-*.log`.
위 3절 한계는 고쳐서 돌렸다: cron·타이머 작업은 `systemd-run`(auid unset, `run_cron`), A5는 실제 `~/bin/backup-s3.sh`(S3 업로드 성공 2.7MB), A9·W9·D3는 실제 공통 cron 줄(`/` 전체), A10은 표대로 기본 1000 포트.
억제 규칙: `forensics/suppress.yml`(관리 쪽 — 12/1 사용자 결정). 집계: `python3 forensics/suppress.py report --from-line N`.

## 4. 기준선 결과(배수 1, 무거운 작업 포함 — 세 서버 차례로 20:10~20:54)

| 작업 | 경보(억제 전) | 원인 | 억제 규칙 / 처리 |
|---|---|---|---|
| A5 S3 백업 cron(app-01) | aws_profile + `~/.aws` 파일 10 | awscli가 IMDS 역할보다 `~/.aws/credentials`를 먼저 읽음 | **S1**(aws-cli + auid unset + postgres) |
| A7·W7 홈 백업 tar(root cron) | ssh_config(T2) 8 + authorized_keys 4 | `/home` 전체 읽기 | **S3**(tar + 그 명령 + auid unset) |
| A9·W9·D3 clamscan(공통 cron) | 16 | 파일 내용 전부 | **S2**(clamscan + auid unset) |
| A10 nmap(app-01 → 10.0.2.0/24) | 디코이 sshd·PG·관문 14 | 디코이 22·5432 두드림(사용자 이름 없음) | **S4**(출발 app-01 + 사용자 없음) |
| D1 unattended-upgrade(디코이) | 디코이 PG `[local]` 16 | needrestart가 PG 재시작 → pg_ctlcluster가 로컬 소켓으로 template1 | **S5**(`[local]`) |
| D1 같은 순간 | 디코이 PG 3(web-01 출발, 사용자 없음) | needrestart가 **moa-notify도 재시작** → 관문이 붙잡던 report-sync(T5) 대기 연결이 끊기고 재접속이 관문 없는 몇 초에 PG로 직접 | **결함 — 고침**(관문 fail-closed, 아래 5절) |
| D5 관리자 디코이 점검(SSM) | 디코이 sshd·세션 3 | SSM 위 SSH는 디코이에 127.0.0.1 출발로 보임 | **S6**(127.0.0.1) |
| (provision 때 연 관리 세션 끝) | 디코이 sshd 1 "인증 전 끊김, 출발 알 수 없음" | moa-notify 재시작 전에 열린 세션의 끝 줄만 봄 — 파서가 끝 줄의 주소를 안 읽고 "인증 전"이라 단정 | **결함 — 고침**(끝 줄 주소, "접속 끝(시작은 감시 전)") |
| W10·A11 개발자 `grep -r password`(로그인 세션) | env_db_url 1·ssh_config 4·aws_profile 1·그 외 4 | 사람이 세션에서 미끼 파일 내용을 엶 | **억제 안 함**(공격자와 같은 모양) |
| A6 관리자 `aws s3 ls`(로그인 세션) | aws_profile 2(+확인용 1회 1) + `~/.aws` 파일 | 같음 | **억제 안 함** |
| W2·W11 배포·재시작 | **0** — 예상(T1 `.env`를 systemd가 읽음) | systemd의 `EnvironmentFile` 읽기는 감사 기록 자체에 안 남음(재시작으로 재확인, 원인 미확인) | — |
| A8·W8·D4 updatedb, A1·W1 상태, A13, W3·W4, W5 apt, W6·D2 logrotate | 0 | — | 예상대로 |
| W13 report-sync 상시 대기 연결 | 0(결함 외) | 핸드셰이크만 — 관문이 조용히 | 예상대로 |

## 5. 고친 결함(기준선이 찾은 것)
1. **관문 fail-open**: nftables `tproxy`는 받을 소켓이 없으면 규칙을 건너뛴다 → moa-notify가 재시작하는 몇 초 동안 바깥 연결이 PG에 바로 닿아 "핸드셰이크만 한 연결"이 PG 로그에 남았다. 패키지 갱신(needrestart)마다 나는 오탐이자, 디코이 5432가 순간적으로 다른 모습을 보이는 단서. → 관문 규칙 뒤에 같은 포트 `drop`(재시작 중엔 SYN을 버림, 클라이언트 재전송이 새 관문에 닿음). **확인**: report-sync를 관문 뒤에 붙인 채 moa-notify 3회 재시작 → 매번 새 관문으로 재접속, 경보 0. 재실행의 D1(PG·moa-notify 재시작)에서도 0
2. **sshd 끝 줄**: 위 표. 단위 테스트 추가(`test_end_line_alone_keeps_client_and_does_not_claim_preauth`)

## 6. 억제 후 재실행(오탐 낸 작업만 1회, 세 서버 동시 20:55~21:24)
`scenarios/baseline/rerun-fp.sh` — W7·W9·W10 / A5·A6·A7·A9·A10·A11 / D1(needrestart 재현)·D3·D5

| 구분 | 억제 전 | 억제 후 사람에게 감 |
|---|---|---|
| 자동 작업(cron·타이머·서비스·관리 점검·nmap·needrestart) | 46(S1 5·S2 16·S3 6·S4 11·S5 8) | **0** |
| 사람 로그인 세션의 미끼·자격증명 파일 열람(W10·A6·A11) | 14 | 14 — **설계상 억제 안 함** |

**성공 기준(plan-wbs 5절 "억제 후 재실행 시 0건")에 대해 정직하게**: 자동 작업이 낸 오탐은 0건이 됐다. 사람이 로그인 세션에서 미끼 파일을 연 경보 14건은 남는다 —
억제하려면 "이 사람(auid)·이 명령(grep)이면 무시"가 필요한데, 그건 웹을 뚫고 deploy 세션을 얻은 공격자의 `grep -r password`(T1552.001 그대로)도 무시하는 규칙이다.
이 14건은 오탐 처리 대상이 아니라 **"미끼 열람은 자동 차단 불가"의 근거**로 판정표에 반영한다.

## 7. 미끼 유형별 자동 차단 판정(변경 D: 기준선 오탐 0건인 유형에만 자동 차단)
탐지 단계를 나눠 본다 — 같은 미끼라도 **열람**(회사 서버 감사)과 **사용**(디코이·AWS에서 미끼 값으로 인증)의 오탐이 전혀 다르다.

| 미끼 유형(레지스트리) | 탐지 단계 | 기준선 오탐(억제 전) | 판정 | 근거 |
|---|---|---|---|---|
| aws_profile(T6, app-01 `~postgres/.aws`) | 열람 | 10(cron) + 3(사람) | **경보만** | 백업 cron이 매일 읽음, 관리자 `aws` 명령도 읽음 |
| 〃 | 사용(backup-legacy 키 → CloudTrail/EventBridge) | **0** | **자동 차단 가능** | 정상 작업은 IAM 역할을 씀 — 옛 키를 쓰는 정상 주체 없음(11/29: 사용 경보 3.6~4.6초) |
| env_db_url(T1, web-01 `.env`) | 열람 | 2(clamscan·grep) | **경보만** | |
| 〃 | 사용(디코이 PG `report_ro` 로그인) | **0** | **자동 차단 가능** | |
| ssh_config(T2, 미끼 키 A) | 열람 | 12(tar·clamscan) + 4(grep) | **경보만** | |
| 〃 | 사용(디코이 sshd 키 A 지문) | **0** | **자동 차단 가능** | |
| history(T3) | — | 감시 없음(T2로 유도하는 포인터) | 해당 없음 | 열람 감시 대상 아님(`~/.ssh`·`~/.aws` 밖) |
| agent_session(T4, 메모리 키 B) | 사용(디코이 sshd 키 B) | **0** | **자동 차단 가능** | 파일이 없어 열람 단계 자체가 없음 |
| sync_service(T5, report-sync 환경변수) | 사용(디코이 PG `sync_svc` 로그인) | **0** | **자동 차단 가능** | 관문 결함이 낸 3건은 사용자 이름 없는 접촉(아래 행) |
| 디코이 접촉(미끼 값 없음: db-backup-01 sshd·PG·관문) | 접촉 | 37(nmap 14·PG 재시작 16·관리 SSM 3·결함 4) | **경보만** | 관리자 점검 nmap = 공격자 정찰과 같은 모양(S4 대가) |
| cache_hint(트랩을 가리키는 .env 줄) | 열람 | env_db_url과 같은 파일(.env) — grep·clamscan이 읽음 | **경보만** | 12/1 밤 팜 구축 뒤 |
| projection(투영 디코이 stg-01·dev-01) | 접촉(팜 터널) | **15**(A10 nmap → dev-01 22·53·5432) | **경보만** | S4를 투영 터널 경보까지 넓혀 억제(12/1 밤). 투영 디코이에 미끼 값으로 로그인 = 위 "사용" 행과 같음 |
| 전환(Attivo Deflect — 운영 서버 닫힌 포트, 12/2 로컬) | 접촉 | 측정 안 함(로컬, 기준선 nmap은 자기 서버·다른 구간을 안 두드림) | **경보만(보수적)** | 트랩과 같은 이유. 관리자 nmap이 닿으면 오탐 → S4에 전환 포함 |
| decoy_port(트랩 app-01:6379·web-01:8080) | 접촉(EDH 포트) | 0 — **근거 부족** | **경보만(보수적)** | 기준선 nmap이 트랩 포트를 안 두드림(app-01은 자기 자신, web-01:8080은 public 구간이라 점검 범위 밖). 같은 nmap이 닿으면 투영처럼 오탐이 날 모양 → 0을 자동 차단 근거로 쓰지 않음 |

**결론**: 자동 차단은 "미끼 값의 사용"(디코이·AWS에서 인증)에만 건다. 미끼 파일 열람·디코이 단순 접촉(db-backup-01·투영·트랩)은 경보만.
구현: `forensics/respond.py`(차단 모드), 검증: 시나리오 4(AWS 12/1 — 미끼 키 A 사용 → web-01 격리, 판정→격리 8.4초).
이건 계획의 "미끼 유형별"보다 한 단계 세분된 결과다 — 유형이 아니라 **탐지 단계**가 오탐을 가른다.

---

# 부록 · 기준선 web-01 (옛 baseline/web-01.md)
<!-- 옛 scenarios/baseline/web-01.md (12/6 문서 통합) -->

작성 11/29 · 사용: 압축 기준선 `run-web-01.sh` (plan-wbs 5절 "기준선 (시간 압축 방식)") · 원칙은 `app-01.md`와 같다
- 출처는 plan-wbs 5절 정상 작업 목록. **web-01에서 실제로 일어나는 것**만 남기고, web-01 역할(모아예약 웹 nginx → gunicorn, `deploy` 계정, 개발자가 `git push`로 배포 — `servers/webapp`, `servers/hosts/web-01/carryover.sh`)에서 생기는 작업을 더함. 새 작업 범주는 만들지 않음
- 횟수 = 실제 주기로 48시간 동안 일어나는 횟수(하루 1회 미만은 최소 1회)
- **예상 오탐**은 11/29 AWS 배치(레지스트리)의 미끼 자리 기준: T1 `/srv/app/.env` REPORT_DB_URL, T2 `~deploy/.ssh/{config,id_ed25519_backup*}`, T3 `~deploy/.bash_history`, T4 deploy tmux 세션 ssh-agent(메모리), T5 `report-sync` 유닛 Environment=, 트랩 cache_hint(팜 켤 때)
- 감시: 공통 감사 규칙(`secret-files` = 계정 `~/.ssh`·`~/.aws`·서비스 Environment 파일, `persistence`, `user-file`) + moa-notify `audit`(세 서버 켬). web-01엔 sshd·postgresql 감시 없음(회사 서버 — 같은 모양으로 꺼 둠)

## 작업 목록

| # | 작업 | 누가·어떻게 | 실제 주기 → 기준선 횟수 | 건드리는 것 | 예상 오탐 | 근거 |
|---|---|---|---|---|---|---|
| W1 | 관리자 SSM 세션 상태 확인(`df`, `free`, `systemctl status moayeyak nginx`, `journalctl -u moayeyak`) | 관리자, SSM | 하루 2회 → 4회 | 셸 명령 | 없음 | plan-wbs 5절 "관리자 SSM 접속" |
| W2 | **개발자 배포**: `git push` → `/srv/app` 작업 트리 갱신, `.venv/bin/pip install -r requirements.txt`, `sudo systemctl restart moayeyak` | 개발자 2명, `deploy` 셸(ssh) | 주 2~3회 → 1회 | `/srv/app/*`, **재시작 때 systemd가 `EnvironmentFile=/srv/app/.env`를 읽음** | **T1 열람 오탐 가능**: `.env`는 서비스 Environment 파일이라 `secret-files` 대상. 읽는 쪽 = PID 1(systemd, auid unset) → 억제 후보 "exe=systemd" | deploy `.bash_history` 서사(carryover.sh), 11/20 webapp README |
| W3 | 배포 확인(`git log --oneline -3`, `curl -sI http://127.0.0.1/`, `journalctl -u moayeyak -n 30`) | 개발자, `deploy` 셸 | 배포마다 → 1회 | 앱 로그 | 없음 | 같은 서사 |
| W4 | 개발자 DB 확인 `psql -h app-01 -U moayeyak -c 'select count(*) from reservations'` | 개발자, `deploy` 셸 | 주 1회 → 1회 | `~deploy/.psql_history`, app-01 PG(진짜 DB) | 없음(app-01 PG 감시 꺼짐, 디코이 아님) | `.psql_history`·`.bash_history` 서사 |
| W5 | apt 업데이트(unattended 자동 + 관리자 주 1회) | 자동 + 관리자 | 자동 2회 + 수동 1회 | 패키지 스크립트 | P0 `/etc/cron.d` 변경 시 오탐 가능(app-01 A3과 같음) | plan-wbs 5절 |
| W6 | 로그 로테이트(nginx·앱 로그) | `logrotate.timer` | 2회 | `/var/log/nginx/*` | 없음 | plan-wbs 5절 |
| W7 | **홈 디렉터리 백업** `tar czf … /home` | root cron | 하루 1회 → 2회 | `/home/deploy` 전체 내용 | **T2(미끼 키·config)·T3(히스토리) 열람 오탐 예상** | plan-wbs 5절 "예상 오탐원: 미끼 파일 내용을 여는 백업" |
| W8 | `updatedb` | `plocate-updatedb.timer`(있으면) | 2회 | 파일 이름 | 없음 예상(이름만 읽음 — 11/29 app-01 실측 0건) | plan-wbs 5절 "실측으로 확인" |
| W9 | **ClamAV 전체 검사** — 공통 cron 03:17 `clamscan -r -i /`(세 서버 같음) | root cron(auid unset) | 하루 1회 → 2회 | 파일 내용 전부 | **T1·T2·T3·T5 유닛 파일 열람 오탐 예상**(내용을 엶). 포렌식은 11/24 결정으로 이미 억제(실행 파일 + auid unset) — 경보 쪽은 11/30 판단 | 11/21 결정(세 서버 공통 매일 검사), `servers/base/clamav/clamav-scan.cron` |
| W10 | 개발자 `grep -rIl password /srv ~ /etc` | 개발자, `deploy` 셸 | 주 1회 → 1회 | 파일 내용 | **T1(`.env`) 오탐 예상**, deploy 홈의 T2 config(내용에 password 없음, 그래도 열림) | plan-wbs 5절 "개발자 grep -r password" |
| W11 | 웹 서비스 재시작·nginx reload(운영) | 관리자, `sudo systemctl restart moayeyak`·`reload nginx`(sudoers 허용 명령) | 주 1회 → 1회 | systemd가 `.env` 다시 읽음 | W2와 같은 T1 오탐 가능 | `/etc/sudoers.d/deploy` |
| W12 | 미끼 배포·교체(관리 채널 SSM 위 SSH + 엔진) | 관리자 | 배포 1회 + 교체 1회 | 미끼 파일 쓰기 | **배포 채널 자체 오탐 예상**(app-01 A12와 같음) | plan-wbs 5절 "Ansible·SSM 배포" |
| W13 | `report-sync`(T5) 대기 연결 — 디코이 5432에 핸드셰이크만 | 상시(서비스) | 상시 | 디코이 PG 관문 | **없음이어야 함**(페이로드 없는 연결은 관문이 조용히 — Attivo 설계). 경보가 나면 결함 | 11/22 3번 연결 테이블 미끼 |

## 빼는 것 (이유)
- 시나리오 공격 행동(T1552 미끼 사용 등)은 넣지 않음
- tmux 세션(T4) 다시 붙기(`tmux attach`): 서사상 "잊힌 세션"이라 아무도 붙지 않음 — 붙는 것은 공격자 행동
- 내부망 nmap은 app-01 A10에서 한 번(역할: 내부 업무 서버) — web-01에서 또 돌리면 같은 범주 중복


---

# 부록 · 기준선 app-01 (옛 baseline/app-01.md)
<!-- 옛 scenarios/baseline/app-01.md (12/6 문서 통합) -->

작성 11/20 · 사용: 11/29 저녁 압축 기준선 스크립트(plan-wbs 5절 "기준선 (시간 압축 방식)")
목적: 기준선에서 돌릴 "정상 작업"을 근거와 함께 미리 고정한다. 기준선이 끝난 뒤 정상 작업을 골라 넣으면, 오탐이 안 나는 작업만 남길 수 있기 때문이다.

## 원칙
- 출처는 plan-wbs 5절 정상 작업 목록이다. 이 중 **app-01에서 실제로 일어나는 것**만 남기고, app-01 역할(운영 PostgreSQL, S3 백업, design.md A부 2·4절)에서 생기는 작업을 더했다. 새 작업 범주는 만들지 않는다
- 횟수는 "실제 주기로 48시간 동안 일어나는 횟수"로 정한다(plan-wbs 5절: 벽시계 대신 작업별 실행 횟수). 주기가 하루 미만인 것은 48시간 상당 횟수만큼, 하루 1회 미만인 것은 최소 1회 돌린다
- **예상 오탐**은 지금 설계(design.md A부 5절 함정, `servers/detection/`)를 기준으로 미리 적는다. 실제 결과는 11/30에 이 표와 비교한다. 예상과 달랐던 것은 학습 로그로 남긴다

## 작업 목록

| # | 작업 | 누가·어떻게 | 실제 주기 → 기준선 횟수 | 건드리는 것 | 예상 오탐 | 근거 |
|---|---|---|---|---|---|---|
| A1 | 관리자 SSM 세션 접속 후 상태 확인(`df`, `free`, `systemctl status`, `journalctl -u postgresql`) | 관리자, SSM Session Manager(`ssm-user`) | 하루 2회 → 4회 | 셸 명령(auditd `user-cmd`) | 없음 | plan-wbs 5절 "관리자 SSM 접속", design.md A부 3절 관리 접속은 SSM |
| A2 | 관리자 SSH 접속(web-01에서 내부망으로) | 관리자, `ssh app-01` | 하루 1회 → 2회 | sshd 로그인 기록, `known_hosts` | 없음(app-01 sshd는 경보 대상 아님) | plan-wbs 5절 "SSH", design.md A부 3절 app-01 22 ← 10.0.0.0/16 |
| A3 | apt 업데이트 | unattended-upgrades(자동, 하루 1회) + 관리자 `apt update && apt upgrade -y`(주 1회) | 자동 2회 + 수동 1회 | `/var/lib/dpkg`, 패키지 스크립트 | P0 `/etc/cron.d` 변경 감시: 패키지가 `/etc/cron.d/*`를 바꾸면(예: sysstat, plocate 업데이트) **오탐 가능** | plan-wbs 5절 "apt 업데이트", design.md A부 2절 공통 베이스 unattended-upgrades |
| A4 | 로그 로테이트 | `logrotate.timer`(하루 1회) | 2회 | `/var/log/*`, PG 로그(postgresql-common 설정) | 없음. 단 `moa-notify`가 PG 로그 잘림(copytruncate)을 놓치는지 확인 | plan-wbs 5절 "로그 로테이트" |
| A5 | **S3 백업 cron**: `pg_dump` → gzip → `aws s3 cp` (IAM 역할 `backup-writer`) | cron, 미끼 파일과 **같은 계정**(design.md A부 4절 T6 계정, 계정은 11/27 확정) | 하루 1회 → 2회 | 운영 DB, `~/.aws/config`·**`~/.aws/credentials`**(awscli가 IMDS보다 먼저 읽음), S3 | **T6 호스트 1차(열람 감시) 오탐 예상** — 매 실행마다. 억제 후보: 실행 파일(`aws`) + cron 세션(auid unset) + 시각 | plan-wbs 5절 "S3 백업 cron(실제, IAM 역할)", design.md A부 4절 |
| A6 | 관리자가 백업 결과 확인(`aws s3 ls s3://moayeyak-db-backup-…/`) | 관리자, SSM 세션 | 하루 1회 → 2회 | `~/.aws/credentials`(같은 이유) | **T6 호스트 1차 오탐 예상**. A5와 달리 로그인 세션(auid 있음)이라 "사람이 열었다"와 구별이 어려움 → 자동 차단 판정(변경 D)의 핵심 사례 | design.md A부 4절 "현재" 서사, plan-wbs 5절 오탐 튜닝 |
| A7 | 홈 디렉터리 백업(`tar czf /var/backups/home-….tgz /home`) | root cron | 하루 1회 → 2회 | `/home/*` 전체 내용 읽기 | **T6 오탐 예상**(미끼 파일 내용을 읽음) | plan-wbs 5절 "홈 디렉터리 백업", "예상 오탐원: 미끼 파일 내용을 여는 백업" |
| A8 | `updatedb` | `plocate-updatedb.timer`(설치돼 있으면, 하루 1회) | 2회 | 파일 이름만 읽음 | **오탐 없을 것으로 예상**(이름만 읽음) → 실측 확인 대상 | plan-wbs 5절 "updatedb는 파일 이름만 읽어 안 걸릴 것으로 예상 — 실측으로 확인" |
| A9 | ClamAV 전체 검사 `clamscan -r --infected /home /etc /srv /opt` | 관리자 또는 cron, clamd 없음(11/20 결정) | 주 1회 → 1회 | 파일 내용 전부 | **T6 오탐 예상**. 메모리: t3.micro 1GB에서 시그니처 적재 시 OOM 여부(11/22 부하 테스트) | plan-wbs 5절 "ClamAV 전체 검사", "예상 오탐원" |
| A10 | 내부망 점검 `nmap -sV 10.0.2.0/24`(디코이 포함) | 관리자, app-01에서 실행 | 월 1회 → 1회 | 디코이 22·5432·rsync에 접속 | **디코이 DB 경보 오탐 예상**(경보 조건이 "모든 접속", 11/20 결정) + 디코이 sshd 접속 기록. 사용자명 없는 접속 → 억제 후보 | plan-wbs 5절 "내부망 nmap(디코이 포함)", "디코이 포트를 두드리는 nmap" |
| A11 | 개발자 `grep -r password` (설정 확인) | 개발자, SSH/SSM 세션, `~`·`/etc`·`/srv` | 주 1회 → 1회 | 파일 내용 | **T6 오탐 예상**(`grep`이 credentials 파일을 엶) | plan-wbs 5절 "개발자 `grep -r password`" |
| A12 | 미끼 배포·교체(SSM Run Command / Ansible) | 관리 채널(변경 C) | 배포 1회 + 교체 1회 | `~/.aws/credentials` 쓰기 | **T6 오탐 예상**(배포 채널 자체). 억제 후보: SSM 에이전트 하위 프로세스 | plan-wbs 5절 "Ansible·SSM 배포(미끼 배포 채널 자체가 오탐을 내는지 포함)" |
| A13 | DB 정기 관리 `vacuumdb --analyze`, 느린 쿼리 확인(`psql -c "select … from pg_stat_activity"`) | 관리자 또는 cron(`postgres`) | 주 1회 → 1회 | 운영 DB, PG 로그(`log_connections`로 접속 기록) | 없음(app-01 PG 로그는 경보 대상 아님) | design.md A부 2절 app-01 운영 PostgreSQL, 11/20 결정(PG 로그 설정 app-01 공통) |
| A14 | web-01 앱의 DB 접속(상시) | gunicorn → app-01:5432 | 상시 | PG 로그에 접속 기록 다수 | 없음(같은 이유). **로그 양이 CloudWatch 비용에 미치는 영향**만 기록 | design.md A부 3절 "웹 → 내부 DB 통신은 실제 회사처럼 허용", 11/20 결정 |

## 기준선에서 빼는 것 (이유)
- 시나리오 공격 행동(T1552 등)은 정상 작업이 아니라 넣지 않는다
- app-01에서 일어나지 않는 작업(웹 배포, nginx 재시작)은 web-01 목록에 둔다

## 11/29까지 정할 것
- A5·A6 계정 이름(11/27 T6 배포 때 확정). A10을 실행할 호스트를 app-01로 둔 것은 "내부 업무 서버"라는 역할에서 고른 것이므로, 11/29에 web-01 목록과 겹치지 않는지 확인
- A3 `/etc/cron.d` 오탐 가능성: P0 감시 규칙(11/28)을 만든 뒤 `dpkg -S /etc/cron.d/*`로 패키지가 소유한 파일 목록을 확인


---

# 부록 · 기준선 db-backup-01 (옛 baseline/db-backup-01.md)
<!-- 옛 scenarios/baseline/db-backup-01.md (12/6 문서 통합) -->

작성 11/29 · 사용: 압축 기준선 `run-db-backup-01.sh` · 원칙은 `app-01.md`와 같다
- 서사(design.md A부 4절): 2025-09-16 S3 전환 뒤 **아무도 쓰지 않는 옛 백업 서버**. 백업 cron은 주석, 사람 로그인 없음. 그래서 이 서버의 "정상 작업" = **사람이 없는 자동 작업뿐**이고, 사람의 로그인·DB 접속은 전부 경보 대상(디코이 설계 — 정상 업무에서 아무도 안 들어옴)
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
