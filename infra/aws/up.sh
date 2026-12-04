#!/usr/bin/env bash
# AWS 전체 구축 한 번에(12/3) — HANDOFF 25절 "다시 올리는 순서(12/1 실제로 한 것)"를 그대로 묶음. 손으로 하던 aws.yml·tfvars 채우기도 여기서.
#   source infra/aws-env.sh; infra/aws/up.sh            # 처음부터 끝까지
#   infra/aws/up.sh 5                                    # 5단계부터 다시(앞 단계가 끝난 뒤 실패했을 때)
# 단계: 1 로컬 → AWS 전환(레지스트리·수신기 원자료 옆으로) / 2 terraform apply / 3 aws.yml 채움 / 4 provision.sh(서버 3대 + 센서)
#       5 센서↔팜 터널 / 6 팜 디코이 디스크(ami-to-farm) / 7 투영 주소 → tfvars → apply → NIC 확인 / 8 투영·트랩 켜고 apply
#       9 경보 수신(alerts_pull) + 탐지 검사(detect.py)
# 지금 상태가 실험(experiment=true)이면 그 값을 그대로 유지한다 — T7 늦은 사용 관찰용 IAM 사용자를 apply가 지우지 않게(12/2 결정)
# 내리는 건 이 스크립트가 하지 않는다(HANDOFF 27절 끝: 키 삭제 → 버킷 비우기 → destroy → 스냅숏)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
A="$ROOT/infra/aws"; TF="$ROOT/infra/terraform"; YML="$ROOT/infra/env/aws.yml"; SRV="$ROOT/servers"
PY="$HOME/.cache/deceptive2-ctl/bin/python3"; RX="$HOME/.cache/deceptive2-vm"
FROM=${1:-1}; DAY=$(date +%F); LOG="$ROOT/out/aws-$DAY"; mkdir -p "$LOG"
say(){ echo; echo "== [$1] $2"; }
step(){ [ "$1" -ge "$FROM" ]; }
[ -n "${AWS_PROFILE:-}" ] || . "$ROOT/infra/aws-env.sh"
aws sts get-caller-identity >/dev/null || { echo "AWS 자격증명 안 됨(source infra/aws-env.sh)" >&2; exit 1; }

# 실험 자원이 남아 있으면 같은 값으로(아니면 false — terraform 기본값)
EXP=false
[ "$(terraform -chdir="$TF" output -json experiment 2>/dev/null || echo null)" = null ] || EXP=true
tf_apply(){   # 12/1: EIP 연결 경합으로 첫 apply가 실패한 적 있음 → 한 번 더
  terraform -chdir="$TF" apply -auto-approve -var experiment=$EXP "$@" || { echo "apply 재시도"; sleep 20; terraform -chdir="$TF" apply -auto-approve -var experiment=$EXP "$@"; }
}
# aws.yml의 한 줄 값만 바꾼다(주석 유지 — yaml 통째 다시 쓰기는 주석을 지움)
yset(){ python3 - "$YML" "$@" <<'EOF'
import re, sys
p, pat, new = sys.argv[1], sys.argv[2], sys.argv[3]
s = open(p).read(); s2, n = re.subn(pat, new, s, count=1, flags=re.M)
if n != 1: sys.exit(f"aws.yml에서 못 찾음: {pat}")
open(p, "w").write(s2)
EOF
}

if step 1; then say 1 "로컬 → AWS 전환"
  env_now=$(sed -n 's/^env: //p' "$ROOT/out/baits/destinations.yml" 2>/dev/null || true)
  if [ "$env_now" = local ]; then
    [ -e "$ROOT/out/baits.local-$DAY" ] && { echo "out/baits.local-$DAY 이미 있음 — 손으로 확인" >&2; exit 1; }
    mv "$ROOT/out/baits" "$ROOT/out/baits.local-$DAY"; echo "로컬 레지스트리 → out/baits.local-$DAY"
    [ -s "$RX/webhook.jsonl" ] && mv "$RX/webhook.jsonl" "$RX/webhook.local-$DAY.jsonl" && echo "로컬 수신 원자료 → webhook.local-$DAY.jsonl"
  elif [ -n "$env_now" ]; then echo "이미 $env_now 레지스트리 — 그대로"
  fi
  mkdir -p "$ROOT/out/baits"
fi

if step 2; then say 2 "terraform apply(experiment=$EXP, 투영 ENI 없이 — 주소는 7단계에서 엔진이 고름)"
  python3 - "$TF/terraform.tfvars" <<'EOF'
import re, sys
p = sys.argv[1]; s = open(p).read()
s = re.sub(r"(?ms)^projections = \{.*?^\}\n", "projections = {}\n", s)
open(p, "w").write(s)
EOF
  tf_apply 2>&1 | tee "$LOG/terraform-1.log" | tail -n 3
fi

if step 3; then say 3 "aws.yml 채움(terraform output)"
  H=$(terraform -chdir="$TF" output -json hosts)
  for h in web-01 app-01 db-backup-01 sensor farm; do
    id=$(echo "$H" | python3 -c "import json,sys;print(json.load(sys.stdin)['$h']['instance_id'])")
    yset "^(  $h: \{.*instance_id: )i-[0-9a-f]+" "\\g<1>$id"; echo "$h $id"
  done
  dbb=$(echo "$H" | python3 -c "import json,sys;print(json.load(sys.stdin)['db-backup-01']['private_ip'])")
  yset "^(  db-backup-01: \{.*ip: )[0-9.]+" "\\g<1>$dbb"; echo "db-backup-01 ip $dbb"
  fe=$(terraform -chdir="$TF" output -raw farm_tunnel_endpoint)
  yset "^(  tunnel_endpoint: )[0-9.]+" "\\g<1>$fe"; echo "tunnel_endpoint $fe"
  echo "SSM 등록 대기"
  for h in web-01 app-01 db-backup-01 sensor farm; do
    for i in $(seq 60); do "$A/ssh.sh" "$h" true 2>/dev/null && break; sleep 10; [ "$i" = 60 ] && { echo "$h 접속 안 됨" >&2; exit 1; }; done
  done
fi

if step 4; then say 4 "provision.sh(서버 3대 + 센서, 미끼 엔진 — 투영·트랩은 끈 채로)"
  "$A/provision.sh" 2>&1 | tee "$LOG/provision.log"
fi

if step 5; then say 5 "센서 ↔ 팜 WireGuard 터널"
  spub=$("$A/ssh.sh" sensor 'sudo sh -c "command -v wg >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -q wireguard-tools >/dev/null
    install -d -m 0700 /etc/wireguard; [ -f /etc/wireguard/relay.key ] || (umask 077; wg genkey > /etc/wireguard/relay.key); wg pubkey < /etc/wireguard/relay.key"')
  URL=$(terraform -chdir="$TF" output -raw alert_webhook_url)
  q(){ printf "'%s'" "$(printf %s "$1" | sed "s/'/'\\\\''/g")"; }
  # 팜: servers 트리 통째로(guest·roles가 같이 필요), 환경 프로필 farm.persist·guest.mirror_intercept 값
  tar -C "$SRV" -czf - . | "$A/ssh.sh" farm "t=\$(mktemp -d); tar -C \$t -xzf -; sudo PERSIST=true NOTIFY_URL=$(q "$URL") MIRROR_INTERCEPT='*:80' bash \$t/hosts/farm/install.sh $(q "$spub"); rc=\$?; sudo rm -rf \$t; exit \$rc" \
    > "$LOG/farm-install.log" 2>&1 || { tail "$LOG/farm-install.log"; exit 1; }
  fpub=$(sed -n 's/^relay_public_key=//p' "$LOG/farm-install.log" | tail -n 1)
  [ -n "$fpub" ] || { echo "팜 공개키 없음"; tail "$LOG/farm-install.log"; exit 1; }
  fe=$(terraform -chdir="$TF" output -raw farm_tunnel_endpoint)
  "$A/run.sh" sensor "$SRV/hosts/sensor" install.sh tunnel "$fe:51820" "$fpub" | tail -n 1
fi

if step 6; then say 6 "팜 디코이 디스크 = 이웃 AMI 루트 스냅숏"
  "$A/ami-to-farm.sh" 2>&1 | tee "$LOG/ami-to-farm.log"
  bi=$(sed -n 's/^base_image: //p; s/^이미 있음: //p' "$LOG/ami-to-farm.log" | tail -n 1)
  [ -n "$bi" ] && yset "^(    base_image: )\S+" "\\g<1>$bi"
fi

if step 7; then say 7 "투영 주소(엔진 블렌딩) → tfvars → apply → 센서 NIC 확인"
  python3 "$ROOT/infra/env/render.py" aws >/dev/null
  "$PY" "$ROOT/baits/engine.py" collect >/dev/null
  # 엔진이 고른 주소(이웃 옆) → terraform projections. 구간 이름은 aws.yml segments, device_index는 sensor_nics 순서(ens6 = 1, ens7 = 2)
  "$PY" - "$ROOT" "$TF/terraform.tfvars" <<'EOF'
import re, sys
from pathlib import Path
root, tfv = Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, str(root / "baits"))
import engine, yaml
prof = yaml.safe_load((root / "infra/env/aws.yml").read_text())
seg = {c: s for c, s in prof["segments"].items()}
r = engine.load_reg()
act = {p["anchor"]["template"]: p["anchor"] for p in r["placements"].values() if p["type"] == "projection" and p["status"] in ("active", "pending", "paused")}
new = {n["anchor"]["template"]: n["anchor"] for n in engine.plan_projection(r, engine.contexts())}
lines = []
for t, a in sorted({**new, **act}.items()):
    s = seg.get(a["segment"]) or next(v for v in seg.values() if v["name"] == a["segment"])
    idx = int(s["sensor_nics"][0].removeprefix("ens")) - 5
    lines.append(f'  {t} = {{ segment = "{s["name"]}", ip = "{a["addr"].split("/")[0]}", device_index = {idx} }}')
    print(f"{t}: {s['name']} {a['addr']} (ens{5 + idx})")
if not lines: sys.exit("엔진이 투영 주소를 못 고름(engine.py plan 확인)")
s = open(tfv).read()
s = re.sub(r"(?ms)^projections = \{.*?^\}\n|^projections = \{\}\n", "projections = {\n" + "\n".join(lines) + "\n}\n", s)
open(tfv, "w").write(s)
EOF
  tf_apply 2>&1 | tee "$LOG/terraform-2.log" | tail -n 3
  # aws.yml sensor_nics(ens6·ens7)는 ens(5+device_index) 추정 — 센서에서 MAC으로 확인(local-aws-parity 4절)
  links=$("$A/ssh.sh" sensor 'ip -br link')
  terraform -chdir="$TF" output -json projection_enis | python3 -c '
import json, sys
links = {l.split()[2].lower(): l.split()[0] for l in sys.argv[1].splitlines() if len(l.split()) > 2}
bad = 0
for k, e in json.load(sys.stdin).items():
    got = links.get(e["mac"].lower())
    print(f"{k}: {e['"'"'mac'"'"']} → {got} (추정 {e['"'"'ifname_guess'"'"']})")
    bad |= got != e["ifname_guess"]
sys.exit("NIC 이름이 추정과 다름 — aws.yml segments.<구간>.sensor_nics를 고치고 up.sh 8" if bad else 0)' "$links"
fi

if step 8; then say 8 "투영·트랩 켜고 배치"
  export NOTIFY_WEBHOOK_URL; NOTIFY_WEBHOOK_URL=$(terraform -chdir="$TF" output -raw alert_webhook_url)
  export BACKUP_LEGACY_KEY_FILE="$HOME/.config/deceptive2-aws/backup-legacy.json"
  python3 "$ROOT/infra/env/render.py" aws
  "$PY" "$ROOT/baits/engine.py" collect >/dev/null
  for f in projection trap; do "$PY" "$ROOT/baits/engine.py" feature "$f" on; done
  "$PY" "$ROOT/baits/engine.py" apply 2>&1 | tee "$LOG/engine-apply-farm.log"
  grep -q '^실패' "$LOG/engine-apply-farm.log" && { echo "배치 실패 있음 — engine.py recall <id> 뒤 up.sh 8" >&2; exit 1; }
  "$A/registry.sh" push
fi

if step 9; then say 9 "경보 수신 + 탐지 검사"
  if ! pgrep -f 'infra/aws/alerts_pull.py' >/dev/null; then
    targs=(); [ "$EXP" = true ] && targs=(--trail "$(terraform -chdir="$TF" output -json experiment | python3 -c 'import json,sys;print(json.load(sys.stdin)["trail_log_group"])')")
    nohup python3 "$A/alerts_pull.py" "${targs[@]}" >> "$LOG/alerts_pull.log" 2>&1 &
    echo "alerts_pull.py 시작(pid $!, 로그 out/aws-$DAY/alerts_pull.log)"
  fi
  for h in web-01 app-01 db-backup-01; do "$A/ssh.sh" "$h" true; done   # 연결 데워 두기(HANDOFF 24절)
  "$PY" "$ROOT/infra/checks/detect.py" 2>&1 | tee "$LOG/detect.log"
fi
echo; echo "== 끝. 관리 접속 infra/aws/ssh.sh <역할>, 기록 out/aws-$DAY/. 다 쓰면 내리기(HANDOFF 27절 끝)"
