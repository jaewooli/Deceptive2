#!/bin/sh
# AWS 관리 접속(lab.sh ssh의 대응물): ssh.sh <역할|instance-id> [명령...]  — 역할 이름은 infra/env/aws.yml hosts에서
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
key="${DECEPTIVE2_ADMIN_KEY:-$HOME/.config/deceptive2-aws/id_ed25519}"
t="$1"; shift
case "$t" in
  i-*) id="$t" ;;
  *) id="$(python3 -c 'import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))["hosts"][sys.argv[2]]["instance_id"] or "")' "$here/../env/aws.yml" "$t")"
     [ -n "$id" ] || { echo "aws.yml에 $t instance_id 없음" >&2; exit 2; } ;;
esac
exec ssh -i "$key" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
  -o ConnectTimeout=60 -o "ProxyCommand=$here/proxy.sh %h %r" "ubuntu@$id" "$@"
