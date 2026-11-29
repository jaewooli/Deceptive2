#!/bin/sh
# lab.sh의 AWS 대응(시나리오·기준선 스크립트가 LAB=infra/aws/lab.sh 로 씀): ssh <역할> [명령] / run <역할> <디렉터리> <스크립트> [인자]
here="$(cd "$(dirname "$0")" && pwd)"
c=${1:?ssh|run}; shift
case "$c" in
  ssh) exec "$here/ssh.sh" "$@" ;;
  run) exec "$here/run.sh" "$@" ;;
  *) echo "AWS에선 ssh·run만" >&2; exit 2 ;;
esac
