# validation — 진정성 검증 세트

"디코이를 실제 운영 서버와 구별할 수 있는가"를 재는 검사 묶음. 같은 검사를 디코이·app-01에 돌리고 서사 시간표·배포판 기본값과 대조해, 어긋나는 항목(= 구별 단서)을 센다.

- **검사 항목: `checks.md`**(11/21 39개 → 11/22 43개 → 지금 44개, **자동 층(봇)·사람 층(시멘틱)** 으로 나눔) — 사용 흔적 / 구축 흔적 / 연결 흔적 / 감시 흔적 차이(app-01 대비) / 구현 차이 / 이야기 일관성. 항목마다 판정 방식(= 같아야 함, ⏱ 서사 시간표, ↔ 맞물림)과 출처(ATT&CK, Spotless Sandboxes, Bitter Harvest) 표시
- 감시 흔적 항목에 `servers/base/audit/check.sh` 결과(기대·실제 규칙 수, 건너뛴 규칙) 포함 — 세 서버가 같아야 함(11/20)
- 일정: 11/21(항목 정의), 11/22(스크립트·첫 실행, 로컬 VM — 11/21 재배치로 하루 당김), 11/24(보완 후 재측정), 11/29(EC2 재측정), 12/2(최종 재측정)
- 근거: `docs/archive/plan-wbs.md` 3절 기능 1, 5절 성공 기준(진정성)

## 실행
```sh
D=out/validation/$(date +%F); mkdir -p $D        # 원자료는 out/(커밋 안 함), 요약만 아래에
VM_NAME=lt-decoy VM_SSH_PORT=2231 infra/local-vm/vm.sh ssh 'sudo bash -s' < validation/collect.sh > $D/lt-decoy.txt
validation/probe.sh 127.0.0.1 2231 15431 > $D/lt-decoy.probe.txt     # 바깥 응답(E1·E2), 공격자 시점
VM_NAME=lt-decoy VM_SSH_PORT=2231 validation/botprobe.sh infra/local-vm/vm.sh ssh > $D/lt-decoy.bot.txt   # 봇 검사(S1~S4)
# app-01도 같게(2232/15432) →
python3 -I validation/compare.py $D/lt-decoy.txt $D/lt-app.txt --probe $D/lt-decoy.probe.txt $D/lt-app.probe.txt --bot $D/lt-decoy.bot.txt $D/lt-app.bot.txt > $D/report.md
```
| 파일 | 하는 일 |
|---|---|
| `collect.sh` | 서버 안 원자료(항목별 `### ID` 구역). 읽기 전용, stdin으로 실행해 파일을 남기지 않음 |
| `probe.sh` · `pgprobe.py` | 바깥에서 본 SSH KEXINIT·PG 인증 실패 응답. 로그인 시도 없음(PG는 없는 계정 1회 → 디코이 경보는 정상) |
| `botprobe.sh` | 자동 층 S1~S4 — 직전 프로젝트 봇 명령 재현, 바깥에서 일반 계정 SSH로 |
| `compare.py` | 43개 항목 규칙으로 판정 → 층별 디코이 전용 / 공통 / 못 잰 것 / [로컬] 원인 |

측정 자체가 남기는 흔적(막을 수 없음): SSH 로그인 기록, 로그인 세션 execve(auditd), C5의 postgres 로컬 접속 1회

## 결과
### 11/22 첫 측정(보완 전) — 로컬 VM `lt-decoy`·`lt-app`(11/21 부하 테스트 VM 재사용)
| 구분 | 수 | 항목 |
|---|---|---|
| **디코이 전용 단서** | **17** | 사용 흔적 A2·A3·A9·A10, 연결 흔적 C1·C2·C3·C5·C6, 감시 흔적 D1·D3·D5·D7·D8, 이야기 F1·F3·F6 |
| **공통 단서**(서사를 깨는 단서) | **12** | A1·A4·A5·A6·A7(켠 지 한 달 안), B1~B6(2026-10~11 구축), F2(24.04 출시 > 운영 시작) |
| 디코이 ✓ | 7 | A8, C4, D2·D4·D6(패키지·audit 규칙 41줄·포트 같음), E1·E2(SSH·PG 바깥 응답이 app-01과 바이트 단위로 같음), F4 |
| 못 잰 것 | 2 | E3(11/24 다중 주소 이후), F5(IMDS, 11/29 EC2) |

- 디코이 전용 17개 중 12개(A·C·F)는 **아직 안 만든 사용 흔적**(`backup` 계정·덤프·rsync, 11/24 보완 대상)이라 예상대로
- **감시 흔적 5개(D1·D3·D5·D7·D8)는 예상 밖** — 원인 2개: ① moa-notify(세 서버 공통, 11/20)를 app VM에 설치하지 않음 ② ClamAV 매일 검사 cron을 공통 베이스에 넣은(11/21 19:37) 뒤 app VM에 base를 다시 돌리지 않음. 둘 다 "디코이에만 감시 장치가 있다"로 보임 → 11/24 보완
- B2: base에서 rsyslog를 재시작하게 고쳤어도(11/21) **첫 부팅~base 설치 전 줄은 UTC로 남는다** → EC2에서도 같음
- [로컬] 원인(EC2에서는 안 생김, 개수엔 포함): B1 cloud-init 인스턴스 여러 개(vm.sh가 켤 때마다 instance-id 새로 만듦 → 11/22 고침, 그 결과 SSH 호스트 키도 다시 생김), C4 app-01에 web-01 연결 없음, F4 호스트 이름 `lt-decoy`의 "decoy"가 14개 파일에 퍼짐(이름 빼면 0건)

#### 층으로 나눠 보면 (11/22, S1~S4 추가 후)
| 층 | 항목 | 디코이 전용 단서 | 공통 단서 | 못 잰 것 |
|---|---|---|---|---|
| **자동(봇·스캐너)** | 7 | **0** | **0** | E3 |
| **사람(시멘틱)** | 36 | 17 | 12 | F5 |

- **봇에게는 지금도 구별되지 않는다.** 셸 동작 5종·오류 형식·스크립트 실행·하드웨어·uptime·SSH/PG 응답 모두 app-01과 같음. 실제 OS 디코이를 고른 것(직전 프로젝트: 에뮬레이터는 산술 확장 하나로 판별됨)만으로 자동 층은 끝난다
- 단서 29개는 모두 **사람 층** → 보완도 사람 층 작업. [로컬] S3: CPU 모델·GPU 1개는 QEMU·내 PC 값(EC2에서 재확인)

### 11/22 보완 1차 — 감시 흔적(D) 동일화
| 층 | 디코이 전용 단서 | 공통 단서 | 바뀐 것 |
|---|---|---|---|
| 자동 | 0 | 0 | — |
| 사람 | 17 → **12** | 12 → **13** | D1·D3·D5·D7·D8 해소, F4 공통 단서로 새로 잡힘 |

- 한 것: app VM에 `base/install.sh base` 다시 실행(ClamAV cron 반영) + moa-notify 설치(설정은 서버마다 감시 항목만 다름 — PG 감시 끔). D5는 설정 *내용* 차이를 단서로 세지 않고 기록(root 0600, 설계대로). D1에서 D-Bus 요청형 데몬(`fwupd`·`packagekitd`, apt 직후 잠깐 뜸)은 세지 않음
- **측정 도구가 서버를 오염시키고 있었음**: F4가 영어 용어만 찾아 디코이에 남은 저장소 `~/servers`(README에 "디코이"·"미끼", `vm.sh push`가 남김)를 놓침 → 한국어 용어 추가 후 발견·삭제. 그런데 용어 목록을 명령 인자로 넘기면 **sudo가 auth.log에, auditd(로그인 세션 execve)가 audit.log에 그 단어를 기록** → 측정할 때마다 서버에 "honeypot|decoy|bait"를 써 넣고 있었음. 셸 내장 `printf` → `/dev/fd`로 바꿔 인자에 안 남게 함(측정 전후 audit.log 용어 건수 증가 0 확인). 이미 남은 줄(디코이 audit.log.1 55줄·auth.log 8줄, app audit.log 10줄)은 로그를 고치면 그것도 흔적이라 로컬 VM에선 둠 → F4 공통 단서는 [측정 오염], EC2에선 고친 도구만 사용
- 같은 날 도구 버그: `pipefail` + `grep -q`(첫 매치에서 종료 → sed SIGPIPE → 실패로 판정)로 큰 로그 파일의 F4 매치를 놓침 → 끝까지 세게 고침
- EC2 배포 때 지킬 것: 배포 파일(`servers/`)은 서버에 남기지 않는다(SSM/Ansible 임시 경로 후 삭제)

### 11/22 보완 2차 — 재구축 서사 + 옮겨 온 데이터 (`servers/hosts/db-backup-01/carryover/`)
| 층 | 디코이 전용 단서 | 공통 단서 |
|---|---|---|
| 자동 | 0 | 0 |
| 사람 | 12 → **2** (C1·C3) | 13 → **2** (B1·F4, 둘 다 [로컬]) |

**줄어든 이유를 나눠서 센다** (서사를 바꿔 없어진 단서를 서버를 고쳐 없앤 것처럼 세지 않기)
| 어떻게 | 수 | 항목 |
|---|---|---|
| **서버를 고쳐서** — 옮겨 온 데이터를 만듦 | 10 | A3 `backup` 히스토리(마지막 2025-09-16), A4 홈 파일 53개가 16개 달에 퍼짐, A9 덤프 45개(최근 30개 + 매월 첫 덤프), B4 호스트 키 2024-06-12(세 서버), C2 rrsync 제한 키, C5 `moayeyak` 복원 DB(2025-09 스키마), C6 SSH 방식 rsync + 주석 처리된 cron.d, F1, F3, F6 |
| **서사를 바꿔서** — 서버는 그대로, 판정 기준이 "재구축된 서버"로 바뀜(한계, `docs/design.md` A부 4절) | 11 | A1·A2·A5·A6·A7·A10·B2·B3·B5·B6·F2 |
| 남음 — 다른 서버 쪽 흔적 | 2 | C1 app-01 known_hosts(백업 계정 11/27 확정), C3 이름 해석(web-01 미끼 T2와 함께 11/25) |
| 남음 — [로컬] | 2 | B1 cloud-init 인스턴스 2개(vm.sh, 고침), F4 측정 오염 줄 + 호스트 이름 `lt-decoy` |

- 덤프 머리말의 PG 버전은 덤프 날짜에 noble-security에 있던 버전(Launchpad 배포 이력): 16.3 → 16.4(2024-08-19) → 16.6 → 16.8 → 16.9 → 16.10(2025-09-08). `\restrict` 줄(16.10부터, CVE-2025-8714)은 2025-09-09 이후 덤프에만. 지금 `pg_dump`(16.15)로 그대로 만들면 2024년 덤프에 2026년 버전과 `\restrict`가 찍힘
- 처음 만든 덤프는 예약 id와 생성 시각 순서가 어긋남(하루치를 매장 순서로 넣어서) → 시각순으로 넣게 고침(어긋남 0건)
- 복원 cron(postgres)이 덤프를 읽을 수 있게 권한도 맞춤(처음엔 backup 전용 0640 — 실제였다면 돌지 않았을 설정)
- 남은 일: app-01 운영 DB가 이 덤프 데이터를 이어받아야 함(같은 시드, 11/27~28), E3 IP별 호스트 키(11/24)

### 11/22 단일 호스트 다중 주소 (E3, `servers/hosts/db-backup-01/addresses.sh`, 지금은 삭제)
**어느 단계까지 여러 대로 보이고, 어디서 무너지는가** (계획 4절 학습 질문 "1 넓이")
| 공격자가 보는 단계 | 4개 주소가 | 근거 |
|---|---|---|
| 포트 스캔 | **4대** — 주 22+5432 / 보조1 22 / 보조2 22+5432 / 보조3 22 | 리스너를 실제로 나눔(PG `listen_addresses`, IP별 sshd) |
| SSH 배너·KEX | 같음 — 주변 서버(app-01)와도 같음 | 같은 24.04·같은 패치 회사라 같은 게 자연스러움(VersionAddendum 안 씀) |
| SSH 호스트 키 | **4대** — 4벌 모두 다름 | sshd 하나 + iptables였다면 여기서 "한 대"로 묶임 |
| 같은 서브넷에서 ARP(`ip neigh`) | **1대일 것** — 보조 IP는 같은 ENI = 같은 MAC | AWS ENI 구조(추론). web-01(다른 서브넷)에선 게이트웨이 MAC만 보임 → 시나리오 1 경로엔 안 보이고, app-01까지 간 공격자에겐 보임. 11/29 EC2에서 확인 |
| **로그인 뒤** | **1대** — 즉시 | 어느 주소로 들어가도 hostname 같음, `ip addr`에 주소 4개, `ss`에 리스너 6개, `ps`에 `-f /etc/ssh/addr/<IP>/sshd_config` 3개(IP까지 노출), `/backup` 같음 → D1·D3 디코이 전용 단서 |

- 측정 결과: 자동 층 단서 0(E3 ✓), 사람 층 디코이 전용 단서 2 → 4(D1·D3 = 넓이의 대가, 감시 장치는 아님 — 성공 기준 "디코이 전용 감시 흔적 0"은 유지)
- 측정 도구 빈틈 2개를 고침: D1이 프로세스 *이름*만 비교해 같은 `sshd` 3개를 못 봄 → 데몬 명령줄 비교, D3가 활성 유닛 *파일*만 봐 템플릿 인스턴스(`ssh-addr@<IP>`)를 못 봄 → 실행 중인 서비스 비교. S3는 커널 차이(디코이만 재부팅해 새 커널)를 세지 않게(봇은 서버끼리 비교하지 않음)
- [로컬] QEMU 포워딩은 게스트 포트가 닫혀도 호스트 쪽 연결을 받아 줌 → 포트 "열림"을 PG SSLRequest 응답으로 판정(`probe_addrs.sh`)

### 11/22 투영 첫 측정 — stg-01(farm의 systemd-nspawn 컨테이너, sensor 투영 주소) vs app-01
설계 변경: 단일 호스트 다중 주소 → **진짜 투영**(사용자 결정, `docs/archive/plan-wbs.md` 3절). 위 다중 주소 결과는 그 근거로 남김
| 단계 | stg-01 | 고칠 수 있나 |
|---|---|---|
| 스캔·SSH 배너·KEX·웹·PG 응답 | app-01과 같음. 컨테이너 로그에 **진짜 출발지**(NAT 없음) | — |
| E1 SSH 인증 방법 | `publickey,password` ≠ app-01 `publickey` | ✅ debootstrap 기본 sshd → EC2 클라우드 이미지 기본(`PasswordAuthentication no`)으로 |
| 패키지 패치 수준 | 처음엔 배너 `Ubuntu-3ubuntu13`(출시판) → 업데이트 후 `13.20` | ✅ 고침 |
| S3 메모리 | 컨테이너는 팜의 메모리를 그대로 봄 | ⚠️ 팜 타입에 따라 다름 |
| B7 가상화 | `systemd-detect-virt` = **systemd-nspawn** | ❌ 컨테이너인 이상 |
| D4 audit 규칙 | **0개**(app-01 41) — 커널 audit은 컨테이너별로 안 나뉨 | ❌ 컨테이너 한계 |
| D2·D3 패키지·서비스 | EC2 이미지 기본(apport·ModemManager·cloud-init·snapd·CloudWatch·SSM 등) 없음, 컨테이너 전용(console-getty) 있음 | ⚠️ 루트파일시스템을 debootstrap 대신 공식 클라우드 이미지 루트 tarball로 만들면 대부분 맞음(에이전트는 일부만 돎) |
- A·C·F 항목 일부(backup 계정 등)는 db-backup-01 역할 규칙이라 stg-01엔 해당 없음 → 역할별 규칙으로 나눌 것

### 11/26 재측정 — db-backup-01 vs app-01 (engagement·forensics·감사 추가 뒤, AWS 전 기준)
11/22 보완 2차 뒤 처음 재측정. 자동 층은 **여전히 디코이 전용 단서 0**(S1·S2 공통, E1·E2 바깥 응답 바이트 동일, B7 kvm, S3 공통). 사람 층 "단서" 11개를 원인별로 나눔:
| 원인 | 항목 | 진짜 단서인가 |
|---|---|---|
| **compare.py 역할 한계**(db-backup-01 역할 고정, HANDOFF 4절 6번) | A10·C1·D4·D5·D7·S4 | ✗ — backup 계정·덤프·역할 규칙 차이를 "단서"로 셈. 역할별 규칙 필요 |
| **측정 오염**(이번 시나리오 리허설이 남긴 라이브 연결) | C4(`10.0.21.11`에서 ESTABLISHED) | ✗ — 측정 중 연결. web-01은 app-01에도 연결(C4 ✓여야) |
| **로컬 드리프트**(AWS 일괄 구축 땐 사라짐) | D2 커널 147 vs 151, D1·D3 패키지·서비스 | △ — app-01만 11/23 수동 full-upgrade, 디코이 unattended는 안 따라감(HANDOFF 15절 기록된 한계). AWS는 같이 빌드 |
| **설계대로 허용**(목적지 탐지 장치, 성공 기준 예외) | D6 포트 15432 | ✗ — `127.0.0.1`만 듣는 관문 계열 python(바깥 안 보임) |
| **[로컬] 호스트 이름·측정 로그** | B1·F4 | ✗ — `lt-decoy` 이름, sudo/auditd가 남긴 줄(11/22 오염 확인) |

- **tar-pit 접속 지연 단서(신규, 실측)**: 투영 디코이(stg) 첫 TCP 접속 **2.22초** vs 진짜 app-01 **0.03초**(web-01에서 3회). 포렌식 P 포착(짧은 연결)의 대가로 팜 relay 출구가 SYN+ACK만 2초 늦추는 설계(11/24, 사용자 승인). **스캐너가 접속 시간을 비교하면 투영 디코이가 드러난다** — 기록된 한계. 그 뒤 패킷은 정상(ping 5~11ms). db-backup-01(팜 밖 진짜 EC2)은 tar-pit 없음 → 영향 없음
- **AWS 전 결론**: 꼭 고칠 진정성 버그 없음. 깨끗한 역할별 숫자(투영·web-01 포함)는 **compare.py 역할별 규칙(HANDOFF 4절 6번)** 이 있어야 — AWS에서 전 역할을 한 번에(11/29 EC2 재측정)
- 원자료: `out/validation/2026-11-26/`(커밋 안 함)

## 역할별 측정 (11/29 — HANDOFF 4절 6번, 전엔 db-backup-01에 고정)
`compare.py --role backup|stale|company`. 비교 서버 쪽 `collect.sh`에는 `PEERS="<대상 이름>"`을 넘겨 known_hosts·이름 해석에서 그 이름을 찾게 한다(stdin 실행 그대로: `sudo PEERS=stg-01 bash -s < validation/collect.sh`).

| 대상 | 비교 | 명령 |
|---|---|---|
| db-backup-01 | app-01 | `compare.py dbb.txt app.txt` (기본 backup) |
| stg-01(투영) | web-01(PEERS=stg-01) | `compare.py stg.txt web.txt --role stale --account deploy --last-use 2025-05-12 --name stg-01` |
| dev-01(투영) | app-01(PEERS=dev-01) | `compare.py dev.txt app.txt --role stale --account <개발자 계정> --last-use 2025-05-12 --name dev-01` |
| web-01 | app-01 | `compare.py web.txt app.txt --role company --allow 'nginx\|gunicorn\|moayeyak\|deploy\|report-sync'` |
- 11/26 원자료로 회귀: 기본 역할 판정 46행 모두 같음(문구 2곳만 — C1·C3 "비교 서버")
- stale·company는 backup 역할의 허용 차이(rsync·backup)를 쓰지 않는다 — 역할 서비스는 `--allow`로 명시
- AWS 실측은 다음 구축 때(11/29 구축에선 팜이 없어 stg·dev 없음, 서버를 내림)

## AWS 역할별 측정 (12/1 — 전 역할 처음, 원자료 out/validation/2026-12-01/)
| 대상 | 비교 | 자동 층 디코이 전용 | 사람 층 디코이 전용 |
|---|---|---|---|
| db-backup-01 | app-01 | 1(S4) | 10 |
| stg-01(투영, EC2 모양) | web-01 | 2(S4·E2) | 10 (B2 시간대 섞임 고친 뒤) |
| dev-01(투영, EC2 모양) | app-01 | 1(S4) | 10 (B4 호스트 키 시각 — 고쳤지만 재측정 전에 AWS 내림, 9 예상) |
| **web-01(진짜 서버 = 대조군)** | app-01 | 2(S4·E2) | **8** |
- **읽는 법**: 진짜 서버끼리 재도 사람 층 "단서"가 8개 나온다(역할 차이·측정 규칙의 바닥 소음). 디코이의 실제 초과분은 2개 안팎 — 남은 것: A4(계정 파일 날짜 분포), C1·C3(다른 서버가 이 이름을 모름 — 서사상 옛 서버), D 계열 일부. 자동 층 S4·E2는 대조군에도 나와 디코이 단서가 아님
- 이 측정이 찾아서 고친 것: B2(nspawn이 디코이 시간대를 UTC로 바꿈), B4(dev 역할이 호스트 키 시각을 안 되돌림 — 로컬 dev-01도 11/23부터 같은 단서였음, 12/2 고침)
