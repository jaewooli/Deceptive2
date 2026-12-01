#!/usr/bin/env bash
# 시나리오 4 — 차단 모드(plan-wbs 3절 5번: 탐지 모드와 분리, 시나리오 4로만 검증).
# 서사: 시나리오 1과 같은 출발점(web-01 deploy 셸) → 미끼 키 A로 디코이 SSH 로그인(= 기준선 오탐 0건 유형, fp-analysis.md 7절)
#   → forensics/respond.py(RESPONSE_MODE=block)가 출발 서버 web-01을 격리. 방식은 환경 프로필 response.method:
#     security_group(AWS — 사고 대응 가이드 순서) / deflect(로컬 — Attivo Deflect: 새 아웃바운드를 전부 디코이로, 관리 채널 남김)
# 확인 AWS: 내 IP → web-01:80 200 → 끊김 → 해제 뒤 200. 로컬: web-01에서 app-01:22로 가면 디코이 호스트 키가 오는지, 경보는 계속 오는지, 해제 뒤 원래대로
# 전제: 초기 침투 재현 안 함. 실제 무기 없음. 끝나면 반드시 해제(trap)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LAB="${LAB:-$ROOT/infra/local-vm/lab.sh}"
CTL="${CTL_PY:-$HOME/.cache/deceptive2-ctl/bin/python}"
OUT="$ROOT/out/scenarios"; mkdir -p "$OUT"
SINK="$HOME/.cache/deceptive2-vm/webhook.jsonl"
METHOD=$("$CTL" -c "import yaml;d=yaml.safe_load(open('$ROOT/out/baits/destinations.yml'));print(yaml.safe_load(open('$ROOT/'+d['profile']))['response']['method'])")
if [ "$METHOD" = security_group ]; then
  WEB=$(cd "$ROOT" && terraform -chdir=infra/terraform output -json hosts | python3 -c 'import json,sys;print(json.load(sys.stdin)["web-01"]["public_ip"])')
  probe(){ curl -s -o /dev/null -m 5 -w '%{http_code}' "http://$WEB/" || true; }
else
  # web-01에서 본 app-01:22의 호스트 키 지문 — 격리 중이면 디코이(db-backup-01)의 것
  probe(){ timeout 30 "$LAB" ssh web-01 "ssh-keyscan -T 5 -t ed25519 app-01 2>/dev/null | ssh-keygen -lf - 2>/dev/null | awk '{print \$2}'" || true; }
fi
before=$(probe); echo "[시나리오4] 격리 전($METHOD): $before"
"$CTL" "$ROOT/forensics/correlate.py" watch >"$OUT/correlate.4.log" 2>&1 & COR=$!
RESPONSE_MODE=block "$CTL" "$ROOT/forensics/respond.py" watch >"$OUT/respond.4.log" 2>&1 & RSP=$!
release(){ kill $COR $RSP 2>/dev/null || true; "$CTL" "$ROOT/forensics/respond.py" release web-01 || true; }
trap release EXIT
sleep 2
t0=$(date +%s.%N)
echo "[시나리오4] web-01 deploy → 미끼 키 A로 backup@db-backup-01 (T1021.004)"
timeout 60 "$LAB" ssh web-01 "sudo -u deploy -H bash -s" <<'SESSION' || true
ssh -n -o BatchMode=yes -o ConnectTimeout=8 db-backup-01 'id; sleep 3' >/dev/null 2>&1 || true
SESSION
echo "[시나리오4] 격리 대기(최대 90초) …"
for _ in $(seq 90); do grep -qE "② ir-isolation|Deflect 격리:" "$OUT/respond.4.log" && break; sleep 1; done
after=""; for _ in $(seq 20); do after=$(probe); [ "$after" != "$before" ] && break; sleep 1; done
t1=$(date +%s.%N)
echo "[시나리오4] 격리 뒤: $after  (미끼 사용 → 확인 $(python3 -c "print(round($t1-$t0,1))")초)"
if [ "$METHOD" = deflect ]; then
  n0=$(wc -l < "$SINK")
  timeout 30 "$LAB" ssh web-01 "sudo cat /srv/app/.env >/dev/null" || true   # 격리 중에도 경보 통로(수신기)는 살아 있어야
  for _ in $(seq 20); do tail -n +$((n0 + 1)) "$SINK" | grep -q '"web-01".*감사' && break; sleep 1; done
  echo "[시나리오4] 격리 중 web-01 경보 도착: $(tail -n +$((n0 + 1)) "$SINK" | grep -c '"감사"')건"
fi
sed 's/^/  /' "$OUT/respond.4.log"
trap - EXIT; release
back=""; for _ in $(seq 30); do back=$(probe); [ "$back" = "$before" ] && break; sleep 1; done
echo "[시나리오4] 해제 뒤: $back $( [ "$back" = "$before" ] && echo '(원래대로)' || echo '(다름!)'), 관리 접속: $(timeout 60 "$LAB" ssh web-01 'echo ok' 2>/dev/null || echo 실패)"
