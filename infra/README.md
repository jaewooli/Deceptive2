# infra — AWS 자원

VPC 10.0.0.0/16, public 10.0.1.0/24 / internal 10.0.2.0/24, 보안 그룹, S3 게이트웨이 엔드포인트, 인스턴스 3대, CloudTrail(단일 리전).

- 일정: 11/21 코드·로컬 부하 테스트, **11/28 AWS 구축 일괄**(11/21 일정 재배치, plan-wbs 7절)
- 근거: `docs/design.md` A부 2·3절, `docs/archive/plan-wbs.md` 6절
- `local-vm/`: 로컬 QEMU VM(Ubuntu 24.04 클라우드 이미지)으로 `servers/`를 계정 없이 미리 돌려 보는 도구(11/20). `vm.sh up|ssh|push|down|reset`, 테스트용 웹훅 수신기 `webhook_sink.py`. KVM 권한이 없으면 TCG로 느리게 돈다(`sudo usermod -aG kvm $USER` 후 `wsl --shutdown`, 11/20 적용 — 공통 베이스 설치 4분 32초 → 7초)
- 금지: NAT 게이트웨이. 보안 그룹·미끼는 사설 IP 기준(공인 IP는 재시작 시 바뀜)

---

# terraform (옛 infra/terraform/README.md)
<!-- 옛 infra/terraform/README.md (12/6 문서 통합) -->

`docs/design.md` A부 설계 + 11/22~23 변경(투영 센서·팜, KVM 디코이 VM)을 코드로 올린다.
**인프라 프로비저닝만** 담당하고, OS 설정·미끼·함정·디코이 VM은 범위 밖(SSM + 미끼 엔진 `baits/engine.py`, 변경 C).

## 상태
- 11/21: 첫 뼈대(VPC·서브넷 2개·SG 3개·호스트 3대), Terraform 1.17.2 + AWS provider 5.100.0, `validate` 통과
- **11/26: 지금 설계로 다시 씀** — farm 서브넷, sensor(+투영 ENI), farm(중첩 가상화), EDH 트랩 포트, backup-writer·backup-legacy, 백업·운영 버킷, CloudTrail + EventBridge(읽기 전용 호출 포함). provider **6.74.0**(중첩 가상화 옵션이 6.x에만 있음 — 스키마로 확인), random 3.9.1. `fmt -check`·`validate` 통과
- **apply·plan 전**: 11/28 자격증명 설정(IAM 사용자 admin, 프로필 `deceptive2`, `infra/aws-env.sh`). 서울 리전 m8i·c8i·r8i `nested-virtualization` 지원 확인(CLI). **EC2 vCPU 한도(L-1216C47A) 8 < 필요 10**(t3.small 4대 8 + m8i.large 2) → 한도 상향 필요
- state: **로컬**(백엔드 없음), `*.tfstate`·`terraform.tfvars`는 `.gitignore`

## 구성
```
versions.tf              provider/TF 버전 핀(aws ~> 6.74, random ~> 3.6)
variables.tf             리전·CIDR·admin_ip·AMI 고정·팜 타입·EDH 트랩 포트·투영 주소·웹훅
main.tf                  provider + 모듈 조립(서버 5대)
outputs.tf               aws.yml 채울 값(인스턴스 ID·사설 IP·팜 터널 끝·투영 ENI·AMI serial·버킷)
modules/
  network/      VPC·서브넷 3개(public·internal·farm)·IGW·라우트·S3 게이트웨이 엔드포인트
  security/     SG: web·app·db-backup(회사 서버) + relay(센서 관리)·relay-in(투영 ENI)·farm + EDH 트랩 포트
  ssm-role/     공통 SSM·CloudWatch 인스턴스 프로파일
  host/         ENI·EIP·인스턴스 1대(서버 5대가 같은 모듈 — 같은 모양)
  projection/   투영 ENI(디코이마다 하나, 주 IP = 투영 주소) + 센서에 붙이기
  storage/      moayeyak-db-backup-<난수6>(30일 만료)·moayeyak-ops-<난수6>(버전 관리)
  iam-backup/   backup-writer 역할(app-01) · backup-legacy 사용자(권한 0, 키 없음)
  cloudtrail/   단일 리전 추적(읽기+쓰기) → EventBridge(backup-legacy 호출 전부) → 웹훅(선택)
```

| 호스트 | 서브넷 | 타입 | SG | 프로파일 |
|---|---|---|---|---|
| web-01 | public | t3.small | web(80/443 ← 내 IP, 8080 ← VPC) | ssm |
| app-01 | internal | t3.small | app(22·5432·6379 ← VPC) | **backup-writer** |
| db-backup-01 | internal | t3.small | db-backup(전체 ← VPC) | ssm |
| sensor | internal(관리) + 투영 ENI | t3.small | relay(인바운드 없음) / relay-in(전체 ← VPC) | ssm |
| farm | farm | m8i.large(중첩) 또는 *.metal | farm(UDP 51820 ← sensor, 51821~ ← web·app) | ssm |

## 설계 메모 — 왜 이렇게
- **NAT 게이트웨이**(12/3 사용자 결정) → internal·farm 서브넷은 `0.0.0.0/0 → NAT`, 공인 IP 없음. EIP는 web-01과 NAT만(계정 EIP 한도 5 — 이전 구성에서 바꿀 때는 apply 두 번: 첫 번째는 기존 EIP 반납 전에 NAT EIP를 요청해 AddressLimitExceeded)
- **서버 안에서 보이는 이름**(IMDS): 보안 그룹 이름(`meta-data/security-groups`), 인스턴스 프로파일·역할 이름(`iam/info`). 그래서 디코이 SG를 `moayeyak-decoy-sg` → **`moayeyak-db-backup-sg`**(11/26 — 예전 이름은 디코이 안에서 curl 한 번에 "decoy"를 보여 줬음). 인스턴스 태그는 `instance_metadata_tags = disabled`로 IMDS에 안 보이게
- **세 회사 서버는 같은 모양**: 같은 AMI·타입·IMDS 설정(토큰 필수, hop 2 = Ubuntu 24.04 AMI 기본)·디스크·user_data 없음
- **AMI 교체 방지**: `ignore_changes = [ami]` — 새 AMI가 나와도 서버를 다시 만들지 않음(호스트 키·데이터·서사 흔적 소실 방지). 패치는 서버 안 unattended-upgrades
- **투영**: VPC는 주소를 그 주소를 가진 ENI에만 넘김(L2 없음) → 투영 주소 = 센서 투영 ENI의 주 IP. 센서 OS는 그 NIC에서 주소를 안 받고(`dhcp4: false`) relay로 넘김. 디코이마다 ENI 따로(같은 MAC 묶임 방지, HANDOFF 9절)
- **src/dst check 전부 켬**: 센서는 자기 ENI 주소로만 받고 내보내고, EDH는 이중 DNAT 뒤 자기 주소로 응답, 터널은 캡슐화 — 끌 곳 없음(첫날 확인)
- **터널 SG**: 센서·EDH가 `PersistentKeepalive`로 먼저 연결 → 팜만 인바운드
- **비밀값**: `backup-legacy` 액세스 키는 Terraform으로 안 만든다(state에 비밀 키 평문). 웹훅 URL은 `terraform.tfvars`에만(커밋 금지) — 단 state엔 남음

## 투영 주소 두 단계
투영 주소는 미끼 엔진의 블렌딩이 이웃을 보고 고른다(이웃 옆 주소). 그래서:
1. `projections = {}`로 `apply` → 서버 5대(센서는 관리 ENI만)
2. `infra/env/aws.yml` 채움 → `python3 infra/env/render.py aws` → `engine.py collect` → `engine.py plan`(투영 주소 결정)
3. 그 주소를 `terraform.tfvars`의 `projections`에 넣고 다시 `apply` → 투영 ENI가 센서에 붙음(인스턴스 재생성 없음)
4. `output projection_enis`의 NIC 이름(첫날 센서에서 MAC으로 확인)을 aws.yml `segments.<구간>.sensor_nics`에 → render → `engine.py apply`

## 알려진 한계
- **CloudTrail·EventBridge가 서울 리전 하나**(CLAUDE.md 단일 리전): 공격자가 다른 리전(또는 STS 전역 엔드포인트 → us-east-1 기록)으로 키를 쓰면 규칙에 안 옴 — **11/28 사용자 결정: 서울 하나 유지**(한계로 기록, 키를 밖으로 가져가 기본 리전 us-east-1에서 쓰는 경우는 못 잡음)
- **S3 객체 시각은 못 되돌림**: 백업 버킷은 서사상 2025-09부터지만 객체는 구축 날부터. 30일 만료로 구축 30일 뒤엔 "오래된 버킷의 최근 30일"과 같은 모양
- **IAM 생성일**(backup-legacy)도 못 되돌림 — 권한 0이라 공격자는 `iam:GetUser`로 못 봄
- OS hostname(결정: 역할 이름 그대로)은 Terraform이 아니라 OS 쪽(SSM, 공통 베이스)에서 — EC2 기본은 `ip-10-0-x-x`

## 쓰는 법
```sh
source ../aws-env.sh                           # 자격증명: 저장소 밖 ~/.config/deceptive2-aws(권한 600, 11/28)
cp terraform.tfvars.example terraform.tfvars   # admin_ip(curl -s https://checkip.amazonaws.com), 필요하면 alert_webhook_url
terraform init
terraform fmt -check -recursive && terraform validate
terraform plan        # -/+ (교체)가 서버에 나오면 멈추고 확인
terraform apply
terraform output -json
aws iam create-access-key --user-name backup-legacy   # T6 미끼 키(출력은 저장소·state에 두지 않고 엔진이 주입)
# 정리: terraform destroy (trail 버킷은 force_destroy — 필요한 로그는 먼저 내려받기)
```

## 12/1 추가
- 사고 대응 격리용 SG 2개(`modules/security` — 평소엔 어디에도 안 붙음, `forensics/respond.py`가 붙였다 뗌): `ir-flush`(0.0.0.0/0 in·out — 추적 중인 연결을 추적 해제 상태로) → `ir-isolation`(규칙 없음). 출력 `ir_security_groups`. SG 이름은 IMDS로 보이므로 일반 운영 용어
- EC2 모양 투영 디코이(12/1): 디스크 = 이웃 AMI 루트 스냅숏(`infra/aws/ami-to-farm.sh` — 볼륨을 팜에 붙여 qcow2로 변환 후 삭제), 메타데이터 = `infra/aws/guest_meta.py`(이웃 IMDS를 긁어 디코이 값으로) → 팜 `meta.py`가 IMDSv2·VPC DHCP로 답함
- 12/1에 실제로 한 재구축 순서·팜 수동 단계: `docs/archive/HANDOFF.md` 25절. destroy 전: backup-legacy 키 삭제(TF 밖), 백업·운영 버킷 비우기(버전 포함), 격리 시험 EBS 스냅숏 삭제(TF 밖)


---

# loadtest (옛 infra/loadtest/README.md)
<!-- 옛 infra/loadtest/README.md (12/6 문서 통합) -->

공통 에이전트 세트 + 역할 서비스 + 기준선 정상 작업(ClamAV 전체 검사)을 동시에 돌려 OOM이 나는지 본다.
**서버에 남기는 코드가 아니다**(`servers/` 밖). `/tmp`에 복사해 실행하고, 끝나면 임시 파일·프로세스를 지운다.

```sh
# 로컬 VM
infra/local-vm/vm.sh ssh 'cat > /tmp/loadtest.sh; sudo bash /tmp/loadtest.sh decoy 300; rm -f /tmp/loadtest.sh' < infra/loadtest/loadtest.sh
# AWS (계정 확인 후): 같은 스크립트를 SSM Run Command(AWS-RunShellScript)로
```

| 프로파일 | 거는 부하 |
|---|---|
| 공통 | 로그인 세션 execve 반복(auditd `50-user-cmd`), `clamscan -r /` |
| `decoy` | sshd 추가 3개(포트 2201~2203, IP별 sshd 대용) + 4개 sshd에 `backup` 공개키 로그인 실패 반복, PG `report_ro`·`sync_svc` 로그인 실패 반복(→ moa-notify 웹훅) |
| `app` | PG 로그인 실패 반복 + `pg_dumpall` 반복 |
| `web` | nginx → gunicorn(워커 2) `/`·`/stores` 동시 요청 |

출력: 에이전트 목록(세 서버 동일 확인용), MemAvailable 유휴·최저, OOM 수(`dmesg`), clamscan 최대 RSS, 최저 시점 상위 RSS.

## 로컬 VM에서 쓰는 것 (VM 전용, 서버 코드 아님)
- CloudWatch 에이전트 `onPremise` 모드는 자격증명이 없으면 `fetch-config`가 실패하고, 서비스는 옛 설정으로 재시작을 반복한다(RSS도 실제와 다름).
  VM에만 AWS 문서 예시 키(가짜 값)로 `/root/.aws/credentials [AmazonCloudWatchAgent]` + `/root/.aws/config [profile AmazonCloudWatchAgent] region`을 두고
  `CWAGENT_MODE=onPremise base/install.sh base`. 에이전트는 실제로 돌고 전송만 `UnrecognizedClientException`으로 거부된다
- web-01 VM은 앱 DB를 SQLite로(실제 web-01에는 PG가 없고 DB는 app-01) — gunicorn 메모리만 잰다
- 로컬엔 보조 IP가 없어 IP별 sshd를 포트로 나눈다. 프로세스 수·메모리는 같다

## 결과 (11/22분, 11/21 로컬 VM · Ubuntu 24.04.5 · 스왑 없음 = EC2 Ubuntu AMI 기본)
| VM | 메모리 | MemAvailable 유휴 → 최저 | OOM | clamscan |
|---|---|---|---|---|
| decoy (t3.small 상당) | 2 GiB | 1545 → 491 MiB | 0 | 최대 RSS 984 MiB, 300초 동안 검사 계속 |
| app (t3.micro 상당) | 1 GiB | 553 → 0 MiB | **1 (clamscan)** | 627 MiB에서 강제 종료 |
| web (t3.micro 상당) | 1 GiB | 326 → 3 MiB | **1 (clamscan)** | 538 MiB에서 강제 종료 |
| app, clamscan만(`/etc`) | 1 GiB | 577 → — | **1** | 574 MiB에서 강제 종료 — 부하가 겹쳐서가 아니라 clamscan 혼자로도 |
| app + 스왑 1GiB(VM에만 임시) | 1 GiB | 581 → 38 MiB | 0 | 600초 안에 안 끝남, 스왑아웃 약 93만 페이지(≈3.6GB) — 쓰래싱 |
| **app, clamscan 없음** | 1 GiB | 555 → 543 MiB | 0 | — |
| **web, clamscan 없음** | 1 GiB | 484 → 468 MiB | 0 | — |
| **app (t3.small)** | 2 GiB | 1596 → 452 MiB | 0 | 최대 RSS 1117 MiB |
| **web (t3.small)** | 2 GiB | 1482 → 502 MiB | 0 | 최대 RSS 979 MiB |

- **결정(11/21 최종)**: 세 서버에 **ClamAV 매일 전체 검사 cron**(`servers/base/clamav/`)을 두고, web-01·app-01은 **t3.small**. 백신을 깔고 검사를 안 하는 서버는 앞뒤가 안 맞고, 정기 검사는 실제로 미끼 파일을 여는 정상 작업이라 오탐 시험에도 그대로 쓰인다. 비용(약 +$8.7)은 후순위. (중간에 micro 유지 + web·app clamscan 제외로 갔다가 되돌림)
- clamscan을 뺀 1GiB(`NO_CLAM=1`, 11/21 로컬): **app 555 → 543 MiB, web 484 → 468 MiB, OOM 0**, 서비스 모두 active. EC2에서 다시 확인

- 에이전트 목록: 세 VM 모두 auditd·SSM 에이전트 snap 3.3.4793.0·CloudWatch 에이전트 1.300075.0b2061-1·freshclam·unattended-upgrades·cron active, `auditctl -l` 41줄
- OOM 때 죽은 것은 clamscan뿐(점수가 가장 높음). PG·gunicorn·에이전트·moa-notify는 살아 있음
- 디코이 웹훅 지연(PG 로그 시각 → 수신): p50 0.2초 / p95 0.4초 / 최대 0.5초. 1분 한도(moa-notify)를 넘는 폭주분은 보류(설계대로)
- 유휴 상위 RSS: CloudWatch 에이전트 약 135~145 MiB(가장 큼), SSM 에이전트 약 16 MiB, snapd 약 45 MiB
