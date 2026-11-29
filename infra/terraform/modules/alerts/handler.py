"""경보 수신기(로컬 infra/local-vm/webhook_sink.py의 AWS 대응물).
함수 URL로 온 POST 본문을 받은 시각과 함께 JSON 한 줄로 CloudWatch Logs에 남긴다(관리 쪽 infra/aws/alerts_pull.py가 같은 jsonl로 내려받음).
경로의 토큰이 맞지 않으면 버린다(함수 URL은 인증 없음 — 가짜 경보 주입 방지)."""
import base64
import json
import os
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def handler(event, context):
    if event.get("rawPath", "") != "/" + os.environ["TOKEN"]:
        return {"statusCode": 404}
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8", "replace")
    rec = {"received_at": datetime.now(KST).isoformat(timespec="milliseconds")}
    try:
        rec["body"] = json.loads(body)
    except ValueError:
        rec["raw"] = body
    rec["from"] = event.get("requestContext", {}).get("http", {}).get("sourceIp")
    print(json.dumps(rec, ensure_ascii=False))
    return {"statusCode": 204}
