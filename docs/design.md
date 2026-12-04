# 설계

인프라 설계, 설계 결정과 근거, 로컬↔AWS 대응. 절 번호는 각 부 안에서 원래 번호 그대로다("design.md A부 4절").

---

# A부 · 인프라 설계

원래 문서: `02-infra-design.md`

## 가상 회사 인프라 설계 (AWS)

작성: 2026-11-19 · 확정: 11/19(11/20 작업을 앞당김) · 구축: 11/21~22
변경: 11/19 OCI + AWS 혼합 → **AWS 단일 환경**으로 전환 (사유는 맨 아래)

### 1. 계정 · 비용
- 신규 AWS 계정, **Paid 플랜**(Free 플랜 대상 아님 — 11/19 확인, 크레딧 없이 실제 과금). 리전: 서울(ap-northeast-2)
  - 주의: Builder ID로 로그인하면 "새 가입 방식(프로젝트)" 화면이 열리고 리전이 연락처 기준(아시아는 시드니)으로 고정된 것처럼 보임 → root로 로그인하니 일반 콘솔에서 서울 사용 가능 확인(11/19)
  - 11/19 현재 **계정 확인 진행 중**(최대 2일, CloudShell 환경 생성 불가). 11/20 저녁까지 안 풀리면 11/21은 계정 없이 가능한 준비(웹 앱, auditd 규칙, 디코이 DB 탐지, Git 저장소)로 돌리고 구축은 11/22에 몰아서 진행
- 기본 설정 완료(11/19): Budgets 알림($10, $20), 루트 계정 MFA. root는 계정 관리용으로만 사용. (권장) Cost Anomaly Detection 활성화
- 예상 사용액(11/19 재계산, 추정): 인스턴스 약 $17 + **공인 IPv4 3개 약 $5**(IP당 시간당 $0.005) + EBS 약 $1 + 로그 소량 ≈ **약 $23** (실제 청구) → **11/21 약 $32**: web-01·app-01 t3.small(+약 $8.7). 비용은 후순위(11/21 결정)
- 비용 절감: 작업하지 않는 밤에 web-01·app-01 중지 가능. 디코이는 uptime이 진정성 측정 항목이라 계속 켜 둠
- **NAT 게이트웨이 사용**(12/3 사용자 결정, 그 전엔 금지)
- 작업이 끝나면 AWS를 내림(12/1 결정). 12/4 2차 철수 뒤 자원 0

### 2. 자원
| 호스트 | 가상 회사 내 역할 | 타입 | 서브넷 | 비고 |
|---|---|---|---|---|
| web-01 | 모아예약 웹 서비스 (의도적 취약점 1개 → 초기 침투 지점) | ~~t3.micro~~ → t3.small (2GB, 11/21) | public 10.0.1.0/24 | 80/443 내 공인 IP만 |
| app-01 | 내부 업무 서버 (운영 PostgreSQL, 실제 S3 백업 작업) | ~~t3.micro~~ → t3.small (2GB, 11/21) | internal 10.0.2.0/24 | IAM 역할 `backup-writer` 부착 |
| db-backup-01 | **디코이** — S3 전환 후 정리되지 않은 옛 DB 백업 서버, 실제 OS | t3.small (2GB) | internal 10.0.2.0/24 | IP 1개(11/22 보조 IP 제거) |
| sensor | **투영 센서**(11/22) — 회사 서버 아님. ENI 3개: 관리용 1(서비스 없음) + 투영용 2(디코이마다 투영 주소). 투영 주소로 온 연결을 출발지 그대로 WireGuard로 farm에 넘김 | t3.small | internal 10.0.2.0/24 | 투영 ENI는 디코이마다 하나(stg-01·dev-01). 관리는 SSM |
| farm | **투영 팜**(11/22) — 서로 다른 디코이를 KVM VM으로: stg-01(옛 스테이징)·dev-01 (11/23, 처음의 nspawn 컨테이너 대체 — B부) | m8i.large(중첩 가상화) | farm 10.0.3.0/24(새 서브넷) | 회사 망에서 직접 안 보임. sensor와 WireGuard만 |

- **ENI 한도 확인(11/19, 콘솔)**: t3.small 최대 네트워크 인터페이스 3개, 인터페이스당 IPv4 4개 → 기본 ENI 하나로 주 IP + 보조 IP 3개 가능. 보조 사설 IP는 무료
- 진정성 검증의 비교 기준: app-01(감시 흔적·서비스 응답이 같아야 함) + 서사 시간표·배포판 기본값(로그 회전·보존 기간 등 "오래 쓴 서버라면 이 정도"). 별도 비교 서버 없음(11/22 표기 수정 — 11/19 AWS 단일 환경 전환 때 OCI 개인 서버 줄이 남아 있었음)

#### 서버 구성 요소와 근거 (11/19)
판별 단서는 세 갈래 — ① 가상화 흔적(dmidecode, `/sys/class/dmi/id/sys_vendor`) ② 구현 차이(흉내 낸 프로토콜·서비스가 진짜와 다르게 응답: Vetterl & Clayton, "Bitter Harvest", USENIX WOOT 2018) ③ 사용 흔적 부족(Miramirkhani et al., "Spotless Sandboxes", IEEE S&P 2017; ATT&CK T1497.002)
- ①은 세 서버가 모두 EC2라 진짜 서버도 같은 값 → 디코이 전용 단서 아님
- ②를 피하려면 **역할 서비스는 진짜 소프트웨어**, 패치 수준도 다른 서버와 동일
- ③이 이 프로젝트의 핵심 작업 — 서사 시간표(운영 시작 → S3 전환)에 맞춰 사용 흔적 생성
- 원칙: 세 서버는 같은 베이스에서 출발하고 차이는 역할에서만 / 서버끼리 서로 아는 흔적(known_hosts, rsync 기록, 접속 이력)이 맞물려야 함

| 구분 | 구성 |
|---|---|
| 공통 베이스 | Ubuntu Server 24.04 LTS AMI(SSM 에이전트 기본 설치), CloudWatch 에이전트, auditd + 같은 규칙, ClamAV + 매일 전체 검사 cron(11/21), unattended-upgrades, logrotate, cron, Asia/Seoul, 관리자 계정 |
| web-01 | nginx → gunicorn → Flask(모아예약: 랜딩·매장 목록·예약 폼·관리자 로그인·예약 확인서 PDF), systemd 유닛, `/srv/app` git 저장소(커밋 이력), `deploy` 계정, 쌓인 접근 로그, 앱이 실제로 app-01 DB에 연결. 웹 앱 작업 3시간 상한. 푸터에 "가상의 회사" 표기 |
| app-01 | PostgreSQL 16(운영 DB, 더미 매장·예약 데이터), `pg_dump` → S3 cron(IAM 역할), awscli, `[backup-legacy]` 흔적 |
| db-backup-01 | 진짜 OpenSSH, rsync 수신 설정, `backup` 계정, `/backup/dumps` 옛 덤프(전환 시점까지), 복원 검증용 DB 5432 (보조 IP는 11/22 제거) |

- **결정(11/20)**: 디코이 5432는 Python 더미 리스너 대신 **진짜 PostgreSQL 16 + `log_connections`**. ②의 구현 차이 단서와 "디코이 전용 프로세스" 단서가 함께 사라짐
  - 미끼 계정(`report_ro`·`sync_svc`)은 디코이 PG에 만들지 않음 → 로그인은 실패하고, 서버 로그에 `password authentication failed for user "…"`가 남음(문서 원안대로, 범위 늘리지 않음)
  - 경보는 **모든 접속**(`connection received`부터)에 울림. 서버에는 미끼 계정 이름 목록을 두지 않고, 사용자명 → T1/T5 대응은 서버 밖(`detection/`)에서 함("접속 자체가 신호", 3절)
  - 같은 PG 로그 설정(`log_connections`·`log_disconnections`, CIS PostgreSQL Benchmark 권고 항목)을 app-01에도 적용(변경 A)
  - 대가: 여유 시 tar-pit은 리스너 코드 대신 PG contrib `auth_delay`로. 메모리는 11/22 부하 테스트에서 확인
- **지울 수 없는 단서 후보**: cloud-init 로그(`/var/log/cloud-init.log`, `/var/lib/cloud`)의 최초 부팅 날짜(11/21~22). 세 서버 공통이라 디코이 전용은 아니지만 "오래 쓴 백업 서버" 서사와 충돌 → 기능 1에서 확인, 안 되면 한계로 기록 → **11/22: 재구축 서사로 서사와 맞춤(4절), 한계로 기록**

#### 구성도 (초안)
```mermaid
flowchart LR
  I[인터넷 · 공격자] -->|80/443| W
  subgraph VPC[VPC 10.0.0.0/16]
    subgraph PUB[public 10.0.1.0/24]
      W[web-01<br/>모아예약 웹 · deploy]
    end
    subgraph INT[internal 10.0.2.0/24]
      A[app-01<br/>운영 PostgreSQL · S3 백업]
      D[db-backup-01 디코이<br/>IP 1개 · DB 5432]
    end
  end
  W -.->|미끼 따라 횡적 이동| D
  W -->|5432| A
  A -->|IAM 역할 · 게이트웨이 엔드포인트| S3[(S3 moayeyak-db-backup-*)]
  VPC -->|CloudWatch 에이전트| CW[CloudWatch Logs]
  CT[CloudTrail] --> EB[EventBridge] --> L[Lambda] --> WH[웹훅]
```

### 3. 네트워크
- VPC 10.0.0.0/16, 서브넷 3개(public / internal / **farm 10.0.3.0/24**, 11/22 투영), 인터넷 게이트웨이 1개
- **투영(11/22)**: VPC엔 L2가 없어 벤더의 L2 터널 대신 **L3 정책 라우팅** — sensor는 투영 주소로 들어온 패킷을 local 테이블보다 먼저 가로채 WireGuard로, farm은 디코이 VM의 탭(ve-<이름>)이 그 서브넷 게이트웨이(.1)를 맡고 proxy ARP(11/23 VM 전환 전에는 컨테이너 veth). 디코이는 투영 주소를 자기 NIC에 갖고, 응답은 투영 주소 그대로 sensor의 투영 ENI로 나감(그 ENI의 주소라 출발지 검사 통과). NAT 없음 → 디코이·경보가 진짜 출발지를 봄
- **내부 서버의 외부 통신(패키지 업데이트, 웹훅 송신)**: public 서브넷의 NAT 게이트웨이. internal·farm 서브넷은 공인 IP 없음(12/3)
  - 이전(11/19~12/3): 비용 때문에 공인 IPv4 + 보안 그룹 인바운드 차단. 12/3 사용자 결정으로 실제 회사 구조(NAT)로 바꿈
- S3 접근: **S3 게이트웨이 엔드포인트**(무료)
- 관리 접속: **SSM Session Manager**
- 경보를 web-01 경유로 보내는 방식은 제외 — web-01은 시나리오상 먼저 장악되는 호스트

#### 보안 그룹
| 대상 | 인바운드 | 비고 |
|---|---|---|
| web-01 | 80/443 ← **내 공인 IP만** | 의도적 RCE가 있는 호스트를 인터넷에 열지 않음(서사상 "외부 공개 웹 서비스"는 유지, 보고서 한계에 기록). 공개 노출 실험(12/2 저녁~) 때만 개방. 관리 접속은 SSM |
| app-01 | 22, 5432 ← 10.0.0.0/16 만 | 웹 → 내부 DB 통신은 실제 회사처럼 허용 |
| db-backup-01 | 모든 포트 ← 10.0.0.0/16 만 | 정상 업무에서 아무도 접속하지 않는 서버 → 접속 자체가 신호 |
| sensor 관리 ENI | 없음(SSM만) | 스캔에선 열린 포트 없는 주소 |
| sensor 투영 ENI | 모든 포트 ← 10.0.0.0/16 만 | 투영 디코이(stg-01·dev-01) 주소 — db-backup-01과 같은 원칙 |
| farm | UDP 51820 ← sensor 관리 ENI만, UDP 51821~ ← EDH(web-01·app-01) 터널(11/22 트랩 중계) | 회사 망에서 farm으로 직접 오는 길 없음 |
| web-01·app-01 디코이 포트(11/22) | web-01 8080, app-01 6379 ← 10.0.0.0/16 (규칙이 정한 포트 — 레지스트리 기준으로 Terraform에 반영) | EDH의 안 쓰는 포트 → farm 트랩(US10404747) |

### 4. 회사 서사 (확정 11/19)
**모아예약(가상의 회사) — 소규모 매장 예약 관리 SaaS. "백업을 서버에서 S3로 옮긴 뒤 옛 서버와 옛 키를 정리하지 않은 회사"**
- 실존 서비스와 이름 겹침 없음(11/19 검색). 보고서에 "가상의 회사" 명시
- 이름 규칙: 버킷 `moayeyak-db-backup-<난수 6자리>`, 웹 앱 계정 `deploy`, 디코이 미끼 계정 `backup`, 미끼 DB 계정 `report_ro`·`sync_svc`, 옛 IAM 사용자 `backup-legacy`, 현재 IAM 역할 `backup-writer`
- **과거**: app-01이 매일 DB 덤프를 db-backup-01로 rsync, S3 업로드는 IAM 사용자 `backup-legacy`의 장기 액세스 키로 수행
- **현재**: app-01의 IAM 역할 `backup-writer`(특정 버킷 `PutObject`만, IMDSv2)로 S3에 직접 백업. db-backup-01로의 rsync는 중단
- **시간표(11/20 확정 → 11/22 수정)**: 개발 시작 2024-03 → **서버 구축 2024-06-12(Ubuntu 24.04) · 운영 시작 2024-06** → S3 전환 **2025-09** → **서버 일괄 재구축 2026-11**(아래). `backup-legacy` 키는 약 2년 5개월, 디코이 사용 흔적은 2025-09에서 멈춤(약 14개월 방치). 11/22 수정 사유: 원래 운영 시작 2024-03이 Ubuntu 24.04 출시(2024-04-25)보다 앞섬(구별 단서 F2). `/srv/app` 커밋은 2024-03부터 그대로 — 출시 전 개발 기간(운영을 전제한 첫 커밋은 2024-07 월간 리포트) 근거: Datadog 2024 "IAM 사용자 60%가 1년 넘은 활성 키". `/srv/app` 커밋 이력·의존성 버전·디코이 흔적은 모두 이 날짜에 맞춤(버전은 PyPI 배포일보다 앞선 커밋에 쓰지 않음)
- **사람(11/20)**: `/srv/app` 커밋 작성자는 가상 개발자 2명, 메일은 RFC 2606 예약 도메인 `@moayeyak.example`(실존 주소와 겹치지 않음. 대가: 도메인으로 가상임을 알 수 있음 → 한계로 기록)
- **T6 계정(11/20)**: S3 백업 cron과 `[backup-legacy]` 미끼 파일은 **같은 계정**(서사: 예전엔 같은 스크립트가 키를 썼음). awscli는 자격증명 탐색 중 `~/.aws/credentials`를 IMDS보다 먼저 읽으므로 매일 백업이 T6 호스트 1차 탐지 오탐을 낼 것으로 예상 → 기준선에서 확인·억제(11/27 strace로 실제 동작 확인). 어느 계정인지는 11/27 확정
- **정리 안 된 것 = 미끼 둘**
  - db-backup-01: 옛 덤프 파일, 중단된 rsync 수신 흔적, "복원 검증용" DB 5432. 사용 흔적은 전환 시점까지만 있으면 되므로 최근 로그인 없음이 자연스러움
  - app-01 `~/.aws/credentials`의 `[backup-legacy]` 프로필: IAM 사용자 `backup-legacy`, 권한 없음 → 공격자가 쓰면 AccessDenied
- 왜 "지금도 쓰는 백업 서버"가 아닌가: 정상 업무로 app-01 → db-backup-01 접속이 생기면 "접속 자체가 경보"라는 디코이 탐지 원칙이 깨짐
- 흔적(키 방식 이전 백업 스크립트 주석 처리, 전환 시점 히스토리·변경 메모): 11/27 중 1시간 상한
- **재구축(11/22 추가)**: 2026-11, 인프라를 코드로 관리하면서 세 서버를 새 인스턴스(Ubuntu 24.04 최신 AMI)로 다시 띄웠다. 홈 디렉터리·데이터·서비스 설정·SSH 호스트 키는 `rsync -a`로 옛 서버에서 옮겼다(파일 시각 보존). **옛 백업 서버도 필요한지 아무도 확인하지 않고 목록대로 같이 옮겼다** — 마이그레이션 뒤 고아 서버(아래 Kaspersky 근거)의 전형
  - 그래서 보이는 것: 시스템 흔적(로그·저널·cloud-init·machine-id·패키지 이력·`last`)은 재구축일부터, 옮긴 것(덤프·홈·bash_history·rsync 설정·`/srv/app`·호스트 키)은 옛 날짜(mtime 보존, ctime은 재구축일). IMDS의 인스턴스 시작 시각(`pendingTime`)과도 맞음
  - 디코이에서 따라오는 것: 새 서버에선 `backup` 로그인·rsync 수신이 한 번도 없음(옛 로그는 옮기지 않음). 마지막 사용 흔적은 옮긴 파일(bash_history·덤프)의 2025-09
  - SSH 호스트 키를 옮긴 이유: 옮기지 않으면 다른 서버 known_hosts의 옛 키와 달라 접속 때 경고가 남(재구축 때 흔히 함께 옮김). 세 서버 공통
- **한계(11/22)**: 이 서사는 의도한 설계가 아니라 **"오래 운영된 정상 서버"를 프로젝트 기간 안에 만들 수 없어서** 넣었다. 세 서버 모두 지난달 빌드된 이미지·이번 달 첫 부팅이고, AWS가 주는 인스턴스 시작 시각은 바꿀 수 없다. 옛 AMI + 로그 위조로 2024년부터 돈 서버처럼 만드는 방법도 따져 봤으나(검사 항목별로 가능·불가능 정리, `validation/README.md`) 바꿀 수 없는 시작 시각과 모순이 남아 버렸다. 실제 회사라면 서버가 정말로 오래 돌았을 것이므로, **이 랩의 정상 서버는 "최근 재구축된 정상 서버"까지만 재현한다**. 벤더가 고객의 실제 운영 골든 이미지·운영 환경 안에서 디코이를 만드는 이유(학습 로그 11/21 "디코이의 OS가 서사보다 늦게 태어났다")와 같은 문제

#### 서사의 현실 근거
- 장기 키 방치: Datadog State of Cloud Security 2024 — AWS IAM 사용자의 60%가 1년 넘은 활성 액세스 키 보유, 2025년 보고서 59%. 2023년 보고서는 1년 넘었고 30일간 미사용인 활성 자격증명을 가진 조직이 3곳 중 1곳
- 잊힌 레거시 자산이 침입 지점: Microsoft(2024, Midnight Blizzard) — MFA 없는 레거시 비운영 테스트 테넌트 계정 → 레거시 테스트 OAuth 앱 → 운영 환경 임원 메일
- 마이그레이션 후 고아 서버: Kaspersky — 물리·가상 서버는 마이그레이션 프로젝트나 인수합병 후 흔히 고아가 됨

#### AWS 키 탐지
- 1차 호스트(파일 열람, 60초) / 2차 CloudTrail → EventBridge → Lambda → 웹훅(5분 이내). `backup-legacy`의 모든 API 호출(성공·실패 무관) 대상
- ~~검증 필요: 읽기 전용 호출이 EventBridge로 전달되는지~~ → **문서로 확인(11/21)**: 전달된다. 조건 ① CloudTrail 추적이 읽기 이벤트까지 기록 ② EventBridge 규칙 상태 `ENABLED_WITH_ALL_CLOUDTRAIL_MANAGEMENT_EVENTS`(그냥 `ENABLED`는 읽기 전용 제외). 2023-11 이전 튜토리얼의 "List·Get·Describe는 처리 안 함"은 옛 제약. `sts:GetCallerIdentity`도 CloudTrail에 기록(IAM 문서: STS 인증 호출 전부 기록) — 탈취 키 유효성 확인에 쓰이는 첫 호출이라 미끼 탐지에 맞음. 남은 것: 실제 지연(5분 목표)과 끝에서 끝까지 동작, 11/28 계정으로
  - 출처: [AWS 블로그](https://aws.amazon.com/blogs/compute/introducing-support-for-read-only-management-events-in-amazon-eventbridge/), [EventBridge 문서](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-service-event-cloudtrail-management.html), [IAM CloudTrail 문서](https://docs.aws.amazon.com/IAM/latest/UserGuide/cloudtrail-integration.html), [Elastic 룰](https://www.elastic.co/guide/en/security/current/aws-sts-getcalleridentity-api-called-for-the-first-time.html)

### 5. 공격 경로와 함정 목록 (시나리오 1·2)
1. 공격자가 web-01 취약점으로 셸 획득 (T1190, 탐지 대상 아님) — 앱은 `deploy` 계정으로 실행, 취약점은 1개: 영수증(예약 확인서) PDF 생성 기능의 명령 주입 — **이 함수는 직접 작성**
2. web-01에서 자격증명 탐색 (T1552) → 미끼 발견
3. app-01에서 `[backup-legacy]` 키 (시나리오 2)
4. 디코이로 SSH 이동 (T1021.004) → 미끼 계정 로그인 경보, 미끼 DB 계정 접속 시 DB 접속 경보

| ID | 위치 | 가리키는 곳 | 고유 ID | 탐지(목적지) | 시나리오 |
|---|---|---|---|---|---|
| T1 | web-01 `/srv/app/.env` `REPORT_DB_URL`(꺼진 기능 플래그) | db-backup-01:5432 | DB 사용자명 `report_ro` | DB 접속 | 1 |
| T2 | web-01 `~deploy/.ssh/config` + 미끼 키 A | `backup@db-backup-01` | 키 지문 A | sshd 로그 | 1 |
| T3 | web-01 `~deploy/.bash_history` | T2로 유도 | (T2) | (T2) | 1 |
| T4 | web-01 deploy의 ssh-agent 미끼 키 B | db-backup-01 | 키 지문 B | sshd 로그 | 1 |
| T5 | web-01 `report-sync` 프로세스 환경변수 | db-backup-01:5432 | DB 사용자명 `sync_svc` | DB 접속 | 1 |
| T6 | app-01 `~/.aws/credentials [backup-legacy]` | AWS | 액세스 키 ID | 호스트 열람 + CloudTrail | 2 |
| T7 | (실험, 12/2 저녁~) web-01 공개 `/.env` | AWS | 실험 전용 키(권한 없음) | CloudTrail | 실험 |

- 고유 ID는 키 지문·DB 사용자명으로 부여(sshd는 비밀번호를 기록하지 않아 비밀번호로는 출처 구별 불가)
- `~/.git-credentials` 미끼는 제외(11/19, 드롭 기준 적용) — 인프라에 git 서버가 없어 사용 시점 탐지 목적지가 없음
- 정상 작업이 건드리지 않는다는 근거: 기준선(plan-wbs 5절)에서 실측

### 6. 로그 · 경보 경로
- 각 호스트의 auditd·sshd 로그 → CloudWatch 에이전트 → CloudWatch Logs (디코이 로그를 디코이 밖에서 확인)
- 경보: 호스트 감시 스크립트 → 웹훅(Discord/Slack) 직접 송신 / 클라우드 키 → EventBridge → Lambda → 웹훅
- CloudTrail 추적은 **단일 리전**으로 생성(공개 노출 실험 동안만 `experiment=true`로 다중 리전)
- 한계로 기록: 공격자가 root를 얻으면 에이전트를 끌 수 있음 → 그 전에 경보가 나가는지가 검증 포인트

### 7. 확인 항목 (11/20 분을 11/19에 진행)
- [x] 계정 생성 (확인 진행 중, 최대 2일)
- [x] 서울 리전 사용 가능 (root 로그인 일반 콘솔)
- [x] t3.small ENI 한도: ENI 3개 × IPv4 4개
- [x] Budgets 알림, root MFA
- [x] 회사 이름·이름 규칙 확정(모아예약)
- [x] 플랜 확인: Free 플랜 대상 아님 → Paid
- [x] SSM Session Manager 접속 — AWS 구축 때부터 관리 접속으로 사용

### 8. 남은 논의 (11/21 구축 전까지)
- ~~app-01 정상 관리 작업 목록(기준선 근거)~~ → 11/20 `scenarios/baseline/app-01.md`
- ~~디코이 5432 구현 방식(2절 미결정)~~ → 11/20 진짜 PostgreSQL 16 + `log_connections`(2절)

### 전환 사유 (11/19)
- OCI 서버에 AWS 키만 있는 구성은 이유를 설명하기 어려워 이야기 일관성이 깨짐. AWS 단일 환경이면 "역할 전환 후 남은 장기 키"라는 현실적인 서사가 가능
- 목표 채용 공고 3곳이 공통으로 AWS 탐지·대응 경험을 요구
- 디코이 arm64 문제, 두 클라우드를 오가는 경보 경로 문제가 함께 해결됨
- 대가: ₩0 구성 포기, 약 $23 실제 과금

---

# B부 · 설계 결정과 근거

원래 문서: `05-design-decisions.md`

## 설정 요소별 고민과 선택 (11/19~11/23)

이 프로젝트(Deceptive-2)는 시중 디셉션 기술을 벤더 메커니즘대로 직접 구현하고, 공격자 앞에서 먹히는지 검증한다.
아래는 그 과정에서 정한 모든 설정을 **요소별로** 묶은 것이다. 각 요소는 `고민(대안)` → `선택` → `근거` 순서이고, 날짜는 결정한 날이다.
자세한 경위는 `docs/04-learning-log.md`(막힌 점·깨달음), `docs/archive/plan-wbs.md` 8절(진행 기록), `docs/archive/HANDOFF.md`(옛 상세 이력 — 현재 상태는 `docs/guide.md`)에 있다.

**모든 결정을 관통하는 세 가지 기준**
1. **진짜 서버와 구별되지 않을 것** — 디코이에만 있는 것(감시 흔적·설정·하드웨어 값)은 단서다. 판단은 "같은 환경의 진짜 서버와 같은가"로 잰다
2. **벤더 메커니즘대로, 줄일 땐 묻는다** — 문서의 축소안도 벤더 원문(특허·데이터시트)과 대조한 뒤 결정. 비용은 판단 근거가 아니다(11/21)
3. **디코이 장치가 망가져도 운영은 멀쩡할 것(fail-safe)** — 운영 서버를 디코이로 쓰는 순간 디코이 장애 = 운영 장애(11/22)

---

### 1. 클라우드·계정
- **클라우드**
  - 고민: 직전 프로젝트의 OCI 서버 + AWS 키 / AWS 단일 환경
  - 선택: **AWS 단일 환경, 서울 리전**(11/19)
  - 근거: OCI 서버에 AWS 키만 있으면 이야기가 안 맞음. AWS면 "IAM 역할로 바꾼 뒤 남은 옛 장기 키"라는 현실적 서사가 가능. 목표 채용 공고 3곳이 AWS 탐지·대응 경험을 요구. 대가: 무료 구성 포기(약 $23)
- **비용**
  - 선택: **후순위**(11/21 사용자) — 진짜 서버다움이 우선. 안 쓰는 자원 정리·Budgets $10/$20 알림은 유지
- **계정 보안**: Paid 플랜, root MFA, root는 계정 관리용만. CloudTrail 추적은 단일 리전(공개 노출 실험 때만 다중 리전)

### 2. 네트워크
- **서브넷**: VPC 10.0.0.0/16 — public 10.0.1.0/24(web-01), internal 10.0.2.0/24(app-01·db-backup-01), farm 10.0.3.0/24(투영 팜, 11/22)
- **내부 서버의 바깥 통신**
  - 고민: NAT 게이트웨이(실제 회사 구조) / 공인 IPv4 + 인바운드 전면 차단
  - 선택: 11/19 공인 IPv4 + 보안 그룹 인바운드 차단 → **12/3 NAT 게이트웨이로 변경**(사용자: 실제 회사는 NAT를 씀)
  - 한계(기록): 실제 회사라면 NAT를 쓴다
- **관리 접속**: SSH 대신 **SSM Session Manager** — 관리용 포트가 열려 있으면 그것도 단서·공격면
- **S3 접근**: S3 게이트웨이 엔드포인트(내부 서버가 인터넷 없이 백업)
- **경보 경로**: web-01 경유 제외 — 시나리오상 가장 먼저 장악되는 호스트
- **MTU**: VPC 안은 9001. 터널을 거치는 디코이도 이웃과 같은 MTU여야 함(5·9절)
- **로컬 랩의 구간**(11/23): 처음엔 LAN 하나 → web-01 ARP에 팜이 보이는 로컬 전용 한계 → **LAN 2개(int·pub) + 라우터 VM**. AWS VPC 라우터는 서브넷 사이에서 TTL을 안 줄이므로 로컬 라우터도 TTL을 되돌림

### 3. 방화벽(보안 그룹·호스트 규칙)
| 대상 | 인바운드 | 왜 |
|---|---|---|
| web-01 | 80/443 ← **내 공인 IP만** | 의도적 RCE가 있는 호스트를 인터넷에 열지 않음. 공개 노출 실험(12/2~) 때만 개방 — 한계로 기록 |
| app-01 | 22, 5432 ← 10.0.0.0/16 | 웹 → 내부 DB는 실제 회사처럼 허용 |
| db-backup-01 | 전체 ← 10.0.0.0/16 | 정상 업무에서 아무도 안 쓰는 서버 → **접속 자체가 신호** |
| sensor 관리 ENI | 없음(SSM) | 스캔에선 열린 포트 없는 주소 |
| sensor 투영 ENI | 전체 ← 10.0.0.0/16 | 투영 디코이 주소 — db-backup-01과 같은 원칙 |
| farm | UDP 51820 ← sensor, 51821~ ← EDH | 회사 망에서 팜으로 직접 오는 길 없음 |
| EDH 디코이 포트 | web-01 8080, app-01 6379 ← 10.0.0.0/16 | 운영 서버의 안 쓰는 포트 → 팜 트랩(규칙이 고른 포트, 레지스트리 기준) |
- **호스트 쪽 규칙 원칙**(11/22~23): 디코이 장치가 거는 규칙은 **자기 테이블·체인·경로표만**(nft `local_fwd`·`local_gate`·`edh_N`, iptables `LOCAL_FWD`, 경로표 110~·120·141~·191~). 운영 서버의 local 규칙(pref 0)은 절대 안 옮김(11/22 먹통 사고), networkd 외래 규칙 보존 설정
- **기능을 끌 때 규칙도 지운다**(11/23): 끈 감시가 남긴 TPROXY·DNAT 규칙이 디코이 PG를 막거나 포트를 계속 넘겼다 → 시작할 때 정리, 단 **우리 흔적이 있을 때만**(남의 경로표를 비우지 않게)
- **WSL2 팜**: Docker가 있으면 FORWARD 기본 DROP일 수 있음 → 팜 인터페이스끼리만 허용(DOCKER-USER)

### 4. 운영체제 공통 베이스(세 서버 + 모든 디코이 동일)
- 구성: Ubuntu Server 24.04 LTS, SSM 에이전트, CloudWatch 에이전트, auditd, ClamAV(매일 03:17 전체 검사 cron), unattended-upgrades, logrotate, cron, Asia/Seoul, 관리자 계정
- **원칙(변경 A, 11/20)**: 세 서버는 같은 베이스에서 출발하고 차이는 역할에서만. **디코이에만 있는 감시 흔적을 만들지 않는다**
- **ClamAV**(11/21): 백신을 깔아 두고 검사를 안 하는 서버는 앞뒤가 안 맞음 → 정기 전체 검사. 대가: 1GiB 서버에서 OOM(부하 테스트로 확인, 이웃과 같은 상태)
- **CloudWatch 에이전트 로컬 모드**: 로컬 VM은 onPremise + AWS 문서 예시 키(가짜) — 실제로 돌고 전송만 거부됨. 이 파일이 손으로만 들어가 있던 것을 11/23 발견 → 디코이 빌드가 진짜 서버에서 그대로 복사(`guest.mirror_files`)

### 5. auditd
- 고민: 디코이에만 촘촘한 감사 규칙 / 모든 서버에 같은 규칙
- 선택: **세 서버 공통 — 배포판 예제(10-base-config + 30-stig + 43-module-load) + 로그인 세션 execve(`auid!=unset`), 99-finalize 없음**(11/20). 30-stig의 NetworkManager 규칙은 없는 서버에서 로드 오류 → `12-ignore-error`로 그 줄만 건너뜀
- 근거: 디코이에만 있는 규칙은 단서. 로그인 세션 명령 기록은 공격자 세션 수집(벤더 "디코이 행동 기록")의 바탕
- **디코이 빌드와의 충돌**(11/23): 원격 명령으로 디코이를 만들면 디코이 자신의 감사 로그에 `touch -d 2024-…` 같은 빌드 명령이 남음 → 디코이 세팅은 **로그인 세션이 아닌 cloud-init**(auid 없음)과 **꺼진 디스크**에서만. 결과: 감사 규칙 전체가 진짜 서버와 md5까지 같음
- 한계: 컨테이너 디코이는 auditd 불가(11/22 D4) → VM으로 전환한 이유 중 하나
- **미끼 열람·결과 기반 감시(11/23, 원래 11/26)**
  - 고민: 미끼 파일마다 정확한 규칙(오탐 적음) / **자격증명 위치 일반 규칙**(모든 서버 같은 모양)
  - 선택: **일반 규칙** — 로그인 셸 계정의 `~/.ssh`·`~/.aws` 안 파일 열람, 서비스 필수 `EnvironmentFile` 열람(`secret-files`) + `authorized_keys`·`~/.ssh` 만들기·`/etc/ld.so.preload`·`/etc/cron.d`·사용자 crontab 변경(`persistence`, crontab은 사용자 추가). 계정이 서버마다 달라 규칙은 그 서버 계정에서 생성(`audit/account-rules.sh`, 꺼진 디코이 디스크도)
  - 근거: 미끼마다 규칙을 두면 root를 딴 공격자가 `auditctl -l` 한 줄로 미끼 위치를 안다 — Illusive가 엔드포인트에 감시를 두지 않는 이유와 같은 문제. 일반 규칙이면 미끼가 지목되지 않고 진짜 자격증명 탐색도 잡힘
  - 대가: 진짜 파일 열람도 경보 → 11/30. 첫 실측: SSM 에이전트가 `/root/.aws/credentials`를 약 30초마다 읽음(로컬 랩 전용 파일 — EC2 11/28 확인), ssh가 `~/.ssh/config`·키를 읽음
  - 알게 된 것: `exe!=`는 `auditctl -l`에 `exe=`로 보임(반대 뜻으로 읽힘) → 거르기는 데몬에서. `auditctl -l`은 path·dir 규칙을 `-w` 형식으로 보여 줌

### 6. sshd·접속 흔적
- **인증**: 비밀번호 인증 끔(EC2 클라우드 이미지 기본값과 같게 — debootstrap 기본은 비밀번호를 받아 단서였음, 11/22)
- **호스트 키**: 재구축 서사("옛 서버의 호스트 키를 rsync -a로 옮김") → 키 파일 시각을 첫 구축 시각(2024-06-12)으로
- **LogLevel VERBOSE**: retired 미끼 키 사용 탐지에 필요 — 공통 베이스에 넣음(`servers/base/ssh/50-loglevel.conf`)
- **사고와 규칙**(11/23): 랩 VM을 VM 안에서 재부팅 → cloud-init이 seed를 못 찾아 새 인스턴스로 보고 app-01 호스트 키를 다시 만듦 → **랩 VM 재부팅은 `lab.sh reboot`로만**

### 7. 회사 서사
- **회사**: 모아예약(가상) — 소규모 매장 예약 SaaS. 백업을 서버(db-backup-01, rsync)에서 S3(IAM 역할)로 옮긴 뒤 옛 서버와 옛 키(`backup-legacy`)를 정리하지 않음
- **시간표**: 운영 시작 2024-06(원래 2024-03이었으나 Ubuntu 24.04 출시 2024-04-25와 충돌, 11/22 수정) → S3 전환 2025-09 → **2026-11 서버 일괄 재구축**(새 AMI, 홈·데이터·설정·호스트 키를 rsync -a로 이전)
  - 고민: 오래 운영된 서버를 진짜로 만들기(병행 세션의 "시계 되돌린 골든 디스크") / 재구축 서사
  - 선택: **재구축 서사**(사용자 결정) — 시계를 되돌려도 EC2의 IMDS 시작 시각은 못 바꿈. 한계: 오래 운영된 정상 서버를 기간 안에 못 만듦
- **이름 규칙**: 버킷 `moayeyak-db-backup-<난수6>`, 웹 계정 `deploy`, 디코이 계정 `backup`, 미끼 DB 계정 `report_ro`·`sync_svc`, 옛 IAM 사용자 `backup-legacy`(권한 없음), 현재 역할 `backup-writer`, 커밋 작성자 가상 2명(`@moayeyak.example`)
- **서버에 올라가는 코드·이름에 프로젝트 용어 금지**(경보 데몬 이름도 회사 도구처럼 `moa-notify`)
- **투영 디코이의 서사**(11/22~23): stg-01 = 옛 스테이징(2025-05-12 마지막 배포), dev-01 = 옛 개발 서버(2024-09-02 이서연 합류 때 구축 ~ 2025-05-12, 개발 DB = 그날 운영 사본, 다른 서버 흔적은 git remote·known_hosts만 — 새 자격증명은 안 만듦)

### 8. 디코이 db-backup-01(깊이 — 자체 설계, 항상 켬)
- **5432 서비스**
  - 고민: 파이썬 더미 리스너 / 진짜 PostgreSQL
  - 선택: **진짜 PostgreSQL 16 + `log_connections`**(11/20) — 흉내 낸 프로토콜의 응답 차이 단서(Vetterl & Clayton 2018)와 "디코이 전용 프로세스" 단서가 함께 사라짐. 같은 로그 설정을 app-01에도(CIS 권고)
  - 미끼 DB 계정은 만들지 않음 → 로그인은 실패하고 로그에 남음. 경보는 **모든 접속**. 서버에 미끼 이름 목록을 두지 않음(공격자가 읽을 수 있으므로)
- **옮겨 온 데이터**(11/22): `backup` 계정·히스토리·덤프 45개(최근 30 + 매월 첫, PG 버전·`\restrict`를 Launchpad 배포 이력대로)·rrsync 키·복원 DB·주석 처리된 cron. 사용 흔적은 S3 전환 시점까지만 쌓이고 멈춘 모습
- **IP**: 다중 주소(보조 IP 3개) → 투영으로 바꾸며 **IP 1개**(11/22)
- **분류**(11/23): "진짜 OS로 만든 고상호작용 디코이"는 특정 벤더 기술이 아님 → 벤더 스위치 대상에서 빼고 항상 켬

### 9. 미끼(Illusive 맥락 기반 배포, US10382483)
- **함정 T1~T6**: T1 `.env`의 꺼진 기능 DB URL, T2 ssh config + 미끼 키, T3 bash 히스토리(T2로 유도), T4 잊힌 tmux 세션의 ssh-agent 키(메모리에만), T5 대기 중 동기화 서비스의 환경변수, T6 `~/.aws/credentials [backup-legacy]`. T7(공개 `.env`)은 12/2 이후 실험
- **배치 방식**
  - 고민: 미리 정한 위치에 손으로 / 서버 맥락을 보고 규칙으로
  - 선택: **맥락 기반 엔진**(`baits/`, 11/22) — 수집(값은 안 읽음) → 규칙(유형 8개) → 적용(표시 없음·시각 보존) → 검증(드리프트 = 경보 + 복구) → 교체(옛 ID는 retired로 남겨 계속 감시) → 회수. 레지스트리로 관리, 배포는 손이 아닌 Ansible/SSM(변경 C)
  - 근거: 벤더 원문(맥락에 맞는 미끼가 진짜처럼 보임). 미끼는 **진짜로 쓰인 서버**에서만 성립 → web-01 deploy 흔적·git 이력·app-01 PG 실제 연결을 먼저 만듦
- **제약**: app-01 postgres의 옛 rsync 개인키는 S3 전환 때 지웠다(사용자 결정) → T1~T6 밖의 새 미끼를 만들지 않음
- **비밀값**: 미끼 실제 값은 저장소에 넣지 않고 배포 때 주입. 레지스트리는 로컬(커밋 안 함), AWS에선 비공개 운영 버킷에도 올림

### 10. 트랩 서버 중계(Illusive, US10404747)
- 운영 서버(EDH)의 **안 쓰는 포트** → 터널 → 팜의 트랩(그 서버의 주소·hostname을 가진 진짜 Redis/nginx). 역할 규칙: DB 서버 → Redis 6379, 웹 서버 → 관리 8080
- **주소 변환**
  - 고민: masquerade / 주소 그대로
  - 선택: **주소 변환 없는 이중 DNAT**(11/22) — masquerade하니 Redis `CLIENT LIST`가 `addr=EDH 자신`·`laddr=트랩 내부`를 보여 중계가 드러남. 서비스는 자기·상대 주소를 말한다
  - 정책 규칙(ip rule)은 운영 서버에 쓰지 않음 — local 규칙을 옮겼다가 networkd 재시작에 운영 서버가 먹통(11/22)
- **양보**: 실제 프로그램이 그 포트를 쓰기 시작하면 넘기기를 멈춤(특허의 충돌 회피). 1초 주기 확인 — bind 순간을 잡는 벤더 에이전트보다 1초 틈이 남음(한계)
- **cache_hint**: 활성 트랩 포트만 가리키는 미끼(같은 특허)
- **L3 단서 제거**(11/23): 같은 서버인데 22번은 TTL 64, 넘긴 포트는 62 → 포워딩 홉마다 TTL +1(양방향)

### 11. 연결 테이블 미끼(Attivo, US10375110 — 벤더 문서의 Illusive 귀속을 정정)
- 공격자는 `netstat`·`ss`·`ip neigh`로 다음 표적을 고름 → T5 report-sync가 디코이 5432에 **핸드셰이크만 한 연결**을 무작위 간격으로 유지
- **오탐 문제**: 미끼 연결도 공격자도 같은 web-01에서 옴 → 출발지로 못 가름 → 벤더처럼 **페이로드로 가름**: 디코이 앞 투명 관문(TPROXY) — 페이로드 없는 연결은 조용히, 첫 바이트가 오면 경보 + PG로(진짜 출발지)
- 한계: 클라이언트가 먼저 말하는 프로토콜(PG·HTTP·Redis)에만 됨(SSH는 서버가 먼저 말함)
- **두 기술의 분리**(11/23): report-sync 하나가 미끼 계정(Illusive T5)과 연결(Attivo)을 같이 실어 스위치가 엉킴 → 4가지 조합으로 분리, 디코이 이름 풀이는 두 기술이 공유

### 12. 투영(Acalvio — 센서 + 중앙 팜 + 터널)
- **L2 / L3**
  - 고민: 벤더 원본처럼 L2 브리지 / L3
  - 선택: **L3**(11/22~23) — VPC엔 L2 브로드캐스트 도메인이 없음(ARP는 하이퍼바이저, 패킷은 그 IP를 가진 ENI로만). DHCP·NetBIOS 같은 브로드캐스트 발견은 VPC가 원래 전달하지 않아 단서가 아님(실측)
  - 원본이 L2인 이유: 온프레미스 VLAN을 팜까지 브리지하면 디코이가 그 구간의 진짜 L2 이웃이 됨(학습 로그)
- **센서**: 투영 주소를 **센서 자신의 주소로 두지 않음**(fail-safe — local 규칙을 옮길 필요 없음), WireGuard로 출발지 그대로 팜에. **디코이 하나 = NIC(ENI) 하나** — 여러 디코이가 같은 MAC으로 ARP 캐시에 묶이면 단서(11/23 실측), 디코이 NIC MAC = 투영 NIC MAC
- **터널이 남기는 흔적**(11/23 공격자 시점 실측): TTL 62, SYN-ACK MSS 1340, DF 1472 ping 소실, traceroute 무응답 → **TTL 홉 보정 + 터널 MTU = 구간 MTU(바깥은 IP 단편화) + MSS 조정 제거**. 장애를 고치려고 넣은 MSS 조정 자체가 단서였다
- **응답 경로**: 터널 수명 주기에 묶음(wg-quick PostUp) — 시작 스크립트에 두면 터널보다 먼저 돌아 경로표가 비고 응답이 LAN으로 새서 SSH 키 교환이 멈췄다(11/23). 터널이 없으면 응답을 버림(fail-closed, `unreachable` 예비 경로)
- **게이트웨이 .1**: 팜 자신의 주소로 두지 않음 — 두면 LAN에서 진짜 라우터의 ARP를 가로챔(11/23 구간 분리 때 발견) → 링크 로컬 + proxy ARP, `arp_ignore=1`
- **탐지 위치**(11/23 특허 원문 US9756075·US9836512): 디코이 망은 "격리되고 면밀히 감시", "디코이에 대한 모든 접근은 자동으로 의심" — **탐지는 디코이 밖(팜)**. 구현은 11/25

### 13. 팜 디코이의 형태
- 고민: A 컨테이너(systemd-nspawn) 유지 / B 팜 안 KVM VM(벤더 방식) / C 디코이마다 EC2
- 선택: **B — KVM VM**(11/23 사용자) — 컨테이너는 `systemd-detect-virt` = systemd-nspawn, auditd 불가. C는 VPC에서 투영 주소를 디코이 OS에 따로 얹어야 해 새 단서
- **팜이 VM이면 중첩**: 로컬 3중 중첩(Hyper-V → WSL2 → farm VM → 디코이)에서 게스트 메모리 손상(Oops·soft lockup·panic — balloon 끔·vCPU 1로도 재현) → 로컬 팜 = **WSL2 자신**(1단, AWS metal 팜과 같은 구조). AWS 팜 = metal 또는 중첩 지원 인스턴스(C8i·M8i·R8i — 서울 리전 확인 필요)
- **트랩은 아직 컨테이너**(결정 B를 트랩까지 넓히는 일은 남음)

### 14. 블렌딩(Acalvio "주변과 섞이게" — AI 대신 규칙, `baits/blend.py`)
- **구간**: 그 역할과 같은 계층(웹·데이터 — 도는 프로세스로 판정) 서버가 사는 서브넷 → stg-01은 웹 옆(pub), dev-01은 DB 옆(int)
- **이름·주소**: 이웃 이름 규칙(`역할-NN`), 그 구간 회사 서버 번호 다음 빈 번호(나중에 추가된 서버처럼), 예약 주소 제외
- **패치 수준**(11/23, 가장 오래 걸린 결정)
  - 고민: 최신으로 full-upgrade / 시각 하나의 스냅숏 / **이웃이 밟은 이력 재현**
  - 선택: **이력 재현** — 같은 이미지 serial → cloud-init이 저장소 파일 생성 → 역할 패키지 설치 → 공통 베이스 → unattended-upgrade → (이웃이 직접 했으면) full-upgrade. 저장소별 스냅숏(일반 = 이웃의 마지막 apt 작업, 보안 = 마지막 unattended)을 빌드 동안만
  - 근거: 최신으로 올리면 디코이만 커널 151(이웃 149). 시각 하나로 찍으면 설치된 커널 목록이 달라짐(이웃은 147·149·151). 진짜 서버도 full-upgrade(11/23 사용자)한 뒤 그 이력을 따라감
- **메모리**: 같은 구간 진짜 서버와 같게(`free -m`으로 바로 보임)
- **빌드 뒤 업데이트(재블렌딩, 11/23)**
  - 고민: 그대로 둠(이웃과 점점 벌어짐) / 주기적으로 다시 만듦(새 호스트 키·파일 시각 = 단서) / 팜이 밀어 넣음(이웃에 없는 흔적) / **디코이가 직접 업데이트하되 시점은 팜이 고정**
  - 선택: **시점 고정 apt 미러** — 디코이는 이웃과 같은 unattended-upgrades로 업데이트, 팜 미러가 이웃 시점의 스냅숏만 돌려줌. `engine.py reblend`가 이웃 시점이 바뀌면 값만 바꿈
  - 근거: 업데이트 흔적(dpkg·apt 로그, unattended 로그)이 이웃과 같은 모양으로 쌓임. 바깥 길은 Ubuntu 저장소 경로만(403) — 디코이가 공격자의 인터넷 통로가 되지 않음
  - 한계: 이웃의 손 full-upgrade는 따라가지 않음(경고만)

### 15. 디코이를 만드는 공정
- **원칙**(11/23): 만드는 과정이 디코이에 흔적으로 남으면 안 됨 — 벤더가 "골든 이미지에서 찍어낸다"고 하는 이유
- 1단계: **공식 클라우드 이미지 + cloud-init 첫 부팅**(EC2 user-data 세팅과 같은 모양, 로그인 세션 아님 → 감사·sudo 기록 없음). 빌드 재료는 `/var/tmp`(`/run`은 noexec), 공통 베이스는 진짜 서버처럼 `/tmp/tmp.XXXX`에서
- 2단계: **VM을 끈 디스크에 비부팅 nspawn**으로 역할 서사(파일 시각·DB 복원) — 게스트 커널이 안 돌아 게스트 로그에 안 남음
- 3단계: **봉인** — user-data를 기본형으로, cloud-init 캐시 삭제(instance-id는 유지 → 호스트 키 재생성 없음)
- seed는 ISO 대신 디스크 안(`/var/lib/cloud/seed/nocloud`) — ISO면 CD-ROM 2개·cidata 흔적
- 디코이 안 **moa-notify**: 회사 표준 구성 그대로(같은 구간 진짜 서버 설정 모양, 트랩 중계 끔). 탐지 판단은 팜이 함

### 16. 경보(moa-notify — 자체 제작, 항상 켬)
- 파이썬 표준 라이브러리만, **세 서버 + 모든 디코이 공통**(디코이에만 있으면 단서). 로그를 따라 읽다가 웹훅으로(Discord/Slack/json), 1분 한도
- 감시: PostgreSQL 접속(T1·T5), 트랩 중계(ports), 페이로드 관문(gate)
- **실패해도 감시는 멈추지 않음**(11/23): 웹훅 주소가 채워지지 않은 템플릿 값이라 경보 순간 데몬이 죽던 결함 수정
- 한계: 공격자가 root를 얻으면 에이전트를 끌 수 있음 → 그 전에 경보가 나가는지가 검증 포인트. 투영 디코이는 팜에서 탐지(디코이 밖)
- **목적지 탐지**(11/23 밤): 디코이 SSH 감시(접속 하나 = 경보 하나, 시도한 키 지문 포함 — 지문 → 미끼 대응은 서버 밖 `whois`, 서버엔 미끼 목록을 두지 않음), 실패한 키도 남기려고 공통 `LogLevel VERBOSE`
- **투영 디코이의 탐지 위치**
  - 고민: 디코이 안 moa-notify / 팜(디코이 밖)
  - 선택: **팜** — relay에서 디코이로 가는 새 연결을 nft로 기록 → 팜 경보 데몬. 디코이 안 데몬은 회사 표준 구성으로만(바깥 길이 없어 경보를 못 보냄 — 바깥 길을 열면 공격자도 씀)
  - 근거: Acalvio 특허(디코이 망은 "면밀히 감시", "모든 접근은 의심"), 공격자가 디코이를 장악해도 끌 수 없음
- **경보 수신**: 세 서버 웹훅을 환경 프로필 값 하나로 통일, 로컬은 호스트 수신기. 탐지 검사(`detect.py`)가 경로 5개를 실제로 건드려 도착 시간을 잼 — 모두 1.4초 이내(기준 60초)
- 관리 접속 소음(로컬 랩의 검사 도구 로그인)은 지금은 울리게 두고 11/30 오탐 단계에서(사용자)

- **감사(audit, 11/23)**: auditd 기록에서 `secret-files`·`persistence` 키 사건을 알림(프로세스·부모·auid·명령줄 포함 — 11/27 상관분석 재료). 거르는 것: 규칙 적재, 디렉터리 열기, sshd의 사전 인증 authorized_keys 읽기, 같은 프로세스·같은 파일 30초 안 반복. 모든 서버·디코이 켬(자체 설계)

### 17. 벤더 기술 스위치(11/23 사용자 원칙)
- **원칙**: 끄면 그 기술의 방식이 환경에서 전부 사라져야 함(파일·커널 규칙·실행 중 프로세스·이름 풀이까지). 특정 벤더와 상관없는 자체 설계는 항상 켬
- 스위치: `breadcrumbs`(Illusive 미끼) · `trap`(Illusive 트랩 + cache_hint) · `conntable`(Attivo) · `projection`(Acalvio). 끄면 고유 ID를 유지한 채 paused, 켜면 같은 ID·같은 MAC으로
- 근거: 기술이 있을 때와 없을 때 공격자 반응을 같은 환경에서 비교하려면

### 18. 검증(무엇을 "같다"로 볼 것인가)
- **진정성 검증 세트**(11/22): 자동 층(봇 — 직전 Cowrie 관측 근거 S1~S4·E)과 사람 층(시멘틱 A~D·F) 44개 항목
- **검사 3겹**(11/23): ① 정적(`static.sh` — 코드에 환경 주소 금지, local 규칙 이동 금지, 단위 테스트) ② 경로 단언(설계한 경로가 각 홉 커널 경로표에서 그 장치로 가는가) ③ 공격자 시점·디코이 안쪽
- **기대값을 박지 않는다**: `ttl=64`·`kvm` 대신 "디코이 = 같은 환경의 진짜 서버"를 그 자리에서 비교(same·samehost) → AWS에서도 같은 명세가 9001·amazon과 비교
- **스위치 검사**: 켜면 있어야, 끄면 없어야(`features.spec`)
- **측정 도구도 서버를 오염시킴**(11/22): 용어 목록을 명령 인자로 넘겨 auditd에 기록 → 셸 내장으로. 디코이 안쪽 검사는 디코이 auth.log에 측정 로그인을 남김(측정 흔적으로 기록)

### 19. 로컬 랩 ↔ AWS(11/23 사용자: 로컬 검증이 AWS에서 깨지지 않게)
- **같은 코드, 차이는 환경 프로필 한 곳**(`infra/env/local.yml`·`aws.yml`, 코드에 환경 분기 금지). 렌더 누락은 프로필 해시로 막음
- 로컬 전용 장치: router VM(VPC 라우터 흉내), lab.sh, apt 캐시, VM의 `01-lab-proxy`, 센서 NIC 링크 로컬
- **로컬로 못 보는 것 = AWS 첫날 목록**: EC2 하드웨어 모양(detect-virt `amazon`·NVMe·ENA), IMDS 흉내·Ec2 데이터소스, ENI 투영 주소 전달, MTU 9001 단편화, metal/중첩 안정성
- **WSL2 = 사용자 작업 환경**: 부팅 자동 시작 없음(`wsl --shutdown`이 완전 복구), 팜이 만든 것만 지움, 홈 디렉터리 와일드카드 삭제 금지, 복구 안내 문서

### 20. 일하는 방식
- 결정은 만들기 전에 근거를 붙여 한 번에 묻는다. 벤더 원문 먼저, 공격자 시점 검사 먼저, 기능마다 학습 로그(질문 → 해본 것 → 막힌 지점 → 벤더 설계에 대해 알게 된 것)
- 마감(12/4)을 넘기면 기간이 아니라 범위를 줄인다(드롭 기준). 계획은 동결
- 11/23의 교훈: 확인 안 한 가정으로 쓰고 10분짜리 빌드로 검증하면 시간이 녹는다 → 같은 버전의 man 페이지·소스로 먼저 확인, 생성될 스크립트는 VM 전에 `sh -n`, 재부팅·재빌드는 모아서 최소로

### 21. 아직 남은 한계(정직하게)
- 오래 운영된 서버의 흔적(재구축 서사로 대신), IMDS 시작 시각
- 디코이 /proc/meminfo 4kB 차이(NIC 수), 디코이 감사 로그에 구축 당일 기록, 진짜 랩 VM의 옛 cloud-init 인스턴스 디렉터리 여러 개
- 투영 디코이는 빌드 뒤 인터넷이 없음(시점 고정 미러만) → 손으로 한 업데이트는 이웃과 벌어짐
- 양보의 1초 틈(트랩), SSH 같은 서버 선발화 프로토콜은 페이로드 관문 불가
- web-01은 평소 내 IP에만 공개(NAT 대신 보안 그룹 격리였던 한계는 12/3 NAT 전환으로 해소)
- 12/3~4 실전에서 드러난 빈틈은 `docs/projects/01-environment.md` "다시 설계할 것"
- app-01 SSH 호스트 키가 11/23 사고로 재생성됨(시각만 복구)

### 22. 기술 고르기 — 무엇을 왜 골랐고, 무엇을 왜 안 골랐나(11/23 정리)
| 기술(벤더) | 선택 | 이유 |
|---|---|---|
| 맥락 기반 미끼 배포(Illusive US10382483) | ✅ | 디셉션의 첫 문제는 "미끼를 어디에 놓아야 그 서버답나"(문제 1·4). 서버 맥락(계정·히스토리·서비스 환경 파일)을 읽고 자리를 정하는 방식이 리눅스 서버에 그대로 옮겨짐. 에이전트 없이 배포 채널(Ansible→SSM)만 있으면 됨 |
| 트랩 서버 중계(Illusive US10404747) | ✅ | 운영 서버의 빈 포트를 두드리는 정찰을 잡는 가장 싼 방법. 서버마다 디코이를 띄우지 않고 터널로 트랩 하나에 모음 |
| 연결 테이블 미끼(Attivo US10375110) | ✅ | 침투자가 가장 먼저 보는 `ss`·ARP에 디코이가 "살아 있는 연결"로 보이게 함. 페이로드가 오면 공격자 — 오탐이 구조적으로 적음 |
| 실제 OS 디코이(Attivo·Illusive·Zscaler RDP) | ✅ db-backup-01 | 직전 Cowrie 프로젝트의 한계(에뮬레이션은 셸 동작으로 들킴)를 넘는 것이 이 프로젝트의 출발점 |
| 중앙 팜 + 센서 투영(Acalvio) | ✅ | 디코이를 늘릴 때 구간마다 서버를 두지 않는 구조. VPC에선 L2가 없어 L3로 — 이 차이 자체가 배울 거리 |
| 규칙 기반 블렌딩(Acalvio·Hologram의 AI 대신) | ✅ 규칙으로 | AI 블렌딩은 학습 데이터·근거 설명이 안 됨. 이웃의 이름·구간·패치 이력·메모리를 규칙으로 따라가면 왜 그 값인지 설명 가능 |
| 클라우드 허니토큰(Canary·Acalvio) | ✅ 11/28 | AWS 장기 키 방치는 실제 침해의 흔한 패턴(위생 실패). CloudTrail 지연(구조적 한계)을 직접 재는 것이 목적 |
| 출발지 포렌식(Illusive) | ✅ 11/27 | 원청 대응자에게 가장 급한 정보 = "어느 진짜 서버가 털렸나" |
| 디코이 행동 기록(Attivo·IllusionBLACK) | ✅ 11/27 | 로그인 경보 다음에 "무엇을 했나". 공통 user-cmd 규칙으로 디코이 전용 흔적 없이 |
| tar-pit(Illusive) | ✅ 구현(일부) | 포렌식 수집 시간을 벌기 위한 보조 — PG `auth_delay` + 팜 연결 tar-pit(`vendor.md` B부) |
| 자동 격리(Zscaler) | ✅ 12/1 | 오탐 0 미끼 유형에만 의미 — 오탐 분석 뒤에만 정할 수 있음 |
| 노출 제거 ASM(Illusive)·ADAssessor(Attivo) | ✅ 12/1 탐색·분류만 | 디셉션 전에 실제 노출을 없애는 것이 먼저라는 원칙만 시나리오 전 점검으로 |
| AD 응답 조작(ADSecure) | ❌ | 환경에 Windows AD가 없음(리눅스 SaaS). 대비로만 언급 |
| 연결 전환(Deflect, Attivo) | ✅ 12/2 구현 | AD 기능이 아님(11/27 정정 — 예전엔 ADSecure와 묶어 ❌). 벤더 원문 확인 후 구현 |
| 에뮬레이션 대량 디코이(MirageMaker) | ❌ | 직전 프로젝트에서 에뮬레이션이 들키는 것을 이미 봄. 넓이는 투영으로 |
| AI 자동 배치·동적 생성(Acalvio) | ❌ | 근거를 설명할 수 없는 배치는 "근거를 갖고 정한다"는 원칙과 충돌 → 규칙으로 대신 |
| 기존 EDR·ZTNA 에이전트로 미끼 배포(S1·Zscaler) | ❌ | 그런 에이전트가 없음. 대신 회사에 원래 있을 관리 채널(SSM/Ansible) |
| 디코이 안 은닉 감시(Illusive 루트킷) | ❌ | 숨기는 대신 "모든 서버에 같은 감시"(변경 A)를 골랐음 — 숨긴 감시는 찾히면 디코이 확정 |
| HASSH 행위자 묶기 | ❌ | 실제 OpenSSH는 HASSH를 남기지 않음(패킷 분석기 별도) |
| `~/.git-credentials` 미끼 | ❌(11/19) | 이 회사 서사에 HTTPS git 자격증명을 쓰는 서버가 없음 |
| LLM 허니팟·T-Pot | ❌ | 탐지 기술이 아니라 관찰 플랫폼 — 목표(벤더 기능 구현·검증)와 다름 |

### 23. 미끼 자리의 근거 — "왜 거기 있고, 왜 말이 되나"(11/23 점검·수정)
| 미끼 | 자리 | 말이 되는 이유(서사) | 점검에서 고친 것 |
|---|---|---|---|
| T1 | web-01 `/srv/app/.env` `REPORT_DB_URL`(계정 이름은 엔진이 후보에서 고름 — 11/23 로컬 `rpt_ro`, 12/3 AWS `report_ro`) + `REPORT_ENABLED=false` | git log 2024-07-08 "월간 매장 리포트: 백업 서버 DB 사본에서 집계" → 2025-09-15 "월간 리포트 끔: S3로 옮겨 사본이 더 갱신되지 않음". 플래그만 끄고 주소는 남김 | — |
| T2 | web-01 deploy `~/.ssh/config`·`id_ed25519_backup` → `backup@db-backup-01` | 리포트를 만들던 때(2024-07-02) 사본 상태를 보러 만든 키. 히스토리의 `ssh db-backup-01 'ls -lh /backup/dumps'`와 이어짐 | 키·config·known_hosts가 **같은 초**(스크립트 티) → ssh-keygen → 백업 서버 등록(+40초) → config(+95초) → 첫 접속 known_hosts(+128초). `~/.ssh` 시각 = 첫 접속(오늘이던 것 수정) |
| T3 | web-01 deploy `.bash_history` 60% 지점 | 위 확인 작업의 기록. 끝에 두면 "최근에 썼다"가 되어 방치 서사와 충돌 | 스위치 끄고 켜기 때 잘못된 위치(끝)로 들어가 있던 것 → 다시 60% 지점 |
| T4 | web-01 deploy 잊힌 tmux 세션의 ssh-agent | 이서연이 2025-02-17 만든 백업 확인용 키 파일이 남아 있다가, 세션에서 에이전트에 올린 뒤 파일만 지움(키는 메모리에만). 백업 서버 등록일 2025-02-17(S3 전환 전) | `ssh-add /tmp/.k<난수> && rm` → 사람답지 않음 + 세션이 죽을 때마다 그 줄이 히스토리에 **11번** 쌓임 → `ssh-add ~/.ssh/id_ed25519_tmp`·`rm`으로, 세션 셸은 기록 파일을 안 씀(앞 공백 줄 + 화면·스크롤백 지움), 쌓인 줄 제거 |
| T5 | web-01 `report-sync` 서비스 환경변수(`sync_svc`) + 상시 연결(Attivo) | 같은 리포트 기능의 집계 갱신 작업. 꺼져도 서비스는 계속 돌고(정리 안 함), 방화벽 유휴 끊김 때문에 연결을 미리 잡아 두는 수정(2024-07-09) | "꺼지면 연결만 유지한다" 같은 사람이 안 쓸 주석 → 집계 갱신·keepalive 이유로, 스크립트 시각을 그 수정일로 |
| T6 | app-01 postgres `~/.aws/credentials [backup-legacy]` | 백업 cron이 postgres 계정에서 aws를 부름. 2025-09-15 S3로 옮기며 처음엔 키로 올림 → 다음 날 역할로 바꾸며 키를 지우지 않고 프로필 이름만 바꿈 | 파일 시각 **2024-06-12**(S3 이전 1년 3개월 전 — 말이 안 됨) → 2025-09-16 10:36(같은 날 bin·.ssh 정리 10:38과 맞음) |
| 트랩 | app-01:6379(redis), web-01:8080 | `.env` 주석 "세션 저장소를 Redis로 옮기려다 보류(2024-10)" → app-01에 띄워 둔 redis. 8080은 정찰 스캔용 | 한계(그대로): 그 서버 안에서 `ss -ltn`엔 리스너가 없음(중계 구조의 본질) |
| 디코이 쪽 | db-backup-01 `/backup/.ssh/authorized_keys` | app-01 rsync 키(`from=`·rrsync 제한) + deploy 키 2개 | 파일 시각 2024-06-12(2024-07 키가 들었는데) → 키 등록 시각으로(앞으로만). `from="10.0.2.20"`(구간 분리 전 옛 주소, 손으로 친 값) → 지금 app-01 주소 |
- 같이 고친 배포 흔적: 미끼 적용기가 임시 파일을 `/root`에 만들어 매번 `/root` 시각이 오늘로 → `/run`(tmpfs). 파일 새로 만들기·지우기·바꿔치기 때 상위 디렉터리 시각 보존(바꿔치기는 시각을 **임시 파일 만들기 전에** 재야 함 — 전에는 이미 바뀐 값을 "되돌렸다"). 확인: 스위치 끄고 켜기 전후 시각·히스토리 차이 0
- 남은 질문(사용자 결정): IAM 사용자 이름 `backup-legacy` — 프로필 이름은 "역할로 바꾸며 이름을 바꿈"으로 설명되지만, AWS IAM 사용자를 처음부터 legacy로 만들진 않는다. 11/28 만들 때 이름(예: `backup-s3`)을 바꿀지 → 이름은 `backup-legacy` 그대로 만듦(Terraform `iam-backup`)

---

# C부 · 로컬↔AWS 대응

원래 문서: `local-aws-parity.md`

## 로컬 ↔ AWS 대응 — 로컬 검증이 AWS에서 깨지지 않게 (11/23 사용자 결정)

목표: **로컬에서 통과한 것이 AWS에서도 통과한다.** 그러려고 로컬은 AWS 구조의 축소판으로 두고, 차이는 환경 프로필 한 곳에만 둔다.

### 1. 원칙
1. **같은 코드, 같은 순서.** 팜·센서·디코이·미끼 엔진·검사는 한 벌. 코드 안에 로컬 분기(`if local`)를 두지 않는다
2. **차이는 환경 프로필 하나(`infra/env/<환경>.yml`)에만.** 주소·MTU·터널 엔드포인트·하드웨어 모양·apt 프록시·부팅 자동 시작 여부. 값마다 왜 다른지 적는다
3. **로컬로 검증 못 하는 것은 목록으로**(4절) — AWS 첫날 검사 항목. "로컬에서 됐다"를 AWS 근거로 쓰지 않는다
4. **검사 기대값은 같은 환경의 진짜 서버에서 그때 잰다**(TTL·MTU·detect-virt·커널 등). 주소는 인벤토리·레지스트리에서 만든다 — 손으로 박은 값 금지
5. 로컬 팜(WSL2)은 사용자 작업 환경 — 부팅 자동 시작 없음, 팜이 만든 것만 지움(`docs/operations.md` B부)

### 2. 대응표
| 구성 | AWS | 로컬 | 코드 | 차이(프로필 값) |
|---|---|---|---|---|
| 팜 | 한 OS가 KVM + 터널·라우팅: metal **또는** 중첩 지원 인스턴스(C8i·M8i·R8i, 3절) | **WSL2 자체**(Ubuntu 24.04, KVM + 터널·라우팅) | 같음 | 커널(WSL2), 부팅 자동 시작 없음, Docker 공존 |
| 디코이 VM | 팜 위 KVM | WSL2 위 KVM(다른 랩 VM과 같은 단계) | 같음(guest.sh) | 하드웨어 모양: aws = EC2처럼, local = 랩 VM처럼 |
| 센서 | t3.small, 디코이마다 ENI(주 IP = 투영 주소) | VM, 구간마다 NIC(proxy ARP) | 같음 | NIC 이름·게이트웨이 |
| 터널 엔드포인트 | 팜 서브넷 주소 | 10.0.2.2(VM에서 본 WSL2) | 같음 | 주소 |
| 서브넷·라우터 | VPC(암묵적 라우터, TTL 안 줄임) | LAN 2개 + router VM(TTL 보정) | 로컬 전용 장치 | 로컬에만 |
| MTU | 9001 | 1500 | 같음(구간 MTU를 읽음) | 자동 |
| IMDS | 진짜 서버: AWS / 디코이: 팜이 흉내 | 없음 | 12/1 구현(`servers/hosts/farm/guest/meta.py`, `infra/aws/guest_meta.py`) | AWS에서만 의미 |
| 로컬 VM에만 손으로 둔 파일 | 없음(에이전트는 IAM 역할) | `/root/.aws` CloudWatch onPremise용 예시 키(infra/loadtest/README.md) | 같음 | `guest.mirror_files` — 빌드 때 진짜 서버에서 그대로 복사(11/23: 없어서 디코이 공통 베이스 실패) |
| 디코이 출발 이미지·패치 | 서버 AMI serial + 이웃의 apt·unattended 시점 | 랩 VM이 쓴 이미지 파일 + 같은 시점 | 같음 | `guest.base_image`, 스냅숏은 블렌딩이 이웃에서 잼 |

### 3. 조사(11/23) — 로컬로 못 보는 것의 가장 가까운 근거
- **EC2 중첩 가상화**: 2026년 초부터 Intel 8세대(C8i·M8i·R8i)에서 공식 지원, KVM·Hyper-V를 L1으로 명시, 추가 요금 없음, 시작 때 CPU 옵션 `NestedVirtualization=enabled`. 성능 민감하면 여전히 metal 권장. 7세대 확대·리전은 2차 출처 → **서울 리전 제공 여부를 AWS 문서로 확인할 것**
  ([InfoQ](https://www.infoq.com/news/2026/03/aws-ec2-nested-virtualization/), [Techzine](https://www.techzine.eu/news/infrastructure/138831/aws-expands-ec2-with-support-for-nested-virtualization/), [AWS Builder](https://builder.aws.com/content/3F3SMtAj6AQCMtLl6hkoLaIVw7O/ditch-the-bare-metal-android-emulation-on-ec2-with-nested-virtualization))
- **detect-virt `amazon`**: systemd는 DMI 제조사 "Amazon EC2" → `amazon`, VM과 metal 구분은 SMBIOS BIOS 특성(가상 머신 비트) — QEMU `-smbios`로 어디까지 맞는지는 실험 필요
  ([systemd 패치](https://git.almalinux.org/rpms/systemd/src/branch/c8s/0848-virt-detect-Amazon-EC2-Nitro-instance.patch), [BIOS 특성 패치](https://git.centos.org/rpms/systemd/raw/28136447b1b4b19552145c094ba06228252cb4fe/f/SOURCES/0852-Use-BIOS-characteristics-to-distinguish-EC2-bare-met.patch), [man](https://man.archlinux.org/man/systemd-detect-virt.1.en))
- **IMDS 흉내**: AWS 공식 [amazon-ec2-metadata-mock](https://www.github.com/aws/amazon-ec2-metadata-mock/releases?page=3)(IMDSv1·v2), cloud-init에도 [mock-meta.py](https://sources.debian.org/src/cloud-init/25.3-2/tools/mock-meta.py). cloud-init Ec2 데이터소스는 플랫폼이 AWS로 판정돼야 IMDSv2(`latest/api/token`, `X-aws-ec2-metadata-token`)를 씀 → DMI 흉내와 묶임
  ([DataSourceEc2.py](https://sources.debian.org/src/cloud-init/25.3-2/cloudinit/sources/DataSourceEc2.py), [문서](https://docs.cloud-init.io/en/26.1/_sources/reference/datasources/ec2.rst.txt))
- **MTU 9001 위 WireGuard**: VPC 안은 9001, 바깥(IGW)은 1500, PMTUD는 보장 안 됨. WireGuard 바깥 UDP 단편화는 성능이 크게 떨어진다는 보고 — 디코이 트래픽은 적어 감수(터널 MTU를 낮추면 MSS 단서가 다시 생김, 11/23 학습 로그)
  ([AWS MTU](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-mtu.html), [AWS 블로그(MSS·PMTUD)](https://aws.amazon.com/ko/blogs/tech/aws-mtu-mss-pmtud/), [Cilium 이슈](https://github.com/cilium/cilium/issues/28413))

### 4. 로컬로 검증 못 하는 것 = AWS 첫날 검사
1. 팜 인스턴스(metal 또는 C8i 등 + 중첩)에서 디코이 VM 빌드·안정성·밀도
2. EC2 하드웨어 모양(detect-virt `amazon`, DMI, NVMe 디스크 이름·모델, NIC 이름·드라이버 `ena` — 드라이버는 못 맞출 수 있음 = 한계 후보)
3. IMDS 흉내 + Ec2 데이터소스(`cloud-id` = `aws`)
4. VPC가 ENI 투영 주소 패킷을 센서에 넘기는지, src/dst check, 보안 그룹
5. MTU 9001 단편화 경로, TTL(VPC 라우터)
6. 공격자 시점·경로·안쪽 검사 전체를 AWS 프로필로 재실행

### 5. 진행 순서
1. 환경 프로필 `infra/env/local.yml`(+ `aws.yml` 뼈대) → 흩어진 값 모으기, 정적 검사(코드에 로컬 주소 금지)
2. 검사 명세 생성형으로(주소 = 인벤토리·레지스트리, 기대값 = 진짜 서버 측정)
3. WSL2 팜 전환(`lab.sh farm-host up|down|check`, 기준선 저장, 정리 스크립트), farm VM 끔
4. 디코이 VM 배치(stg·dev) → 검사 3종
5. AWS 첫날 목록을 HANDOFF에 고정

### 6. AWS 첫날 결과(12/1 — 4절 목록)
1. 팜 m8i.large 중첩 가상화로 디코이 VM 2대 빌드·운영(빌드 1대 약 5분). 막힌 것: EC2 지역 미러 403·첫 부팅 /run/sshd·IMDS 버전 경로 — 고침
2. EC2 모양: 디스크를 이웃 AMI 루트 스냅숏으로 → detect-virt `amazon`, DMI 한 줄(`Amazon EC2 t3.small/, BIOS 1.0 10/16/2017`), CPU 이름, NVMe(nvme0n1), ens5, MemTotal 1905MB가 이웃과 같음. **못 맞춘 것(한계)**: NVMe 모델("QEMU NVMe Ctrl")·PCI 제조사 ID(Red Hat/1234 vs Amazon)·00:01.1 IDE·NIC 드라이버 virtio_net(ena 흉내 불가)
3. IMDSv2(v1 401·헤더 순서·Server EC2ws) + Ec2 데이터소스 → `cloud-id aws`, VPC DHCP 흉내(서버 .1·MTU 9001·임대 1시간). 빠진 것: 공인 IPv4·IAM 자격증명·서명된 신원 문서 → 디코이의 SSM·CloudWatch 에이전트가 등록·전송 실패를 반복(진짜 자격증명을 줄 수 없음)
4. ENI 주소 → 센서 → 팜 정상(탐지 10경로 ○). 팜에만 networkd 외래 규칙 보존 설정이 빠져 두 번째 디코이를 만들 때 첫 디코이 응답 규칙이 지워졌음 — 고침
5. 시간: nspawn 기본(`--timezone=auto`)이 디코이 시간대를 팜(UTC)으로 바꿈(로컬 팜은 KST라 안 보였음) — 고침. 시간 동기화는 이웃과 같이 169.254.169.123
6. 역할별 진정성: 사람 층 단서 db-backup-01·stg-01·dev-01 각 10 vs **대조군 web-01(진짜 서버) 8** — `validation/README.md`

