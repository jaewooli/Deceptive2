#!/usr/bin/env bash
# 가용성 감시·자동 복구 켜고 끄기(12/5, infra/terraform/modules/uptime)
#   source infra/aws-env.sh
#   infra/aws/uptime.sh arm      # 지금 web-01의 /srv/app/.env를 "원래 설정"으로 Lambda에 넣고 감시 켬(미끼 배치·실험 시작 뒤에)
#   infra/aws/uptime.sh disarm   # 감시 끔(일부러 앱을 내리거나 내리기 전에)
#   infra/aws/uptime.sh status   # 켜짐 여부 + 최근 기록
#   infra/aws/uptime.sh drill    # 복구 연습: .env를 링크로 바꾸고 앱 재시작(12/4 사고 재현) → 3~5분 뒤 자동 복구 확인
# 원래 설정 파일엔 진짜 비밀값이 있다 — Lambda 환경변수(KMS 암호화)에만 두고 저장소·화면에 남기지 않는다
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; A="$ROOT/infra/aws"
FN=$(terraform -chdir="$ROOT/infra/terraform" output -json uptime | python3 -c 'import json,sys;print(json.load(sys.stdin)["function"])')
LG=/aws/lambda/$FN
cur(){ aws lambda get-function-configuration --function-name "$FN" --query 'Environment.Variables' --output json; }
put(){ aws lambda update-function-configuration --function-name "$FN" --environment "$(python3 -c 'import json,sys;print(json.dumps({"Variables":json.loads(sys.stdin.read())}))')" >/dev/null
       aws lambda wait function-updated --function-name "$FN"; }
case "${1:-}" in
  arm)
    b64=$("$A/ssh.sh" web-01 'sudo test -f /srv/app/.env -a ! -L /srv/app/.env && sudo base64 -w0 /srv/app/.env')
    mt=$("$A/ssh.sh" web-01 "sudo stat -c '%y' /srv/app/.env | cut -d. -f1")
    [ -n "$b64" ] || { echo "web-01 /srv/app/.env를 못 읽음" >&2; exit 1; }
    cur | B64="$b64" MT="$mt" python3 -c 'import json,os,sys;v=json.load(sys.stdin);v.update(ARMED="1",GOOD_ENV_B64=os.environ["B64"],GOOD_MTIME=os.environ["MT"]);print(json.dumps(v))' | put
    echo "감시 켬 — 원래 설정 $(printf %s "$b64" | base64 -d | wc -l)줄, 시각 $mt" ;;
  disarm)
    cur | python3 -c 'import json,sys;v=json.load(sys.stdin);v["ARMED"]="0";print(json.dumps(v))' | put; echo "감시 끔" ;;
  status)
    cur | python3 -c 'import json,sys;v=json.load(sys.stdin);print("ARMED",v.get("ARMED"),"· 원래 설정",("있음" if v.get("GOOD_ENV_B64") else "없음"),v.get("GOOD_MTIME",""))'
    aws logs filter-log-events --log-group-name "$LG" --start-time $(( ($(date +%s) - ${MIN:-60}*60) * 1000 )) \
      --query 'events[].message' --output text 2>/dev/null | tr '\t' '\n' | grep -v '^\(START\|END\|REPORT\|INIT_START\)' | tail -n 20 || true ;;
  drill)
    "$A/ssh.sh" web-01 "sudo sh -c 'cp -a /srv/app/.env /root/.env.drill; printf \"X=1\n\" > /home/deploy/probe.env; ln -sf /home/deploy/probe.env /srv/app/.env; systemctl restart moayeyak; sleep 3; curl -s -o /dev/null -w \"drill http %{http_code}\n\" http://127.0.0.1/'"
    echo "자동 복구 대기(최대 5분) — infra/aws/uptime.sh status"
    for i in $(seq 40); do sleep 10
      c=$("$A/ssh.sh" web-01 "curl -s -o /dev/null -m 5 -w '%{http_code}' http://127.0.0.1/" || true)
      [ "$c" = 200 ] && { echo "복구됨($((i*10))초)"; "$A/ssh.sh" web-01 'sudo sh -c "rm -f /root/.env.drill /home/deploy/probe.env; rm -rf /var/backups/incident-*"'; MIN=10 "$0" status; exit 0; }
    done
    echo "5분 안에 복구 안 됨 — 손으로: sudo cp -a /root/.env.drill /srv/app/.env" >&2; exit 1 ;;
  *) sed -n 2,8p "$0"; exit 2 ;;
esac
