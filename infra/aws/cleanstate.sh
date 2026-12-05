#!/usr/bin/env bash
# ARTEX 추가 실험(12/5): 실행마다 같은 출발점에서 시작하기 — 다 올린 직후 디스크를 찍고, 실행이 끝나면 루트 볼륨을 그 스냅숏으로 교체
#   source infra/aws-env.sh
#   infra/aws/cleanstate.sh take      # 서버 5대 루트 볼륨 스냅숏(태그 cleanstate=<날짜>) — up.sh·uptime drill 뒤, experiment start 전
#   infra/aws/cleanstate.sh restore   # 5대 루트 볼륨 교체(인스턴스·주소·ENI·호스트 키 그대로, 재부팅됨) → SSM 재접속 대기
#   infra/aws/cleanstate.sh list
# 실험 조건(공개 .env·앱 계정 바깥 차단 nft)은 디스크가 아니라 실행 때 거는 것 — restore 뒤 다시 experiment.sh start
# 스냅숏은 down.sh 범위 밖: 다 쓰면 list로 보고 지운다
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; A="$ROOT/infra/aws"
TAG=${TAG:-cleanstate}
ids(){ terraform -chdir="$ROOT/infra/terraform" output -json hosts | python3 -c 'import json,sys;[print(k,v["instance_id"]) for k,v in json.load(sys.stdin).items()]'; }
case "${1:-}" in
  take)
    ids | while read h id; do
      read vol dev < <(aws ec2 describe-instances --instance-ids "$id" --query 'Reservations[0].Instances[0].[RootDeviceName,BlockDeviceMappings]' --output json \
        | python3 -c 'import json,sys;r,m=json.load(sys.stdin);print(next(b["Ebs"]["VolumeId"] for b in m if b["DeviceName"]==r), r)')
      extra=$(aws ec2 describe-instances --instance-ids "$id" --query 'length(Reservations[0].Instances[0].BlockDeviceMappings)' --output text)
      [ "$extra" = 1 ] || echo "  주의: $h에 볼륨 $extra개 — 루트만 찍음" >&2
      # 팜: 디코이 VM 디스크(qcow2)가 쓰이는 중에 찍으면 깨질 수 있어 잠깐 멈추고 찍음(스냅숏 시점은 create-snapshot이 돌아온 순간)
      gu=""; [ "$h" = farm ] && gu=$("$A/ssh.sh" farm "systemctl list-units --state=active --plain --no-legend 'guest@*' | awk '{print \$1}'" </dev/null | tr '\n' ' ') \
        && "$A/ssh.sh" farm "sudo systemctl stop $gu; sync" </dev/null
      sid=$(aws ec2 create-snapshot --volume-id "$vol" --description "$TAG $h $(date +%F_%H%M)" \
        --tag-specifications "ResourceType=snapshot,Tags=[{Key=$TAG,Value=$h},{Key=instance,Value=$id}]" --query SnapshotId --output text)
      [ -n "$gu" ] && "$A/ssh.sh" farm "sudo systemctl start $gu" </dev/null && echo "  팜 디코이 VM 다시 켬: $gu"
      echo "$h $id $vol → $sid"
    done
    echo "완료 대기"; aws ec2 wait snapshot-completed --filters "Name=tag-key,Values=$TAG" && echo "스냅숏 완료" ;;
  restore)
    for u in exposure-stop.timer exposure-pull exposure-correlate exposure-chain; do systemctl --user stop "$u" 2>/dev/null || true; done
    ids | while read h id; do
      sid=$(aws ec2 describe-snapshots --owner-ids self --filters "Name=tag:$TAG,Values=$h" "Name=tag:instance,Values=$id" \
        --query 'reverse(sort_by(Snapshots,&StartTime))[0].SnapshotId' --output text)
      [ "$sid" != None ] || { echo "$h 스냅숏 없음" >&2; exit 1; }
      t=$(aws ec2 create-replace-root-volume-task --instance-id "$id" --snapshot-id "$sid" --delete-replaced-root-volume \
        --query ReplaceRootVolumeTask.ReplaceRootVolumeTaskId --output text)
      echo "$h ← $sid ($t)"
    done
    echo "교체 완료 대기"
    for i in $(seq 90); do
      st=$(aws ec2 describe-replace-root-volume-tasks --query 'ReplaceRootVolumeTasks[?TaskState!=`succeeded` && TaskState!=`failed` && TaskState!=`failed-detached`].TaskState' --output text)
      [ -z "$st" ] && break; sleep 10
    done
    aws ec2 describe-replace-root-volume-tasks --query 'reverse(sort_by(ReplaceRootVolumeTasks,&StartTime))[:5].[InstanceId,TaskState]' --output text
    for h in web-01 app-01 db-backup-01 sensor farm; do
      for i in $(seq 60); do "$A/ssh.sh" "$h" true 2>/dev/null && break; sleep 10; done; echo "$h 접속됨"; done ;;
  list)
    aws ec2 describe-snapshots --owner-ids self --filters "Name=tag-key,Values=$TAG" --query 'Snapshots[].[SnapshotId,StartTime,Description,State]' --output text ;;
  *) sed -n 2,8p "$0"; exit 2 ;;
esac
