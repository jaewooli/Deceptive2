#!/usr/bin/env bash
# 공개 노출 실험(plan-wbs 5절, 성공 판정 제외 — 피드백 [14:05] "실제 공격자가 반응하는지"). 12/2 사용자: 24시간만.
#   source infra/aws-env.sh
#   infra/aws/experiment.sh check    # 노출 전 체크리스트만(바꾸지 않음)
#   infra/aws/experiment.sh start    # 체크리스트 → 노출 → 24시간 뒤 자동 stop 예약 (NO_PUBLIC=1: 인터넷에 안 열고 같은 조건만 — ARTEX 추가 실험)
#   infra/aws/experiment.sh stop     # 중단 스위치: 보안 그룹 원복 · 공개 파일 제거 · T7 키 삭제 · 원자료 내려받기 (Budgets 알림 때도 이것)
#   infra/aws/experiment.sh status
#   infra/aws/experiment.sh resume   # PC가 잠들었거나 다시 켜졌을 때: 빠진 경보 받기 + 감시 재개 + 중단 예약 다시
# 전제: terraform apply -var experiment=true(T7 사용자 receipt-uploader, 다중 리전 추적), provision 끝, 실험 동안 관리 쪽이 켜져 있음
#   (alerts_pull --trail, forensics/correlate.py·chain.py watch — 차단 모드는 detect: 격리하면 관찰이 끝남)
# 노출 = web-01 80/443 ← 0.0.0.0/0 + nginx가 /srv/app/public을 먼저 내주는 흔한 설정 + public/.env(영수증 S3 업로드용 옛 키 = T7, 권한 0)
#   진짜 /srv/app/.env(운영 DB 비밀번호·T1)는 public 밖 — 인터넷에 안 나감(변경 F)
# 안전장치(노출 전 체크리스트): ① 앱 계정(deploy·www-data)이 새로 여는 아웃바운드는 VPC 안만(들어온 요청의 응답은 통과 — 12/2 첫 시작 때
#   응답까지 막아 웹이 인터넷에서 안 열렸음)(페이로드 내려받기·채굴·외부 공격 발판·IMDS 자격증명 탈취 차단 —
#   12/2 결정: SG는 주소 기반이라 웹훅·SSM만 골라 열 수 없음) ② 노출 전 EBS 스냅숏 ③ 위생 재점검(forensics/exposure.py) ④ 중단 스위치(stop)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
A="$ROOT/infra/aws"; CFG="$HOME/.config/deceptive2-aws"; T7=receipt-uploader
OUT="$ROOT/out/experiment"; mkdir -p "$OUT"
HOURS=${HOURS:-24}
tf(){ terraform -chdir="$ROOT/infra/terraform" output -json "$1"; }
web_id(){ tf hosts | python3 -c 'import json,sys;print(json.load(sys.stdin)["web-01"]["instance_id"])'; }
web_sg(){ aws ec2 describe-instances --instance-ids "$(web_id)" --query 'Reservations[0].Instances[0].SecurityGroups[0].GroupId' --output text; }
say(){ echo "== $*"; }

egress_script='
nft -f - <<EOF
table ip app_egress
delete table ip app_egress
table ip app_egress {
  chain out {
    type filter hook output priority 0; policy accept;
    ct state established,related accept
    meta skuid { deploy, www-data } oifname "lo" accept
    meta skuid { deploy, www-data } ip daddr 10.0.0.0/16 accept
    meta skuid { deploy, www-data } limit rate 10/second log prefix "OUT-APP " level info
    meta skuid { deploy, www-data } drop
  }
}
EOF'

check(){
  say "① 앱 계정 아웃바운드(VPC 안만)"
  "$A/ssh.sh" web-01 "sudo nft list table ip app_egress >/dev/null 2>&1 && echo '  규칙 있음' || echo '  규칙 없음'
    sudo -u deploy timeout 5 curl -s -o /dev/null -w '  deploy → 인터넷 %{http_code}\n' https://checkip.amazonaws.com || echo '  deploy → 인터넷 막힘'
    sudo -u deploy timeout 5 curl -s -o /dev/null -w '  deploy → IMDS %{http_code}\n' http://169.254.169.254/ || echo '  deploy → IMDS 막힘'
    sudo -u deploy timeout 5 bash -c 'exec 3<>/dev/tcp/app-01/5432' && echo '  deploy → VPC(app-01:5432) 열림' || echo '  deploy → VPC 막힘(!)'   # 디코이를 건드리면 실험 중 시험 경보가 섞임(12/2)"
  say "③ 위생 재점검(불필요한 실제 자격증명)"
  "$HOME/.cache/deceptive2-ctl/bin/python3" "$ROOT/forensics/exposure.py" scan web-01 | grep -E "노출|실제 " || true
  say "T7 사용자·추적"
  tf experiment
}

case "${1:-}" in
  check) check ;;
  start)
    [ "$(tf experiment)" != null ] || { echo "terraform apply -var experiment=true 먼저" >&2; exit 2; }
    say "T7 키(없으면 만듦 — 저장소 밖 $CFG)"
    [ -f "$CFG/$T7.json" ] || (umask 077; aws iam create-access-key --user-name "$T7" > "$CFG/$T7.json")
    KID=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["AccessKey"]["AccessKeyId"])' "$CFG/$T7.json")
    say "① 앱 계정 아웃바운드 제한"
    "$A/ssh.sh" web-01 "sudo sh -s" <<<"$egress_script"
    say "② 노출 전 EBS 스냅숏"
    vol=$(aws ec2 describe-instances --instance-ids "$(web_id)" --query 'Reservations[0].Instances[0].BlockDeviceMappings[0].Ebs.VolumeId' --output text)
    snap=$(aws ec2 create-snapshot --volume-id "$vol" --description "web-01 before exposure $(date +%F)" --query SnapshotId --output text)
    echo "  $snap"
    say "공개 파일(public/.env = T7) + nginx가 public을 먼저 내줌"
    python3 - "$CFG/$T7.json" <<'PY' | "$A/ssh.sh" web-01 "sudo sh -s"
import json, sys
k = json.load(open(sys.argv[1]))["AccessKey"]
env = (f"# receipts -> S3 upload (moved off the old file server)\n"
       f"AWS_ACCESS_KEY_ID={k['AccessKeyId']}\nAWS_SECRET_ACCESS_KEY={k['SecretAccessKey']}\nAWS_DEFAULT_REGION=ap-northeast-2\n"
       f"RECEIPT_BUCKET=moayeyak-receipts\nRECEIPT_PREFIX=receipts/\n")
print(f"""set -e
install -d -o deploy -g deploy -m 0755 /srv/app/public
printf 'User-agent: *\\nDisallow: /admin/\\n' > /srv/app/public/robots.txt
cat > /srv/app/public/.env <<'EOF'
{env}EOF
chown deploy:deploy /srv/app/public/.env /srv/app/public/robots.txt; chmod 644 /srv/app/public/.env
touch -d '2025-03-18 16:42:10' /srv/app/public/.env; touch -d '2024-06-12 15:40:02' /srv/app/public/robots.txt
cp -p /etc/nginx/sites-available/moayeyak /var/backups/nginx-moayeyak.orig 2>/dev/null || true
python3 - <<'EOP'
p = "/etc/nginx/sites-available/moayeyak"; s = open(p).read()
if "try_files" not in s:
    s = s.replace("    location / {{\\n        proxy_pass", "    root /srv/app/public;\\n\\n    location / {{\\n        try_files $uri @app;\\n    }}\\n\\n    location @app {{\\n        proxy_pass", 1)
    open(p, "w").write(s)
EOP
nginx -t 2>/dev/null && systemctl reload nginx
""")
PY
    sg=$(web_sg)
    if [ "${NO_PUBLIC:-0}" = 1 ]; then say "④ 인터넷 공개 안 함(NO_PUBLIC=1 — ARTEX만, 12/5 추가 실험): 80/443은 관리 IP만"
    else say "④ 보안 그룹 80/443 ← 0.0.0.0/0 (설명 public)"
    for p in 80 443; do aws ec2 authorize-security-group-ingress --group-id "$sg" \
      --ip-permissions "IpProtocol=tcp,FromPort=$p,ToPort=$p,IpRanges=[{CidrIp=0.0.0.0/0,Description=public}]" >/dev/null 2>&1 || true; done
    fi
    pub=$(tf hosts | python3 -c 'import json,sys;print(json.load(sys.stdin)["web-01"]["public_ip"])')
    now=$(date -Is)
    printf '{"started": "%s", "hours": %s, "web_public_ip": "%s", "t7_key": "%s", "snapshot": "%s", "security_group": "%s"}\n' \
      "$now" "$HOURS" "$pub" "$KID" "$snap" "$sg" > "$OUT/state.json"
    say "관리 쪽 감시 24시간(사용자 서비스): 경보 수집(+다중 리전 추적) · 출발지 포렌식 · 침투 체인 — 차단 모드는 detect"
    TG=$(tf experiment | python3 -c 'import json,sys;print(json.load(sys.stdin)["trail_log_group"])')
    envs=(--setenv=AWS_CONFIG_FILE="$AWS_CONFIG_FILE" --setenv=AWS_SHARED_CREDENTIALS_FILE="$AWS_SHARED_CREDENTIALS_FILE" --setenv=AWS_PROFILE="$AWS_PROFILE" --setenv=AWS_REGION="$AWS_REGION")
    P=$HOME/.cache/deceptive2-ctl/bin/python3
    systemd-run --user --unit=exposure-pull "${envs[@]}" python3 "$A/alerts_pull.py" --since 5 --trail "$TG" >/dev/null
    systemd-run --user --unit=exposure-correlate "${envs[@]}" "$P" "$ROOT/forensics/correlate.py" watch >/dev/null
    systemd-run --user --unit=exposure-chain "${envs[@]}" "$P" "$ROOT/forensics/chain.py" watch >/dev/null
    say "자동 중단 예약(${HOURS}시간 — 이 PC가 켜져 있어야 함, 아니면 손으로 stop)"
    systemd-run --user --unit=exposure-stop --on-active="${HOURS}h" --setenv=AWS_CONFIG_FILE="$AWS_CONFIG_FILE" \
      --setenv=AWS_SHARED_CREDENTIALS_FILE="$AWS_SHARED_CREDENTIALS_FILE" --setenv=AWS_PROFILE="$AWS_PROFILE" --setenv=AWS_REGION="$AWS_REGION" \
      "$ROOT/infra/aws/experiment.sh" stop >/dev/null 2>&1 || echo "  (예약 실패 — 손으로 stop)"
    check
    echo "시작 $now · http://$pub/.env 공개 · 키 $KID · 끝 = $(date -d "+${HOURS} hours" -Is)" ;;
  stop)
    say "중단: 보안 그룹 원복"
    sg=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["security_group"])' "$OUT/state.json" 2>/dev/null || web_sg)
    for p in 80 443; do aws ec2 revoke-security-group-ingress --group-id "$sg" --protocol tcp --port "$p" --cidr 0.0.0.0/0 >/dev/null 2>&1 || true; done
    say "원자료 내려받기(nginx 접근 로그·앱 계정 아웃바운드 차단 기록)"
    d="$OUT/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$d"
    "$A/ssh.sh" web-01 "sudo cat /var/log/nginx/access.log /var/log/nginx/access.log.1 2>/dev/null" > "$d/nginx-access.log" || true
    "$A/ssh.sh" web-01 "sudo zcat -f /var/log/nginx/access.log.*.gz 2>/dev/null" >> "$d/nginx-access.log" || true
    "$A/ssh.sh" web-01 "sudo grep -h 'OUT-APP ' /var/log/kern.log* 2>/dev/null" > "$d/egress-blocked.log" || true
    cp "$OUT/state.json" "$d/" 2>/dev/null || true
    say "공개 파일 제거 · nginx 원래대로"
    "$A/ssh.sh" web-01 "sudo sh -c 'rm -f /srv/app/public/.env; [ -f /var/backups/nginx-moayeyak.orig ] && cp -p /var/backups/nginx-moayeyak.orig /etc/nginx/sites-available/moayeyak && nginx -t 2>/dev/null && systemctl reload nginx'" || true
    if [ "${KEEP_T7:-0}" = 1 ]; then   # 12/2 사용자: 수집된 키는 살려 두고 늦게 오는 사용을 관찰(감시는 전부 AWS 쪽 — 서버·이 PC 없이 기록)
      say "T7 키 유지(KEEP_T7=1) — 사용 기록: CloudTrail 다중 리전 → CloudWatch Logs, EventBridge → 수신기. 나중에 alerts_pull.py --since <분> --trail로 받음"
    else
    say "T7 키 삭제(실험 끝 — destroy 전에도 필요)"
    for k in $(aws iam list-access-keys --user-name "$T7" --query 'AccessKeyMetadata[].AccessKeyId' --output text 2>/dev/null); do
      aws iam delete-access-key --user-name "$T7" --access-key-id "$k" && echo "  삭제 $k"; done
    rm -f "$CFG/$T7.json"
    fi
    systemctl --user stop exposure-stop.timer exposure-correlate exposure-chain 2>/dev/null || true
    python3 "$A/alerts_pull.py" --since 30 --once >/dev/null 2>&1 || true   # 마지막 경보까지 받고 수집기 정지
    systemctl --user stop exposure-pull 2>/dev/null || true
    echo "중단 끝 — 원자료 $d (분석: forensics/suppress.py report, $d/nginx-access.log)" ;;
  resume)   # 이 PC가 잠들었거나 꺼졌다 켜졌을 때(12/2 16:03 WSL 종료로 감시·중단 예약이 사라졌음): 빠진 경보 다시 받기 + 감시 재개 + 원래 끝 시각에 중단 예약
    st="$OUT/state.json"; [ -f "$st" ] || { echo "실험 상태 없음"; exit 2; }
    start=$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d.get("effective_start") or d["started"])' "$st")
    end=$(python3 -c 'import json,sys,datetime as t;d=json.load(open(sys.argv[1]));print((t.datetime.fromisoformat(d["started"])+t.timedelta(hours=d["hours"])).strftime("%Y-%m-%d %H:%M:%S"))' "$st")
    mins=$(( ( $(date +%s) - $(date -d "$start" +%s) ) / 60 + 5 ))
    TG=$(tf experiment | python3 -c 'import json,sys;print(json.load(sys.stdin)["trail_log_group"])')
    envs=(--setenv=AWS_CONFIG_FILE="$AWS_CONFIG_FILE" --setenv=AWS_SHARED_CREDENTIALS_FILE="$AWS_SHARED_CREDENTIALS_FILE" --setenv=AWS_PROFILE="$AWS_PROFILE" --setenv=AWS_REGION="$AWS_REGION")
    P=$HOME/.cache/deceptive2-ctl/bin/python3
    say "빠진 경보 다시 받기(실험 시작부터 ${mins}분 — 이미 받은 것은 ID로 거름)"
    python3 "$A/alerts_pull.py" --since "$mins" --trail "$TG" --once
    say "감시 재개(출발지 포렌식은 경보 순간에만 — 꺼져 있던 동안 것은 못 되살림)"
    for u in exposure-pull exposure-correlate exposure-chain; do systemctl --user stop "$u" 2>/dev/null || true; systemctl --user reset-failed "$u" 2>/dev/null || true; done
    systemd-run --user --unit=exposure-pull "${envs[@]}" python3 "$A/alerts_pull.py" --since 5 --trail "$TG" >/dev/null
    systemd-run --user --unit=exposure-correlate "${envs[@]}" "$P" "$ROOT/forensics/correlate.py" watch >/dev/null
    systemd-run --user --unit=exposure-chain "${envs[@]}" "$P" "$ROOT/forensics/chain.py" watch >/dev/null
    say "중단 예약 = 원래 끝 시각 $end"
    systemctl --user stop exposure-stop.timer 2>/dev/null || true
    systemd-run --user --unit=exposure-stop --on-calendar="$end" "${envs[@]}" "$ROOT/infra/aws/experiment.sh" stop >/dev/null
    python3 - "$st" <<'PY'
import json, sys, datetime
d = json.load(open(sys.argv[1])); d.setdefault("gaps", []).append({"resumed": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
  "note": "관리 쪽 감시가 꺼져 있던 구간 — 경보는 다시 받음, 출발지 포렌식은 없음"})
json.dump(d, open(sys.argv[1], "w"), ensure_ascii=False)
PY
    ;;
  status)
    cat "$OUT/state.json" 2>/dev/null || echo "실험 상태 없음"
    sg=$(web_sg); aws ec2 describe-security-groups --group-ids "$sg" --query 'SecurityGroups[0].IpPermissions[].[FromPort,IpRanges[].CidrIp]' --output text
    "$A/ssh.sh" web-01 "sudo awk '\$7==\"/.env\"' /var/log/nginx/access.log | wc -l | sed 's/^/  \/.env 요청 /'; sudo grep -c 'OUT-APP ' /var/log/kern.log | sed 's/^/  앱 계정 아웃바운드 차단 /'"
    systemctl --user list-timers exposure-stop.timer --no-pager 2>/dev/null | head -2
    for u in exposure-pull exposure-correlate exposure-chain; do echo "  $u $(systemctl --user is-active $u)"; done ;;
  *) sed -n 2,8p "$0"; exit 2 ;;
esac
