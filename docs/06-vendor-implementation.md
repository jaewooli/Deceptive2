# 시중 디셉션 솔루션 기능별 구현 현황 (11/27 기준)

벤더 제품마다 **주요 기능 → 이 프로젝트에서 했는지 → 어떻게 했는지(파일) → 어떻게 확인했는지 → 벤더 방식과 다른 점**을 한 표로 정리한다.
근거 자료: 벤더별 동작 사실은 `01-vendor-feature-map.md` 3절, 고르고 안 고른 이유는 `05-design-decisions.md` 22절, 진행 기록은 `HANDOFF.md`, 막힌 점은 `04-learning-log.md`.

상태 표시
- ✅ 구현·검증 완료
- ◐ 일부 구현 또는 벤더와 다른 방식(차이를 적음)
- ⏳ 일정은 잡혔지만 아직 안 함
- ❓ 할지 말지 결정 안 남
- ❌ 하지 않음(이유를 적음)

스위치: `baits/engine.py feature <이름> on|off`. 끄면 그 기술의 흔적이 환경에서 전부 사라지고, 검사는 `infra/checks/features.spec`이 한다(11/23 원칙).

---

## 1. Proofpoint Shadow (옛 Illusive Networks)
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 맥락 기반 미끼 배포 (US10382483). 에이전트 없이 관리 서버가 엔드포인트 맥락을 읽고 맞춤 미끼를 놓음 | ✅ 스위치 `breadcrumbs` | `baits/engine.py`의 collect → plan → apply/verify/rotate/recall. 서버 맥락 수집은 `collect_context.py`, 미끼 유형은 `bait_types.py`, 규칙은 `constraints.yml`. 배포 채널은 Ansible(`playbooks/`)이고 AWS에선 SSM으로 바꿈. 배치는 레지스트리 `out/baits/registry.json`에 기록하고, `engine.py whois <값>`으로 미끼 ID를 털린 위치로 되짚음 | 미끼 6개 배치. 탐지 검사(`infra/checks/detect.py`) T1 `.env` 0.7초, T6 1.2초. 시나리오 1에서 미끼 ID → web-01까지 되짚음 | 원본은 Windows 엔드포인트 대상이라 Linux 서버 맥락(계정·히스토리·서비스 환경 파일)으로 옮김. T7(공개 `/.env`)은 12/2 실험 |
| 트랩 서버 중계 (US10404747). 운영 서버의 안 쓰는 포트를 트랩 서버로 넘기고, 진짜 서비스가 그 포트를 쓰면 양보 | ✅ 스위치 `trap` | 운영 서버(EDH) → WireGuard → 팜 트랩 컨테이너(`servers/detection/edh-tunnel.sh`, `servers/hosts/farm/trap/`). 진짜 서비스가 bind하면 양보. 살아 있는 트랩 포트만 가리키는 `cache_hint` 미끼 | 배치 3개. 탐지 검사 app-01 6379 → 트랩 1.1초. 시나리오 1 체인에 포함 | 양보할 때 1초 틈. 같은 특허 청구항 1의 "브라우저 미끼 → 가짜 웹사이트 트랩"은 **안 함**(아래 행) |
| ↳ 브라우저 미끼 → 가짜 웹사이트 트랩 (같은 특허 청구항 1) | ❌ (11/27 결정) | — | — | 서버에 브라우저가 없음. 보고서에 안 한 이유로 기록 |
| 출발지 포렌식 (US10382484). 트랩 경보가 오면 출발 컴퓨터에서 트랩에 접속 중인 프로세스 P를 찾아 활동을 기록 | ✅ 스위치 `forensics` | 관리 쪽 상관기 `forensics/correlate.py`가 경보를 받으면 출발 서버에 수집기 `collect.py`를 표준입력으로 보냄(서버에 파일이 안 남고 ps엔 `python3 -`만 보임). `/proc`만으로 소켓 → P를 찾고 최대 300초 추적. P가 이미 끝났으면 감사 기록에서 복원. 즉시 경보(접속 첫 줄)는 `moa-notify` | P 특정 0.57~0.9초(11/24). 시나리오 1에서 출발 프로세스 = deploy의 bash, 앞 홉 SSH 주소까지 잡음. 11/27에 가짜 P(`systemd[1]`)를 고침 | 벤더는 트랩 경보에만 수집하지만, 여기선 미끼 열람(감사) 경보에도 수집함(벤더보다 이른 시점). 로컬 전달은 SSH, AWS는 SSM Run Command(11/29) |
| tar-pit (US10382484). 트랩이 응답을 늦춰 포렌식 시간을 범 | ◐ 스위치 `forensics`에 묶임 | ① PG `auth_delay` 3초(공통 베이스, app-01·디코이 같게) ② 팜 연결 tar-pit `servers/hosts/farm/tarpit.sh`(relay 출구 SYN+ACK 2초, 값은 `forensics/config.yml tarpit_ms`) | 짧은 연결(투영 SSH 인증 실패·디코이 PG 실패)에서도 P를 특정하게 됨 | SSH 공개키 실패는 OpenSSH 9.6에 지연 수단이 없음. 대가로 투영 디코이 첫 접속이 2.22초(app-01 0.03초) — 한계로 유지(11/26 결정) |
| 일부 미끼는 AD 로그인 실패로 경보 | ◐ 같은 발상을 DB로 | 미끼 DB 계정(`report_ro`·`sync_svc`)을 일부러 안 만듦 → 디코이 PostgreSQL 로그인 실패 자체가 경보(`log_connections`) | 시나리오 1에서 postgresql 경보 4건(접속 시작·인증 실패) | AD가 없어서 DB 로그인 실패로 같은 원리를 씀 |
| 고상호작용 VM(골든 이미지) 디코이 | ✅ 항상 켬 | db-backup-01(실제 Ubuntu 24.04, 재구축 서사). 투영 디코이는 팜 안 KVM VM(공식 클라우드 이미지) | 진정성 재측정(11/26): 자동 층의 디코이 전용 단서 0 | 자체 설계라 스위치 없음 |
| 디코이 안 은닉 감시(난독화 루트킷) | ❌ | — | — | 감시를 숨기는 대신 **모든 서버에 같은 감시**(변경 A)를 둠. 숨긴 감시는 들키는 순간 디코이로 확정됨(05 22절) |
| 노출 제거 모듈(ASM). 실제로 남아 있는 자격증명·경로를 찾아 없앰 | ⏳ 12/2 | 시나리오 전에 실제 자격증명(다른 AWS 키, 평문 비밀번호, 불필요한 SSH 키)을 찾음(변경 F). **11/27 결정: 수동 점검 대신 벤더처럼 자동 탐색으로**, AWS 위에서 | — | 11/22 축소 감사 7번(자동 탐색 축소)을 되돌림 |

## 2. SentinelOne Identity·Hologram (옛 Attivo Networks)
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| BOTsink 실제 OS 디코이(운영 골든 이미지에 맞춤) | ✅ | 위 Illusive 고상호작용 디코이와 같음(db-backup-01 + 팜 KVM VM). 이웃 서버와 같은 공통 베이스(auditd·CloudWatch·SSM·ClamAV) | 진정성 검증 세트 `validation/` 44개 항목 | 운영 골든 이미지가 없어서 이웃 서버를 따라 손으로 맞춤(재구축 서사) |
| ThreatStrike 엔드포인트 미끼(가짜 자격증명·SSH 키·클라우드 키) | ✅ (`breadcrumbs`) | T2 ssh config + 미끼 키 A, T4 ssh-agent 미끼 키 B, T6 `backup-legacy` AWS 키, T1·T5 DB 접속 정보 | 탐지 8경로 중 미끼 관련 전부 60초 안 | SMB 공유·매핑 드라이브는 Windows라 없음. T6 실제 IAM 키는 11/28 |
| 연결 테이블 미끼 (US10375110). 페이로드 없는 핸드셰이크만 해서 `netstat`에 디코이가 보이게 하고, 페이로드가 오면 공격자로 판정 | ✅ 스위치 `conntable` | report-sync 서비스가 디코이와 맺어 두는 연결(`bait_types.py` SyncService) + db-backup-01의 페이로드 관문(15432, `moa-notify`). 페이로드가 오면 "첫 페이로드 nB → 서비스로 넘김" 경보 | 시나리오 1에서 관문 경보 2건 | SSH처럼 서버가 먼저 말하는 프로토콜엔 관문을 못 씀. NBNS·`net view` 노출은 Windows라 없음 |
| 디코이 행동 기록(세션 전체·반입 도구) | ✅ 스위치 `engagement` | db-backup-01은 `moa-notify sessions`(공통 감사 규칙 user-cmd·user-file로 세션 명령·만든 파일 내용과 해시). 투영 디코이는 팜이 디코이 디스크를 읽기 전용으로 읽음(`qemu-nbd -s`) + `ve-<이름>` pcap | 시나리오 3에서 명령 15개·파일 3개, 시나리오 1에서 명령 9개 | 투영 디코이는 세션이 끝나고 4~14초 뒤에 도착, 메모리에만 있는 것은 못 봄 |
| ↳ db-backup-01의 디코이 밖 트래픽 녹화 | ❌ (11/27 결정) | 후보: AWS VPC Traffic Mirroring | — | 서버 안에서 녹화하면 디코이 전용 흔적이 생겨서 안 함. 핵심 구축엔 안 넣고 여유가 있으면 보강 |
| Hologram 자동 디코이 생성(환경을 학습해 운영 시스템 옆에 생성) | ◐ 규칙으로 | `baits/blend.py` + `projection.yml`: 이웃 서버를 보고 투영 디코이의 구간·이름·주소를 정함. `engine.py reblend`는 이웃 패치 시점을 따라감(시점 고정 apt 미러 `servers/hosts/farm/guest/mirror.py`) | `baits/tests/test_blend.py`. 로컬 결과: stg-01은 웹 서버 옆, dev-01은 DB 서버 옆 | 학습 대신 규칙. 왜 그 값인지 설명할 수 있게 하려는 선택(05 22절) |
| ADSecure(AD 조회 결과 숨김·가짜 결과) | ❌ | — | — | 환경에 Windows AD가 없음(Linux SaaS) |
| Deflect(악성 연결을 디코이로 돌림) | ⏳ 구현하기로 함(11/27 결정) | AWS 구축 뒤. 벤더 원문 확인 → 공격자 시점 검사 → 구현 | — | 05 22절은 AD 쪽과 묶어 ❌로 적었지만, Deflect 자체는 AD 기능이 아님(11/27 정정) |

## 3. Zscaler Deception (옛 Smokescreen IllusionBLACK)
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 경보 = 확정 위협 → 자동 격리 | ⏳ 12/1 | 계획: 차단 모드(출발 내부 IP를 보안 그룹·iptables로 격리), 설정 플래그로 전환. **기준선에서 오탐 0건이었던 미끼 유형에만** 적용(변경 D), 시나리오 4로 따로 검증 | — | 어느 미끼 유형에 걸지는 11/30 오탐 분석 결과가 있어야 정할 수 있음 |
| 서브넷마다 디코이 | ◐ 투영으로 | 아래 Acalvio 투영(구간 2개: public·internal) | — | — |
| 디코이 행동 기록 | ✅ | Attivo 행과 같음(`engagement`) | — | — |
| RDP 완전 상호작용 디코이 | ◐ | 대응물 = 실제 OS SSH 디코이 | — | Linux 환경이라 RDP 없음 |
| MirageMaker 에뮬레이션 앱 대량 디코이 | ❌ | — | — | 직전 Cowrie 프로젝트에서 에뮬레이션이 들키는 것을 이미 봄. 넓이는 투영으로 |
| ZTNA 에이전트로 미끼 배포 | ❌ | 대신 회사에 원래 있을 관리 채널(SSM·Ansible) | — | 그런 에이전트가 없음 |
| 디코이 직원(전화·이메일) | ❌ | — | — | 범위 밖 |

## 4. Acalvio ShadowPlex
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 중앙 팜 + 구간별 센서 터널 투영 ("Tunneling for Network Deceptions") | ◐ 스위치 `projection` | sensor가 투영 주소만 차지(서비스 없음) → 출발지를 그대로 WireGuard로 팜에 → 팜 KVM VM 디코이(stg-01 옛 스테이징, dev-01 옛 개발 서버). 디코이마다 ENI 따로(MAC 묶임 방지) | 탐지 검사 투영 stg-01 3.5초, dev-01 3.6초. 시나리오 1 체인 끝이 stg-01 | **원본은 L2(VLAN 브리지), VPC엔 L2가 없어서 L3로 구현.** ARP·DHCP·브로드캐스트 발견은 VPC가 원래 전달하지 않아 단서는 아님(HANDOFF 9절) |
| 팜 쪽 접속 탐지(디코이 밖에서 탐지) | ✅ | relay PostUp nft `proj_watch` + 팜 `relay-notify` | 위 탐지 검사 | — |
| AI 블렌딩(호스트명·사용자명·서비스) | ◐ 규칙으로 | `baits/blend.py`(위 Hologram 행) | — | AI 대신 규칙 |
| 즉석 생성·회수 | ✅ | 미끼 엔진의 `projection` 유형(apply가 센서 주소 + 팜 VM 생성, recall이 흔적 없이 회수) | 11/23 끄고 켜기 시험(같은 주소·같은 MAC으로 복구) | — |
| AI 자동 배치·동적 생성 | ❌ | — | — | 배치 근거를 설명할 수 없어 "근거를 갖고 정한다"는 원칙과 충돌 |
| 클라우드 허니토큰 | ◐ 11/28 | T6 `backup-legacy` 키: 서버에서 키 파일 열람(감사) 1차 탐지는 됨. CloudTrail → EventBridge → 웹훅 2차는 AWS에서 | 시나리오 2(1차) ○ | CloudTrail이 단일 리전이라 다른 리전·STS 전역 엔드포인트로 키를 쓰면 안 잡힘 — 결정 대기 |

## 5. Thinkst Canary (비교 기준점)
| 기능 | 상태 | 비고 |
|---|---|---|
| AWS 키 토큰(CloudTrail, 공식 2~30분 지연) | 비교용 | 내 AWS 키 경보 5분 목표가 현실적인지 판단하는 근거로만 씀. 키는 내 계정으로 직접 만듦(TruffleHog가 Canary 계정 ID를 판별하기 때문) |

## 6. 벤더 기능이 아닌 자체 설계 (항상 켬)
| 구성 | 파일 | 하는 일 |
|---|---|---|
| 경보 데몬 `moa-notify` | `servers/detection/moa-notify/` | 세 서버 공통(Python 표준 라이브러리만). sshd·PG·감사·관문·세션 감시 |
| 결과 기반 감시 P0 | `servers/base/audit/60-persistence.rules` | authorized_keys·ld.so.preload·cron.d·사용자 crontab 변경 경보(탐지 검사 0.7~1.0초) |
| 자격증명 열람 감시 | `servers/base/audit/` | 미끼별 규칙이 아니라 **자격증명 위치 일반 규칙**(`auditctl -l`에 미끼 위치가 드러나지 않게) |
| 침투 체인 상관분석 | `forensics/chain.py` | 출발 서버 + 로그인 세션 기준으로 미끼 열람 → 디코이 접촉 → 디코이 세션 → 포렌식을 한 체인으로 묶음(시나리오 1 ○) |
| 진정성 검증 세트 | `validation/` | 디코이와 운영 서버를 같은 항목으로 비교(자동 층·사람 층) |

## 7. 남은 것 한눈에 (11/27 결정 반영)
순서: **AWS 구축(11/28)이 먼저**다. 자동 격리·노출 제거는 기준선과 AWS 자원이 있어야 의미가 있어서 원래 날짜에 AWS 위에서 만든다.

| 구분 | 항목 | 일정·조건 |
|---|---|---|
| ⏳ 일정 있음 | 클라우드 허니토큰 2차(CloudTrail) | 11/28 AWS |
| ⏳ 구현 | Attivo Deflect | AWS 구축 뒤(벤더 원문 먼저) |
| ⏳ 일정 있음 | Zscaler 자동 격리 | 12/1, 오탐 분석(11/30) 뒤 |
| ⏳ 일정 있음 | Illusive 노출 제거(자동 탐색) | 12/2 |
| ❓ 결정 필요 | CloudTrail 단일 리전 vs 다중 리전 | 11/28 apply 전 |
| ❌ 안 함(이유 기록) | Illusive 브라우저 미끼 대응물, db-backup-01 디코이 밖 트래픽 녹화 | 보고서에 이유 기록 |
