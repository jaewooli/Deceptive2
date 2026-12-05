#!/bin/sh
# AWS 대응물 of lab.sh run: run.sh <역할> <디렉터리> <스크립트> [인자...]
# 디렉터리를 tar로 표준입력에 실어 임시 경로에 풀고 root로 실행한 뒤 지운다(배포 파일을 서버에 남기지 않음 — servers/README.md(hosts/db-backup-01))
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
h=${1:?역할}; d=${2:?디렉터리}; sc=${3:?스크립트}; shift 3
case "$sc" in *.py) int="python3 -I" ;; *) int=bash ;; esac
args=$(for a in "$@"; do printf "'%s' " "$(printf %s "$a" | sed "s/'/'\\\\''/g")"; done)
tar -C "$d" -czf - . | "$here/ssh.sh" "$h" "t=\$(mktemp -d); tar -C \$t -xzf -; sudo $int \$t/$sc $args; rc=\$?; sudo rm -rf \$t; exit \$rc"
