# 경보 수신기: Lambda 함수 URL(서버 moa-notify·EventBridge 웹훅이 같은 곳으로) → CloudWatch Logs
variable "project" { type = string }

resource "random_password" "token" {
  length  = 32
  special = false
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
  name               = "${var.project}-notify-fn"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "logs" {
  role       = aws_iam_role.fn.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "fn" {
  name              = "/aws/lambda/${var.project}-notify"
  retention_in_days = 30
}

resource "aws_lambda_function" "fn" {
  function_name    = "${var.project}-notify"
  role             = aws_iam_role.fn.arn
  runtime          = "python3.13"
  handler          = "handler.handler"
  filename         = data.archive_file.fn.output_path
  source_code_hash = data.archive_file.fn.output_base64sha256
  timeout          = 5
  memory_size      = 128
  environment {
    variables = { TOKEN = random_password.token.result }
  }
  depends_on = [aws_cloudwatch_log_group.fn, aws_iam_role_policy_attachment.logs]
}

resource "aws_lambda_function_url" "fn" {
  function_name      = aws_lambda_function.fn.function_name
  authorization_type = "NONE"
}

output "webhook_url" {
  value     = "${aws_lambda_function_url.fn.function_url}${random_password.token.result}"
  sensitive = true
}

output "log_group" {
  value = aws_cloudwatch_log_group.fn.name
}

# 인증 없는 함수 URL: URL 호출 권한(FunctionURLAllowPublicAccess)은 aws_lambda_function_url이 자동으로 붙임 → 함수 호출 권한만
resource "aws_lambda_permission" "invoke" {
  statement_id  = "FunctionURLAllowInvokeAction"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fn.function_name
  principal     = "*"
}
