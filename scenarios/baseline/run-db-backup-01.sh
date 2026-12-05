#!/usr/bin/env bash
# 기준선 정상 작업 — db-backup-01 디코이 (근거: scenarios/baseline/fp-analysis.md 부록(db-backup-01) D1~D6). 사람이 없는 서버 → 자동 작업만
#   LAB=infra/aws/lab.sh [MULT=1] [BASELINE_HEAVY=1] scenarios/baseline/run-db-backup-01.sh
#   D5: 이 스크립트의 관리 접속 자체가 "관리자 점검" — sshd·세션 경보가 나는 것이 맞다(11/30 관리 접속 소음 억제 재료)
set -euo pipefail
HOST=db-backup-01
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

run_cron D1-unattended "$(n 2)" root 'unattended-upgrade -v 2>&1 | tail -2'
run_cron D2-logrotate "$(n 2)" root 'logrotate -f /etc/logrotate.d/postgresql-common; ls -l /var/log/postgresql | tail -2'
run_cron D4-updatedb "$(n 2)" root 'command -v updatedb >/dev/null && updatedb || echo "(plocate 없음)"'
run_task D5-status "$(n 1)" root 'df -h /backup; systemctl is-active postgresql ssh; tail -n 2 /var/log/auth.log'
if [ "$HEAVY" = 1 ]; then
  run_cron D3-clamscan "$(n 1)" root "nice -n 19 ionice -c3 clamscan -r -i --exclude-dir='^/(proc|sys|dev|run|snap)' / 2>&1 | tail -3"
else
  mark "D3-clamscan 생략 (BASELINE_HEAVY=1 로 켠다)"
fi
# D2 뒤 PG 감시가 회전을 따라가는지: 회전 뒤 디코이 PG 접속 하나 → postgresql 경보가 와야 함(놓치면 미탐)
mark "D2-check 회전 뒤 PG 감시 확인용 접속(app-01에서 한 번 — 경보 1건 기대)"
timeout 60 "$LAB" ssh app-01 "timeout 3 bash -c 'exec 3<>/dev/tcp/db-backup-01/5432; printf \"\\000\\000\\000\\010\\004\\322\\026\\057\" >&3; head -c1 <&3' >/dev/null 2>&1 || true" >>"$LOG" 2>&1
finish
