"""차단 모드 판정(forensics/respond.py decide) — 미끼 값의 사용만 격리 대상, 열람·단순 접촉·억제는 아님(12/1 판정표)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import respond  # noqa: E402

REG = {"placements": {
    "a": {"type": "ssh_config", "host": "web-01", "status": "active", "anchor_key": "k", "ident": {"kind": "ssh_key", "value": "SHA256:AAA"}},
    "b": {"type": "env_db_url", "host": "web-01", "status": "active", "anchor_key": "k", "ident": {"kind": "db_user", "value": "report_ro"}},
    "c": {"type": "aws_profile", "host": "app-01", "status": "active", "anchor_key": "k", "ident": {"kind": "aws_key", "value": "AKIATEST"}},
}}
IP = {"10.0.1.50": "web-01", "10.0.2.93": "app-01"}


class TestDecide(unittest.TestCase):
    def d(self, alert):
        return respond.decide(alert, REG, IP)

    def test_bait_key_login_is_confirmed(self):
        ip, hits, _ = self.d({"host": "db-backup-01", "source": "sshd", "client": "10.0.1.50:4000", "user": "backup",
                              "result": "로그인 성공(publickey) 키 SHA256:AAA"})
        self.assertEqual(ip, "10.0.1.50")
        self.assertEqual(hits[0]["type"], "ssh_config")

    def test_bait_db_user(self):
        ip, hits, _ = self.d({"host": "db-backup-01", "source": "postgresql", "client": "10.0.1.50:5000 (관문 경유)",
                              "user": "report_ro", "result": "비밀번호 인증 실패"})
        self.assertEqual((ip, hits[0]["type"]), ("10.0.1.50", "env_db_url"))

    def test_aws_key_use(self):
        ip, hits, _ = self.d({"content": "[AWS] backup-legacy 키 사용: sts GetCallerIdentity 출발 3.38.63.21 키 AKIATEST 리전 x"})
        self.assertEqual((ip, hits[0]["type"]), ("3.38.63.21", "aws_profile"))

    def test_not_confirmed(self):
        # 미끼 파일 열람(감사) / 미끼 값 없는 디코이 접촉 / 억제 규칙(nmap) / 자기 경보
        self.assertIsNone(self.d({"host": "web-01", "source": "감사", "audit": {"exe": "/usr/bin/cat", "auid": "ubuntu"}})[0])
        self.assertIsNone(self.d({"host": "db-backup-01", "source": "sshd", "client": "10.0.1.50:1", "user": "root",
                                  "result": "인증 실패(password)"})[0])
        self.assertIsNone(self.d({"host": "db-backup-01", "source": "sshd", "client": "10.0.2.93:1", "user": None, "result": "접속 시작"})[0])
        self.assertIsNone(self.d({"host": "web-01", "source": "대응", "client": "10.0.1.50", "result": "SHA256:AAA"})[0])


if __name__ == "__main__":
    unittest.main()
