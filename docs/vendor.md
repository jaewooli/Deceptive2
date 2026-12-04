# 벤더 기능

시중 디셉션 솔루션 조사와 구현 현황.

---

# A부 · 벤더 기능 조사

원래 문서: `01-vendor-feature-map.md`

## 시중 디셉션 솔루션 조사 — 디셉션의 핵심 문제와 벤더별 해법

작성: 2026-11-19 · 개정: 2026-11-19 (벤더 나열 → "디셉션이 풀어야 하는 문제" 기준 교차 분석. 근거는 특허·제3자 기술 리뷰·공식 문서)

> 읽는 법: 2절이 본론. 디셉션 제품이 공통으로 풀어야 하는 문제 6개를 세우고, 벤더가 각각 어떻게 풀었는지, 그 선택이 무엇을 대가로 치렀는지, 원청 내부 보안팀과 내 프로젝트에 무엇을 의미하는지를 본다. 3절은 근거가 된 벤더별 동작 사실. 근거 표시: [공식] [특허] [리뷰] [사례]

### 1. 조사 대상
| 제품 | 계보 | 구조 요약 |
|---|---|---|
| Proofpoint Shadow | Illusive Networks | 관리 서버가 엔드포인트에 미끼를 원격 배포(에이전트 없음), 미끼의 목적지는 트랩 서버·AD |
| SentinelOne Identity + Hologram | Attivo (BOTsink·ThreatStrike·ADSecure) | 실제 OS·골든 이미지 디코이 + 엔드포인트 미끼 + AD 응답 조작·연결 전환, Identity는 현재 S1 에이전트 일부 |
| Zscaler Deception | Smokescreen IllusionBLACK | 에뮬레이션 앱 대량 디코이 + 일부 완전 상호작용(RDP) + ZTNA 에이전트로 미끼 배포·자동 격리 |
| Acalvio ShadowPlex | — | 중앙 디셉션 팜 + VLAN별 경량 센서 터널로 디코이 투영, AI 블렌딩 |
| Thinkst Canary | — | 저상호작용 트립와이어 장비·토큰 (비교 기준점으로만 사용) |

### 2. 디셉션의 핵심 문제 6개와 벤더별 해법

#### 문제 1. 미끼를 "어떤 경로로" 실제 환경에 깔 것인가 (배포 채널)
| 벤더 | 해법 | 근거 |
|---|---|---|
| Illusive | 관리 서버가 엔드포인트 맥락(로그인 사용자, 실행 프로세스)을 읽고 기계별 미끼를 골라 원격 설치. 상주 에이전트 없음 | [특허] US10382483, [리뷰] KuppingerCole |
| Zscaler | 이미 깔려 있는 ZTNA 에이전트(Client Connector)가 미끼를 심음 | [해설] |
| SentinelOne | 이미 깔려 있는 EDR 에이전트의 Identity 모듈 | [공식] |
| Acalvio | AI 추천 엔진이 브레드크럼 내용·배치를 제안, 관리 콘솔에서 사이트·서브넷별 배포 | [공식][리뷰] |

**분석**
- 셋 중 둘(Zscaler, SentinelOne)은 디셉션을 위해 새 경로를 만들지 않고 **이미 고객이 운영하는 제어 평면(ZTNA·EDR 에이전트)에 얹었다.** Illusive는 에이전트 없이 원격 관리 접근으로 같은 효과를 낸다
- 즉 기업 환경에서 디셉션의 진짜 비용은 미끼를 만드는 것이 아니라 **수천 대에 깔고 유지하는 경로**다. 벤더 경쟁력이 미끼 종류보다 배포 채널에서 갈림
- **원청 시사점**: 디셉션을 도입할지는 "이미 가진 배포 채널(MDM, 구성 관리, EDR)에 얹을 수 있는가"로 판단해야 한다
- **내 프로젝트**: 미끼를 손으로 심지 말고 SSM(Run Command/State Manager) 또는 Ansible로 배포 → "이미 쓰는 관리 채널에 얹는다"를 그대로 재현. 미끼 교체·회수도 같은 채널로

#### 문제 2. 디코이를 진짜처럼 보이게 하면서 개수를 늘리는 법 (진정성 × 규모 × 비용)
| 벤더 | 해법 | 포기한 것 |
|---|---|---|
| Attivo | 실제 OS + 고객 골든 이미지 디코이, 네트워크에 투영 | 디코이당 자원 비용 |
| Smokescreen/Zscaler | 수백 종 내장 앱 에뮬레이션으로 대량 생성(MirageMaker), 깊이가 필요한 곳만 완전 상호작용 OS(RDP) | 에뮬레이션 디코이의 깊은 관여 시 일관성 |
| Acalvio | 중앙 팜에 디셉션을 두고 VLAN별 센서 터널로 그 구간 주소를 할당해 투영, AI가 주변 이름·서비스와 섞이게 속성 생성 | 터널 경유에 따른 네트워크 흔적 가능성(공개 측정 없음 — 추정), 블렌딩 품질 비공개 |
| Illusive | 디코이 서버보다 실제 엔드포인트 위 미끼를 주력, 고상호작용 VM은 별도 모듈(골든 이미지) | 미끼가 실제 단말에 있어 정상 작업과 충돌 위험 |

**분석**
- 진정성·규모·비용 셋을 동시에 만족한 벤더는 없다. 모두 **둘을 고르고 하나를 다른 장치로 보완**한다: Attivo는 진정성+규모를 고르고 비용을 투영으로 줄임, Zscaler는 규모+비용을 고르고 진정성은 선택적 실제 OS로 보완, Acalvio는 규모+비용을 고르고 진정성을 AI 블렌딩에 맡김
- 공통적으로 **"넓이(많은 디코이)"와 "깊이(실제 OS)"를 분리**한다. 하나의 디코이로 둘 다 하려 하지 않는다
- 투영의 실체(Acalvio 특허): OS 하나에 IP 여러 개가 아니라, **서로 다른 디셉션 여러 개를 중앙에 두고 네트워크 존재만 각 구간으로 옮김**
- **내 프로젝트**: 내 "디코이 투영"은 원리가 다르다(OS 하나에 IP 여러 개) → **단일 호스트 다중 주소(넓이용, 포트·배너만)**와 **실제 OS 디코이(깊이용)**로 역할을 명시적으로 나누고, 로그인 후 페르소나가 같아지는 한계를 "벤더가 중앙 팜을 택한 이유"로 정리

#### 문제 3. 감시를 공격자에게 들키지 않고, 끌 수도 없게 하는 법
| 벤더 | 해법 |
|---|---|
| Illusive | 엔드포인트엔 감시를 두지 않고 **미끼의 목적지(트랩 서버, AD 로그인 실패)에서 탐지** [리뷰]. 고상호작용 디코이 안의 감시는 **난독화된 루트킷으로 은닉** [리뷰] |
| Acalvio | 디셉션 자체가 중앙 팜에 있음 → 감시도 팜 쪽. 엔드포인트 에이전트리스 [공식] |
| SentinelOne · Zscaler | 감시를 **원래 깔려 있는 EDR·ZTNA 에이전트**에 둠 |

**분석 — 가장 중요한 발견**
- 언뜻 SentinelOne·Zscaler는 "에이전트가 보이는" 약점을 가진 것 같지만, 그 에이전트는 **회사의 모든 정상 단말에도 똑같이 깔려 있다.** 공격자 입장에서 EDR 에이전트는 이상 신호가 아니라 정상 환경의 일부다
- 즉 감시 장치가 단서가 되는 조건은 "감시 장치가 있다"가 아니라 **"디코이에만 있고 실제 서버엔 없다(또는 다르다)"**이다
- 이 관점에서 해법은 둘로 정리된다: (a) 감시를 디코이 밖(목적지·팜)으로 뺀다 — Illusive·Acalvio, (b) 감시의 겉모습을 운영 환경과 똑같이 맞춘다 — S1·Zscaler(이미 있는 에이전트 재사용), Illusive AIS(디코이에만 있는 감시는 루트킷으로 숨김)
- **내 프로젝트 — 설계 수정 필요**: 현재 성공 기준 "감시 장치 노출 단서 0개"는 잘못된 목표. 실제 회사 서버에도 CloudWatch 에이전트·auditd는 흔히 깔림 → 목표는 **"디코이의 감시 흔적이 운영 서버(app-01)와 동일"**이어야 한다. 디코이에만 있는 것(미끼 계정 전용 auditd 규칙, 5432를 연 Python 프로세스)만 구별 단서로 센다
  - 구현: app-01과 디코이에 **같은 에이전트·같은 기본 auditd 규칙 세트**를 깔고, 디코이 전용 규칙은 최소화
  - 남는 디코이 전용 흔적(더미 DB 리스너)은 목적지 탐지의 대가로 기록

#### 문제 4. 미끼가 실제 환경에 있을 때 오탐을 어떻게 막는가
| 벤더 | 해법 |
|---|---|
| Illusive | 기계별 맥락에 맞춘 미끼, 정책 기반 배포, 환경이 바뀌면 미끼도 갱신 [특허][리뷰] |
| Zscaler | 디코이를 "정상 사용자는 존재를 모르는 곳"에만 두고, 경보를 **확정 위협으로 간주해 자동 격리** [공식] |
| Acalvio | AI가 다수 경보를 자동 분류해 고신뢰 경보만 생성 [공식] |
| SentinelOne | AD 조회 결과를 숨기거나 가짜로 줄 때 공격자로 판단된 조회에만 적용(판단 방식은 공개 자료로 확인 못 함) |

**분석**
- Zscaler의 "경보 = 확정 위협 → 자동 격리"는 **오탐률이 사실상 0일 때만** 성립한다. 자동 대응의 수준은 오탐률이 결정한다
- 따라서 오탐 튜닝은 품질 개선이 아니라 **어떤 미끼에 자동 대응을 걸 수 있는지를 결정하는 관문**
- **내 프로젝트 — 설계 연결**: 차단 모드(여유 시)를 켜는 조건을 "기준선에서 오탐 0건이었던 미끼 유형에만"으로 명시. 오탐 분석표에 미끼 유형별 열을 두고, 유형별로 "자동 차단 가능 / 경보만"을 판정 → 오탐 튜닝과 대응 모드가 하나의 논리로 이어짐

#### 문제 5. 경보가 울린 뒤 무엇을 얻을 것인가 (탐지 후 가치)
| 벤더 | 해법 |
|---|---|
| Illusive | 트랩 서버가 응답을 일부러 늦추는(tar-pit) 동안 관리 서버가 **공격자가 출발한 실제 엔드포인트에 포렌식 도구를 즉석 투입** [특허] |
| Attivo/Hologram | 디코이 안에서 공격자 행동 전체를 기록, 가짜 데이터 제공, 위협 정보 수집 [공식] |
| Zscaler | 침해된 사용자의 실제 앱 접근을 즉시 차단 [공식] |

**분석**
- Illusive가 포렌식을 **디코이가 아니라 출발 엔드포인트**에서 한다는 점이 핵심. 원청 대응자에게 가장 급한 정보는 "공격자가 디코이에서 뭘 했나"보다 **"어느 실제 서버가 뚫렸고 거기에 무엇이 남았나"**다
- Attivo식 관찰은 위협 정보(공격자 도구·기법)에 강하고, Illusive식은 사고 대응(침해 범위 확정)에 강하다
- **내 프로젝트 — 기능 추가 제안(작음, AWS 네이티브)**: 경보 발생 시 침투 체인 상관분석이 찾아낸 **출발 내부 IP의 인스턴스에 SSM Run Command로 포렌식 스냅샷**(프로세스 목록, 네트워크 연결, 최근 로그인, 최근 변경 파일, 셸 히스토리)을 자동 수집해 경보에 첨부 → Illusive의 "출발지 포렌식"을 직접 구현. 더미 DB 리스너의 응답 지연(tar-pit)은 수집 시간을 버는 장치로 함께 검증(여유 시)

#### 문제 6. 디셉션과 실제 노출 제거(위생)의 관계
| 벤더 | 해법 |
|---|---|
| Illusive | Attack Surface Manager로 엔드포인트의 실제 불필요 자격증명·연결을 찾아 제거하는 기능을 디셉션과 함께 제공 [리뷰] |
| Attivo | ADAssessor 등으로 AD 노출 평가 병행 [공식] |

**분석**
- 공격자가 미끼를 고를지 실제 자격증명을 고를지는 경쟁 관계다. **실제 남은 자격증명이 많을수록 미끼가 선택될 확률이 떨어진다** → 그래서 위생과 디셉션을 묶어 판다
- **내 프로젝트**: 내 AWS 미끼 서사("역할 전환 후 남은 장기 키") 자체가 위생 실패 사례. 보고서에서 "원청이라면 먼저 실제 장기 키를 찾아 없애고, 그 자리에 미끼를 둔다"로 정리하고, 진정성 검증과 별개로 **app-01·web-01에 실제로 남은 자격증명이 없는지 점검하는 항목**을 시나리오 전 점검에 추가

### 3. 근거: 벤더별 동작 사실
#### Proofpoint Shadow (Illusive)
- 구성: Deception Management Server + 트랩 서버 [리뷰·특허]. 공식 자료는 "에이전트나 악용될 수 있는 허니팟을 쓰지 않는다"고 하지만 구조상 트랩 서버(미끼의 목적지)는 존재 — 정확히는 "엔드포인트에 상주 에이전트가 없다"
- 맥락 기반 맞춤 미끼 배포 [특허 US10382483], 실제 호스트 포트를 디코이 포트로 쓰고 트랩 서버로 중계 [특허 US10404747 — 11/22 원문 확인: "endemic decoy host", 안 쓰는 포트만, bind 시 양보]. (11/22 정정: "연결 테이블에 트랩 서버가 보이게 하는 미끼" US10375110은 Illusive가 아니라 **Attivo** 특허 "Luring attackers towards deception servers" — 아래 Attivo 항목으로 옮김)
- 트랩 서버 tar-pit + 출발 엔드포인트 포렌식 투입 [특허 US10382484], 일부 미끼는 AD 로그인 실패로 경보 [리뷰]
- 고상호작용 VM(골든 이미지) + 난독화 루트킷 감시, 실제 노출 제거 모듈 [리뷰]

#### SentinelOne (Attivo)
- BOTsink 디코이: 실제 OS·서비스, 운영 골든 이미지 맞춤, 네트워크에 투영 [공식 데이터시트]
- ThreatStrike: 가짜 자격증명, SSH 토큰, 클라우드 키, SMB 공유·매핑 드라이브 [공식]
- 연결 테이블 미끼 [특허 US10375110 B2, 11/22 원문 일부 확인]: 엔드포인트 에이전트가 디코이로 **페이로드 없는 TCP 핸드셰이크**만 해서 netstat·ARP 캐시에 디코이가 보이게 하고, 무작위 간격으로 다시 맺음. 디코이는 상태를 만들지 않고(SYN 쿠키) **페이로드가 오면 공격자**로 판정. NBNS·브라우저 공지로 `net view`에도 노출(Windows)
- ADSecure: AD 조회 결과 은닉·가짜 결과, Deflect: 악성 연결을 디코이로 전환 [공식]
- 미끼 목적지는 블랙홀 IP도 가능하나 디코이가 있으면 현실감 상승 [공식 블로그], Hologram은 환경을 학습해 운영 시스템 옆에 디코이 자동 생성 [공식]

#### Zscaler (Smokescreen)
- IllusionBLACK: BSD 기반, 디코이용 보안 하이퍼바이저 [리뷰], MirageMaker로 수백 종 내장 앱 디코이 대량 생성 [리뷰], 서브넷마다 디코이·AD 통합·엔드포인트 미끼 [공식], 디코이 직원(전화·이메일) [리뷰]
- 현재: ZTNA 에이전트가 미끼 배포, RDP 완전 상호작용 디코이 [해설], 경보를 확정 위협으로 보고 자동 격리 [공식]

#### Acalvio
- 특허 "Tunneling for Network Deceptions": 투영 지점을 터널 한쪽 끝, 반대쪽은 디셉션 센터. 디셉션에 그 네트워크 주소를 할당해 노드처럼 보이게 [특허·공식]
- 팜에 에뮬레이션·물리 장치 혼재, 터널별 맥락 유지 [특허], 즉석 생성·상호작용 수준 조절 [리뷰], AI 블렌딩(호스트명·사용자명·서비스·브레드크럼) [리뷰·공식], 에이전트리스 [공식]

#### Thinkst Canary (비교 기준점)
- 저상호작용 트립와이어. AWS 키 토큰은 Thinkst 소유 계정 CloudTrail 경유, 공식 문서상 2~30분 지연 [공식] — 내 AWS 키 5분 목표의 현실성 근거로만 사용
- 공개 토큰은 TruffleHog가 계정 ID로 판별 [사례] — 내 계정으로 직접 만드는 근거

### 4. 이 분석이 내 설계에 요구하는 변경 (제안 — 확정 전)
> 4·5절은 11/19 조사 시점의 제안·계획이다("여유 시" 등). 실제 구현 상태는 B부가 기준.
| # | 변경 | 근거 문제 | 일정 영향 |
|---|---|---|---|
| A | 성공 기준 "감시 장치 노출 0개" → **"디코이의 감시 흔적이 운영 서버와 동일, 디코이 전용 흔적만 구별 단서로 셈"**. app-01과 디코이에 같은 에이전트·기본 규칙 세트 | 문제 3 | 없음(11/22 구성 시 함께) |
| B | "디코이 투영" → **"단일 호스트 다중 주소(넓이)" + "실제 OS 디코이(깊이)"**로 명칭·역할 분리 | 문제 2 | 없음 |
| C | 미끼 배포를 **SSM/Ansible**로(손 배포 금지), 회수·교체도 같은 채널 | 문제 1 | 11/26 소폭 |
| D | 오탐 분석표에 **미끼 유형별 자동 차단 가능 여부** 판정, 차단 모드는 오탐 0 유형에만 | 문제 4 | 없음(12/1 분석 시) |
| E | 경보 시 **출발 인스턴스에 SSM Run Command 포렌식 스냅샷** 자동 수집·첨부 | 문제 5 | 11/29 반나절 — 대신 HASSH(여유 시) 삭제 |
| F | 시나리오 전 **실제 남은 자격증명 점검** 항목 | 문제 6 | 12/2 30분 |

### 5. 기능 단위 대응 (구현 체크용)
| 벤더 기능 | 내 구현 | 범위 |
|---|---|---|
| 실제 OS·골든 이미지 디코이 (Attivo, Illusive AIS, Zscaler RDP) | **기능 1** 실제 OS 디코이 (깊이) | 포함 |
| 중앙 팜 + 터널 투영 (Acalvio) / 에뮬레이션 대량 디코이 (MirageMaker) | **기능 1** 단일 호스트 다중 주소 — 포트·배너 분리 (넓이, 원리가 다름을 명시) | 포함 (3시간 상한) |
| 자동 블렌딩 (Acalvio, Hologram) | **기능 1** 진정성 검증 세트 — 구별 단서 측정과 수동 보완 | 포함 — 차별점 |
| 맥락 기반 엔드포인트 미끼 (Illusive, ThreatStrike, Zscaler) | **기능 2** `.env`·`~/.ssh/config`·`~/.bash_history`·DB 접속 정보, SSM/Ansible 배포 | 포함 |
| 자격증명 저장소 미끼 (Illusive, ThreatStrike, S1 Identity) | **기능 2** `ssh-agent` 미끼 키, 프로세스 환경변수 미끼 | 포함 |
| 목적지 탐지·트랩 서버 (Illusive) | **기능 2** 더미 DB 리스너, **기능 1** 디코이 로그인 경보 | 포함 |
| 클라우드 허니토큰 (Canary, Acalvio) | **기능 2** 장기 키 `backup-legacy`, 내 계정 CloudTrail → EventBridge → Lambda → 웹훅 | 포함 |
| 결과 기반 감시 | **기능 3** P0: authorized_keys·ld.so.preload·cron.d | 포함 |
| 디코이 행동 기록 (Attivo, IllusionBLACK) | **기능 4** 디코이 세션 명령 첨부, 판별·정찰 명령 표시 | 포함 |
| 출발지 포렌식 (Illusive) | **제안 E** SSM Run Command 포렌식 스냅샷 | 제안 |
| tar-pit (Illusive) | 더미 DB 리스너 응답 지연 | 여유 시 |
| 경보 연동·상관분석 | **기능 4** 웹훅 + CloudWatch Logs, 침투 체인 상관분석 | 포함 |
| 경보 억제 | 오탐 튜닝 — 원인별 억제 규칙, 미끼 유형별 자동 대응 판정(제안 D) | 포함 |
| 자동 격리 (Zscaler) | 차단 모드 — 오탐 0 미끼 유형에만 | 여유 시 |
| AD 응답 조작·연결 전환 (ADSecure, Deflect) | — | 제외 (대비로 언급) |
| AI 자동 배치·동적 생성 (Acalvio) | — | 제외 |
| 노출 제거 (Illusive ASM, Attivo ADAssessor) | **제안 F** 실제 남은 자격증명 점검 | 제안 |

### 6. ATT&CK 커버리지
#### 6-1. P0 — 성공 기준 판정 대상 (탐지율 100% 요구)
| 시나리오 | 단계 | ATT&CK | 탐지 기능 |
|---|---|---|---|
| 1 웹 침투→횡적 이동 | 초기 침투 | T1190 | 탐지 대상 아님(전제) |
|  | 자격증명 탐색 | T1552.001, T1552.004 | 기능 2 (미끼 파일 열람 감시 — 호스트 쪽) |
|  | 내부 정찰 | T1018, T1046 | 기능 1 (디코이 포트 접속 — 목적지 쪽) |
|  | 디코이로 SSH 이동 | T1021.004, T1078 | 기능 1·2 (미끼 계정 로그인 — 목적지 쪽) |
|  | 디코이 내 판별·정찰 명령 | T1497.001, T1497.002, T1518.001 | 기능 4 (로그인 경보에 세션 명령 첨부) |
|  | 미끼 DB 계정 사용 | T1078 | 기능 2 (더미 DB 리스너 — 목적지 쪽) |
| 2 남은 장기 AWS 키 | 키 사용 | T1552.001 → T1078.004 | 기능 2 (호스트 1차 + CloudTrail 2차) |
| 3 봇 행동 재현 | SFTP 반입 | T1105 | 기능 3·4 |
|  | 지속성 | T1574.006, T1053.003, T1098.004 | 기능 3 (P0) |

#### 6-2. P1 — 구현한 만큼 별도 보고
| 시나리오 | 단계 | ATT&CK | 탐지 기능 |
|---|---|---|---|
| 3 봇 행동 재현 | 실행·숨김 | T1059.004, T1564.001 | 기능 3 |
|  | 지속성(셸 시작 파일) | T1546.004 | 기능 3 |
|  | 자격증명 덤프 | T1003.008 | 기능 3 |
|  | 삭제된 페이로드 증거 | — | 기능 3 (사본 보존) |

### 출처
**Proofpoint Shadow (Illusive)**
- [공식] https://www.proofpoint.com/us/products/identity-threat-detection-response/shadow
- [공식] https://www.proofpoint.com/sites/default/files/solution-briefs/pfpt-au-sb-shadow.pdf
- [리뷰] https://www.scworld.com/product-test/illusive-networks-illusive
- [리뷰] https://www.kuppingercole.com/research/ev80426/illusive-platform
- [특허] US10382483 https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10382483
- [특허] US10382484 https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10382484
- [특허] US10375110 https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10375110
- [특허] US10404747 https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10404747

**SentinelOne (Attivo)**
- [공식] BOTsink 데이터시트 https://www.asia-net.com.hk/wp-content/uploads/2021/11/Attivo_Networks-Botsink-Family.pdf
- [공식] Attivo 포트폴리오 https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-13/documents/700039/960932579304887-service-definition-document-2022-05-13-1543.pdf
- [공식] Attivo 디셉션 백서 https://www.mtechpro.com/marketing/newsletter/2019/oct/dyncontent/Attivo_Networks_Understanding_Deception_technology_FINAL_9112019.pdf
- [공식] https://fr.sentinelone.com/?p=1639
- [공식] https://www.sentinelone.com/blog/exit-sandman-how-sentinelone-deflects-apt-level-identity-security-risks/

**Zscaler (Smokescreen)**
- [공식] https://www.zscaler.com/products/deception
- [공식] https://www.zscaler.com/blogs/product-insights/introducing-integrated-deception-part-world-s-first-and-only-next-gen-ztna
- [리뷰] https://www.scworld.com/news/smokescreen-illusionblack
- [리뷰] https://www.scworld.com/product-test/smokescreen-technologies-illusionblack-3-7
- [공식] https://www.smokescreen.io/lateral-movement-detection/
- [해설] https://www.securityscientist.net/blog/12-questions-and-answers-about-zscaler-deception/

**Acalvio**
- [공식] https://www.acalvio.com/blog/cyber-deception/tunneling-for-network-deceptions/
- [특허] https://patents.google.com/patent/WO2017189765A1/en
- [리뷰] https://www.scworld.com/news/acalvio-technologies-shadowplex
- [리뷰] https://www.csoonline.com/article/562559/acalvio-weaves-a-web-of-deception-on-demand.html
- [공식] https://www.acalvio.com/?p=2325
- [공식] https://www.acalvio.com/resources/guide/acalvio-cyber-deception-buyers-guide/

**Thinkst Canary**
- [공식] https://docs.canarytokens.org/guide/aws-keys-token.html
- [사례] https://grafana.com/blog/canary-tokens-learn-all-about-the-unsung-heroes-of-security-at-grafana-labs/

**주의**: 특허는 출원 시점 설계라 현재 제품과 다를 수 있음. 인수 이후 구조 변화 가능(특히 SentinelOne Identity는 현재 에이전트 기반)

---

# B부 · 구현 현황

원래 문서: `06-vendor-implementation.md`

## 시중 디셉션 솔루션 기능별 구현 현황 (11/27 작성, 이후 갱신분 포함)

> 12/3~4 AWS 실전 결과(Deflect가 AWS에서도 켜져 있었음, T1·T2·T5·T7 사용 등)는 `projects/02-operation-validation.md`가 최신이다. 아래 표의 "AWS 미검증" 표기는 작성 시점 기준.

벤더 제품마다 **주요 기능 → 이 프로젝트에서 했는지 → 어떻게 했는지(파일) → 어떻게 확인했는지 → 벤더 방식과 다른 점**을 한 표로 정리한다.
근거 자료: 벤더별 동작 사실은 `vendor.md` A부 3절, 고르고 안 고른 이유는 `design.md` B부 22절, 진행 기록은 `archive/HANDOFF.md`, 막힌 점은 `04-learning-log.md`.

상태 표시
- ✅ 구현·검증 완료
- ◐ 일부 구현 또는 벤더와 다른 방식(차이를 적음)
- ⏳ 일정은 잡혔지만 아직 안 함
- ❓ 할지 말지 결정 안 남
- ❌ 하지 않음(이유를 적음)

스위치: `baits/engine.py feature <이름> on|off`. 끄면 그 기술의 흔적이 환경에서 전부 사라지고, 검사는 `infra/checks/features.spec`이 한다(11/23 원칙).

---

### 1. Proofpoint Shadow (옛 Illusive Networks)
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 맥락 기반 미끼 배포 (US10382483). 에이전트 없이 관리 서버가 엔드포인트 맥락을 읽고 맞춤 미끼를 놓음 | ✅ 스위치 `breadcrumbs` | `baits/engine.py`의 collect → plan → apply/verify/rotate/recall. 서버 맥락 수집은 `collect_context.py`, 미끼 유형은 `bait_types.py`, 규칙은 `constraints.yml`. 배포 채널은 Ansible(`playbooks/`)이고 AWS에선 SSM으로 바꿈. 배치는 레지스트리 `out/baits/registry.json`에 기록하고, `engine.py whois <값>`으로 미끼 ID를 털린 위치로 되짚음 | 미끼 6개 배치. 탐지 검사(`infra/checks/detect.py`) T1 `.env` 0.7초, T6 1.2초. 시나리오 1에서 미끼 ID → web-01까지 되짚음 | 원본은 Windows 엔드포인트 대상이라 Linux 서버 맥락(계정·히스토리·서비스 환경 파일)으로 옮김. T7(공개 `/.env`)은 12/2 실험 |
| 트랩 서버 중계 (US10404747). 운영 서버의 안 쓰는 포트를 트랩 서버로 넘기고, 진짜 서비스가 그 포트를 쓰면 양보 | ✅ 스위치 `trap` | 운영 서버(EDH) → WireGuard → 팜 트랩 컨테이너(`servers/detection/edh-tunnel.sh`, `servers/hosts/farm/trap/`). 진짜 서비스가 bind하면 양보. 살아 있는 트랩 포트만 가리키는 `cache_hint` 미끼 | 배치 3개. 탐지 검사 app-01 6379 → 트랩 1.1초. 시나리오 1 체인에 포함 | 양보할 때 1초 틈. 같은 특허 청구항 1의 "브라우저 미끼 → 가짜 웹사이트 트랩"은 **안 함**(아래 행) |
| ↳ 브라우저 미끼 → 가짜 웹사이트 트랩 (같은 특허 청구항 1) | ❌ (11/27 결정) | — | — | 서버에 브라우저가 없음. 보고서에 안 한 이유로 기록 |
| 출발지 포렌식 (US10382484). 트랩 경보가 오면 출발 컴퓨터에서 트랩에 접속 중인 프로세스 P를 찾아 활동을 기록 | ✅ 스위치 `forensics` | 관리 쪽 상관기 `forensics/correlate.py`가 경보를 받으면 출발 서버에 수집기 `collect.py`를 표준입력으로 보냄(서버에 파일이 안 남고 ps엔 `python3 -`만 보임). `/proc`만으로 소켓 → P를 찾고 최대 300초 추적. P가 이미 끝났으면 감사 기록에서 복원. 즉시 경보(접속 첫 줄)는 `moa-notify` | P 특정 0.57~0.9초(11/24). 시나리오 1에서 출발 프로세스 = deploy의 bash, 앞 홉 SSH 주소까지 잡음. 11/27에 가짜 P(`systemd[1]`)를 고침 | 벤더는 트랩 경보에만 수집하지만, 여기선 미끼 열람(감사) 경보에도 수집함(벤더보다 이른 시점). 로컬 전달은 SSH, AWS는 SSM Run Command(11/29) |
| tar-pit (US10382484). 트랩이 응답을 늦춰 포렌식 시간을 범 | ◐ 스위치 `forensics`에 묶임 | ① PG `auth_delay` 3초(공통 베이스, app-01·디코이 같게) ② 팜 연결 tar-pit `servers/hosts/farm/tarpit.sh`(relay 출구 SYN+ACK 2초, 값은 `forensics/config.yml tarpit_ms`) | 짧은 연결(투영 SSH 인증 실패·디코이 PG 실패)에서도 P를 특정하게 됨 | SSH 공개키 실패는 OpenSSH 9.6에 지연 수단이 없음. 대가로 투영 디코이 첫 접속이 2.22초(app-01 0.03초) — 한계로 유지(11/26 결정) |
| 일부 미끼는 AD 로그인 실패로 경보 | ◐ 같은 발상을 DB로 | 미끼 DB 계정(`report_ro`·`sync_svc`)을 일부러 안 만듦 → 디코이 PostgreSQL 로그인 실패 자체가 경보(`log_connections`) | 시나리오 1에서 postgresql 경보 4건(접속 시작·인증 실패) | AD가 없어서 DB 로그인 실패로 같은 원리를 씀 |
| 고상호작용 VM(골든 이미지) 디코이 | ✅ 항상 켬 | db-backup-01(실제 Ubuntu 24.04, 재구축 서사). 투영 디코이는 팜 안 KVM VM — 로컬은 공식 클라우드 이미지, **AWS는 이웃과 같은 AMI 루트 스냅숏 + EC2 모양**(12/1: i440fx·DMI Amazon EC2/t3.small·인스턴스 ID 자산 태그·CPU 이름 8259CL·NVMe·ens5·UEFI, 팜 meta.py가 IMDSv2·VPC DHCP 흉내 → detect-virt amazon·cloud-id aws·커널 -aws·MemTotal 1905MB가 이웃과 같음. 못 맞춤: NVMe 모델·PCI 제조사 ID·IDE 장치·NIC 드라이버 virtio_net) | 진정성 재측정(11/26): 자동 층의 디코이 전용 단서 0 | 자체 설계라 스위치 없음 |
| 디코이 안 은닉 감시(난독화 루트킷) | ❌ | — | — | 감시를 숨기는 대신 **모든 서버에 같은 감시**(변경 A)를 둠. 숨긴 감시는 들키는 순간 디코이로 확정됨(`design.md` B부 22절) |
| 노출 제거 모듈(ASM). 실제로 남아 있는 자격증명·경로를 찾아 없앰 | ✅ 12/1(탐색·분류) | `forensics/exposure.py scan` — 관리 쪽에서 회사 서버에 표준입력 수집기(서버에 안 남음): SSH 개인키(암호 여부)·AWS 자격증명·.pgpass/.netrc/.git-credentials·설정 파일 평문 비밀·URL 비밀번호·셸 기록·프로세스 환경변수·연결(known_hosts·ssh config). 패키지 원본 그대로인 파일은 dpkg md5로 제외. **값 단위로 레지스트리 미끼와 실제 노출을 나눔** | AWS 12/1: 불필요한 실제 자격증명 0건. 실제 4건 = web-01 앱 실행에 필요한 운영 DB 자격증명·Flask 비밀키(.env·moayeyak 환경). app-01 postgres known_hosts(옛 백업 서버) = 서사 흔적 | 자동 **삭제**는 안 함(필요한 자격증명과 섞여 있음 — Illusive ASM도 관리자 승인 후 정리). 처음엔 파일 단위로 붙여 같은 .env의 진짜 운영 DB 자격증명이 "미끼"로 가려졌음(12/1 고침) |

### 2. SentinelOne Identity·Hologram (옛 Attivo Networks)
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| BOTsink 실제 OS 디코이(운영 골든 이미지에 맞춤) | ✅ | 위 Illusive 고상호작용 디코이와 같음(db-backup-01 + 팜 KVM VM). 이웃 서버와 같은 공통 베이스(auditd·CloudWatch·SSM·ClamAV) | 진정성 검증 세트 `validation/` 44개 항목 | 운영 골든 이미지가 없어서 이웃 서버를 따라 손으로 맞춤(재구축 서사) |
| ThreatStrike 엔드포인트 미끼(가짜 자격증명·SSH 키·클라우드 키) | ✅ (`breadcrumbs`) | T2 ssh config + 미끼 키 A, T4 ssh-agent 미끼 키 B, T6 `backup-legacy` AWS 키, T1·T5 DB 접속 정보 | 탐지 8경로 중 미끼 관련 전부 60초 안 | SMB 공유·매핑 드라이브는 Windows라 없음. T6 실제 IAM 키는 11/28 |
| 연결 테이블 미끼 (US10375110). 페이로드 없는 핸드셰이크만 해서 `netstat`에 디코이가 보이게 하고, 페이로드가 오면 공격자로 판정 | ✅ 스위치 `conntable` | report-sync 서비스가 디코이와 맺어 두는 연결(`bait_types.py` SyncService) + db-backup-01의 페이로드 관문(15432, `moa-notify`). 페이로드가 오면 "첫 페이로드 nB → 서비스로 넘김" 경보 | 시나리오 1에서 관문 경보 2건 | SSH처럼 서버가 먼저 말하는 프로토콜엔 관문을 못 씀. NBNS·`net view` 노출은 Windows라 없음 |
| 디코이 행동 기록(세션 전체·반입 도구) | ✅ 스위치 `engagement` | db-backup-01은 `moa-notify sessions`(공통 감사 규칙 user-cmd·user-file로 세션 명령·만든 파일 내용과 해시). 투영 디코이는 팜이 디코이 디스크를 읽기 전용으로 읽음(`qemu-nbd -s`) + `ve-<이름>` pcap | 시나리오 3에서 명령 15개·파일 3개, 시나리오 1에서 명령 9개 | 투영 디코이는 세션이 끝나고 4~14초 뒤에 도착, 메모리에만 있는 것은 못 봄 |
| ↳ db-backup-01의 디코이 밖 트래픽 녹화 | ❌ (11/27 결정) | 후보: AWS VPC Traffic Mirroring | — | 서버 안에서 녹화하면 디코이 전용 흔적이 생겨서 안 함. 핵심 구축엔 안 넣고 여유가 있으면 보강 |
| Hologram 자동 디코이 생성(환경을 학습해 운영 시스템 옆에 생성) | ◐ 규칙으로 | `baits/blend.py` + `projection.yml`: 이웃 서버를 보고 투영 디코이의 구간·이름·주소를 정함. `engine.py reblend`는 이웃 패치 시점을 따라감(시점 고정 apt 미러 `servers/hosts/farm/guest/mirror.py`) | `baits/tests/test_blend.py`. 로컬 결과: stg-01은 웹 서버 옆, dev-01은 DB 서버 옆 | 학습 대신 규칙. 왜 그 값인지 설명할 수 있게 하려는 선택(05 22절) |
| ADSecure(AD 조회 결과 숨김·가짜 결과) | ❌ | — | — | 환경에 Windows AD가 없음(Linux SaaS) |
| Deflect(악성 연결을 디코이로 돌림). 원문(EDN 데이터시트 2021): 닫힌 포트에 닿는 트래픽을 디코이로 넘기고 경보, 열린 포트·운영 서비스는 안 건드림 / 아웃바운드를 포트 무관하게 디코이로만 보내 격리 | ✅ 12/2 스위치 `deflect`(로컬) | 들어오는 쪽: 트랩 터널 위에서 운영 서버(web-01·app-01)의 **닫힌 TCP 포트 전부**의 새 연결 → 그 서버의 트랩 컨테이너(서비스 있으면 응답, 없으면 닫힘). 한 번 LISTEN한 포트는 영구 제외, 출발지별 묶음 경보(source "전환"). 나가는 쪽: 차단 모드 격리 방식 `response.method: deflect`(로컬) — 새 아웃바운드 전부 → 디코이(db-backup-01), 경보 수신기·팜은 제외 | 공격자 시점(web-01→app-01): 열린 22·트랩 6379 그대로, 닫힌 포트 RST·응답 TTL 64 동일·지연 8~16ms(넘기지 않은 닫힌 포트 5~10ms). 시나리오 1 "전환" ○·체인에 붙음, 시나리오 4(로컬): 격리 뒤 app-01:22에서 디코이 호스트 키, 격리 중 경보 도착, 판정→격리 0.3~0.8초, 해제 뒤 원래대로. 스위치 끄면 nft·설정·상태 칸 사라짐 | 벤더는 BOTsink에 서비스가 많아 "찌른 포트의 서비스"로 응답 — 여기선 트랩 컨테이너의 서비스 1개뿐이라 나머지 닫힌 포트는 여전히 닫힘(경보·정찰 혼란은 됨, 서비스 흉내는 적음). 2020년 발표의 "실패한 아웃바운드 연결 → 디코이"는 안 함(SYN 단계에선 실패를 미리 알 수 없어 근사가 필요 — 사용자 결정). 격리 중 이미 열린 연결은 안 끊음. 격리 규칙은 root면 nft로 보임. 랩을 켠 직후 첫 전환 연결 0.5초 1회(재현 안 됨). 작성 당시 AWS 미검증 → 12/3~4 AWS 2차에서 전환 경보는 동작, 격리는 AWS 미검증

### 3. Zscaler Deception (옛 Smokescreen IllusionBLACK)
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 경보 = 확정 위협 → 자동 격리 | ✅ 12/1 차단 모드 | `forensics/respond.py` — 판정 = 기준선 오탐 0건 유형(미끼 값의 **사용**: 디코이 sshd 미끼 키 A·B, 디코이 PG report_ro·sync_svc, backup-legacy 키 CloudTrail)만, 억제 규칙 제외, 출발이 회사 서버일 때. 격리 = AWS 사고 대응 가이드 순서(원래 SG 태그 → 포렌식 스냅숏 대기 → ir-flush 0.0.0.0/0로 연결 추적 해제 → ir-isolation 규칙 없음 → EBS 스냅숏). `config.yml response.mode` detect(기본)/block | 시나리오 4(AWS): 미끼 키 A 사용 → web-01 격리, 내 IP→웹 200→000, 해제 뒤 200·관리 접속 복구. 판정→격리 8.4초, 미끼 사용→끊김 27초. 포렌식 스냅숏이 격리 전에 도착 | 보편적 방식은 디셉션 → **EDR 네트워크 격리**(EDR 관리 채널만 남김). EDR이 없어 AWS 네이티브(SG 교체)로 — 대가: 격리하면 SSM 관리 채널도 끊겨 P의 이후 활동 추적(follow 300초)이 끊김, ir-flush 순간(약 4초) 인바운드 전체 허용 |
| 서브넷마다 디코이 | ◐ 투영으로 | 아래 Acalvio 투영(구간 2개: public·internal) | — | — |
| 디코이 행동 기록 | ✅ | Attivo 행과 같음(`engagement`) | — | — |
| RDP 완전 상호작용 디코이 | ◐ | 대응물 = 실제 OS SSH 디코이 | — | Linux 환경이라 RDP 없음 |
| MirageMaker 에뮬레이션 앱 대량 디코이 | ❌ | — | — | 직전 Cowrie 프로젝트에서 에뮬레이션이 들키는 것을 이미 봄. 넓이는 투영으로 |
| ZTNA 에이전트로 미끼 배포 | ❌ | 대신 회사에 원래 있을 관리 채널(SSM·Ansible) | — | 그런 에이전트가 없음 |
| 디코이 직원(전화·이메일) | ❌ | — | — | 범위 밖 |

### 4. Acalvio ShadowPlex
| 기능 | 상태 | 어떻게 했나 | 확인 | 벤더와 다른 점·한계 |
|---|---|---|---|---|
| 중앙 팜 + 구간별 센서 터널 투영 ("Tunneling for Network Deceptions") | ◐ 스위치 `projection` | sensor가 투영 주소만 차지(서비스 없음) → 출발지를 그대로 WireGuard로 팜에 → 팜 KVM VM 디코이(stg-01 옛 스테이징, dev-01 옛 개발 서버). 디코이마다 ENI 따로(MAC 묶임 방지) | 탐지 검사 투영 stg-01 3.5초, dev-01 3.6초. 시나리오 1 체인 끝이 stg-01 | **원본은 L2(VLAN 브리지), VPC엔 L2가 없어서 L3로 구현.** ARP·DHCP·브로드캐스트 발견은 VPC가 원래 전달하지 않아 단서는 아님(HANDOFF 9절) |
| 팜 쪽 접속 탐지(디코이 밖에서 탐지) | ✅ | relay PostUp nft `proj_watch` + 팜 `relay-notify` | 위 탐지 검사 | — |
| AI 블렌딩(호스트명·사용자명·서비스) | ◐ 규칙으로 | `baits/blend.py`(위 Hologram 행) | — | AI 대신 규칙 |
| 즉석 생성·회수 | ✅ | 미끼 엔진의 `projection` 유형(apply가 센서 주소 + 팜 VM 생성, recall이 흔적 없이 회수) | 11/23 끄고 켜기 시험(같은 주소·같은 MAC으로 복구) | — |
| AI 자동 배치·동적 생성 | ❌ | — | — | 배치 근거를 설명할 수 없어 "근거를 갖고 정한다"는 원칙과 충돌 |
| 클라우드 허니토큰 | ✅ 11/29·12/1 | T6 `backup-legacy` 키: 서버에서 키 파일 열람(감사) 1차 탐지는 됨. CloudTrail → EventBridge → 웹훅 2차는 AWS에서 확인(11/29·12/1) | 시나리오 2(1차) ○ | 평소 CloudTrail은 단일 리전이라 다른 리전에서 키를 쓰면 안 잡힘. 공개 노출 실험 때만 다중 리전(다른 리전 약 2분) |

### 5. Thinkst Canary (비교 기준점)
| 기능 | 상태 | 비고 |
|---|---|---|
| AWS 키 토큰(CloudTrail, 공식 2~30분 지연) | 비교용 | 내 AWS 키 경보 5분 목표가 현실적인지 판단하는 근거로만 씀. 키는 내 계정으로 직접 만듦(TruffleHog가 Canary 계정 ID를 판별하기 때문) |

### 6. 벤더 기능이 아닌 자체 설계 (항상 켬)
| 구성 | 파일 | 하는 일 |
|---|---|---|
| 경보 데몬 `moa-notify` | `servers/detection/moa-notify/` | 세 서버 공통(Python 표준 라이브러리만). sshd·PG·감사·관문·세션 감시 |
| 결과 기반 감시 P0 | `servers/base/audit/60-persistence.rules` | authorized_keys·ld.so.preload·cron.d·사용자 crontab 변경 경보(탐지 검사 0.7~1.0초) |
| 자격증명 열람 감시 | `servers/base/audit/` | 미끼별 규칙이 아니라 **자격증명 위치 일반 규칙**(`auditctl -l`에 미끼 위치가 드러나지 않게) |
| 침투 체인 상관분석 | `forensics/chain.py` | 출발 서버 + 로그인 세션 기준으로 미끼 열람 → 디코이 접촉 → 디코이 세션 → 포렌식을 한 체인으로 묶음(시나리오 1 ○) |
| 진정성 검증 세트 | `validation/` | 디코이와 운영 서버를 같은 항목으로 비교(자동 층·사람 층) |

### 7. 남은 것 한눈에 (11/27 결정 반영)
순서: **AWS 구축(11/28)이 먼저**다. 자동 격리·노출 제거는 기준선과 AWS 자원이 있어야 의미가 있어서 원래 날짜에 AWS 위에서 만든다.

| 구분 | 항목 | 일정·조건 |
|---|---|---|
| ✅ 11/29·12/1 | 클라우드 허니토큰 2차(CloudTrail) | 시나리오 2 AWS: 열람 + 키 사용 경보 약 4초(STS는 공인 IP, S3는 게이트웨이 엔드포인트라 사설 IP로 찍힘) |
| ✅ 12/2(로컬) | Attivo Deflect | 스위치 `deflect`, `forensics/respond.py` response.method deflect, 시나리오 1·4 |
| ✅ 12/1 | Zscaler 자동 격리 | `forensics/respond.py`, 시나리오 4 |
| ✅ 12/1 | Illusive 노출 제거(자동 탐색) | `forensics/exposure.py` |
| ✅ 결정 | CloudTrail 평소 단일 리전, 공개 노출 실험 때만 다중 리전 | Terraform `experiment=true` |
| ❌ 안 함(이유 기록) | Illusive 브라우저 미끼 대응물, db-backup-01 디코이 밖 트래픽 녹화 | 보고서에 이유 기록 |

