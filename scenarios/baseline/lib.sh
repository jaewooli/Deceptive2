# shellcheck shell=bash
# 기준선 스크립트 공통(run-web-01.sh·run-db-backup-01.sh가 source). run-app-01.sh와 같은 로그 형식 — 작업 귀속은 시각 + 실행 파일(11/29 교훈)
# 호출 전: HOST, LAB 설정. 쓰는 것: MULT(배수), HEAVY, LOG
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LAB="${LAB:-$ROOT/infra/local-vm/lab.sh}"   # AWS: LAB=infra/aws/lab.sh
MULT="${MULT:-1}"; HEAVY="${BASELINE_HEAVY:-0}"
OUT="$ROOT/out/baseline"; mkdir -p "$OUT"
LOG="$OUT/$HOST.$(date +%Y%m%d-%H%M%S).log"
echo "# 기준선 $HOST 배수=$MULT heavy=$HEAVY 시작 $(date -Is)" | tee "$LOG"
on(){ timeout 600 "$LAB" ssh "$HOST" "$@"; }
mark(){ echo "$(date -Is) $*" | tee -a "$LOG"; }
n(){ echo $(( $1 * MULT )); }
run_task(){ # 이름 횟수 사용자 명령 [표준입력 한 줄(비밀값 — 명령줄에 두면 sudo 로그·감사 execve에 남음)]
  local name=$1 count=$2 user=$3 cmd=$4 stdin=${5:-} i
  for ((i=1;i<=count;i++)); do
    mark "A:$name ($i/$count) user=$user"
    printf '%s\n' "$stdin" | on "sudo -u $user -H bash -lc $(printf %q "$cmd")" >>"$LOG" 2>&1 || mark "  (비정상 종료 — 로그 참고)"
    sleep 1
  done
}
finish(){ echo "# 기준선 $HOST 끝 $(date -Is)" | tee -a "$LOG"; echo "로그: $LOG — 경보는 시각 + audit.exe로 작업에 귀속"; }
# cron·systemd 타이머 작업은 로그인 세션 밖에서(systemd-run → auid unset, 실제 cron과 같음 — 12/1, fp-analysis.md 3절 ①)
run_cron(){ # 이름 횟수 사용자 명령
  local name=$1 count=$2 user=$3 cmd=$4 i
  for ((i=1;i<=count;i++)); do
    mark "A:$name ($i/$count) user=$user via=systemd-run(auid unset)"
    on "sudo systemd-run --quiet --wait --pipe --collect -p User=$user bash -lc $(printf %q "$cmd")" >>"$LOG" 2>&1 || mark "  (비정상 종료 — 로그 참고)"
    sleep 1
  done
}
