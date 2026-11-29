#!/bin/sh
# SSH ProxyCommand(AWS): 관리 SSH를 SSM Session Manager 위로. 연결마다 EC2 Instance Connect로 60초짜리 공개키를 넣는다
# (서버 authorized_keys에 영구 관리 키가 없음 — 로컬 랩의 lab.sh ssh와 같은 흔적: sshd 로그인 + sudo).
# 쓰는 법: ssh -o ProxyCommand='infra/aws/proxy.sh %h %r' ubuntu@<instance-id>
set -eu
# shellcheck disable=SC1091  # 자격증명 파일(저장소 밖 경로를 export만)
. "$(dirname "$0")/../aws-env.sh"
key="${DECEPTIVE2_ADMIN_KEY:-$HOME/.config/deceptive2-aws/id_ed25519}"
aws ec2-instance-connect send-ssh-public-key --instance-id "$1" --instance-os-user "${2:-ubuntu}" \
  --ssh-public-key "file://$key.pub" --output text >/dev/null
exec aws ssm start-session --target "$1" --document-name AWS-StartSSHSession --parameters portNumber=22
