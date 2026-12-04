data "aws_region" "current" {}

# ---------------------------------------------------------------- VPC
# SSM·CloudWatch 가 DNS 로 엔드포인트를 해석하므로 DNS 지원/호스트네임을 켠다.
resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = "${var.project}-vpc" }
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id

  tags = { Name = "${var.project}-igw" }
}

# ---------------------------------------------------------------- 서브넷
# public — web-01. 인터넷에서 80/443 수신(단, 보안 그룹으로 내 공인 IP 만 허용).
resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = true

  tags = { Name = "${var.project}-public" }
}

# internal — app-01, db-backup-01, sensor. 공인 IP 없음, 아웃바운드는 NAT 게이트웨이(12/3 사용자 결정 — 실제 회사 구조).
#   그 전(11/19~12/3)은 공인 IP + IGW 라우트 + 보안 그룹 인바운드 차단이었음.
resource "aws_subnet" "internal" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = var.internal_subnet_cidr
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = false

  tags = { Name = "${var.project}-internal" }
}

# farm — 팜(디코이 VM을 돌리는 KVM 호스트, 11/22 투영). 회사 서버가 아니므로 회사 구간과 다른 서브넷.
# 회사 망에서 팜으로 직접 오는 길은 없다(보안 그룹: 터널 UDP만). 아웃바운드(SSM·apt·스냅숏 미러)는 internal과 같은 NAT.
resource "aws_subnet" "farm" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = var.farm_subnet_cidr
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = false

  tags = { Name = "${var.project}-farm" }
}

# ---------------------------------------------------------------- NAT (internal·farm 아웃바운드, public 서브넷에 둠)
resource "aws_eip" "nat" {
  domain = "vpc"

  tags = { Name = "${var.project}-nat-eip" }
}

resource "aws_nat_gateway" "this" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public.id
  depends_on    = [aws_internet_gateway.this, aws_route.public_internet, aws_route_table_association.public]

  tags = { Name = "${var.project}-nat" }
}

# ---------------------------------------------------------------- 라우팅
# public: 0.0.0.0/0 -> IGW
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id

  tags = { Name = "${var.project}-public-rt" }
}

resource "aws_route" "public_internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.this.id
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# internal: 0.0.0.0/0 -> NAT
resource "aws_route_table" "internal" {
  vpc_id = aws_vpc.this.id

  tags = { Name = "${var.project}-internal-rt" }
}

resource "aws_route" "internal_internet" {
  route_table_id         = aws_route_table.internal.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.this.id
}

resource "aws_route_table_association" "internal" {
  subnet_id      = aws_subnet.internal.id
  route_table_id = aws_route_table.internal.id
}

# farm: 0.0.0.0/0 -> NAT
resource "aws_route_table" "farm" {
  vpc_id = aws_vpc.this.id

  tags = { Name = "${var.project}-farm-rt" }
}

resource "aws_route" "farm_internet" {
  route_table_id         = aws_route_table.farm.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.this.id
}

resource "aws_route_table_association" "farm" {
  subnet_id      = aws_subnet.farm.id
  route_table_id = aws_route_table.farm.id
}

# ---------------------------------------------------------------- S3 게이트웨이 엔드포인트
# 무료. app-01 의 pg_dump -> S3 백업이 인터넷을 거치지 않게 한다.
# 게이트웨이 엔드포인트는 라우트 테이블에 prefix list 라우트를 추가하는 방식 → 두 RT 모두 연결.
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.this.id
  service_name      = "com.amazonaws.${data.aws_region.current.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.public.id, aws_route_table.internal.id, aws_route_table.farm.id]

  tags = { Name = "${var.project}-s3-gw" }
}
