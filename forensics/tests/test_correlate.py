"""출발지 포렌식 상관기 — 경보 → 출발지 결정(decide) 단위 테스트(11/27). 주소는 직접 채움(실제 랩 값 아님)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import correlate  # noqa: E402

IP2HOST = {"10.9.0.11": "web"}
NAME2HOST = {"web-01": "web"}


class Decide(unittest.TestCase):
    def test_session_summary_skipped(self):
        # 디코이 행동 기록 요약은 출발 포트가 없다 → 스냅숏을 뜨면 P=pid 1로 적힘(11/27 시나리오1). 로그인 경보가 이미 수집
        host, args, _ = correlate.decide({"source": "세션", "client": "10.9.0.11", "host": "decoy"}, IP2HOST, NAME2HOST)
        self.assertIsNone(host)
        self.assertIsNone(args)

    def test_decoy_login_uses_socket(self):
        host, args, _ = correlate.decide({"source": "sshd", "client": "10.9.0.11:54660", "host": "decoy"}, IP2HOST, NAME2HOST)
        self.assertEqual(host, "web")
        self.assertEqual(args[:3], ["sock", "10.9.0.11", "54660"])

    def test_portless_from_company_server_is_snapshot_only(self):
        host, args, _ = correlate.decide({"source": "포트", "client": "10.9.0.11", "host": "decoy"}, IP2HOST, NAME2HOST)
        self.assertEqual(host, "web")
        self.assertIsNone(args)

    def test_non_company_source_skipped(self):
        host, _, _ = correlate.decide({"source": "sshd", "client": "10.9.9.9:22", "host": "decoy"}, IP2HOST, NAME2HOST)
        self.assertIsNone(host)


if __name__ == "__main__":
    unittest.main()
