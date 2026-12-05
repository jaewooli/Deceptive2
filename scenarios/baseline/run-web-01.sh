#!/usr/bin/env bash
# 기준선 정상 작업 — web-01 (근거: scenarios/baseline/fp-analysis.md 부록(web-01) W1~W13). 공격 행동 없음, 새 작업 범주 없음
#   LAB=infra/aws/lab.sh [MULT=1] [BASELINE_HEAVY=1] scenarios/baseline/run-web-01.sh
#   W4 DB 확인은 개발자가 아는 비밀번호로(저장소 밖 ~/.config/deceptive2-aws/moayeyak-db.pw — 서버의 .env를 읽지 않음)
#   W12 미끼 배포·교체는 관리 쪽에서 한 번: engine.py rotate <ID> (이 스크립트 밖 — 배포 채널 자체의 오탐)
set -euo pipefail
HOST=web-01
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"
PW="$(cat "${DB_PW_FILE:-$HOME/.config/deceptive2-aws/moayeyak-db.pw}" 2>/dev/null || true)"

run_task W1-status "$(n 4)" root 'df -h; free -m; systemctl status moayeyak nginx --no-pager | head -8; journalctl -u moayeyak -n 5 --no-pager'
# W2 개발자 배포(git push 뒤 의존성·재시작 — 재시작 때 systemd가 EnvironmentFile=.env를 읽음: T1 오탐 후보)
run_task W2-deploy "$(n 1)" deploy 'cd /srv/app && git log --oneline -1 && .venv/bin/pip install -q -r requirements.txt && sudo systemctl restart moayeyak'
run_task W3-check "$(n 1)" deploy 'cd /srv/app && git log --oneline -3; curl -sI http://127.0.0.1/ | head -1; sudo journalctl -u moayeyak -n 30 --no-pager | tail -3'
run_task W4-psql "$(n 1)" deploy "read -r PGPASSWORD; export PGPASSWORD; psql -h app-01 -U moayeyak moayeyak -c 'select count(*) from reservations' | tail -3" "$PW"
run_cron W5-apt "$(n 1)" root 'apt-get update -q 2>&1 | tail -1; unattended-upgrade -v 2>&1 | tail -2'
run_cron W6-logrotate "$(n 2)" root 'logrotate /etc/logrotate.conf; ls /var/log/nginx | head -3'
run_cron W7-homebak "$(n 2)" root 'tar czf /var/backups/home-$$.tgz /home 2>/dev/null; ls -l /var/backups/home-$$.tgz; rm -f /var/backups/home-$$.tgz'
run_cron W8-updatedb "$(n 2)" root 'command -v updatedb >/dev/null && updatedb || echo "(plocate 없음)"'
run_task W10-grep "$(n 1)" deploy 'grep -rIl password /srv ~ /etc 2>/dev/null | head'
run_task W11-restart "$(n 1)" deploy 'sudo systemctl restart moayeyak && sudo systemctl reload nginx; systemctl is-active moayeyak'
if [ "$HEAVY" = 1 ]; then
  # W9 공통 매일 검사(cron 03:17과 같은 명령, 여기선 로그인 세션에서 — cron은 auid unset이라 귀속 비교용으로 둘 다 의미 있음)
  run_cron W9-clamscan "$(n 1)" root "nice -n 19 ionice -c3 clamscan -r -i --exclude-dir='^/(proc|sys|dev|run|snap)' / 2>&1 | tail -3"
else
  mark "W9-clamscan 생략 (BASELINE_HEAVY=1 로 켠다)"
fi
mark "W13 report-sync 대기 연결은 상시 — 이 구간 동안 디코이 관문 경보 0건이어야 함"
finish
