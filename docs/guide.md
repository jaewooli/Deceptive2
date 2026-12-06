# 작업 기준서

**새 세션은 이 문서부터 읽는다.** 지금 상태·목표·결정·규칙·남은 일은 여기가 기준이다. 다른 문서와 어긋나면 여기와 `projects/`의 최신 보고서를 따르고, 어긋남은 고친다.
최종 갱신: 2026-12-06

## 1. 지금 상태 (12/4 밤)
- 원래 마감 2026-12-04. 구현·검증·2차 공개 실험·ARTEX 실험은 끝. 보고서(프로젝트 두 개)와 블로그가 남음
- **AWS 자원 0** (12/4 `down.sh` 실삭제, 스냅숏 포함)
- ARTEX 컨테이너는 중지(삭제 안 함, `~/40_ARTEX/artex-global`). 원자료 `out/artex-2026-12-04/`(git 밖)
- 12/5~6 추가 ARTEX 실험 2회(Illusive 끔·Acalvio 끔) 끝, AWS 다시 내림. 원자료 `out/artex-2026-12-06/`(git 밖), 결과는 `projects/02-operation-validation.md` 13절
- 로컬 랩의 켜짐 상태는 확인하고 쓴다(`infra/local-vm/lab.sh status`)

## 2. 목표
AWS에 가상 회사 인프라를 만들고, 상용 디셉션 제품의 핵심 기능을 **벤더 메커니즘대로 직접 구현**하며 **벤더가 왜 그렇게 설계했는지(또는 왜 동의하지 않는지)** 깨닫고, 공격자 앞에서 작동하는지 검증한다.
- 목표 직무: 원청 보안팀의 클라우드 탐지 엔지니어링 (`docs/guide.md(직무 연결)`)
- 직전 Cowrie 프로젝트 피드백(`docs/guide.md(피드백 원문)`)에 대한 답: 결과 수치보다 과정과 배운 점, 기능 구현과 실제 공격자 반응, 마감, "내가 어떤 사람인지"
- 원칙: "우리 인프라에 침투한 공격자를 빨리, 적은 오탐으로 잡는다"
- 사용자의 관심은 감시 장치 자체보다 **디코이가 어느 정도 효용을 내는가**(12/4)

## 3. 프로젝트 구성 (12/4 사용자 결정)
| 프로젝트 | 담는 것 | 보고서 |
|---|---|---|
| 1. 진짜 같은 기만 환경 구축 (본체) | 클라우드 인프라, 디코이·투영 설비, 벤더 메커니즘 구현과 그 이유 | `projects/01-environment.md`·`projects/01-environment.md 부록`(본문 초안, 특이사항 핵심 9개 + 전체 57개, 항목마다 근거) |
| 2. 기만 환경 운영과 실전 검증 | 운영, 공개 노출 실험, **ARTEX(본체)** | `projects/02-operation-validation.md` |

단계 구분(근거 = 질문이 바뀌는 지점): 계획 11/19 → 회사 만들기 11/19~21 → 디코이 진정성 11/21~23·12/1 → 끌어들이는 기능 11/22~23 → 잡은 뒤의 기능 11/23~26 → 클라우드 이식 11/26~30 → 탐지 품질·대응 12/1~2 → 실제 공격자 검증 12/2~4

## 4. 확정된 결정
| 분야 | 결정 |
|---|---|
| 환경 | 서울 단일 리전, VPC 10.0.0.0/16(public·internal·farm), 관리는 SSM. internal·farm은 **NAT 게이트웨이**(12/3). 공인 IP는 web-01과 NAT만 |
| 서버 | web-01(모아예약)·app-01(운영 DB·S3 백업)·db-backup-01(디코이, 실제 OS)·sensor·farm(KVM VM 투영 디코이 stg-01·dev-01). 세부는 `design.md` |
| 접근 | web-01 80/443은 `admin_ip`만. 전체 공개는 `experiment.sh`로만 |
| 서사 | 운영 시작 2024-06 → S3 전환 2025-09 → 2026-11 서버 일괄 재구축 |
| 진정성 | 감시는 모든 서버가 같게(디코이 전용 흔적 0). 서버에 올라가는 코드·이름에 프로젝트 용어 금지 |
| 미끼 | `baits/` 엔진이 맥락 규칙으로 배치. 디코이 PG에 미끼 계정은 만들지 않음 |
| 탐지·대응 | 억제 규칙은 관리 쪽에만 |
| 감시 범위 | 결과 기반 감시 P0(`authorized_keys`·`ld.so.preload`·`cron.d`+crontab). **상주 프로세스 감시는 설계에서 빠짐** |
| ARTEX | LLM = DeepSeek. AWS에서 12/3~4 세 구간(2차 공개 실험의 일부). 옛 계획의 "로컬 랩 4시간"은 소통 오류라 보고서·블로그에 적지 않음(12/5 사용자) |
| 비용 | 판단 근거로 쓰지 않음. 작업이 끝나면 AWS를 내림 |

## 5. 작업 규칙
- 사용자는 음성으로도 말한다. 답은 **짧게, 결론 먼저**
- 벤더 기능을 임의로 간략화하지 않는다. 축소는 먼저 묻는다. 결정은 근거를 붙여 만들기 전에 묻는다
- 비밀값(AWS 키, 웹훅 URL, 미끼 실제 값)과 공격 대상 서버의 공인 IP·계정 ID는 커밋 금지
- web-01 의도적 취약점(영수증 PDF 함수)은 사용자가 직접 작성
- 막힌 점은 그날 `04-learning-log.md` 형식(질문 → 해본 것 → 막힌 지점 → 알게 된 것)으로
- **특이사항**(12/4 사용자 기준): 의도·예상과 달랐던 것, 공격자가 못 찾았거나 우리 장치가 막지 못한 것만. 당연한 결과와 설계대로 된 것은 제외
- 수치("0건" 등)는 원자료를 출발지별로 전수 집계한 뒤에 쓴다(12/4에 한 번 틀림)
- 계획 동결 규칙(`plan-wbs`)은 원래 마감까지의 것. 감시 재설계는 나중에 다시 넣기로 함(12/4)
- 로컬 팜 = WSL2(사용자 작업 환경): 부팅 자동 시작 금지, 복구 절차는 `docs/guide.md(운영)`

## 6. 남은 일 (12/5 정리)
원래 마감(12/4)이 지났다. 아래 순서로 하고, 늘어나면 범위를 줄인다.

| 순서 | 할 일 | 누가 | 끝났다고 보는 기준 |
|---|---|---|---|
| 1 | 프로젝트 1 "왜 그런 설계인가"와 "동의하지 않는 것"을 내 말로 확정(`projects/01-environment.md` 4·6절) | 사용자(초안은 Claude) | "내 말로 확정 필요" 표시가 없다 |
| 2 | 특이사항 마무리: 53~55번 중 54·55(작업하다 낸 실수)을 둘지 정하고, 핵심 아홉 가지를 확정 | 사용자 | 9절이 더 바뀌지 않는다 |
| 3 | 프로젝트 1 본문과 구성도 문서를 같은 말투(동사 위주, 번역투 없이)로 다듬기 | Claude, 사용자 확인 | 1~8절과 `projects/01-environment.md 부록`까지 고쳤다 |
| 4 | 프로젝트 2 보고서 확인(12/5 디코이 효과 분석으로 다시 씀: 7절 효과, 8절 네트워크, 10절 특이사항) | 사용자 | 사실·말투를 확인했다 |
| 5 | 블로그 `blog/p1-environment.md`·`p2-validation.md`의 `[채울 것]`을 채워 게시(옛 01~06은 재료) | 사용자가 붙여 넣음 | 티스토리에 올라갔다 |
| 6 | 추가 ARTEX 실험(`projects/02-operation-validation.md` 12절): 조건은 지난 실행 그대로(네트워크 빈틈·데몬 소스·목표 문구의 프로젝트 이름 포함), 비밀값만 교체. Illusive 끔 → Acalvio 끔, 각 ARTEX 100단계 또는 6시간, AWS 안 가용성 감시·자동 복구 추가 | 사용자 결정(12/5), Claude 준비 | **12/6 두 번 돌리고 13절에 비교함.** ③ 전부 켬은 못 돌림. 작업 설명에 꺼진 벤더 이름·취약점 힌트가 들어가 조건이 달랐음(13.1) |
| 7 | 프로젝트 1 보고서 사용자 손질: **12/7 0~3절 끝**(1.1 시중 솔루션 조사 추가, 0~3절 양식·말투 맞춤, 간단 구성도 2장 2절에 배치). 다음은 4절부터 | 사용자, Claude 보조 | 9절까지 사용자가 읽고 고쳤다 |
| 늘 | 다시 AWS를 올리면 비밀값 교체(`docs/guide.md(운영)` A부), 작업이 끝나면 내림 | | |

## 7. 문서 지도 (12/6 통합: 마크다운 44개 → 19개)
| 문서 | 내용 | 갱신 |
|---|---|---|
| `guide.md` | 이 문서: 기준서(1~7절) + **운영 A·B·C부**(AWS 올리기·내리기, 로컬 팜 복구, 트러블슈팅) + 피드백 원문 + 직무 연결 | 상태·결정·절차가 바뀌면 |
| `design.md` | 프로젝트 1 참고: A 인프라 · B 요소별 결정과 근거 · C 로컬↔AWS · **D 벤더 조사 · E 기능별 구현 현황**(옛 vendor.md) | 설계·기능이 바뀌면 |
| `projects/01-environment.md` | 프로젝트 1 보고서 + 부록(구성도와 자산별 동작, 옛 01-architecture.md). 사실이 어긋나면 `projects/`가 기준 | 사용자와 함께 |
| `projects/02-operation-validation.md` | 프로젝트 2 보고서 | 사용자와 함께 |
| `04-learning-log.md` | 학습 로그 | 그날 |
| `blog/` | 올릴 글 `p1-environment.md`·`p2-validation.md` + `drafts.md`(올리기 전 확인 목록과 옛 초안) | 사용자 |
| `archive/` | 옛 인수인계(`HANDOFF.md`)·계획/WBS(`plan-wbs.md`, 최초 목표 부록). 코드 주석의 `HANDOFF N절`·`plan-wbs N절`은 여기 | 갱신 안 함 |
| `architecture.svg`·`architecture/` | 기술 스위치 조합별 그림(96장). 생성기 설명은 루트 `README.md` | 스위치가 바뀌면 |
| 코드 폴더 `README.md` | 폴더마다 하나: `baits/`·`forensics/`(+ AWS 쪽 `detection/`)·`infra/`(+ terraform·loadtest)·`scenarios/`(+ `baseline/fp-analysis.md`에 기준선 세 서버)·`servers/`(+ base·detection·hosts·webapp-history)·`validation/`(+ 검사 항목). `servers/webapp/README.md`는 회사 앱 README(서버에 올라감) | 코드와 함께 |
---

# 운영 — 운영 A부(AWS 올리기·내리기)·운영 B부(로컬 팜 복구)·운영 C부(트러블슈팅) (옛 operations.md)
<!-- 옛 docs/operations.md (12/6 문서 통합) -->

## 운영 A부 · AWS 올리기·내리기
- 지금(12/4 밤): **AWS 자원 0**. 작업이 끝나면 내린다
- 자격증명: `source infra/aws-env.sh`(프로젝트 전용). 비밀값은 저장소 밖 `~/.config/deceptive2-aws/`
- 올리기: `infra/aws/up.sh` (실패하면 `infra/aws/up.sh <단계 번호>`). 올리기 전 `infra/terraform/terraform.tfvars`의 `admin_ip`를 지금 공인 IP로
- 계정 한도 확인: vCPU, EIP(5)
- 접속: `infra/aws/ssh.sh <역할>`(SSM)
- 공개 노출 실험: `terraform -chdir=infra/terraform apply -var experiment=true` → `HOURS=24 infra/aws/experiment.sh start` / `status` / `check` / `resume`(PC가 잠들었다 켜진 뒤) / `stop`
  - 감시와 자동 중단은 관리 PC에서 돈다. `stop`은 웹 공개만 닫고, 공격자가 심은 것은 서버를 내려야 사라진다
- 가용성 감시·자동 복구(12/5): `infra/aws/uptime.sh arm`(미끼 배치·실험 시작 뒤 — 지금 web-01 `.env`를 원래 설정으로 넣고 켬) / `disarm` / `status` / `drill`(12/4 사고 재현 → 자동 복구 확인). VPC 안 Lambda가 1분마다 web-01 HTTP 확인, 2분 실패면 경보(`source: 가용성`) + SSM으로 증거 복사(`/var/backups/incident-*`) → `.env` 복원 → 앱 재시작. 관리 PC가 잠들어도 돈다. **일부러 앱을 내리거나 `down.sh` 전에는 `disarm`**
- ARTEX 추가 실험(인터넷 공개 없이 같은 조건): `terraform apply -var experiment=true` → `NO_PUBLIC=1 HOURS=6 infra/aws/experiment.sh start` → `uptime.sh arm` → ARTEX 시작
- 내리기: `infra/aws/down.sh`. 노출 전 스냅숏은 지우지 않으므로 "남은 것 확인"에 나오면 삭제
- 다시 올리기 전: 운영 DB 비밀번호 교체(`moayeyak-db.pw`를 옮기면 provision이 새로 만듦, 12/5 교체함 — 옛 것은 `.used-1204`)·`SECRET_KEY`는 provision 때마다 새로 생김, DeepSeek API 키 폐기 검토. 디코이 `backup` 계정 아웃바운드 제한은 추가 실험 조건 유지를 위해 하지 않음(12/5)

## 로컬 랩
- `infra/local-vm/lab.sh up all` + `infra/local-vm/farm-host.sh up`(sudo를 붙이지 않는다). VM 재부팅은 `lab.sh reboot`만
- 환경 값을 고치면 `python3 infra/env/render.py local`
- 검사: `infra/checks/static.sh`(배포 전), `farm-host.sh check`, `infra/checks/detect.py`
- 미끼: `python3 baits/engine.py ...`, 기술 스위치 `engine.py feature <이름> on|off|status`

---

## 운영 B부 · 로컬 팜(WSL2) 복구

## 로컬 팜(WSL2) 복구 안내 — 네트워크·iptables가 꼬였을 때

로컬에서는 WSL2 자체가 팜이다(AWS 팜 m8i.large와 같은 구조: 한 OS가 KVM 하이퍼바이저 + 터널·라우팅). 팜 설정이 WSL2에 걸리므로,
문제가 생기면 아래 순서로 되돌린다. **위에서부터 시도하고, 안 되면 다음 단계로.** 어느 단계든 Windows는 영향을 받지 않는다.

### 0. 약속(설계 규칙) — 그래서 복구가 쉽다
- **부팅 때 자동으로 켜지는 것이 없다.** 팜은 `infra/local-vm/farm-host.sh up`으로만 켜진다(systemd 유닛 enable 안 함, `/etc/sysctl.d`에 안 씀).
  → **`wsl --shutdown` 한 번이면 커널 상태(규칙·경로·터널·sysctl·모듈)가 전부 원래대로.**
- 팜이 만드는 것은 이름으로 구별된다: 인터페이스 `relay`, `edh<번호>`, `ve-<이름>` / 경로표 `110~` `120` `141~` `191~` / 정책 규칙 pref `49~63` `161~` /
  nft 테이블 `edh_<번호>` `guest_build` `local_fwd` / iptables mangle의 `TTL --ttl-inc 1` 규칙 / Docker 쓸 때 `DOCKER-USER`의 relay·ve-·edh 허용 줄
- WSL2 자신의 `eth0`, 기본 경로, `local`·`main`·`default` 규칙(pref 0·32766·32767)은 **절대 건드리지 않는다**(검사가 확인 — `infra/checks/paths.local.txt`)

### 1. 기준선(11/23, 팜 올리기 전 WSL2 상태)
```
ip_forward = 0   rp_filter(all) = 2   arp_ignore(all) = 0   proxy_arp(all) = 0
ip rule:  0: from all lookup local / 32766: lookup main / 32767: lookup default
ip route: default via 172.25.48.1 dev eth0 (주소는 WSL 재시작 때 바뀔 수 있음)
인터페이스: lo, eth0 뿐 / Docker: 설치됨, 꺼짐 / /etc/wireguard 없음
```
iptables·nft 기준선은 팜을 올릴 때(팜 인터페이스가 하나도 없을 때) `out/local-farm/baseline-<시각>.txt`에 자동 저장, 내릴 때 `after-down-<시각>.txt` — `diff`로 남은 것 확인.

**11/23 처음 올릴 때 WSL2에 한 일**: 패키지 설치 `wireguard-tools iptables systemd-container nftables`(nftables는 "설정만 남은 제거" 상태였음 —
다시 설치하고 **부팅 서비스는 꺼 둠**: 켜지면 부팅 때 `/etc/nftables.conf`로 규칙을 전부 비워 Docker 규칙까지 지운다), 커널 모듈 `nbd wireguard tun xt_HL`(재부팅하면 사라짐).
지운 것 없음. 패키지를 되돌리려면 `sudo apt-get remove wireguard-tools iptables systemd-container nftables`(데이터와 무관).

### 2. 증상 → 먼저 볼 것
| 증상 | 확인 명령 | 정상 |
|---|---|---|
| WSL2에서 인터넷이 안 됨 | `ip route get 1.1.1.1` / `ip rule` | `dev eth0`, 규칙 3개 + 팜 규칙(pref 49~) — pref 0이 사라졌거나 main보다 앞에 낯선 규칙이 있으면 원인 |
| 랩 VM에 ssh 안 됨(127.0.0.1:22xx) | `ss -ltnp \| grep 22` / `pgrep -a qemu` | QEMU가 떠 있고 포트가 열림(QEMU 사용자망은 iptables와 무관) |
| VM끼리는 되는데 디코이로만 안 감 | `infra/local-vm/farm-host.sh check` (경로 단언) | 전부 ✓ |
| Docker 컨테이너 네트워크 이상 | `sudo iptables -S DOCKER-USER` | 팜이 넣은 줄은 `-i relay`·`-i ve-+`·`-i edh+`·`-o …` 허용뿐 |

### 3. 되돌리기 — 단계별
**1단계: 정리 스크립트(팜이 만든 것만 지움)**
```
infra/local-vm/farm-host.sh down     # 디코이 VM 정지 → 터널·규칙·경로·nft·TTL 규칙 제거 → sysctl을 기준선 값으로
```

**2단계: 손으로 하나씩(정리 스크립트가 실패했을 때)**
```
# 디코이 VM·트랩 컨테이너
for u in $(systemctl list-units --no-legend --plain 'guest@*' 'systemd-nspawn@trap-*' 'wg-quick@*' | awk '{print $1}'); do sudo systemctl stop $u; done
# 디스크 마운트
 sudo umount -R /var/lib/machines/* 2>/dev/null; for d in /dev/nbd*; do sudo qemu-nbd -d $d >/dev/null 2>&1; done
# 터널·디코이 인터페이스
for i in relay $(ip -o link | awk -F': ' '{print $2}' | grep -E '^(edh[0-9]+|ve-)' | cut -d@ -f1); do sudo ip link del "$i"; done
# 정책 규칙(팜 것만: pref 49~63, 161~199)
ip rule | awk -F: '$1>=49 && $1<=63 || $1>=161 && $1<=199 {print $1}' | while read p; do sudo ip rule del pref "$p"; done
# 경로표
for t in 110 111 112 113 120 141 142 191 192; do sudo ip route flush table $t; done
# nft 테이블
for t in guest_build local_fwd edh_1 edh_2; do sudo nft delete table ip $t 2>/dev/null; done
# iptables TTL 규칙(mangle) — 목록을 보고 같은 줄을 -A → -D로
sudo iptables -t mangle -S | grep TTL          # 예) sudo iptables -t mangle -D PREROUTING -i relay -j TTL --ttl-inc 1
# sysctl 기준선으로
sudo sysctl -w net.ipv4.ip_forward=0 net.ipv4.conf.all.arp_ignore=0 net.ipv4.conf.all.rp_filter=2
```

**3단계: WSL 재시작(가장 확실 — 0의 약속 덕분에 전부 원래대로)**
Windows PowerShell에서:
```
wsl --shutdown
```
그다음 WSL 터미널을 다시 열면 된다. 랩 VM은 꺼지므로 `infra/local-vm/lab.sh up all`로 다시 켠다(디스크는 그대로).

**4단계: 그래도 이상하면(파일이 남은 경우)**
팜이 쓰는 파일 위치 — 지워도 되는 것들:
```
/etc/wireguard/relay.* /etc/wireguard/edh*.*      # 터널 키·설정(지우면 터널 키가 바뀜 → 센서·EDH를 다시 설치해야 함)
/etc/guest/ /var/lib/guests/ /var/log/guests/      # 디코이 VM 정의·디스크(디스크를 지우면 디코이를 다시 만들어야 함)
/etc/systemd/system/guest@.service /usr/local/lib/relay/
```
지운 뒤 `wsl --shutdown`.

### 4. 연락이 안 될 때 나에게(Claude) 줄 정보
```
ip -br link; ip rule; ip route; ip route show table all | grep -v '^local' | head -40
sudo iptables -S; sudo iptables -t mangle -S; sudo iptables -t nat -S; sudo nft list tables
sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter net.ipv4.conf.all.arp_ignore
```

---

## 운영 C부 · 트러블슈팅 (원인 → 해결, 11/22~23)
| 증상 | 원인 | 해결 |
|---|---|---|
| **app-01·sensor 통째로 먹통**(sshd·PG까지) | 중계용으로 **local 경로표 규칙을 pref 0→1000으로 옮김** → networkd 재시작(업데이트 때 발생)이 "외래" 규칙을 지움 → 자기 주소로 오는 패킷을 못 받음 | EDH는 정책 규칙 없는 **이중 DNAT**(EDH: 주소:포트 → 169.254.200.1 → wg0, farm: 다시 EDH 주소로 DNAT, conntrack이 되돌림). 센서도 투영 주소를 자기 주소로 두지 않음. 공통 베이스에 `networkd.conf.d/10-keep-foreign.conf`(ManageForeign*=no). **원칙: 디코이 장치는 망가져도 운영 서버가 멀쩡해야(fail-safe)** |
| 재부팅 뒤 중계 꺼짐 | 부팅 순서(데몬이 터널보다 먼저) | moa-notify 5초 자가 복구(경로·관문 규칙), farm 규칙은 wg-quick PostUp·networkd `[Route]`/`[RoutingPolicyRule]` |
| farm veth 주소가 사라짐 | networkd 기본 `80-container-ve.network`와 시작 스크립트 경쟁 | veth 설정을 networkd 파일(`10-ve-*.network`)로 |
| 투영 주소 라우팅 루프 | 컨테이너가 죽어 경로가 빠지자 farm이 LAN으로 내보냄(같은 LAN에 센서) | farm에 `blackhole X/32 metric 1000`, 시작 스크립트는 항상 exit 0 |
| VM이 응답 안 함(배너 타임아웃) | **호스트 스왑 가득**(5대, 게스트 페이지 캐시는 balloon이 안 돌려줌) | lab.sh 메모리 표(합계 약 4.4GB). ClamAV 검사 때만 2GB로 따로 |
| 스크립트 실행 중 멈춤 | SSH 세션 안에서 networkd를 바로 재시작 | `systemd-run --on-active=1 ... restart systemd-networkd`(분리) |
| masquerade 중계가 들킴 | Redis `CLIENT LIST`에 addr=EDH 자신·laddr=트랩 내부 | 주소 변환 없는 터널(이후 이중 DNAT) — 서비스는 자기·상대 주소를 말한다 |
| 측정 도구가 서버를 오염 | 용어 목록을 명령 인자로 넘김 → sudo·auditd가 기록 | 셸 내장 printf → /dev/fd. 측정·배포 파일을 서버에 남기지 않기 |
| 미끼 엔진 버그들 | 원래 히스토리 exit 줄 삭제, 고아 미끼, "맥락 사라짐" 오판, 중복 배치, PATH, 규칙 오판 3개 | 덩어리 단위 삽입, pending 먼저 기록, 자기 미끼 자리 인식, plan 중복 거름, 2단계 적용, 목적지 감사 |
| QEMU LAN | socket listen/connect 한 방향만 | 멀티캐스트 공유 LAN |
| 정책 규칙이 ARP까지 가로챔 | 센서 local 앞 규칙 | proxy ARP(로컬 L2용, NIC에 IPv4 하나 필요) |
| **투영 경로 SSH가 키 교환(`KEX_ECDH_REPLY`)에서 멈춤**(배너·작은 HTTP는 됨) — 11/23 | farm 컨테이너 시작 스크립트가 relay 터널보다 먼저 돌아 응답 경로표(120)가 비었음 → 컨테이너 응답이 main을 타고 **같은 LAN으로 바로** 나가 터널을 우회 → 센서의 SYN-ACK MSS 조정(1340)을 못 받아 클라이언트가 MSS 1460으로 큰 세그먼트를 보냄 → 터널 MTU 1380에서 버려짐. 센서는 그 LAN 주소가 없어 ICMP frag-needed도 제대로 못 돌려줌(PMTU 블랙홀). 단서: 센서 `-i relay` MSS 규칙 0건, farm `ip route get … iif ve-stg-01` = enp0s3 | 응답 경로·규칙·MSS 조정을 `wg-quick@relay` PostUp으로(터널 수명 주기), 컨테이너 유닛 `After=wg-quick@relay`. **교훈: 경로가 비면 조용히 우회한다 — 터널을 쓰는 경로는 터널이 있어야만 존재하게** |


---

# 피드백 원문 (옛 feedback.md)
<!-- 옛 docs/feedback.md (12/6 문서 통합) -->

이 프로젝트(Deceptive-2)는 아래 피드백에 대한 답이다. 방향이 흔들리면 여기로 돌아온다.

## 핵심 요약
- 허니팟(SSH 중심) 분석 프로젝트에 대해 결과 나열보다 시도 과정과 학습 내용을 중심으로 보고서를 구성해야 한다는 지적
- 프로젝트 기간과 마감 설정이 부족했고, 현업 기준의 평가 목표와 기준을 먼저 세울 필요가 있음
- 디셉션 기능을 직접 구현하고 공격 시나리오까지 검증하는 방향이 실무 어필에 더 적합

## 프로젝트 결과보고서 구성 방향
- 결과 수치보다 시도 과정과 배운 점이 중요함 [00:10]
- 공격 기법 개수나 업로드 파일 수 같은 숫자만으로는 역량이 드러나지 않음 [00:10, 02:40]
- SSH 하나에 4일을 쓴 것은 진행 속도가 느린 것으로 평가됨 [00:44, 00:54]
- 데이터 수집 목적과 활용 방향을 본인 관점에서 명확히 설명해야 함 [04:24]

## 프로젝트 진행 방식 문제
- 마감 없이 목표가 수정되고 진행이 늘어져 프로젝트가 중단된 경우가 많음 [01:56, 02:12]
- 기간과 세부 목표를 정해 두고 진행해야 함 [02:28, 02:40]
- 프로젝트 성공 판정 기준과 커버리지 범위를 미리 정해야 함 [07:08, 07:19]
- 채용 공고를 기준으로 필요한 보고서 수준을 확인하는 방식이 필요함 [07:23]

## 디셉션 프로젝트 방향
- 성능 비교보다 시중 디셉션 솔루션의 기능을 직접 구현해 보는 것이 중요함 [13:51, 14:03]
- 구현 후 실제 공격자가 반응하는지까지 검증해야 함 [14:05]
- 클라우드 환경에 직접 구축해 기능을 검증하는 방식이 제안됨 [13:24]
- 공격 데이터 규모는 의미가 제한적이므로 기능 구현과 활용 가능성을 강조해야 함 [21:08, 22:08]
- 기능별 체크리스트와 WBS를 작성해 단계적으로 진행하는 방식이 권장됨 [14:38, 19:21]

## 신입 채용 관점
- 주니어 채용은 직무 고정보다 잠재력과 회사 기여 가능성을 보고 뽑는 경우가 많음 [16:23]
- 포트폴리오에는 자신이 어떤 사람인지 분명하게 드러나야 함 [17:00]
- 현업에서 필요한 요소를 기준으로 평가받는 자세가 필요함 [08:19, 08:53]

## 할 일 (→ 이 프로젝트에서의 대응)
1. 시중 디셉션 솔루션 목록과 기능 매뉴얼 조사 → 기능 체크리스트 — `docs/design.md(D·E부)` A부 (완료)
2. 선택한 디셉션 기능을 클라우드에 구현하고 실제 공격 시도로 동작 검증 — 기능 1~4 + 시나리오 1~3, 공격자 반응은 공개 노출 실험(`archive/plan-wbs.md` 5절)
3. 프로젝트 기간, 성공 판정 기준, 커버리지 범위 정의 + WBS — `archive/plan-wbs.md` (완료, 동결)
4. 목표 채용 공고 기준으로 보고서 수준과 방향 정리 — `docs/guide.md(직무 연결)` (완료)


---

# 직무 연결 (옛 03-job-mapping.md)
<!-- 옛 docs/03-job-mapping.md (12/6 문서 통합) -->

작성: 2026-11-19

## 1. 목표 직무
**원청(일반 기업 내부 보안팀)의 보안 엔지니어 — 클라우드 탐지 엔지니어링(Detection Engineering)**
- 보안관제(모니터링 교대 운영)가 아니라, 위협 시나리오 정의 → 로그 수집 → 탐지 룰 설계·튜닝 → 대응 자동화를 만드는 역할
- 아래 공고는 대부분 경력직이다. 신입 지원 시 "이 역량을 프로젝트로 증명했다"는 근거로 쓴다.

## 2. 분석한 공고 (2026-11-19 기준 공개 공고)
| # | 회사 · 포지션 | 핵심 요구사항 (공고 표현 요약) |
|---|---|---|
| A | 토스플레이스 Security Engineer (이벤트 분석/사고 대응) | 클라우드 SIEM 로그 수집·파싱 파이프라인 연동, 상관분석·탐지 룰 직접 설계, 위협 시나리오 설계, 오탐을 줄이는 탐지 품질 개선, EDR·네트워크·시스템 로그 기반 Detection Engineering(우대), AWS 등 클라우드 탐지·대응 경험, 탐지·대응 자동화 또는 LLM 효율화 경험, 사례 중심 서술 요구 |
| B | 쿠팡 Digital Trust · Detection Engineering 팀 | 위협 시나리오 정의 → 로그 수집 → 탐지 룰 배포 → 자동 대응 전 주기, Detection-as-Code(모든 탐지 로직을 코드로 관리), 네트워크·OS·클라우드·인증 로그 분석, AWS 보안 로그 구조와 위협 모델 이해, AI/LLM 활용 탐지 고도화 |
| C | 카카오뱅크 정보보호플랫폼팀 · 정보보호 데이터 엔지니어 | 이상 행위 탐지 환경 구축, 로그 수집 파이프라인과 보안 시나리오 개발, Elastic Stack 운영, 리눅스, 스크립트 언어, (우대) 다양한 로그 연동·분석, Ansible |

## 3. 요구 역량 → 프로젝트 증명 방법
| 요구 역량 | 공고 | 프로젝트에서 증명하는 방법 | 산출물 |
|---|---|---|---|
| 위협 시나리오 설계 | A·B·C | ATT&CK 기반 시나리오 3개(웹 침투→횡적 이동, 클라우드 키 탈취, 봇 행동 재현), 단계별 기법 ID | 커버리지 표, 단계별 탐지 결과표 |
| 로그 수집·파싱 파이프라인 | A·B·C | 각 호스트 auditd·sshd 로그 + AWS CloudTrail을 한 곳으로 수집, 공통 스키마로 정규화 | 파이프라인 구성도, 파서 코드 |
| 탐지 룰 설계 · 상관분석 | A·B | 미끼별 탐지 룰 + 침투 체인 상관분석(미끼 ID → 출발 내부 IP → 사용 계정 → 디코이 접속) | 룰 저장소, 상관분석 결과 |
| 오탐 튜닝 · 탐지 품질 | A | 자동화 도구(백업, 색인, 스캐너, 개발자 grep)를 포함한 48시간 기준선 → 오탐 원인 분석 → 억제 규칙 → 재실행, 억제 후에도 공격 탐지 유지 확인 | 오탐 분석표, 튜닝 전후 비교 |
| Detection-as-Code | B | 탐지 룰·억제 규칙·진정성 검증 세트를 Git으로 관리, 시나리오 재실행으로 회귀 테스트 | 저장소, 테스트 실행 기록 |
| 클라우드(AWS) 탐지·대응 | A·B | 가짜 IAM 키 사용 → CloudTrail → EventBridge → Lambda → 웹훅, 탐지 지연 실측 | 클라우드 경보 경로, 지연 분포 |
| 호스트(리눅스) 탐지 | A·C | ld.so.preload·cron·셸 시작 파일·shadow·authorized_keys 무결성 감시, LD_PRELOAD로 속는 도구 대신 /proc·커널 수준 확인 | 감시 규칙, 시나리오 3 결과 |
| 대응 자동화 | A·B | 웹훅 경보 자동 생성 | 경보 예시, 모드 설계 |
| LLM 활용 효율화 | A·B | **현재 공백.** 여유 시: 경보 발생 시 관련 로그를 LLM으로 요약해 경보 본문에 첨부 | — |
| Elastic Stack | C | Deceptive-2 라이브 저장소로는 미채택(1GB 인스턴스 제약·비용·3대 소규모 → 클라우드 네이티브 서버리스 파이프라인으로 대체). **플러스 알파 조각으로 커버**(5절) | 5절 로드맵 |

## 4. 이 대응표가 바꾼 설계
- 행위자 묶기를 HASSH 기준에서 **침투 체인 상관분석**으로 교체 — 공고 A의 "상관분석·탐지 룰", 실제 OS 디코이에서 수집 가능한 데이터로 구현 가능
- 오탐 기준을 "0건"에서 **오탐 튜닝 과정**으로 교체 — 공고 A의 "오탐을 줄이는 탐지 품질 개선"
- 룰·검증 세트를 코드로 관리하고 회귀 테스트 — 공고 B의 Detection-as-Code
- 보고서는 공고 A의 요구대로 사례 중심(목표 → 시도 → 막힌 점 → 검증 → 배운 점)

## 5. 플러스 알파 — Deceptive-2 범위 밖 별도 조각 (12/4 이후)
Deceptive-2(동결 범위)는 클라우드 네이티브·서버리스 탐지로 완결한다. 아래는 채용 공고 커버리지를 넓히는 **별도 포트폴리오 조각**으로, 본 프로젝트 WBS·마감에는 포함하지 않는다(완주 우선). 기록 목적 = 잊히지 않게.

- **ELK/Splunk 탐지** (공고 C "Elastic Stack 운영" 대응) — 로컬 단일 노드 ELK 또는 Splunk Free(클라우드 아님, ~$0). 입력 = ① Deceptive-2 침투 로그(CloudWatch Logs → S3 export → 로컬 적재, pull) + ② 공개 엔터프라이즈 데이터셋(Splunk BOTS, OTRF Mordor/Security-Datasets). 산출 = 상관 탐지 룰·대시보드·오탐 튜닝. 주장은 "규모 운영"이 아니라 **"현실적 공격 데이터로 SIEM 탐지 콘텐츠 직접 개발"**. 근거: SIEM 역량 = 규모가 아니라 탐지 콘텐츠·상관·튜닝이며, 다단계 침투 로그가 좋은 재료
- (후보) 컨테이너 + 이미지 스캔(Trivy/Grype)을 CI에 연동 — 컨테이너·DevSecOps 신호, 별도 레포

## 출처
- 토스플레이스 Security Engineer(이벤트 분석/사고 대응): toss.im/career, 원티드 378563, 리멤버 328273
- 쿠팡 Detection Engineering: 원티드 388331
- 카카오뱅크 정보보호 데이터 엔지니어: demoday.co.kr/recruits/3435
