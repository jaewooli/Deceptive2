# 기술 스위치 조합별 아키텍처

미끼 엔진의 벤더 기술 스위치(`python3 baits/engine.py feature <이름> on|off` — 끄면 그 기술의 방식이 환경에서 전부 사라짐)마다 구성이 달라진다.
스위치 7개 → 2⁷ = 128 조합, Deflect는 트랩 터널 위에서만 동작해 **서로 다른 그림 96장**.

- 보기: `index.html`(브라우저로 열어 스위치를 눌러 봄)
- 파일: `arch-<BTCPEFD>.svg` — 비트 순서 B breadcrumbs · T trap · C conntable · P projection · E engagement · F forensics · D deflect (예: `arch-1111111.svg` 전부 켬, `arch-0000000.svg` 전부 끔)
- 다시 만들기: `python3 docs/architecture/generate.py`(`../architecture.svg`도 전부 켬 그림으로 갱신)

| 스위치 | 그림에 더해지는 것 |
|---|---|
| breadcrumbs(Illusive 맥락 기반 미끼) | web-01 미끼 T1~T5, app-01 미끼 T6(AWS 키) + CloudTrail 감시, 흐름 "미끼 발견·미끼로 접속"(끄면 "내부 정찰·정찰로 접촉") |
| trap(Illusive 트랩 중계) | 트랩 포트(빈 포트 → 가짜 서비스), 팜 |
| deflect(Attivo Deflect) | 트랩 포트가 "빈·닫힌 포트"로 — 트랩이 있어야 |
| conntable(Attivo 연결 테이블 미끼) | web-01 대기 연결(report-sync) + db-backup-01 페이로드 관문 |
| projection(Acalvio 투영) | 투영 디코이 stg-01·dev-01, 센서 → 팜 디코이 VM |
| engagement(Attivo 행동 기록) | db-backup-01 세션 기록, 팜이 디코이 디스크 밖에서 세션 기록 |
| forensics(Illusive 출발지 포렌식) | 관리 쪽 출발지 포렌식(투영이 있으면 tar-pit) |
| 항상(자체 설계) | web-01·app-01·db-backup-01(실제 OS 디코이)·경보 수신기·억제·침투 체인·자동 격리(차단 모드일 때)·미끼 엔진 |
