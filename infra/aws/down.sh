#!/usr/bin/env bash
# AWS 전부 내리기 한 번에(12/3) — HANDOFF 27절 끝 순서 + 로컬 랩으로 되돌리기. up.sh의 짝.
#   source infra/aws-env.sh; infra/aws/down.sh        # 지울 것을 보여 주고 "yes"를 받아야 진행
#   infra/aws/down.sh -y                               # 확인 없이(이미 확인한 뒤 다시 돌릴 때)
# 단계: 0 지울 것 보여 주고 확인 / 1 경보 수신 끄기 + 원자료 보관 / 2 Terraform 밖 키 삭제(backup-legacy, 실험이면 T7)
#       3 버킷 비우기(버전·삭제 마커까지) / 4 terraform destroy(추적 버킷에 새 로그가 쓰여 실패하면 다시 비우고 한 번 더)
#       5 남은 것 확인(인스턴스·EIP·볼륨·스냅숏·버킷·state) / 6 로컬로 되돌리기(레지스트리·수신 원자료·render local)
# 안 지우는 것: CloudWatch 로그 그룹 /moayeyak/*(Terraform 밖, 보관비 거의 0 — 지우려면 사용자 확인), 계정·Budgets
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TF="$ROOT/infra/terraform"; CFG="$HOME/.config/deceptive2-aws"; RX="$HOME/.cache/deceptive2-vm"
DAY=$(date +%F); LOG="$ROOT/out/aws-$DAY"
say(){ echo; echo "== [$1] $2"; }
[ -n "${AWS_PROFILE:-}" ] || . "$ROOT/infra/aws-env.sh"
aws sts get-caller-identity >/dev/null || { echo "AWS 자격증명 안 됨(source infra/aws-env.sh)" >&2; exit 1; }

n_state=$(terraform -chdir="$TF" state list 2>/dev/null | wc -l)
EXP=false; USERS="backup-legacy"
if [ "$n_state" -gt 0 ] && [ "$(terraform -chdir="$TF" output -json experiment 2>/dev/null || echo null)" != null ]; then
  EXP=true; USERS="backup-legacy receipt-uploader"
fi
BUCKETS=""; [ "$n_state" -gt 0 ] && BUCKETS=$(terraform -chdir="$TF" output -json buckets | python3 -c 'import json,sys;print(*json.load(sys.stdin).values())')

say 0 "지울 것"
echo "Terraform 자원 ${n_state}개(experiment=$EXP)"
aws ec2 describe-instances --filters Name=instance-state-name,Values=pending,running,stopping,stopped \
  --query 'Reservations[].Instances[].[Tags[?Key==`Name`]|[0].Value,InstanceType,InstanceId]' --output text | sed 's/^/  인스턴스 /'
for u in $USERS; do
  aws iam list-access-keys --user-name "$u" --query 'AccessKeyMetadata[].AccessKeyId' --output text 2>/dev/null | tr '\t' '\n' | grep . | sed "s/^/  키 $u /" || true
done
for b in $BUCKETS; do echo "  버킷 $b(비운 뒤 삭제)"; done
if [ "${1:-}" != -y ]; then
  read -r -p "전부 지웁니다. 계속하려면 yes: " ans
  [ "$ans" = yes ] || { echo "취소"; exit 1; }
fi
mkdir -p "$LOG"

say 1 "경보 수신 끄기 + 원자료 보관(out/aws-$DAY/)"
pkill -f 'infra/aws/alerts_pull.py' && echo "alerts_pull.py 끔" || echo "alerts_pull.py 안 돌고 있었음"
[ -s "$RX/webhook.jsonl" ] && cp "$RX/webhook.jsonl" "$LOG/webhook.jsonl" && echo "수신 원자료 → out/aws-$DAY/webhook.jsonl"
[ -s "$ROOT/out/baits/registry.json" ] && cp "$ROOT/out/baits/registry.json" "$LOG/registry.json"

say 2 "Terraform 밖에서 만든 키 삭제"
for u in $USERS; do
  for k in $(aws iam list-access-keys --user-name "$u" --query 'AccessKeyMetadata[].AccessKeyId' --output text 2>/dev/null); do
    aws iam delete-access-key --user-name "$u" --access-key-id "$k" && echo "삭제 $u $k"
  done
  rm -f "$CFG/$u.json"
done

empty(){   # 버전 관리 버킷: 객체 버전·삭제 마커까지 지워야 destroy가 지움
  local b=$1 n=0 c j f; f=$(mktemp)
  aws s3api head-bucket --bucket "$b" 2>/dev/null || { echo "$b 없음"; rm -f "$f"; return 0; }
  while :; do
    j=$(aws s3api list-object-versions --bucket "$b" --max-items 900 --output json \
      --query '{Objects: [Versions[].{Key:Key,VersionId:VersionId}, DeleteMarkers[].{Key:Key,VersionId:VersionId}][]}')
    c=$(echo "$j" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(len([x for x in d.get("Objects") or [] if x]))')
    [ "$c" = 0 ] && break
    echo "$j" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(json.dumps({"Objects":[x for x in d["Objects"] if x],"Quiet":True}))' > "$f"
    aws s3api delete-objects --bucket "$b" --delete "file://$f" >/dev/null; n=$((n + c))
  done
  rm -f "$f"; echo "$b 비움($n)"
}

say 3 "버킷 비우기"
for b in $BUCKETS; do empty "$b"; done

say 4 "terraform destroy(experiment=$EXP)"
if [ "$n_state" -gt 0 ]; then
  if ! terraform -chdir="$TF" destroy -auto-approve -var experiment=$EXP > "$LOG/destroy.log" 2>&1; then
    echo "destroy 실패 — 버킷 다시 비우고 한 번 더(추적이 지우는 도중 로그를 씀)"; tail -n 5 "$LOG/destroy.log"
    for b in $BUCKETS; do empty "$b"; done
    terraform -chdir="$TF" destroy -auto-approve -var experiment=$EXP >> "$LOG/destroy.log" 2>&1 || { tail -n 20 "$LOG/destroy.log"; exit 1; }
  fi
  grep -E "Destroy complete" "$LOG/destroy.log" | tail -n 1
else echo "state 비어 있음 — 건너뜀"
fi

say 5 "남은 것 확인"
left=0
chk(){ if [ -n "$2" ]; then echo "  남음 $1: $2"; left=1; else echo "  $1 0"; fi; }
chk "Terraform state" "$(terraform -chdir="$TF" state list 2>/dev/null | tr '\n' ' ' | sed 's/ *$//')"
chk "인스턴스" "$(aws ec2 describe-instances --filters Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' --output text)"
chk "NAT 게이트웨이" "$(aws ec2 describe-nat-gateways --filter Name=state,Values=pending,available --query 'NatGateways[].NatGatewayId' --output text)"
chk "EIP" "$(aws ec2 describe-addresses --query 'Addresses[].PublicIp' --output text)"
chk "EBS 볼륨" "$(aws ec2 describe-volumes --query 'Volumes[].VolumeId' --output text)"
chk "스냅숏" "$(aws ec2 describe-snapshots --owner-ids self --query 'Snapshots[].SnapshotId' --output text)"
chk "moayeyak 버킷" "$(aws s3 ls | grep moayeyak | tr '\n' ' ' || true)"
[ "$left" = 0 ] || echo "  ↑ 남은 것이 있음 — 손으로 확인(비용)"

say 6 "로컬 랩으로 되돌리기"
env_now=$(sed -n 's/^env: //p' "$ROOT/out/baits/destinations.yml" 2>/dev/null || true)
loc=$(ls -d "$ROOT"/out/baits.local-* 2>/dev/null | sort | tail -n 1 || true)
if [ "$env_now" = aws ] && [ -n "$loc" ]; then
  dst="$ROOT/out/baits.aws-$DAY"; [ -e "$dst" ] && dst="$dst-$(date +%H%M)"
  mv "$ROOT/out/baits" "$dst" && mv "$loc" "$ROOT/out/baits"
  echo "레지스트리: AWS 것 → ${dst#$ROOT/}, ${loc#$ROOT/} → out/baits"
  rx_loc=$(ls "$RX"/webhook.local-*.jsonl 2>/dev/null | sort | tail -n 1 || true)
  if [ -s "$RX/webhook.jsonl" ]; then mv "$RX/webhook.jsonl" "$RX/webhook.aws-$DAY.jsonl"; fi
  [ -n "$rx_loc" ] && mv "$rx_loc" "$RX/webhook.jsonl" && echo "수신 원자료: 로컬 것으로 되돌림(AWS 것 webhook.aws-$DAY.jsonl)"
  python3 "$ROOT/infra/env/render.py" local
else
  echo "건너뜀(지금 레지스트리 = ${env_now:-없음}, 로컬 백업 = ${loc:-없음}) — 손으로 확인"
fi
echo; echo "== 끝. 다시 올리기: infra/aws/up.sh"
