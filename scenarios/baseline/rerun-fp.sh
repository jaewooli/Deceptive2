#!/usr/bin/env bash
# 억제 확인 — 기준선에서 오탐을 낸 작업만 1회 재실행(plan-wbs 5절 "오탐을 낸 정상 작업만 1회 집중 재실행(약 30분)").
# 전체 기준선은 다시 돌리지 않는다. 작업 목록 근거: scenarios/baseline/fp-analysis.md 2절(12/1 AWS 기준선).
# 세 서버를 동시에(작업 귀속은 host + 실행 파일 + 출발 주소로 갈림). 끝나면 forensics/suppress.py report로 "억제 후 경보"를 센다.
#   LAB=infra/aws/lab.sh SCAN_CIDR=10.0.2.0/24 scenarios/baseline/rerun-fp.sh
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SINK="$HOME/.cache/deceptive2-vm/webhook.jsonl"
start=$(( $(wc -l < "$SINK") + 1 ))
echo "# 재실행 시작 $(date -Is) — 수신기 ${start}줄부터"
export MULT=1 BASELINE_HEAVY=1

(HOST=web-01; . "$ROOT/scenarios/baseline/lib.sh"
  run_cron W7-homebak 1 root 'tar czf /var/backups/home-$$.tgz /home 2>/dev/null; rm -f /var/backups/home-$$.tgz'
  run_task W10-grep 1 deploy 'grep -rIl password /srv ~ /etc 2>/dev/null | head'
  run_cron W9-clamscan 1 root "nice -n 19 ionice -c3 clamscan -r -i --exclude-dir='^/(proc|sys|dev|run|snap)' / 2>&1 | tail -3"
  finish) &
(HOST=app-01; . "$ROOT/scenarios/baseline/lib.sh"
  run_cron A5-backup 1 postgres '"$HOME"/bin/backup-s3.sh >> /var/log/postgresql/backup.log 2>&1; tail -n 1 /var/log/postgresql/backup.log'
  run_task A6-s3ls 1 postgres 'b=$(grep -o "s3://[^/]*" ~/bin/backup-s3.sh | head -1); /snap/bin/aws s3 ls "$b/daily/" 2>&1 | tail -1'
  run_cron A7-homebak 1 root 'tar czf /var/backups/home-$$.tgz /home 2>/dev/null; rm -f /var/backups/home-$$.tgz'
  run_task A11-grep 1 postgres 'grep -rIl password ~ /etc /srv 2>/dev/null | head'
  run_task A10-nmap 1 root "nmap -sV ${SCAN_CIDR:-10.0.20.0/24} 2>&1 | tail -2"
  run_cron A9-clamscan 1 root "nice -n 19 ionice -c3 clamscan -r -i --exclude-dir='^/(proc|sys|dev|run|snap)' / 2>&1 | tail -3"
  finish) &
(HOST=db-backup-01; . "$ROOT/scenarios/baseline/lib.sh"
  # D1에서 본 원인 그대로: 패키지 갱신 뒤 needrestart가 PostgreSQL·moa-notify를 재시작(갱신할 패키지가 이미 없으니 재시작만 재현)
  run_cron D1-needrestart 1 root 'systemctl restart postgresql@16-main moa-notify; sleep 5; systemctl is-active postgresql@16-main moa-notify'
  run_task D5-status 1 root 'df -h /backup; systemctl is-active postgresql ssh'
  run_cron D3-clamscan 1 root "nice -n 19 ionice -c3 clamscan -r -i --exclude-dir='^/(proc|sys|dev|run|snap)' / 2>&1 | tail -3"
  finish) &
wait
echo "# 재실행 끝 $(date -Is) — clamscan은 systemd 단위로 계속 돌 수 있음(접속 시간 초과와 무관). 다 끝난 뒤:"
echo "python3 $ROOT/forensics/suppress.py report --from-line $start"
