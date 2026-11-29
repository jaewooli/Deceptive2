# web-01 정상 관리 작업 목록 (기준선 근거)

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
