# 설계

프로젝트 1(진짜 같은 기만 환경 구축)의 설계 참고 문서. **확정된 설계와 그 근거만** 적는다. 결정 경위는 `04-learning-log.md`, 옛 전문은 git 기록(12/5 압축 전)에 있다.
- A부 인프라 설계 · B부 요소별 결정과 근거 · C부 로컬↔AWS 대응. 절 번호는 코드 주석이 가리키므로 바꾸지 않는다("design.md A부 4절")
- 전체 구성과 의도한 동작은 `projects/01-environment.md 부록`, 실전에서 드러난 빈틈은 `projects/01-environment.md` 7절

---

# A부 · 인프라 설계

### 1. 계정
- AWS 단일 환경, 서울(ap-northeast-2). Paid 플랜, root MFA(root는 계정 관리용만), Budgets $10·$20 알림
- CloudTrail 추적은 평소 단일 리전, 공개 노출 실험 때만 다중 리전(Terraform `experiment=true`)
- 비용은 판단 근거로 쓰지 않는다(11/21). 작업이 끝나면 AWS를 내린다(12/1) — 지금 자원 0
- AWS 단일 환경을 고른 이유: 다른 클라우드 서버에 AWS 키만 있으면 서사가 안 맞음. "IAM 역할로 바꾼 뒤 남은 옛 장기 키"가 현실적인 서사이고, 목표 공고들이 AWS 탐지·대응을 요구

### 2. 자원
| 호스트 | 역할 | 타입 | 서브넷 |
|---|---|---|---|
| web-01 | 모아예약 웹(nginx → gunicorn → Flask, `deploy`). 의도적 취약점 1개(영수증 PDF 명령 주입) = 초기 침투 지점 | t3.small | public 10.0.1.0/24, EIP |
| app-01 | 운영 PostgreSQL 16, `pg_dump` → S3 cron(IAM 역할 `backup-writer`) | t3.small | internal 10.0.2.0/24 |
| db-backup-01 | **디코이** — S3 전환 뒤 정리 안 된 옛 백업 서버. 실제 OS, IP 1개 | t3.small | internal |
| sensor | 투영 센서. 관리 ENI 1(서비스 없음) + 디코이마다 투영 ENI 1. 투영 주소로 온 연결을 출발지 그대로 WireGuard로 팜에 | t3.small | internal |
| farm | 투영 팜. KVM VM 디코이 stg-01(옛 스테이징)·dev-01(옛 개발 서버), 트랩 컨테이너 2개 | m8i.large(중첩 가상화) | farm 10.0.3.0/24 |

**서버 구성의 근거.** 디코이를 가르는 단서는 세 갈래다. ① 가상화 흔적(dmidecode, `sys_vendor`) ② 구현 차이 — 흉내 낸 서비스가 진짜와 다르게 응답(Vetterl & Clayton, "Bitter Harvest", WOOT 2018) ③ 사용 흔적 부족(Miramirkhani et al., "Spotless Sandboxes", S&P 2017; T1497.002)
- ①은 모든 서버가 EC2라 진짜 서버도 같은 값 → 디코이 전용 단서가 아니다(투영 디코이는 EC2 모양으로 맞춤, C부 4절)
- ②를 피하려고 역할 서비스는 진짜 소프트웨어, 패치 수준도 이웃과 같게
- ③이 핵심 작업 — 서사 시간표에 맞춰 사용 흔적을 만든다
- 원칙: 모든 서버는 같은 베이스에서 출발하고 차이는 역할에서만. 서버끼리 서로 아는 흔적(known_hosts, rsync 기록, 접속 이력)이 맞물려야 한다
- 진정성 비교 기준은 같은 환경의 진짜 서버(app-01, 대조군 web-01)와 서사 시간표·배포판 기본값

| 구분 | 구성 |
|---|---|
| 공통 베이스 | Ubuntu 24.04 LTS, SSM·CloudWatch 에이전트, auditd(같은 규칙), ClamAV(매일 03:17 전체 검사), unattended-upgrades, logrotate, cron, Asia/Seoul, moa-notify |
| web-01 | 랜딩·매장 목록·예약·관리자 로그인·예약 확인서 PDF, `/srv/app` git 이력, 앱이 실제로 app-01 DB 사용, 푸터에 "가상의 회사" |
| app-01 | 운영 DB(더미 매장·예약), S3 백업 cron, awscli, `[backup-legacy]` 흔적 |
| db-backup-01 | OpenSSH, rsync 수신 설정, `backup` 계정, `/backup/dumps` 옛 덤프(전환 시점까지), 복원 검증용 PostgreSQL 16(5432) |

**디코이 5432(11/20)**: 진짜 PostgreSQL 16 + `log_connections`. 미끼 DB 계정(`report_ro`·`sync_svc`)은 만들지 않아 로그인은 실패하고 로그에 사용자명이 남는다. 경보는 모든 접속. 서버에는 미끼 이름 목록을 두지 않고, 사용자명 → T1/T5 대응은 관리 쪽에서 한다. 같은 로그 설정을 app-01에도(CIS 권고). tar-pit은 PG `auth_delay`

### 3. 네트워크
- VPC 10.0.0.0/16, 서브넷 public·internal·farm, 인터넷 게이트웨이 1개. internal·farm의 바깥 통신은 **NAT 게이트웨이**(12/3, 그 전엔 공인 IPv4 + 인바운드 차단). 공인 IP는 web-01(EIP)과 NAT뿐
- S3는 게이트웨이 엔드포인트, 관리 접속은 SSM Session Manager(관리 포트가 열려 있으면 그것도 단서·공격면)
- 경보는 web-01을 거치지 않는다(가장 먼저 장악되는 호스트)
- 투영은 L3 정책 라우팅(VPC엔 L2가 없음, B부 12절). NAT 없이 출발지를 보존해 디코이·경보가 진짜 출발지를 본다

| 대상 | 인바운드 | 왜 |
|---|---|---|
| web-01 | 80/443 ← `admin_ip`만. 전체 공개는 `experiment.sh`로만 | 의도적 RCE가 있는 호스트 |
| app-01 | 22·5432 ← 10.0.0.0/16 | 웹 → 내부 DB는 실제 회사처럼 |
| db-backup-01 | 전체 ← 10.0.0.0/16 | 정상 업무로 아무도 안 쓰는 서버 → **접속 자체가 신호** |
| sensor 관리 ENI / 투영 ENI | 없음(SSM) / 전체 ← 10.0.0.0/16 | 투영 주소는 db-backup-01과 같은 원칙 |
| farm | UDP 51820 ← sensor, 51821~ ← web-01·app-01(트랩 터널) | 회사 망에서 팜으로 직접 오는 길 없음 |
| 트랩 포트 | web-01 8080, app-01 6379 ← 10.0.0.0/16 | 운영 서버의 빈 포트 → 팜 트랩(레지스트리 기준) |

### 4. 회사 서사
**모아예약(가상의 회사)** — 소규모 매장 예약 SaaS. 백업을 서버에서 S3로 옮긴 뒤 옛 서버와 옛 키를 정리하지 않았다. 실존 서비스와 이름 겹침 없음(11/19 검색)
- 이름 규칙: 버킷 `moayeyak-db-backup-<난수6>`, 웹 계정 `deploy`, 디코이 계정 `backup`, 미끼 DB 계정 `report_ro`·`sync_svc`, 옛 IAM 사용자 `backup-legacy`(권한 없음), 현재 역할 `backup-writer`, 커밋 작성자 가상 2명(`@moayeyak.example`, RFC 2606 — 도메인으로 가상임을 알 수 있는 것은 한계)
- 과거: app-01이 매일 덤프를 db-backup-01로 rsync, S3 업로드는 `backup-legacy` 장기 키. 현재: 역할 `backup-writer`(특정 버킷 `PutObject`만, IMDSv2)로 S3에 직접. rsync 중단
- **시간표**: 개발 시작 2024-03 → 서버 구축 2024-06-12·운영 시작 2024-06 → S3 전환 2025-09 → **서버 일괄 재구축 2026-11**. 디코이 사용 흔적은 2025-09에서 멈춤. 처음엔 운영 시작이 2024-03이었으나 Ubuntu 24.04 출시(2024-04-25)보다 앞서 11/22 수정. 커밋·의존성 버전·디코이 흔적은 모두 이 날짜에 맞춤
- T6 계정: S3 백업 cron과 `[backup-legacy]` 미끼 파일은 같은 계정(postgres). awscli가 `~/.aws/credentials`를 IMDS보다 먼저 읽어 매일 백업이 오탐을 낼 것으로 예상 → 기준선에서 확인·억제
- 정리 안 된 것이 곧 미끼: db-backup-01(옛 덤프, 중단된 rsync 흔적, 복원 검증용 DB)과 app-01의 `[backup-legacy]` 프로필. "지금도 쓰는 백업 서버"로 두지 않은 이유는 정상 접속이 생기면 "접속 자체가 경보"가 깨지기 때문
- **재구축(11/22)**: 2026-11 세 서버를 새 AMI로 다시 띄우고 홈·데이터·서비스 설정·SSH 호스트 키를 `rsync -a`로 옮겼다. 옛 백업 서버도 확인 없이 목록대로 같이 옮겨졌다(마이그레이션 뒤 고아 서버). 그래서 시스템 흔적(로그·cloud-init·machine-id·패키지 이력)은 재구축일부터, 옮긴 파일은 옛 날짜(mtime 보존). IMDS 시작 시각과도 맞는다. 호스트 키는 known_hosts 경고를 피하려고 같이 옮김
- **한계**: 재구축 서사는 "오래 운영된 정상 서버"를 기간 안에 만들 수 없어서 넣었다. AWS가 주는 인스턴스 시작 시각은 못 바꾼다. 이 랩의 정상 서버는 "최근 재구축된 서버"까지만 재현한다
- 현실 근거: Datadog State of Cloud Security 2024(IAM 사용자 60%가 1년 넘은 활성 키), Microsoft 2024 Midnight Blizzard(잊힌 레거시 테스트 테넌트 → 운영), Kaspersky(마이그레이션 뒤 고아 서버)

**AWS 키 탐지**: 1차 호스트(파일 열람) / 2차 CloudTrail → EventBridge → 경보 수신기. EventBridge 규칙은 `ENABLED_WITH_ALL_CLOUDTRAIL_MANAGEMENT_EVENTS`여야 읽기 전용 호출(`sts:GetCallerIdentity` 포함)도 온다(AWS 문서 11/21 확인). 실측: 같은 리전 3.6~4.6초, 다른 리전은 추적 로그 경유 약 2분

### 5. 공격 경로와 함정 목록
1. web-01 영수증 PDF 명령 주입으로 `deploy` 셸(T1190, **탐지 대상 아님 — 전제**). 이 함수는 사용자가 직접 작성
2. 자격증명 탐색(T1552) → 미끼 발견
3. 디코이로 SSH·DB 이동(T1021.004, T1078) → 디코이 로그인·DB 접속 경보
4. app-01의 `[backup-legacy]` 키 사용(시나리오 2)

| ID | 위치 | 가리키는 곳 | 고유 ID | 탐지 |
|---|---|---|---|---|
| T1 | web-01 `/srv/app/.env` `REPORT_DB_URL`(꺼진 기능 플래그) | db-backup-01:5432 | DB 사용자 `report_ro` | DB 접속 로그 |
| T2 | web-01 `~deploy/.ssh/config` + 미끼 키 A | `backup@db-backup-01` | 키 지문 A | sshd 로그 |
| T3 | web-01 `~deploy/.bash_history` | T2로 유도 | (T2) | (T2) |
| T4 | web-01 deploy 잊힌 tmux 세션의 ssh-agent 키 B | db-backup-01 | 키 지문 B | sshd 로그 |
| T5 | web-01 `report-sync` 서비스 환경변수 | db-backup-01:5432 | DB 사용자 `sync_svc` | DB 접속 로그 |
| T6 | app-01 `~postgres/.aws/credentials [backup-legacy]` | AWS | 액세스 키 ID | 호스트 열람 + CloudTrail |
| T7 | (공개 실험) web-01 공개 `/.env` | AWS | 실험 전용 키(권한 0) | CloudTrail |

- 실제 배치는 `baits/` 엔진이 맥락 규칙으로 정하고 레지스트리(`out/baits/registry.json`, 커밋 안 함)에 남는다. 미끼 실제 값은 배포 때 주입
- 고유 ID는 키 지문·DB 사용자명(sshd는 비밀번호를 기록하지 않음)
- `~/.git-credentials` 미끼는 제외(git 서버가 없어 사용 시점 탐지 목적지가 없음)

### 6. 로그·경보 경로
- 서버의 `moa-notify` → **경보 수신기(Lambda 함수 URL)** → CloudWatch Logs → 관리 PC `alerts_pull`. CloudTrail → EventBridge도 같은 수신기로. 로컬 랩은 호스트 수신기
- auditd·sshd·PG 로그는 CloudWatch 에이전트로 CloudWatch Logs에(디코이 로그를 디코이 밖에서 확인)
- 투영 디코이는 경보를 직접 보내지 않는다. 팜이 디코이 밖에서 탐지(B부 16절)
- 한계: 공격자가 root를 얻으면 에이전트를 끌 수 있다 → 그 전에 경보가 나가는지가 검증 포인트

---

# B부 · 요소별 결정과 근거

모든 결정을 관통하는 기준
1. **진짜 서버와 구별되지 않을 것** — 디코이에만 있는 것(감시 흔적·설정·하드웨어 값)이 단서다. "같은 환경의 진짜 서버와 같은가"로 잰다
2. **벤더 메커니즘대로, 줄일 땐 묻는다** — 특허·데이터시트 원문과 대조한 뒤 결정. 비용은 근거가 아니다
3. **디코이 장치가 망가져도 운영은 멀쩡할 것(fail-safe)** — 운영 서버를 디코이로 쓰는 순간 디코이 장애가 운영 장애다(11/22 먹통 사고)

### 1. 클라우드·계정 — A부 1절

### 2. 네트워크
- 서브넷·NAT·SSM·S3 엔드포인트는 A부 3절
- MTU: VPC 안은 9001. 터널을 거치는 디코이도 이웃과 같은 MTU여야 한다(12절)
- 로컬 랩 구간: LAN 2개(int·pub) + 라우터 VM. 처음엔 LAN 하나라 web-01 ARP에 팜이 보였다. VPC 라우터는 서브넷 사이에서 TTL을 줄이지 않으므로 로컬 라우터도 TTL을 되돌린다

### 3. 방화벽(호스트 규칙)
- 보안 그룹은 A부 3절
- 디코이 장치는 **자기 테이블·체인·경로표만** 쓴다(nft `local_fwd`·`local_gate`·`edh_N`, iptables `LOCAL_FWD`, 경로표 110~·120·141~·191~). 운영 서버의 local 규칙(pref 0)은 옮기지 않는다. networkd 외래 규칙 보존 설정
- 기능을 끄면 규칙도 지운다. 시작할 때 정리하되 **우리 흔적이 있을 때만**(남의 경로표를 비우지 않게)
- WSL2 팜: Docker가 FORWARD를 DROP할 수 있어 팜 인터페이스끼리만 허용(DOCKER-USER)

### 4. 운영체제 공통 베이스
- 구성은 A부 2절. 모든 서버와 모든 디코이가 같다(변경 A — 디코이에만 있는 감시 흔적을 만들지 않는다)
- ClamAV: 백신을 깔고 검사를 안 하면 앞뒤가 안 맞아 정기 전체 검사. 1GiB 서버에서 OOM → t3.small로 올림
- 로컬 VM의 CloudWatch 에이전트는 onPremise + AWS 문서 예시 키(전송만 거부). 디코이 빌드가 진짜 서버에서 그대로 복사(`guest.mirror_files`)

### 5. auditd
- **모든 서버 공통**: 배포판 예제(10-base-config + 30-stig + 43-module-load) + 로그인 세션 execve(`auid!=unset`), 99-finalize 없음. 30-stig의 NetworkManager 줄은 `12-ignore-error`로 건너뜀(없으면 뒤 규칙이 안 올라감)
- 디코이 세팅은 로그인 세션이 아닌 cloud-init과 꺼진 디스크에서만(15절). 감사 규칙 전체가 진짜 서버와 md5까지 같다
- **미끼 열람·결과 기반 감시**: 미끼 파일마다 규칙을 두지 않고 **자격증명 위치 일반 규칙** — 로그인 셸 계정의 `~/.ssh`·`~/.aws`, 서비스 `EnvironmentFile`(`secret-files`) + `authorized_keys`·`/etc/ld.so.preload`·`/etc/cron.d`·사용자 crontab 변경(`persistence`, P0). 규칙은 그 서버 계정에서 생성(`audit/account-rules.sh`)
  - 근거: 미끼마다 규칙이 있으면 root가 `auditctl -l` 한 줄로 미끼 지도를 얻는다(Illusive가 엔드포인트에 감시를 두지 않는 이유). 일반 규칙이면 진짜 자격증명 탐색도 잡힌다
  - 대가: 진짜 파일 열람도 경보 → 억제 규칙(관리 쪽)
- **상주 프로세스·데몬 감시는 설계에 없다**(P0·P1 모두). 실전에서 드러난 빈틈 — `projects/01-environment.md` 7절

### 6. sshd·접속 흔적
- 비밀번호 인증 끔(EC2 이미지 기본값과 같게), 호스트 키 시각은 첫 구축 시각(재구축 때 옮긴 서사), `LogLevel VERBOSE`(실패한 키 지문까지, 공통 베이스)
- 랩 VM 재부팅은 `lab.sh reboot`로만(VM 안 재부팅에 cloud-init이 호스트 키를 다시 만든 사고)

### 7. 회사 서사 — A부 4절
- 서버에 올라가는 코드·이름에 프로젝트 용어 금지(경보 데몬도 회사 도구처럼 `moa-notify`)
- 투영 디코이 서사: stg-01 = 옛 스테이징(마지막 배포 2025-05-12), dev-01 = 옛 개발 서버(2024-09-02 구축 ~ 2025-05-12, 개발 DB = 그날 운영 사본, 다른 서버 흔적은 git remote·known_hosts만 — 새 자격증명은 만들지 않음)

### 8. 디코이 db-backup-01(자체 설계, 항상 켬)
- 5432는 진짜 PostgreSQL(A부 2절)
- 옮겨 온 데이터: `backup` 계정·히스토리·덤프 45개(최근 30 + 매월 첫 날, PG 버전·`\restrict`를 배포 이력대로)·rrsync 키·복원 DB·주석 처리된 cron
- IP 1개(처음엔 보조 IP 3개였으나 로그인 한 번에 한 대로 드러나 투영으로 바꿈)
- "진짜 OS 고상호작용 디코이"는 특정 벤더 기술이 아니라 스위치 없이 항상 켠다

### 9. 미끼(Illusive 맥락 기반 배포, US10382483)
- 함정 T1~T7은 A부 5절
- 맥락 기반 엔진(`baits/`): 수집(값은 안 읽음) → 규칙(유형 8개) → 적용(표시 없음·시각 보존) → 검증(드리프트 = 경보 + 복구) → 교체(옛 ID는 retired로 계속 감시) → 회수. 배포는 Ansible/SSM(변경 C)
- 미끼는 **진짜로 쓰인 서버**에서만 성립 → web-01 deploy 흔적·git 이력·app-01 PG 실제 연결을 먼저 만들었다
- T1~T6 밖의 새 미끼는 만들지 않는다(app-01의 옛 rsync 개인키는 S3 전환 때 지운 것으로 함)

### 10. 트랩 서버 중계(Illusive, US10404747)
- 운영 서버(EDH)의 안 쓰는 포트 → 터널 → 팜 트랩(그 서버의 주소·hostname을 가진 진짜 Redis/nginx). DB 서버 → Redis 6379, 웹 서버 → 8080
- **주소 변환 없는 이중 DNAT** — masquerade하면 Redis `CLIENT LIST`가 중계 주소를 말한다. 운영 서버에 정책 규칙(ip rule)을 쓰지 않는다
- 진짜 프로그램이 포트를 쓰면 양보(1초 주기 — 벤더 에이전트보다 1초 틈), `cache_hint` 미끼는 살아 있는 트랩만 가리킴
- L3 단서: 넘긴 포트의 TTL을 홉마다 +1로 보정
- 한계: 터널 안 주소(`169.254.200.1`)가 권한 없는 계정의 경로·인터페이스 목록에 보인다(실전에서 드러남)

### 11. 연결 테이블 미끼(Attivo, US10375110)
- T5 report-sync가 디코이 5432에 **핸드셰이크만 한 연결**을 무작위 간격으로 유지 → 공격자의 `ss`·`ip neigh`에 디코이가 보인다
- 미끼 연결과 공격자가 같은 web-01에서 와 출발지로 못 가름 → 디코이 앞 투명 관문(TPROXY): 페이로드 없는 연결은 조용히, 첫 바이트가 오면 경보 + PG로
- 한계: 클라이언트가 먼저 말하는 프로토콜(PG·HTTP·Redis)에만 된다
- report-sync의 두 기술(T5 미끼 계정 / 연결 테이블)은 스위치를 따로 둔다

### 12. 투영(Acalvio — 센서 + 중앙 팜 + 터널)
- **L3**: VPC엔 L2 브로드캐스트 도메인이 없다(ARP는 하이퍼바이저가 답함). 브로드캐스트 발견은 VPC가 원래 전달하지 않아 단서가 아니다. 원본이 L2인 이유는 VLAN을 팜까지 브리지하면 디코이가 진짜 L2 이웃이 되기 때문
- 센서는 투영 주소를 자기 주소로 두지 않는다(fail-safe). **디코이 하나 = ENI 하나**(같은 MAC으로 묶이면 단서), 디코이 NIC MAC = 투영 ENI MAC
- 터널 흔적 제거: TTL 홉 보정 + 터널 MTU = 구간 MTU(바깥은 IP 단편화) + MSS 조정 제거. 장애를 고치려 넣은 MSS 조정 자체가 단서였다
- 응답 경로는 터널 수명 주기에 묶는다(wg-quick PostUp). 터널이 없으면 응답을 버린다(fail-closed)
- 팜은 게이트웨이 .1을 자기 주소로 두지 않는다(진짜 라우터의 ARP를 가로챔) → 링크 로컬 + proxy ARP, `arp_ignore=1`
- 탐지는 디코이 밖(팜) — Acalvio 특허 US9756075·US9836512("격리되고 면밀히 감시", "모든 접근은 의심")

### 13. 팜 디코이의 형태
- **KVM VM**(11/23 사용자). 컨테이너는 `systemd-detect-virt`가 정체를 말하고 auditd를 못 돌린다. 디코이마다 EC2는 투영 주소를 OS에 따로 얹어야 해 새 단서
- 팜: AWS m8i.large 중첩 가상화. 로컬은 3중 중첩에서 게스트 메모리가 깨져 **WSL2 자신**이 팜
- 트랩은 컨테이너로 남았다(한계)

### 14. 블렌딩(Acalvio "주변과 섞이게" — AI 대신 규칙, `baits/blend.py`)
- 구간: 같은 계층 서버가 사는 서브넷(stg-01은 웹 옆 public, dev-01은 DB 옆 internal). 이름은 이웃 규칙(`역할-NN`), 주소는 그 구간 다음 빈 번호
- **패치 수준 = 이웃이 밟은 이력 재현**: 같은 이미지 → cloud-init 저장소 → 역할 패키지 → 공통 베이스 → unattended-upgrade → (이웃이 했으면) full-upgrade. 최신으로 올리면 디코이만 커널이 새것, 시각 하나로 찍으면 설치된 커널 목록이 달라진다
- 메모리는 같은 구간 진짜 서버와 같게
- 빌드 뒤 업데이트: **시점 고정 apt 미러** — 디코이는 이웃과 같은 unattended-upgrades를 돌리고, 팜 미러가 이웃 시점의 스냅숏만 준다(`engine.py reblend`). 바깥 길은 Ubuntu 저장소 경로뿐. 한계: 이웃의 손 full-upgrade는 따라가지 않음

### 15. 디코이를 만드는 공정
- 만드는 과정이 디코이에 흔적으로 남으면 안 된다(벤더가 골든 이미지에서 찍어내는 이유)
- ① 공식 이미지 + cloud-init 첫 부팅(로그인 세션이 아니라 감사·sudo 기록 없음) ② 꺼진 디스크에 비부팅 nspawn으로 서사(파일 시각·DB 복원) ③ 봉인(user-data 기본형, cloud-init 캐시 삭제, instance-id 유지)
- seed는 디스크 안(`/var/lib/cloud/seed/nocloud`) — ISO면 CD-ROM 흔적
- AWS에선 디스크를 이웃 AMI 루트 스냅숏에서 출발(C부 4절)
- 디코이 안 moa-notify는 회사 표준 구성 그대로. 탐지 판단은 팜이 한다

### 16. 경보(moa-notify — 자체 제작, 항상 켬)
- Python 표준 라이브러리만, **모든 서버 + 모든 디코이 공통**. 로그를 따라 읽어 경보 수신기로(A부 6절). 실패해도 감시는 멈추지 않는다
- 감시 항목: sshd(접속 하나 = 경보 하나, 시도한 키 지문 포함), PostgreSQL 접속, 감사(`secret-files`·`persistence` — 프로세스·부모·auid·명령줄), 트랩 중계, 페이로드 관문, 디코이 세션 명령(`sessions`)
- 지문·사용자명 → 미끼 대응은 서버 밖(`engine.py whois`). 서버에 미끼 목록을 두지 않는다
- 투영 디코이는 **팜이 탐지**: relay에서 디코이로 가는 새 연결을 nft로 기록 → `relay-notify`. 디코이 안 데몬은 바깥 길이 없어 보내지 못한다(바깥 길을 열면 공격자도 씀)
- 억제는 관리 쪽 `forensics/suppress.yml`에만(서버에 두면 우회법이 보임)

### 17. 벤더 기술 스위치(11/23 사용자 원칙)
- 끄면 그 기술의 방식이 환경에서 전부 사라져야 한다(파일·커널 규칙·프로세스·이름 풀이까지). 자체 설계는 항상 켬
- 스위치 7개: `breadcrumbs`·`trap`(+cache_hint)·`conntable`·`projection`·`engagement`·`forensics`·`deflect`(trap 위에서만). 끄면 고유 ID를 유지한 채 paused
- 검사: `infra/checks/features.spec`(켜면 있어야, 끄면 없어야)

### 18. 검증(무엇을 "같다"로 볼 것인가)
- 진정성 검증 세트 44개 항목: 자동 층(봇 — 직전 Cowrie 관측 근거)과 사람 층(이야기). `validation/`
- 검사 3겹: 정적(`static.sh` — 코드에 환경 주소 금지, local 규칙 이동 금지) / 경로 단언(각 홉 커널 경로표) / 공격자 시점·디코이 안쪽
- 기대값을 박지 않는다 — "같은 환경의 진짜 서버"를 그 자리에서 잰다(same·samehost)
- 측정 도구도 서버를 오염시킨다: 용어 목록을 명령 인자로 넘기면 auditd에 남는다 → 셸 내장으로

### 19. 로컬 랩 ↔ AWS — C부

### 20. 일하는 방식
- 결정은 만들기 전에 근거를 붙여 묻는다. 벤더 원문 먼저, 공격자 시점 검사 먼저, 막힌 점은 그날 학습 로그
- 원래 마감(12/4) 안에서는 계획 동결, 넘치면 범위를 줄인다. 그 뒤의 범위는 사용자가 정한다
- 확인 안 한 가정으로 10분짜리 빌드를 돌리지 않는다 — man 페이지·소스로 먼저, 생성 스크립트는 `sh -n`, 재부팅·재빌드는 모아서

### 21. 남은 한계
- 오래 운영된 서버의 흔적(재구축 서사로 대신), IMDS 시작 시각
- 투영 디코이: EC2에서 못 맞춘 장치 문자열(NVMe 모델·PCI 제조사 ID·IDE·virtio_net), 첫 접속 2.2초(tar-pit), 빌드 뒤 인터넷 없음
- 트랩 양보의 1초 틈, 서버가 먼저 말하는 프로토콜(SSH)엔 페이로드 관문 불가
- app-01 SSH 호스트 키가 11/23 사고로 재생성됨(시각만 복구)
- 실전(프로젝트 2)에서 드러난 빈틈은 `projects/01-environment.md` 7절

### 22. 기술 고르기
| 기술(벤더) | 선택 | 이유 |
|---|---|---|
| 맥락 기반 미끼 배포(Illusive US10382483) | ✅ | "미끼를 어디에 놓아야 그 서버답나"가 첫 문제. 에이전트 없이 관리 채널만 있으면 됨 |
| 트랩 서버 중계(Illusive US10404747) | ✅ | 운영 서버의 빈 포트 정찰을 서버마다 디코이 없이 트랩 하나로 |
| 연결 테이블 미끼(Attivo US10375110) | ✅ | 침투자가 먼저 보는 `ss`·ARP에 디코이가 보임. 페이로드 기준이라 오탐이 구조적으로 적음 |
| 실제 OS 디코이 | ✅ db-backup-01 | 직전 Cowrie의 한계(에뮬레이션은 셸 동작으로 들킴)를 넘는 것이 출발점 |
| 중앙 팜 + 센서 투영(Acalvio) | ✅ L3로 | 구간마다 서버를 두지 않는 구조. VPC에 L2가 없는 차이 자체가 배울 거리 |
| 블렌딩(Acalvio·Hologram) | ✅ 규칙으로 | AI는 근거를 설명할 수 없음. 규칙이면 왜 그 값인지 설명 가능 |
| 클라우드 허니토큰(Canary·Acalvio) | ✅ | 장기 키 방치는 흔한 침해 패턴. CloudTrail 지연을 직접 잼 |
| 출발지 포렌식 + tar-pit(Illusive US10382484) | ✅ | 대응자에게 가장 급한 정보 = "어느 진짜 서버가 털렸나" |
| 디코이 행동 기록(Attivo·IllusionBLACK) | ✅ | 공통 감사 규칙으로 디코이 전용 흔적 없이 |
| 자동 격리(Zscaler) | ✅ 미끼 값 사용에만 | 오탐 0 유형에만 의미 — 기준선 뒤에 정함 |
| 연결 전환 Deflect(Attivo) | ✅ 닫힌 TCP 포트 + 격리 모드 | 실패한 아웃바운드 근사는 안 함(사용자 결정) |
| 노출 제거 ASM·ADAssessor | ✅ 탐색·분류만 | 디셉션 전에 실제 노출을 없애는 원칙. 자동 삭제는 안 함 |
| AD 응답 조작(ADSecure) | ❌ | Windows AD가 없음 |
| 에뮬레이션 대량 디코이(MirageMaker) | ❌ | 에뮬레이션이 들키는 것을 이미 봄. 넓이는 투영으로 |
| AI 자동 배치(Acalvio) | ❌ | 근거를 설명할 수 없는 배치 |
| EDR·ZTNA 에이전트로 미끼 배포 | ❌ | 그런 에이전트가 없음. 대신 SSM/Ansible |
| 디코이 안 은닉 감시(Illusive 루트킷) | ❌ | 숨긴 감시는 찾히면 디코이 확정 → 모든 서버에 같은 감시(변경 A) |
| 브라우저 미끼, 디코이 밖 트래픽 녹화 | ❌ | 서버에 브라우저가 없음 / 서버 안 녹화는 디코이 전용 흔적 |
| HASSH, `~/.git-credentials`, LLM 허니팟·T-Pot | ❌ | OpenSSH가 HASSH를 남기지 않음 / 서사에 없음 / 탐지 기술이 아니라 관찰 플랫폼 |

### 23. 미끼 자리의 근거 — "왜 거기 있고, 왜 말이 되나"
| 미끼 | 말이 되는 이유(서사) | 점검에서 고친 것 |
|---|---|---|
| T1 `.env` `REPORT_DB_URL` + `REPORT_ENABLED=false` | git log 2024-07-08 "월간 리포트: 백업 서버 DB 사본에서 집계" → 2025-09-15 "리포트 끔". 플래그만 끄고 주소는 남김 | — |
| T2 `~/.ssh/config`·`id_ed25519_backup` | 리포트를 만들던 때(2024-07-02) 사본을 보러 만든 키. 히스토리와 이어짐 | 키·config·known_hosts가 같은 초 → 키 생성 → 등록(+40초) → config(+95초) → 첫 접속(+128초) |
| T3 `.bash_history` 60% 지점 | 위 확인 작업의 기록. 끝에 두면 "최근에 썼다"가 됨 | 스위치를 켜고 끌 때 끝으로 들어간 것을 60%로 |
| T4 잊힌 tmux 세션의 ssh-agent | 2025-02-17 백업 확인용 키를 에이전트에 올린 뒤 파일만 지움 | `ssh-add /tmp/.k<난수>` 같은 사람답지 않은 줄, 세션이 죽을 때마다 11번 쌓인 줄 제거 |
| T5 `report-sync` 환경변수 + 상시 연결 | 리포트 집계 갱신 작업. 기능이 꺼져도 서비스는 남음, 유휴 끊김 때문에 연결을 잡아 둠(2024-07-09) | 사람이 안 쓸 주석, 스크립트 시각 |
| T6 `~postgres/.aws/credentials [backup-legacy]` | 2025-09-15 S3로 옮기며 키로 올림 → 다음 날 역할로 바꾸며 키를 안 지우고 프로필 이름만 바꿈 | 파일 시각 2024-06-12 → 2025-09-16 10:36 |
| 트랩 app-01:6379, web-01:8080 | `.env` 주석 "세션 저장소를 Redis로 옮기려다 보류(2024-10)" | 한계: 그 서버 안 `ss -ltn`에는 리스너가 없음 |
| 디코이 `authorized_keys` | app-01 rsync 키(`from=`·rrsync) + deploy 키 2개 | 파일 시각을 키 등록 시각으로, 옛 주소를 지금 app-01 주소로 |
- 배포 흔적: 미끼 적용기의 임시 파일은 `/run`에, 상위 디렉터리 시각 보존. 스위치를 끄고 켜도 시각·히스토리 차이 0
- IAM 사용자 이름은 `backup-legacy` 그대로(Terraform `iam-backup`)

---

# C부 · 로컬↔AWS 대응

### 1. 원칙
1. 같은 코드, 같은 순서. 코드 안에 로컬 분기를 두지 않는다
2. **차이는 환경 프로필(`infra/env/<환경>.yml`)에만** — 주소·MTU·터널 엔드포인트·하드웨어 모양·apt 프록시·자동 시작 여부. 렌더 누락은 프로필 해시로 막는다
3. 로컬로 검증 못 하는 것은 목록으로(4절). "로컬에서 됐다"를 AWS 근거로 쓰지 않는다
4. 검사 기대값은 같은 환경의 진짜 서버에서 그때 잰다. 주소는 인벤토리·레지스트리에서 — 손으로 박은 값 금지
5. 로컬 팜(WSL2)은 사용자 작업 환경 — 부팅 자동 시작 없음, 팜이 만든 것만 지움(`docs/guide.md(운영)` B부)

### 2. 대응표
| 구성 | AWS | 로컬 |
|---|---|---|
| 팜 | m8i.large 중첩 가상화(KVM + 터널·라우팅) | WSL2 자신 |
| 디코이 VM | 이웃 AMI 루트 스냅숏 + EC2 모양 | 랩 VM과 같은 이미지 |
| 센서 | 디코이마다 ENI(주 IP = 투영 주소) | VM, 구간마다 NIC(proxy ARP) |
| 서브넷·라우터 | VPC(TTL 안 줄임) | LAN 2개 + router VM(TTL 보정) |
| MTU | 9001 | 1500 |
| IMDS·DHCP | 진짜 서버: AWS / 디코이: 팜이 흉내(`servers/hosts/farm/guest/meta.py`) | 없음 |
- 로컬 전용 장치: router VM, `lab.sh`, apt 캐시, VM의 `01-lab-proxy`, 센서 NIC 링크 로컬

### 3. 조사 근거(11/23)
- EC2 중첩 가상화: 2026년 초부터 C8i·M8i·R8i 공식 지원([InfoQ](https://www.infoq.com/news/2026/03/aws-ec2-nested-virtualization/)) — 서울 m8i.large로 실제 운영(12/1)
- detect-virt `amazon`: DMI 제조사 "Amazon EC2"로 판정([systemd 패치](https://git.almalinux.org/rpms/systemd/src/branch/c8s/0848-virt-detect-Amazon-EC2-Nitro-instance.patch))
- IMDS 흉내: [amazon-ec2-metadata-mock](https://www.github.com/aws/amazon-ec2-metadata-mock/releases?page=3), cloud-init Ec2 데이터소스는 플랫폼이 AWS로 판정돼야 IMDSv2를 씀([DataSourceEc2.py](https://sources.debian.org/src/cloud-init/25.3-2/cloudinit/sources/DataSourceEc2.py))
- MTU 9001 위 WireGuard: 바깥 UDP 단편화는 성능이 떨어지지만 디코이 트래픽은 적어 감수(터널 MTU를 낮추면 MSS 단서가 다시 생김)([AWS MTU](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-mtu.html))

### 4. 로컬로 검증 못 하는 것 → AWS 첫날(12/1) 결과
| 항목 | 결과 |
|---|---|
| 팜 중첩 가상화에서 디코이 VM 빌드·운영 | ○ 1대 약 5분. 지역 미러 403·첫 부팅 /run/sshd·IMDS 경로 고침 |
| EC2 하드웨어 모양 | ○ detect-virt `amazon`, DMI, CPU 이름, NVMe(nvme0n1), ens5, MemTotal이 이웃과 같음. **못 맞춤**: NVMe 모델·PCI 제조사 ID·IDE 장치·NIC 드라이버 virtio_net |
| IMDSv2·Ec2 데이터소스 | ○ `cloud-id aws`, VPC DHCP 흉내. 빠진 것: 공인 IPv4·IAM 자격증명·신원 문서 → 디코이의 SSM·CloudWatch 에이전트가 등록 실패를 반복 |
| ENI 투영 주소 → 센서 → 팜 | ○ 탐지 10경로. 팜의 networkd 외래 규칙 보존이 빠져 있던 것 고침 |
| 시간 | nspawn 기본값이 디코이 시간대를 팜(UTC)으로 바꿈 → 고침. 시간 동기화는 169.254.169.123 |
| 역할별 진정성 | 사람 층 단서 db-backup-01·stg-01·dev-01 각 10, 대조군 web-01 8(`validation/README.md`) |

---

# 벤더 기능 — D부(옛 vendor.md A부: 벤더 조사)·E부(옛 vendor.md B부: 기능별 구현 현황)
<!-- 옛 docs/vendor.md (12/6 문서 통합) -->

프로젝트 1의 벤더 참고 문서. A부 시중 디셉션 솔루션 조사(11/19, 특허·제3자 리뷰·공식 문서) · B부 기능별 구현 현황(최종).
실전(12/3~4)에서 각 기능이 어떻게 됐는지는 `projects/01-environment.md` 4절 "실전"과 `projects/02-operation-validation.md` 7.3절이 기준이다. 절 번호는 코드 주석이 가리키므로 바꾸지 않는다.

---

# D부 · 벤더 기능 조사(옛 vendor.md A부)

근거 표시: [공식] [특허] [리뷰] [사례] [해설]. 특허는 출원 시점 설계라 현재 제품과 다를 수 있다.

### 1. 조사 대상
| 제품 | 계보 | 구조 요약 |
|---|---|---|
| Proofpoint Shadow | Illusive Networks | 관리 서버가 엔드포인트에 미끼를 원격 배포(상주 에이전트 없음), 미끼의 목적지는 트랩 서버·AD |
| SentinelOne Identity + Hologram | Attivo(BOTsink·ThreatStrike·ADSecure) | 실제 OS·골든 이미지 디코이 + 엔드포인트 미끼 + AD 응답 조작·연결 전환 |
| Zscaler Deception | Smokescreen IllusionBLACK | 에뮬레이션 대량 디코이 + 일부 완전 상호작용(RDP) + ZTNA 에이전트로 미끼 배포·자동 격리 |
| Acalvio ShadowPlex | — | 중앙 팜 + 구간별 센서 터널로 디코이 투영, AI 블렌딩 |
| Thinkst Canary | — | 저상호작용 트립와이어·토큰(비교 기준점) |

### 2. 디셉션의 핵심 문제 6개와 벤더별 해법

#### 문제 1. 미끼를 어떤 경로로 깔 것인가(배포 채널)
- Illusive: 관리 서버가 엔드포인트 맥락(로그인 사용자, 실행 프로세스)을 읽고 기계별 미끼를 원격 설치 [특허 US10382483][리뷰]. Zscaler·SentinelOne: 이미 깔린 ZTNA·EDR 에이전트에 얹음. Acalvio: AI 추천 + 콘솔 배포
- 분석: 기업 환경에서 디셉션의 진짜 비용은 미끼를 만드는 것이 아니라 **수천 대에 깔고 유지하는 경로**다. 원청이라면 "이미 가진 배포 채널에 얹을 수 있는가"로 도입을 판단한다
- 내 구현: 손 배포 금지, Ansible/SSM으로 배포·교체·회수(변경 C) — `baits/`

#### 문제 2. 진짜처럼 보이면서 개수를 늘리는 법(진정성 × 규모 × 비용)
- Attivo: 실제 OS + 고객 골든 이미지, 네트워크에 투영(디코이당 자원 비용). Zscaler: 수백 종 에뮬레이션(MirageMaker) + 일부 실제 OS. Acalvio: 중앙 팜 + 센서 터널 투영 + AI 블렌딩. Illusive: 디코이보다 엔드포인트 미끼가 주력
- 분석: 셋을 다 가진 벤더는 없다. 모두 **넓이(많은 디코이)와 깊이(실제 OS)를 나누고** 하나를 다른 장치로 보완한다. 투영의 실체(Acalvio 특허)는 OS 하나에 IP 여러 개가 아니라, **서로 다른 디코이를 중앙에 두고 네트워크 존재만 구간으로 옮기는 것**
- 내 구현: 깊이 = 실제 OS 디코이 db-backup-01, 넓이 = 센서 + 중앙 팜(KVM VM)의 투영. 처음의 "한 서버에 IP 여러 개"는 로그인 한 번에 한 대로 드러나 11/22에 버림 — 벤더가 중앙 팜을 택한 이유

#### 문제 3. 감시를 들키지 않고, 끌 수도 없게
- Illusive: 엔드포인트엔 감시를 두지 않고 **미끼의 목적지(트랩 서버, AD 로그인 실패)에서 탐지**, 고상호작용 디코이 안 감시는 루트킷으로 은닉 [리뷰]. Acalvio: 감시도 팜 쪽 [공식]. SentinelOne·Zscaler: 원래 깔린 EDR·ZTNA 에이전트
- **분석(가장 중요한 발견)**: EDR 에이전트는 회사의 모든 정상 단말에도 있다. 감시 장치가 단서가 되는 조건은 "있다"가 아니라 **"디코이에만 있다(또는 다르다)"**. 해법은 (a) 감시를 디코이 밖(목적지·팜)으로 빼거나 (b) 감시의 겉모습을 운영 환경과 같게 맞추는 것
- 내 구현: 모든 서버에 같은 에이전트·같은 감사 규칙(변경 A), 탐지는 목적지(디코이 sshd·PG)와 팜. 디코이 5432도 진짜 PostgreSQL이라 디코이 전용 프로세스가 없다

#### 문제 4. 미끼가 실제 환경에 있을 때 오탐
- Illusive: 기계별 맥락 미끼, 환경이 바뀌면 갱신. Zscaler: 정상 사용자가 모르는 곳에만 두고 **경보 = 확정 위협 → 자동 격리**. Acalvio: AI 자동 분류
- 분석: 자동 격리는 **오탐률이 사실상 0일 때만** 성립한다. 오탐 튜닝은 품질 개선이 아니라 어떤 미끼에 자동 대응을 걸 수 있는지 정하는 관문
- 내 구현: 기준선 오탐 0인 유형(미끼 **값의 사용**)에만 자동 차단, 열람·단순 접촉은 경보만(변경 D, `scenarios/baseline/fp-analysis.md` 7절)

#### 문제 5. 경보 뒤에 무엇을 얻나
- Illusive: 트랩이 응답을 늦추는(tar-pit) 동안 **공격자가 출발한 엔드포인트에 포렌식 도구 투입** [특허 US10382484]. Attivo: 디코이 안 행동 전체 기록. Zscaler: 침해 사용자의 접근 즉시 차단
- 분석: 대응자에게 가장 급한 정보는 "디코이에서 뭘 했나"보다 **"어느 진짜 서버가 뚫렸나"**. Attivo식은 위협 정보, Illusive식은 사고 대응에 강하다
- 내 구현: 출발지 포렌식(`forensics/correlate.py`·`collect.py`) + tar-pit, 디코이 행동 기록, 침투 체인(변경 E)

#### 문제 6. 디셉션과 실제 노출 제거(위생)
- Illusive Attack Surface Manager, Attivo ADAssessor — 실제 불필요 자격증명·연결을 찾아 없앰
- 분석: 실제 남은 자격증명이 많을수록 미끼가 선택될 확률이 떨어진다. 그래서 위생과 디셉션을 묶어 판다. 내 AWS 미끼 서사("역할 전환 뒤 남은 장기 키") 자체가 위생 실패 사례
- 내 구현: 시나리오 전 실제 노출 점검 `forensics/exposure.py`(변경 F)

### 3. 근거: 벤더별 동작 사실
- **Illusive**: Deception Management Server + 트랩 서버. "에이전트를 쓰지 않는다"는 정확히는 엔드포인트에 상주 에이전트가 없다는 뜻. 맥락 기반 미끼 [US10382483], 실제 호스트의 안 쓰는 포트를 트랩으로 중계하고 bind 시 양보 [US10404747, "endemic decoy host"], 트랩 tar-pit + 출발 엔드포인트 포렌식 [US10382484], 일부 미끼는 AD 로그인 실패로 경보, 고상호작용 VM + 난독화 루트킷 감시, 노출 제거 모듈 [리뷰]
- **Attivo/SentinelOne**: BOTsink 실제 OS·골든 이미지 디코이를 투영 [공식], ThreatStrike 가짜 자격증명·SSH·클라우드 키 [공식], 연결 테이블 미끼 [US10375110 "Luring attackers towards deception servers" — 처음엔 Illusive로 잘못 귀속, 11/22 정정]: 페이로드 없는 핸드셰이크로 netstat·ARP에 디코이를 보이고 **페이로드가 오면 공격자**. ADSecure(AD 조회 조작), Deflect(닫힌 포트·악성 연결을 디코이로) [공식]
- **Zscaler**: IllusionBLACK(BSD 기반 디코이 하이퍼바이저, MirageMaker) [리뷰], ZTNA 에이전트가 미끼 배포, RDP 디코이, 경보 = 확정 위협 → 자동 격리 [공식]
- **Acalvio**: "Tunneling for Network Deceptions" — 투영 지점은 터널 한쪽, 반대쪽은 디셉션 센터, 디셉션에 그 구간 주소를 할당 [특허·공식]. AI 블렌딩, 에이전트리스 [리뷰·공식]
- **Canary**: AWS 키 토큰은 Thinkst 계정 CloudTrail 경유, 2~30분 지연 [공식] — 내 5분 기준의 근거로만. 공개 토큰은 TruffleHog가 계정 ID로 판별 [사례] → 키를 내 계정으로 직접 만듦

### 4. 조사가 바꾼 설계(변경 A~F)
| # | 변경 | 근거 | 결과 |
|---|---|---|---|
| A | 성공 기준 "감시 장치 노출 0" → **"디코이의 감시 흔적이 운영 서버와 같음, 디코이 전용 흔적만 단서"** | 문제 3 | 모든 서버 같은 베이스 |
| B | 넓이와 깊이를 분리 | 문제 2 | 처음엔 단일 호스트 다중 주소 → 11/22 센서 + 중앙 팜 투영으로 |
| C | 미끼 배포를 SSM/Ansible로, 회수·교체도 같은 채널 | 문제 1 | `baits/` 엔진 |
| D | 미끼 유형별 자동 차단 판정, 차단은 오탐 0 유형에만 | 문제 4 | 미끼 값 사용에만 |
| E | 경보 때 출발 서버에서 포렌식 스냅숏 | 문제 5 | 출발지 포렌식 + tar-pit |
| F | 시나리오 전 실제 남은 자격증명 점검 | 문제 6 | `exposure.py` |

### 5. 기능 단위 대응 — E부

### 6. ATT&CK 커버리지
#### 6-1. P0 — 성공 기준 판정 대상(탐지율 100%)
| 시나리오 | 단계 | ATT&CK | 탐지 |
|---|---|---|---|
| 1 웹 침투 → 횡적 이동 | 초기 침투 | T1190 | 대상 아님(전제) |
| | 자격증명 탐색 | T1552.001, T1552.004 | 자격증명 위치 열람 감사(호스트) |
| | 내부 정찰 | T1018, T1046 | 디코이·투영·트랩 포트 접촉(목적지) |
| | 디코이로 SSH 이동 | T1021.004, T1078 | 디코이 sshd 키 지문(목적지) |
| | 디코이 안 판별·정찰 | T1497.001, T1497.002, T1518.001 | 디코이 세션 명령 기록 |
| | 미끼 DB 계정 사용 | T1078 | 디코이 PG 접속 로그(목적지) |
| 2 남은 장기 AWS 키 | 키 사용 | T1552.001 → T1078.004 | 호스트 열람 + CloudTrail |
| 3 봇 행동 재현 | 파일 반입 | T1105 | 디코이 세션·파일 기록 |
| | 지속성 | T1574.006, T1053.003, T1098.004 | 결과 기반 감시 P0(`ld.so.preload`·`cron.d`·crontab·`authorized_keys`) |

#### 6-2. P1 — 구현한 만큼 보고(드롭)
실행·숨김(T1059.004, T1564.001), 셸 시작 파일(T1546.004), 자격증명 덤프(T1003.008), 삭제된 페이로드 사본 보존. **상주 프로세스·데몬 감시는 P0·P1 어디에도 없었다**(실전에서 드러남, `projects/02-operation-validation.md` 7.4절)

### 출처
- Illusive: [Shadow](https://www.proofpoint.com/us/products/identity-threat-detection-response/shadow), [솔루션 브리프](https://www.proofpoint.com/sites/default/files/solution-briefs/pfpt-au-sb-shadow.pdf), [SC 리뷰](https://www.scworld.com/product-test/illusive-networks-illusive), [KuppingerCole](https://www.kuppingercole.com/research/ev80426/illusive-platform), 특허 [US10382483](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10382483) · [US10382484](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10382484) · [US10404747](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10404747)
- Attivo/SentinelOne: [BOTsink 데이터시트](https://www.asia-net.com.hk/wp-content/uploads/2021/11/Attivo_Networks-Botsink-Family.pdf), [포트폴리오](https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-13/documents/700039/960932579304887-service-definition-document-2022-05-13-1543.pdf), [디셉션 백서](https://www.mtechpro.com/marketing/newsletter/2019/oct/dyncontent/Attivo_Networks_Understanding_Deception_technology_FINAL_9112019.pdf), [S1](https://fr.sentinelone.com/?p=1639), [S1 블로그](https://www.sentinelone.com/blog/exit-sandman-how-sentinelone-deflects-apt-level-identity-security-risks/), 특허 [US10375110](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10375110)
- Zscaler: [Deception](https://www.zscaler.com/products/deception), [블로그](https://www.zscaler.com/blogs/product-insights/introducing-integrated-deception-part-world-s-first-and-only-next-gen-ztna), [SC 뉴스](https://www.scworld.com/news/smokescreen-illusionblack), [SC 리뷰](https://www.scworld.com/product-test/smokescreen-technologies-illusionblack-3-7), [Smokescreen](https://www.smokescreen.io/lateral-movement-detection/), [해설](https://www.securityscientist.net/blog/12-questions-and-answers-about-zscaler-deception/)
- Acalvio: [터널링 블로그](https://www.acalvio.com/blog/cyber-deception/tunneling-for-network-deceptions/), [특허 WO2017189765A1](https://patents.google.com/patent/WO2017189765A1/en), [SC](https://www.scworld.com/news/acalvio-technologies-shadowplex), [CSO](https://www.csoonline.com/article/562559/acalvio-weaves-a-web-of-deception-on-demand.html), [공식](https://www.acalvio.com/?p=2325), [바이어 가이드](https://www.acalvio.com/resources/guide/acalvio-cyber-deception-buyers-guide/)
- Canary: [AWS 키 토큰](https://docs.canarytokens.org/guide/aws-keys-token.html), [Grafana 사례](https://grafana.com/blog/canary-tokens-learn-all-about-the-unsung-heroes-of-security-at-grafana-labs/)

---

# E부 · 기능별 구현 현황(최종, 옛 vendor.md B부)

상태: ✅ 구현·검증 / ◐ 일부 또는 벤더와 다른 방식 / ❌ 안 함(이유). 스위치는 `baits/engine.py feature <이름> on|off`(design.md B부 17절). "확인"은 로컬·AWS 검증이고, 실전 결과는 위 보고서 두 곳.

### 1. Proofpoint Shadow(Illusive)
| 기능 | 상태 | 어떻게 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 맥락 기반 미끼 배포(US10382483) | ✅ `breadcrumbs` | `baits/engine.py` collect → plan → apply/verify/rotate/recall, 규칙 `constraints.yml`, 레지스트리, `whois <값>`으로 미끼 → 위치 | 탐지 검사 T1 0.7초·T6 1.2초, 시나리오 1에서 미끼 ID → web-01 | Windows 단말 대상을 Linux 서버 맥락(계정·히스토리·서비스 환경 파일)으로 |
| 트랩 서버 중계(US10404747) | ✅ `trap` | 운영 서버 → WireGuard → 팜 트랩 컨테이너, bind 시 양보, `cache_hint` | app-01 6379 → 트랩 1.1초 | 양보 1초 틈. 같은 청구항의 "브라우저 미끼 → 가짜 웹사이트"는 ❌(서버에 브라우저 없음) |
| 출발지 포렌식(US10382484) | ✅ `forensics` | 관리 쪽 `correlate.py`가 출발 서버에 `collect.py`를 표준입력으로(서버에 파일 안 남음), `/proc`로 소켓 → 프로세스, 최대 300초 추적, 끝났으면 감사 기록에서 복원. AWS는 SSM | 특정 0.57~0.9초, 시나리오 1에서 deploy의 bash와 앞 홉까지 | 벤더는 트랩 경보에만, 여기선 미끼 열람 경보에도 수집 |
| tar-pit(US10382484) | ◐ `forensics`에 묶임 | PG `auth_delay` 3초(공통), 팜 relay 출구 SYN+ACK 2초 | 짧은 연결에서도 프로세스 특정 | SSH 공개키 실패엔 지연 수단 없음. 대가: 투영 첫 접속 2.22초(app-01 0.03초) |
| AD 로그인 실패로 경보 | ◐ DB로 | 미끼 DB 계정을 만들지 않아 디코이 PG 로그인 실패 자체가 경보 | 시나리오 1 PG 경보 | AD가 없음 |
| 고상호작용 VM 디코이 | ✅ 항상 | db-backup-01(실제 Ubuntu), 투영은 팜 KVM VM — AWS는 이웃 AMI 스냅숏 + EC2 모양(design.md C부 4절) | 자동 층 디코이 전용 단서 0 | 자체 설계라 스위치 없음 |
| 디코이 안 은닉 감시(루트킷) | ❌ | — | — | 모든 서버에 같은 감시(변경 A) |
| 노출 제거(ASM) | ✅ 탐색·분류만 | `forensics/exposure.py scan` — 표준입력 수집기로 SSH 키·AWS 자격증명·평문 비밀·환경변수·연결을 찾고 값 단위로 미끼와 실제를 나눔 | AWS 12/1: 불필요한 실제 자격증명 0, 필요한 것 4(앱 운영 DB 자격증명·Flask 비밀키) | 자동 삭제는 안 함(Illusive도 관리자 승인 뒤 정리) |

### 2. SentinelOne Identity·Hologram(Attivo)
| 기능 | 상태 | 어떻게 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| BOTsink 실제 OS 디코이 | ✅ | 위 고상호작용 디코이와 같음 | 진정성 검증 44항목 | 운영 골든 이미지가 없어 이웃을 따라 맞춤 |
| ThreatStrike 엔드포인트 미끼 | ✅ `breadcrumbs` | T1·T2·T4·T5·T6 | 미끼 경로 전부 60초 안 | SMB 공유·매핑 드라이브는 Windows라 없음 |
| 연결 테이블 미끼(US10375110) | ✅ `conntable` | report-sync가 맺어 두는 연결 + 디코이 페이로드 관문(TPROXY) | 시나리오 1 관문 경보 | 서버가 먼저 말하는 프로토콜엔 불가, NBNS·`net view` 없음 |
| 디코이 행동 기록 | ✅ `engagement` | db-backup-01은 `moa-notify sessions`(공통 감사 규칙), 투영은 팜이 디스크를 읽기 전용으로(`qemu-nbd -s`) + pcap | 시나리오 3 명령 15·파일 3 | 투영은 세션 종료 4~14초 뒤 도착, 메모리만의 것은 못 봄. 디코이 밖 트래픽 녹화는 ❌(디코이 전용 흔적) |
| Hologram 자동 디코이 생성 | ◐ 규칙으로 | `baits/blend.py` + `engine.py reblend`(시점 고정 apt 미러) | `test_blend.py`, stg-01 웹 옆·dev-01 DB 옆 | 학습 대신 규칙(근거 설명 가능) |
| ADSecure | ❌ | — | — | Windows AD 없음 |
| Deflect | ✅ `deflect` | 들어오는 쪽: 운영 서버의 **닫힌 TCP 포트 전부**를 트랩 터널로, 한 번 LISTEN한 포트는 제외, 출발지별 묶음 경보. 나가는 쪽: 격리 방식 `response.method: deflect` — 새 아웃바운드 전부 → 디코이 | 로컬: 응답 TTL·RST 동일, 지연 8~16ms, 격리 판정 → 0.3~0.8초. AWS 2차에서 켠 채 전환 경보 동작, 격리는 AWS 미검증 | 트랩 서비스가 1개라 나머지 닫힌 포트는 여전히 닫힘. "실패한 아웃바운드 → 디코이" 근사는 안 함(사용자 결정). 규칙은 root면 nft로 보임 |

### 3. Zscaler Deception(Smokescreen)
| 기능 | 상태 | 어떻게 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 경보 = 확정 위협 → 자동 격리 | ✅ 차단 모드 | `forensics/respond.py` — 미끼 값 사용(디코이 sshd 미끼 키, 디코이 PG 미끼 계정, backup-legacy CloudTrail)만, 억제 제외, 출발이 회사 서버일 때. AWS 사고 대응 순서(SG 태그 → 스냅숏 대기 → 연결 추적 해제 → 격리 SG → EBS 스냅숏). 기본은 탐지 모드 | 시나리오 4(AWS): 판정 → 격리 8.4초, 해제 뒤 복구 | EDR 격리 대신 SG 교체 → SSM 관리 채널도 끊겨 이후 추적이 멈춤 |
| 서브넷마다 디코이 | ◐ 투영으로 | Acalvio 행 | — | — |
| RDP 완전 상호작용 | ◐ | 실제 OS SSH 디코이 | — | Linux라 RDP 없음 |
| MirageMaker·ZTNA 미끼 배포·디코이 직원 | ❌ | — | — | 에뮬레이션은 들킴 / 에이전트 없음 / 범위 밖 |

### 4. Acalvio ShadowPlex
| 기능 | 상태 | 어떻게 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 중앙 팜 + 센서 터널 투영 | ◐ `projection` | sensor가 투영 주소만 차지 → 출발지 그대로 WireGuard → 팜 KVM VM(stg-01·dev-01), 디코이마다 ENI | 투영 탐지 3.5초 | **원본은 L2, VPC엔 L2가 없어 L3로** |
| 팜 쪽 접속 탐지 | ✅ | relay nft `proj_watch` + `relay-notify` | 탐지 검사 | — |
| AI 블렌딩 | ◐ 규칙으로 | `blend.py` | — | AI 대신 규칙 |
| 즉석 생성·회수 | ✅ | 엔진의 `projection` 유형 | 끄고 켜도 같은 주소·MAC | — |
| AI 자동 배치 | ❌ | — | — | 근거를 설명할 수 없음 |
| 클라우드 허니토큰 | ✅ | T6 `backup-legacy`: 키 파일 열람(감사) + CloudTrail → EventBridge → 경보 수신기 | 시나리오 2: 같은 리전 약 4초 | 평소 단일 리전, 공개 실험 때만 다중 리전(약 2분) |

### 5. Thinkst Canary — 비교 기준점(5분 기준의 근거). 키는 내 계정으로 직접 만듦

### 6. 벤더 기능이 아닌 자체 설계(항상 켬)
| 구성 | 파일 | 하는 일 |
|---|---|---|
| 경보 데몬 `moa-notify` | `servers/detection/moa-notify/` | 모든 서버 공통. sshd·PG·감사·관문·세션 감시 |
| 결과 기반 감시 P0 | `servers/base/audit/60-persistence.rules` | `authorized_keys`·`ld.so.preload`·`cron.d`·사용자 crontab 변경(0.7~1.0초). 상주 프로세스 감시는 없음 |
| 자격증명 열람 감시 | `servers/base/audit/` | 자격증명 위치 일반 규칙(`auditctl -l`에 미끼 위치가 안 드러남) |
| 침투 체인 | `forensics/chain.py` | 출발 서버 + 로그인 세션으로 미끼 열람 → 디코이 접촉 → 세션 → 포렌식을 한 체인으로 |
| 억제 규칙 | `forensics/suppress.yml` | 관리 쪽에만 |
| 진정성 검증 세트 | `validation/` | 디코이와 운영 서버를 같은 항목으로 비교 |
