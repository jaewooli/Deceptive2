#!/usr/bin/env bash
# 투영 디코이 기본 디스크 = 이웃 서버와 같은 AMI의 루트 스냅숏 그대로(12/1, EC2 모양 — 일반 클라우드 이미지는 커널이 -generic이라 이웃 -aws와 다름).
#   source infra/aws-env.sh; infra/aws/ami-to-farm.sh
# AMI 스냅숏 → 팜과 같은 AZ에 EBS 볼륨 → 팜에 붙임 → 팜에서 qcow2로 변환(/var/cache/ami/<AMI>.qcow2) → 떼고 지움
# 결과 경로를 infra/env/aws.yml farm.guest.base_image 에 둔다(guest.sh가 그 파일에서 디코이 디스크를 만든다)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
A="$ROOT/infra/aws"
ami=$(terraform -chdir="$ROOT/infra/terraform" output -json server_ami | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
farm=$(python3 -c 'import yaml,sys;print(yaml.safe_load(open(sys.argv[1]))["hosts"]["farm"]["instance_id"])' "$ROOT/infra/env/aws.yml")
out=/var/cache/ami/$ami.qcow2
if "$A/ssh.sh" farm "test -s $out"; then echo "이미 있음: $out"; exit 0; fi
snap=$(aws ec2 describe-images --image-ids "$ami" --query 'Images[0].BlockDeviceMappings[0].Ebs.SnapshotId' --output text)
az=$(aws ec2 describe-instances --instance-ids "$farm" --query 'Reservations[0].Instances[0].Placement.AvailabilityZone' --output text)
vol=$(aws ec2 create-volume --snapshot-id "$snap" --availability-zone "$az" --volume-type gp3 \
  --tag-specifications 'ResourceType=volume,Tags=[{Key=Name,Value=image-copy}]' --query VolumeId --output text)
trap 'aws ec2 detach-volume --volume-id "$vol" >/dev/null 2>&1 || true; aws ec2 wait volume-available --volume-ids "$vol" 2>/dev/null || true; aws ec2 delete-volume --volume-id "$vol" >/dev/null 2>&1 || true' EXIT
echo "볼륨 $vol (← $snap, $ami)"
aws ec2 wait volume-available --volume-ids "$vol"
aws ec2 attach-volume --volume-id "$vol" --instance-id "$farm" --device /dev/sdf >/dev/null
aws ec2 wait volume-in-use --volume-ids "$vol"
# NVMe 시리얼 = 볼륨 ID(하이픈 없이)로 장치를 찾는다
"$A/ssh.sh" farm "set -e; dpkg -s qemu-utils >/dev/null 2>&1 || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends qemu-utils >/dev/null; for i in \$(seq 60); do d=\$(lsblk -dno NAME,SERIAL | awk '\$2==\"${vol/-/}\" {print \$1}'); [ -n \"\$d\" ] && break; sleep 2; done
  sudo install -d /var/cache/ami; sudo qemu-img convert -q -O qcow2 /dev/\$d $out.part && sudo mv $out.part $out; ls -l $out"
echo "base_image: $out"
