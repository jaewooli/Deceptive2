#!/bin/sh
# 미끼 레지스트리(out/baits/registry.json — 미끼 실제 값) ↔ 비공개 S3 운영 버킷(버전 관리, 서버 역할은 접근 못 함)
#   infra/aws/registry.sh push|pull     (engine.py apply·rotate·recall 뒤 push)
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
. "$here/../aws-env.sh"
b=$(terraform -chdir="$here/../terraform" output -json buckets | python3 -c 'import json,sys;print(json.load(sys.stdin)["ops"])')
f="$here/../../out/baits/registry.json"
case "${1:-}" in
  push) aws s3 cp "$f" "s3://$b/baits/registry.json" --sse AES256 --only-show-errors && echo "push → s3://$b/baits/registry.json" ;;
  pull) aws s3 cp "s3://$b/baits/registry.json" "$f" --only-show-errors && echo "pull ← s3://$b/baits/registry.json" ;;
  *) sed -n '2,3p' "$0"; exit 2 ;;
esac
