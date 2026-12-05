# 가용성 감시·자동 복구(12/5) — 2차 실험 때 ARTEX가 web-01 설정 파일을 덮어써 서비스가 약 6시간 죽은 채 아무도 몰랐다(02-operation-validation 4.2절).
# 서버에는 아무것도 설치하지 않는다: VPC 안(internal 구간) Lambda가 1분마다 web-01 사설 주소로 HTTP를 확인하고,
# 2분 넘게 실패하면 경보(같은 수신기) → SSM Run Command로 증거 복사 → 원래 설정 파일로 되돌림 → 앱 재시작.
# 관리 PC가 잠들어도 돈다. 평소엔 꺼져 있고(ARMED=0) infra/aws/uptime.sh arm이 원래 설정 파일을 넣으며 켠다.
variable "project" { type = string }
variable "subnet_id" { type = string }
variable "vpc_id" { type = string }
variable "web_sg_id" { type = string }
variable "web_private_ip" { type = string }
variable "web_instance_id" { type = string }
variable "notify_url" {
  type      = string
  sensitive = true
}

data "archive_file" "fn" {
  type        = "zip"
  source_file = "${path.module}/handler.py"
  output_path = "${path.module}/.build/handler.zip"
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "fn" {
  name               = "${var.project}-uptime-fn"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "vpc" {
  role       = aws_iam_role.fn.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

data "aws_region" "this" {}
data "aws_caller_identity" "this" {}

# web-01 한 대에만 셸 스크립트 실행 + 결과 조회
data "aws_iam_policy_document" "ssm" {
  statement {
    actions = ["ssm:SendCommand"]
    resources = [
      "arn:aws:ec2:${data.aws_region.this.region}:${data.aws_caller_identity.this.account_id}:instance/${var.web_instance_id}",
      "arn:aws:ssm:${data.aws_region.this.region}::document/AWS-RunShellScript",
    ]
  }
  statement {
    actions   = ["ssm:GetCommandInvocation", "ssm:ListCommands"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "ssm" {
  name   = "run-on-web"
  role   = aws_iam_role.fn.id
  policy = data.aws_iam_policy_document.ssm.json
}

resource "aws_security_group" "fn" {
  name        = "${var.project}-health-check-sg"
  description = "health check: outbound only"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.project}-health-check-sg" }
}

resource "aws_vpc_security_group_egress_rule" "fn_all" {
  security_group_id = aws_security_group.fn.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
  description       = "all outbound"
}

# web-01 80 ← 헬스 체크(보안 그룹 참조 — 주소가 아니라 이 함수만)
resource "aws_vpc_security_group_ingress_rule" "web_from_fn" {
  security_group_id            = var.web_sg_id
  referenced_security_group_id = aws_security_group.fn.id
  ip_protocol                  = "tcp"
  from_port                    = 80
  to_port                      = 80
  description                  = "HTTP health check"
}

resource "aws_cloudwatch_log_group" "fn" {
  name              = "/aws/lambda/${var.project}-uptime"
  retention_in_days = 30
}

resource "aws_lambda_function" "fn" {
  function_name    = "${var.project}-uptime"
  role             = aws_iam_role.fn.arn
  runtime          = "python3.13"
  handler          = "handler.handler"
  filename         = data.archive_file.fn.output_path
  source_code_hash = data.archive_file.fn.output_base64sha256
  timeout          = 300
  memory_size      = 128
  vpc_config {
    subnet_ids         = [var.subnet_id]
    security_group_ids = [aws_security_group.fn.id]
  }
  environment {
    variables = {
      ARMED       = "0"
      TARGET      = "http://${var.web_private_ip}/"
      INSTANCE_ID = var.web_instance_id
      NOTIFY_URL  = var.notify_url
    }
  }
  # uptime.sh arm이 원래 설정 파일(GOOD_ENV_B64)과 ARMED=1을 넣는다 — apply가 되돌리지 않게
  lifecycle { ignore_changes = [environment] }
  depends_on = [aws_cloudwatch_log_group.fn, aws_iam_role_policy_attachment.vpc]
}

# 밀린 호출은 버림. 겹친 호출이 같은 복구를 두 번 하지 않게는 handler가 최근 복구 명령을 보고 거른다(계정 동시 실행 한도 10이라 예약 동시성 불가)
resource "aws_lambda_function_event_invoke_config" "fn" {
  function_name                = aws_lambda_function.fn.function_name
  maximum_event_age_in_seconds = 60
  maximum_retry_attempts       = 0
}

resource "aws_cloudwatch_event_rule" "every_minute" {
  name                = "${var.project}-uptime"
  schedule_expression = "rate(1 minute)"
}

resource "aws_cloudwatch_event_target" "fn" {
  rule = aws_cloudwatch_event_rule.every_minute.name
  arn  = aws_lambda_function.fn.arn
  retry_policy {
    maximum_event_age_in_seconds = 60
    maximum_retry_attempts       = 0
  }
}

resource "aws_lambda_permission" "events" {
  statement_id  = "AllowEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fn.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.every_minute.arn
}

output "function_name" { value = aws_lambda_function.fn.function_name }
output "log_group" { value = aws_cloudwatch_log_group.fn.name }
