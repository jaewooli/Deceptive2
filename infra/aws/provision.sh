#!/usr/bin/env bash
# AWS 회사 서버 3대 + 센서 구성 — 11/29 손으로 한 순서를 그대로 묶음(terraform apply 다음에 실행).
#   source infra/aws-env.sh; infra/aws/provision.sh
# 전제: infra/env/aws.yml hosts.*.instance_id·db-backup-01 ip를 terraform output으로 채움(app-01 주소는 여기서 aws.yml에서 읽음)
# 비밀값(저장소 밖 ~/.config/deceptive2-aws/): moayeyak-db.pw(없으면 만듦), backup-legacy.json(없으면 IAM 키 생성)
# 팜·투영·트랩은 범위 밖(팜 apply 뒤 farm install.sh·sensor tunnel·engine feature on) — HANDOFF 참고
# 11/29 상태: 각 단계는 손으로 실행해 확인함. 이 스크립트를 통째로 돌린 적은 없음(다음 구축 때 첫 실행 — 실패하면 그 단계부터)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
A="$ROOT/infra/aws"; SRV="$ROOT/servers"; CFG="$HOME/.config/deceptive2-aws"
PY="$HOME/.cache/deceptive2-ctl/bin/python3"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
say(){ echo "== $*"; }
yml(){ python3 -c 'import sys,yaml;d=yaml.safe_load(open(sys.argv[1]));[d:=d[k] for k in sys.argv[2:]];print(d)' "$ROOT/infra/env/aws.yml" "$@"; }
APP_IP=$("$A/ssh.sh" app-01 "hostname -I | cut -d' ' -f1"); DBB_IP=$(yml hosts db-backup-01 ip)
BUCKET=$(terraform -chdir="$ROOT/infra/terraform" output -json buckets | python3 -c 'import json,sys;print(json.load(sys.stdin)["backup"])')
SERVERS="web-01 app-01 db-backup-01"

say "hostname = 역할 이름, 호스트 키 주석(HANDOFF 22b-2)"
for h in $SERVERS sensor; do
  "$A/ssh.sh" "$h" "sudo sh -s" <<EOF
set -e
printf 'preserve_hostname: true\n' > /etc/cloud/cloud.cfg.d/90-hostname.cfg
hostnamectl set-hostname $h
grep -q " $h\$" /etc/hosts || sed -i "s/^127.0.0.1 localhost\$/127.0.0.1 localhost\n127.0.1.1 $h/" /etc/hosts
for k in /etc/ssh/ssh_host_*_key; do ssh-keygen -q -c -C root@$h -f \$k >/dev/null; sed -i "s/root@[^ ]*\$/root@$h/" \$k.pub; done
EOF
done

say "공통 베이스(네 대 병렬)"
for h in $SERVERS sensor; do "$A/run.sh" "$h" "$SRV/base" install.sh base > "$TMP/base-$h.log" 2>&1 & done
wait; for h in $SERVERS sensor; do grep -q '기대 \([0-9]*\), 실제 \1' "$TMP/base-$h.log" || { echo "$h base 실패"; tail "$TMP/base-$h.log"; exit 1; }; done

say "db-backup-01: PostgreSQL + 옮겨 온 데이터"
"$A/run.sh" db-backup-01 "$SRV" hosts/db-backup-01/install.sh >/dev/null
"$A/run.sh" db-backup-01 "$SRV/hosts/db-backup-01/carryover" make_carryover.py --app-ip "$APP_IP"

say "app-01: 운영 DB + S3 백업(IAM 역할)"
[ -f "$CFG/moayeyak-db.pw" ] || (umask 077; head -c 24 /dev/urandom | base64 | tr -d '/+=' | cut -c1-28 > "$CFG/moayeyak-db.pw")
"$A/ssh.sh" app-01 'sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q postgresql-16 nmap >/dev/null'
"$A/run.sh" app-01 "$SRV" base/install.sh postgresql >/dev/null
"$A/run.sh" app-01 "$SRV/hosts/db-backup-01/carryover" make_carryover.py --live "$(date +%F)" --password "$(cat "$CFG/moayeyak-db.pw")"
mkdir "$TMP/app"; cp "$SRV/hosts/app-01/carryover.sh" "$TMP/app/"
"$A/ssh.sh" db-backup-01 'cat /etc/ssh/ssh_host_ed25519_key.pub' > "$TMP/app/dbb.pub"
printf '#!/bin/bash\ncd "$(dirname "$0")" && exec bash ./carryover.sh "$@"\n' > "$TMP/app/go.sh"
"$A/run.sh" app-01 "$TMP/app" go.sh "$BUCKET" "$DBB_IP" dbb.pub

say "web-01: 앱(이력 포함) + 사전 준비 + 옮겨 온 것"
mkdir "$TMP/web"; python3 "$SRV/webapp-history/build_history.py" --out "$TMP/web/app" >/dev/null
cp -r "$SRV/webapp/deploy" "$TMP/web/deploy"; cp "$SRV/hosts/web-01/carryover.sh" "$TMP/web/"
"$A/ssh.sh" app-01 'cat /etc/ssh/ssh_host_ed25519_key.pub' > "$TMP/web/app.pub"; cp "$CFG/moayeyak-db.pw" "$TMP/web/db.pw"
cat > "$TMP/web/go.sh" <<EOF
#!/bin/bash
set -euo pipefail
cd "\$(dirname "\$0")"
bash deploy/install.sh >/dev/null
id deploy >/dev/null 2>&1 || useradd -m -s /bin/bash deploy
install -d -o deploy -g deploy /srv/app
[ -x /srv/app/.venv/bin/pip ] || runuser -u deploy -- python3 -m venv /srv/app/.venv
install -m 0644 deploy/moayeyak.service /etc/systemd/system/moayeyak.service
install -m 0644 deploy/nginx-moayeyak.conf /etc/nginx/sites-available/moayeyak
ln -sf /etc/nginx/sites-available/moayeyak /etc/nginx/sites-enabled/moayeyak; rm -f /etc/nginx/sites-enabled/default
systemctl daemon-reload; systemctl enable moayeyak >/dev/null 2>&1; nginx -t 2>/dev/null && systemctl reload nginx
bash ./carryover.sh "\$PWD" $APP_IP app.pub db.pw
EOF
"$A/run.sh" web-01 "$TMP/web" go.sh | tail -n 1

say "호스트 키 시각(서사 2024-06-12)"
"$A/run.sh" db-backup-01 "$SRV" base/install.sh hostkeys "2024-06-12 14:21:37"
"$A/run.sh" app-01 "$SRV" base/install.sh hostkeys "2024-06-12 11:08:52"
"$A/run.sh" web-01 "$SRV" base/install.sh hostkeys "2024-06-12 15:31:06"

say "moa-notify(세 서버)"
mkdir "$TMP/moa"; cp "$SRV"/detection/moa-notify/{install.sh,moa_notify.py,moa-notify.service,config.example.json} "$TMP/moa/"
printf '#!/bin/bash\ncd "$(dirname "$0")" && exec bash ./install.sh config.example.json\n' > "$TMP/moa/go.sh"
for h in $SERVERS; do "$A/run.sh" "$h" "$TMP/moa" go.sh >/dev/null; done
# 디코이: PG 접속 감시 + 페이로드 관문(로컬에선 설치 때 손으로 켰던 것)
"$A/ssh.sh" db-backup-01 'sudo python3 -' <<'EOF'
import json, subprocess
p = "/etc/moa-notify/config.json"; c = json.load(open(p)); w = c["watch"]
w["postgresql"]["enabled"] = True
w.setdefault("gate", {"port": 5432})["enabled"] = True
json.dump(c, open(p, "w"), indent=2, ensure_ascii=False); subprocess.run(["systemctl", "restart", "moa-notify"])
EOF

say "미끼 엔진(팜 없는 동안 projection·trap 끔)"
export NOTIFY_WEBHOOK_URL; NOTIFY_WEBHOOK_URL=$(terraform -chdir="$ROOT/infra/terraform" output -raw alert_webhook_url)
[ -f "$CFG/backup-legacy.json" ] || (umask 077; aws iam create-access-key --user-name backup-legacy > "$CFG/backup-legacy.json")
export BACKUP_LEGACY_KEY_FILE="$CFG/backup-legacy.json"
python3 "$ROOT/infra/env/render.py" aws
"$PY" "$ROOT/baits/engine.py" collect
for f in projection trap; do "$PY" "$ROOT/baits/engine.py" feature "$f" off; done
"$PY" "$ROOT/baits/engine.py" apply
"$PY" "$ROOT/baits/engine.py" notify-config

say "계정 감사 규칙 다시 생성(역할·미끼가 만든 계정·파일 반영 — 11/29 막힌 점)"
for h in $SERVERS; do "$A/run.sh" "$h" "$SRV" base/install.sh audit | grep '기대'; done

"$A/registry.sh" push
say "끝 — 확인: infra/aws/alerts_pull.py 켜고 infra/checks/detect.py"
