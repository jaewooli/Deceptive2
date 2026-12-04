# 프로젝트 1 — 전체 구성과 의도한 동작

AWS 서울 리전에 올렸던 구성을 설정 파일과 설계 문서에 맞춰 정리했다. **의도한 상태**를 적었고, 어긋났던 일은 [본문 9절](01-environment.md)의 번호로 가리킨다. 지금 AWS 자원은 없다.

![상세 구성도](01-architecture.png)

원본 `01-architecture.svg`, 다시 그리기 `python3 docs/projects/architecture/generate.py`. 기술 스위치를 켜고 끈 조합별 그림은 [`../architecture/`](../architecture/README.md)에 있다.

## 1. 자산별 정리
| 자산 | 위치 | 들어올 수 있는 길 | 듣는 것·도는 것 | 평소에 해야 하는 일 | 하면 안 되는 일 | 어긋났던 번호 |
|---|---|---|---|---|---|---|
| web-01 | public, 공인 IP | 80/443 ← 관리자 IP, 8080 ← VPC | nginx, gunicorn(`deploy`), report-sync, ssh-agent, moa-notify, wg0 | 예약 웹을 서비스하고 app-01 DB를 읽고 쓴다 | 미끼 값을 스스로 쓰기, 8080에 진짜 서비스 두기 | 7, 31, 43, 49 |
| app-01 | internal | 22, 5432, 6379 ← VPC | PostgreSQL, sshd, 백업 cron, moa-notify, wg0 | 운영 DB를 돌리고 03:15에 S3로 백업한다 | 디셉션 장치 때문에 DB·SSH가 멈추기 | 1, 4, 5, 8, 11 |
| db-backup-01 (디코이) | internal | 전부 ← VPC | sshd, PostgreSQL, moa-notify(관문 포함) | 아무 일도 하지 않는 옛 서버로 남는다 | 미끼 계정 로그인이 DB에서 성공하기, 디코이만 가진 흔적 | 2, 12, 20, 30, 37, 38, 40 |
| sensor | internal(관리) + 투영 ENI 2 | 투영 ENI 전부 ← VPC, 관리 ENI 없음 | wg relay, 정책 라우팅 | 투영 주소로 온 연결을 출발지 그대로 팜에 넘긴다 | 자기 서비스를 보이기, 홉·MTU로 중계 티 내기 | 3, 25 |
| farm | farm | UDP 51820 ← sensor, 51821·51822 ← web-01·app-01 | relay-notify, relay-mirror, meta, tar-pit, VM 2대, 트랩 컨테이너 2개 | 디코이를 돌리고 밖에서 지켜본다 | 진짜 라우터 대신 대답하기, 디코이에 바깥 길 열기 | 6, 15, 26, 27, 46, 48 |
| stg-01 · dev-01 (투영) | 주소는 public·internal, 실체는 farm | 센서가 넘긴 것만 | sshd, nginx·gunicorn(stg), PostgreSQL | 이웃과 같은 서버처럼 대답한다 | 가상화·패치·접속 시간이 이웃과 다르기 | 17, 18, 47, 48 |
| trap-app-01 · trap-web-01 | farm | EDH 터널 | redis / nginx(401) | 운영 서버의 빈 포트인 것처럼 대답한다 | 중계 주소를 말하기 | 4 |
| AWS 관리 서비스 | VPC 밖 | IAM으로만 | S3, CloudTrail, EventBridge, Lambda, CloudWatch Logs, SSM | 미끼 키 사용을 알리고 경보·로그를 모은다 | 미끼 키가 권한을 갖기 | 13 |
| 관리 PC | 내 PC | 밖에서 서버로만 나간다 | alerts_pull, correlate, chain, respond, engine | 경보를 거르고 묶고 쫓는다 | 서버에 도구·용어·억제 규칙 남기기 | 9, 22, 32, 34, 39 |

모든 회사 서버와 디코이에는 같은 베이스를 깐다: Ubuntu 24.04, auditd 같은 규칙, ClamAV 03:17, unattended-upgrades, CloudWatch·SSM 에이전트, moa-notify, Asia/Seoul.

## 2. 네트워크 흐름 (그림의 번호)
| # | 어디서 → 어디로 | 포트·방식 | 의도한 동작 | 경보 |
|---|---|---|---|---|
| 1 | 인터넷 → web-01 | TCP 80(443은 열었지만 듣지 않음) | 평소엔 관리자 IP만. 공개 실험 때만 전부 | 없음 |
| 2 | web-01 → app-01 | TCP 5432 | 웹이 운영 DB를 쓴다 | 없음 |
| 3 | app-01 → S3 | HTTPS, 게이트웨이 엔드포인트 | 역할 `backup-writer`로 덤프를 올린다 | 없음 |
| 4 | web-01 report-sync → db-backup-01 | TCP 5432, 연결만 | `ss`·`ip neigh`에 디코이가 보이게 잡아 둔다. 데이터는 보내지 않는다 | 관문이 조용히 넘긴다 |
| 5 | web-01 → db-backup-01 | SSH 22, PG 5432 | 공격자만 지나간다(T1~T5를 따라) | 첫 접속부터. PG는 첫 데이터가 온 순간 |
| 6 | web-01·app-01 → farm 트랩 | 빈 포트(8080·6379)와 닫힌 포트 → nftables → wg0 → UDP 51822·51821 | 서버는 주소를 안쪽 터널 주소로 바꾸고, 팜이 다시 원래 주소로 되돌린다. 진짜 프로그램이 포트를 쓰면 양보한다 | 넘길 때마다. 닫힌 포트는 30초씩 묶음 |
| 7 | VPC 서버 → 투영 주소 | 아무 TCP | 이웃 서버에 붙는 것처럼 보인다 | 새 연결마다(팜) |
| 8 | 투영 ENI → sensor | VPC 안 | 센서가 local 규칙보다 먼저 가로챈다 | – |
| 9 | sensor → farm → VM | WireGuard UDP 51820 → 탭 `ve-*` | 출발지 주소를 보존하고, 응답은 같은 길로 돌아간다 | 팜의 relay-notify |
| 10 | 서버·팜·CloudTrail → AWS 관리 서비스 | HTTPS | moa-notify는 Lambda 함수 URL로, 로그는 CloudWatch로 보낸다. 투영 디코이는 직접 보내지 않는다 | – |
| 11 | CloudWatch Logs → 관리 PC | API 조회 | 관리 PC가 받아 파일에 쌓는다 | – |
| 12 | 관리 PC → 서버 | SSM 위 SSH | 배치·검사·출발지 수집. 서버에 파일을 남기지 않는다 | 관리 세션은 억제 규칙으로 구분 |

## 3. 프로세스는 이렇게 움직여야 한다
### 3.1 공격자가 미끼를 따라올 때
1. web-01 셸에서 `.env`나 `~/.ssh`를 연다 → auditd가 남기고 moa-notify `audit`이 알린다(열람은 경보만).
2. 미끼 키나 DB 계정으로 db-backup-01에 붙는다 → `sshd` 감시는 시도한 키 지문까지, `postgresql` 감시는 사용자명까지 알린다. DB 로그인은 실패해야 한다.
3. 관리 PC의 correlate가 출발 서버에 수집기를 보내 접속한 프로세스를 찾는다. DB 인증 실패는 3초, 투영 접속은 2초 늦춰 시간을 번다.
4. 디코이에 들어오면 `sessions`(db-backup-01)와 팜의 디스크 읽기(투영 VM)가 명령과 만든 파일을 기록한다.
5. chain이 경보를 한 경로로 묶는다. 차단 모드일 때만, 미끼 **값을 쓴** 경우에 respond가 출발 서버를 격리한다.

### 3.2 미끼 AWS 키(T6)를 쓸 때
app-01에서 파일을 읽으면 감사 경보, AWS에서 쓰면 CloudTrail → EventBridge → Lambda 경보. 키에는 권한이 없어 호출은 거부된다. 서울 밖 리전의 호출은 평소 구성에선 보지 못한다.

### 3.3 켜지고 다시 켜질 때
| 대상 | 의도 | 지키는 장치 |
|---|---|---|
| 트랩 중계 | 재부팅·networkd 재시작 뒤에도 서버는 멀쩡해야 한다. 최악이 "중계만 꺼짐" | 정책 규칙 없이 nftables, moa-notify가 5초마다 복구 |
| 센서·팜 경로 | networkd가 남의 규칙을 지우지 않는다. 경로가 빠져도 루프가 없다 | `ManageForeignRoutingPolicyRules=no`, blackhole 예비 경로 |
| DB 관문 | 데몬이 재시작하는 동안 PG에 바로 닿지 않는다 | TPROXY 뒤에 drop(fail-closed) |
| 기술 스위치 | 끄면 그 기술의 규칙·프로세스·이름이 모두 사라진다 | `baits/engine.py feature <이름> off` |

### 3.4 평소의 정상 작업과 경보
| 작업 | 서버 | 경보가 나야 하나 |
|---|---|---|
| S3 백업 cron(자격증명 파일을 읽음) | app-01 | 관리 쪽에서 억제 |
| ClamAV 03:17 전체 검사, 홈 백업 `tar` | 세 서버 | 관리 쪽에서 억제 |
| 월 1회 내부망 점검 nmap | app-01 → 디코이 | 접촉만이면 억제, 로그인 시도는 경보 |
| 로그인한 사람이 `grep -r password` | 어디든 | 경보가 남는다(공격자와 모양이 같다) |

## 4. 의도와 실제가 달랐던 구성
- 디코이의 바깥 길과 IMDS가 열려 있었고, web-01의 트랩 터널 주소가 권한 없는 계정에게도 보였다(프로젝트 2).
- 상주 프로세스를 지켜보는 장치는 설계에 없었다(프로젝트 2).
- 나머지는 [본문 7·9절](01-environment.md).
