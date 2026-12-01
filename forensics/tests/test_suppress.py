"""억제 규칙(forensics/suppress.yml) — 기준선 오탐 모양은 억제, 같은 파일을 사람 세션·다른 프로그램이 열면 경보(12/1)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import suppress  # noqa: E402

IP = {"10.0.2.93": "app-01", "10.0.1.50": "web-01"}
CRED = "/var/lib/postgresql/.aws/credentials"


def audit(exe, auid, uid, paths, host="app-01", cmd=""):
    return {"host": host, "source": "감사", "result": "자격증명 파일 열람",
            "audit": {"key": "secret-files", "exe": exe, "auid": auid, "uid": uid, "paths": paths, "cmd": cmd}}


class TestSuppress(unittest.TestCase):
    def rid(self, alert):
        r = suppress.match(alert, IP)
        return r and r["id"]

    def test_backup_cron_suppressed_but_human_aws_alerts(self):
        aws = "/snap/aws-cli/1234/aws/dist/aws"
        self.assertEqual(self.rid(audit(aws, "unset", "postgres", [CRED])), "S1-app01-s3-backup-cron")
        self.assertIsNone(self.rid(audit(aws, "ubuntu", "postgres", [CRED])))       # A6 관리자 aws s3 ls = 사람 세션
        self.assertIsNone(self.rid(audit("/usr/bin/cat", "unset", "postgres", [CRED])))   # cron이라도 다른 프로그램
        self.assertIsNone(self.rid(audit(aws, "unset", "postgres", [CRED], host="web-01")))

    def test_clamscan_only_without_session(self):
        self.assertEqual(self.rid(audit("/usr/bin/clamscan", "4294967295", "root", [CRED])), "S2-clamscan-daily-cron")
        self.assertIsNone(self.rid(audit("/usr/bin/clamscan", "ubuntu", "root", [CRED])))

    def test_home_backup_needs_its_command(self):
        tar = "/usr/bin/tar"
        self.assertEqual(self.rid(audit(tar, "unset", "root", [CRED], cmd="tar czf /var/backups/home-1.tgz /home")), "S3-home-backup-cron")
        self.assertIsNone(self.rid(audit(tar, "unset", "root", [CRED], cmd="tar czf /tmp/x.tgz /var/lib/postgresql")))

    def test_scan_from_app01_without_user_only(self):
        probe = {"host": "db-backup-01", "source": "sshd", "client": "10.0.2.93:59346", "user": None}
        self.assertEqual(self.rid(probe), "S4-internal-scan-from-app01")
        self.assertIsNone(self.rid(dict(probe, user="backup")))                  # 로그인 시도는 경보
        self.assertIsNone(self.rid(dict(probe, client="10.0.1.50:40000")))       # web-01 출발(시나리오1 경로)은 경보
        tun = {"host": "farm", "source": "터널", "client": "10.0.2.93:35526", "user": None, "result": "dev-01(10.0.2.94:5432/TCP) 새 연결"}
        self.assertEqual(self.rid(tun), "S4-internal-scan-from-app01")
        self.assertIsNone(self.rid(dict(tun, client="10.0.1.50:38264")))          # 시나리오1 투영 접촉(web-01 출발)은 경보

    def test_decoy_local_only(self):
        self.assertEqual(self.rid({"host": "db-backup-01", "source": "postgresql", "client": "[local]", "user": "postgres"}),
                         "S5-decoy-pg-local-maintenance")
        self.assertIsNone(self.rid({"host": "db-backup-01", "source": "postgresql", "client": "10.0.1.50:5000", "user": "report_ro"}))
        self.assertEqual(self.rid({"host": "db-backup-01", "source": "sshd", "client": "127.0.0.1:56606", "user": "ubuntu"}),
                         "S6-decoy-admin-via-ssm")
        self.assertIsNone(self.rid({"host": "db-backup-01", "source": "sshd", "client": "10.0.1.50:4000", "user": "backup"}))
        self.assertIsNone(self.rid({"host": "db-backup-01", "source": "sshd", "client": "127.0.0.10:1", "user": "x"}))

    def test_own_alerts_never_suppressed(self):
        self.assertIsNone(self.rid({"source": "체인", "host": "db-backup-01", "user": None}))


if __name__ == "__main__":
    unittest.main()
