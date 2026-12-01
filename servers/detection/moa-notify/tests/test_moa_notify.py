"""moa-notify 단위 테스트 (서버에 올리지 않음)
실행: python3 -m unittest discover -s servers/detection/moa-notify/tests
"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import moa_notify as mn  # noqa: E402

FIXTURES = HERE / "fixtures"


def feed_all(watcher, lines):
    out = []
    for line in lines:
        out += watcher.feed(line)
    return out


class PgConnectionsTest(unittest.TestCase):
    def setUp(self):
        self.w = mn.PgConnections({"settle_seconds": 0}, "db-backup-01")

    def test_password_failed_nonexistent_role(self):
        ev = feed_all(self.w, [
            "2026-11-20 12:00:00.100 KST [4242] LOG:  connection received: host=10.0.1.15 port=53110",
            '2026-11-20 12:00:00.130 KST [4242] report_ro@moayeyak FATAL:  password authentication failed for user "report_ro"',
            '2026-11-20 12:00:00.130 KST [4242] report_ro@moayeyak DETAIL:  Role "report_ro" does not exist.',
        ])
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["client"], "10.0.1.15:53110")
        self.assertEqual(ev[0]["user"], "report_ro")
        self.assertEqual(ev[0]["database"], "moayeyak")
        self.assertEqual(ev[0]["result"], "비밀번호 인증 실패")

    def test_authorized_then_disconnect_is_one_event(self):
        ev = feed_all(self.w, [
            "2026-11-20 12:00:01.000 KST [5000] LOG:  connection received: host=[local]",
            "2026-11-20 12:00:01.010 KST [5000] postgres@postgres LOG:  connection authorized: user=postgres database=postgres application_name=psql",
            "2026-11-20 12:00:05.000 KST [5000] postgres@postgres LOG:  disconnection: session time: 0:00:03.990 user=postgres database=postgres host=[local]",
        ])
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["result"], "접속 성공")
        self.assertEqual(ev[0]["client"], "[local]")

    def test_port_scan_without_startup(self):
        ev = feed_all(self.w, [
            "2026-11-20 12:00:02.000 KST [5100] LOG:  connection received: host=10.0.2.20 port=40000",
            "2026-11-20 12:00:02.001 KST [5100] [unknown]@[unknown] LOG:  incomplete startup packet",
        ])
        self.assertEqual(len(ev), 1)
        self.assertIsNone(ev[0]["user"])
        self.assertEqual(ev[0]["result"], "시작 패킷 이상")

    def test_received_only_is_flushed_by_tick(self):
        self.assertEqual(feed_all(self.w, [
            "2026-11-20 12:00:03.000 KST [5200] LOG:  connection received: host=10.0.2.21 port=40001",
        ]), [])
        ev = self.w.tick()
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["result"], "결과 기록 없음")

    def test_no_hba_entry(self):
        ev = feed_all(self.w, [
            "2026-11-20 12:00:04.000 KST [5300] LOG:  connection received: host=192.0.2.9 port=40002",
            '2026-11-20 12:00:04.002 KST [5300] sync_svc@backup FATAL:  no pg_hba.conf entry for host "192.0.2.9", user "sync_svc", database "backup", no encryption',
        ])
        self.assertEqual(ev[0]["user"], "sync_svc")
        self.assertEqual(ev[0]["database"], "backup")
        self.assertEqual(ev[0]["result"], "허용되지 않은 접속")

    def test_unrelated_lines_ignored(self):
        self.assertEqual(feed_all(self.w, [
            "2026-11-20 12:00:00.000 KST [900] LOG:  checkpoint starting: time",
            "2026-11-20 12:00:00.000 KST [900] LOG:  database system is ready to accept connections",
            "\tConnection matched file \"/etc/postgresql/16/main/pg_hba.conf\" line 132",
        ]), [])
        self.assertEqual(self.w.tick(), [])

    def test_pid_reuse_after_finish(self):
        lines = [
            "2026-11-20 12:00:00.100 KST [6000] LOG:  connection received: host=10.0.1.15 port=1",
            '2026-11-20 12:00:00.130 KST [6000] a@b FATAL:  password authentication failed for user "a"',
        ]
        self.assertEqual(len(feed_all(self.w, lines)), 1)
        self.assertEqual(len(feed_all(self.w, lines)), 1)

    def test_captured_fixture(self):
        """로컬 VM의 실제 PostgreSQL 16 로그(fixtures/pg16-*.log)로 확인."""
        for path in sorted(FIXTURES.glob("pg16-*.log")):
            expected = json.loads(path.with_suffix(".expected.json").read_text())
            w = mn.PgConnections({"settle_seconds": 0}, "t")
            ev = feed_all(w, path.read_text().splitlines()) + w.tick()
            got = [{k: e[k] for k in ("user", "result")} for e in ev]
            self.assertEqual(got, expected, path.name)


class ImmediateTest(unittest.TestCase):
    """immediate: 접속 첫 줄에서 '접속 시작'을 바로, 결과 알림은 그대로 따로(11/24 — 출발지 포렌식이 연결이 살아 있을 때 도착하게)"""

    def test_pg_start_then_result(self):
        w = mn.PgConnections({"settle_seconds": 0, "immediate": True}, "db-backup-01")
        a = w.feed("2026-11-24 20:00:00.000 KST [700] [unknown]@[unknown] LOG:  connection received: host=10.0.21.11 port=40000")
        self.assertEqual([(x["result"], x["client"]) for x in a], [("접속 시작", "10.0.21.11:40000")])
        b = w.feed('2026-11-24 20:00:03.000 KST [700] rpt_ro@moayeyak FATAL:  password authentication failed for user "rpt_ro"')
        self.assertEqual([x["result"] for x in b], ["비밀번호 인증 실패"])

    def test_pg_off_by_default(self):
        w = mn.PgConnections({"settle_seconds": 0}, "db-backup-01")
        self.assertEqual(w.feed("2026-11-24 20:00:00.000 KST [701] [unknown]@[unknown] LOG:  connection received: host=10.0.21.11 port=40001"), [])

    def test_ssh_start_then_result(self):
        w = mn.SshSessions({"immediate": True}, "lt-decoy")
        a = w.feed("2026-11-24T20:00:00.000000+09:00 lt-decoy sshd[800]: Connection from 10.0.21.11 port 50000 on 10.0.20.15 port 22 rdomain \"\"")
        self.assertEqual([(x["result"], x["client"]) for x in a], [("접속 시작", "10.0.21.11:50000")])
        w.feed("2026-11-24T20:00:00.300000+09:00 lt-decoy sshd[800]: Failed publickey for backup from 10.0.21.11 port 50000 ssh2: ED25519 SHA256:abc")
        b = w.feed("2026-11-24T20:00:00.400000+09:00 lt-decoy sshd[800]: Connection closed by authenticating user backup 10.0.21.11 port 50000 [preauth]")
        self.assertEqual(len(b), 1)
        self.assertIn("SHA256:abc", b[0]["result"])


class LoginSessionsTest(unittest.TestCase):
    """11/24 실제 기록(web-01 deploy가 미끼 키로 db-backup-01 backup 로그인, 파일 만들고 실행·복사·이름 바꿈)"""

    def run_fixture(self, root):
        w = mn.LoginSessions({"files_root": root, "flush_seconds": 0}, "db-backup-01")
        out = []
        with open(os.path.join(os.path.dirname(__file__), "fixtures", "session-audit.log")) as f:
            for line in f:
                out += w.feed(line.rstrip("\n"))
        return out + w.tick(force=True)

    def test_commands_files_and_end(self):
        import base64, hashlib, tempfile
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "tmp"))
        body = b"#!/bin/sh\necho scan\n"
        for n in (".x.sh", ".z"):
            open(os.path.join(root, "tmp", n), "wb").write(body)
        out = self.run_fixture(root)
        self.assertEqual(len(out), 1)
        e = out[0]
        self.assertEqual((e["source"], e["client"], e["user"]), ("세션", "10.0.21.11", "backup"))
        self.assertTrue(e["session"]["end"])
        argv = [" ".join(c["argv"]) for c in e["session"]["commands"]]
        self.assertIn("chmod +x /tmp/.x.sh", argv)
        self.assertIn("mv /tmp/.y /tmp/.z", argv)
        files = {f["path"]: f for f in e["session"]["files"]}
        self.assertEqual(set(files), {"/tmp/.x.sh", "/tmp/.y", "/tmp/.z"})
        self.assertEqual(files["/tmp/.x.sh"]["sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(base64.b64decode(files["/tmp/.z"]["content_b64"]), body)
        self.assertIn("error", files["/tmp/.y"])   # 옮겨져 없어진 중간 파일

    def test_other_sessions_ignored(self):
        w = mn.LoginSessions({}, "t")
        self.assertEqual(w.feed('type=SYSCALL msg=audit(1.0:1): arch=c000003e syscall=59 success=yes ses=999 key="user-cmd"'), [])
        self.assertEqual(w.tick(force=True), [])


class GuestSessionsTest(unittest.TestCase):
    """팜이 손님 디스크(마운트 자리)에서 감사 기록을 이어 읽어 세션을 만든다(11/26) — 마운트는 바꿔 끼움"""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.root = os.path.join(self.d, "root")
        os.makedirs(os.path.join(self.root, "var/log/audit"))
        os.makedirs(os.path.join(self.root, "tmp"))
        self.log = os.path.join(self.root, "var/log/audit/audit.log")
        Path(self.log).write_text("old line\n")

    def test_read_audit_start_partial_rotate_truncate(self):
        lines, pos = mn.GuestSessions.read_audit(self.root, None)
        self.assertEqual(lines, [])   # 처음엔 끝에서
        with open(self.log, "a") as f:
            f.write("a\nhalf")
        lines, pos = mn.GuestSessions.read_audit(self.root, pos)
        self.assertEqual(lines, ["a"])
        with open(self.log, "a") as f:
            f.write("-done\nb\n")
        os.rename(self.log, self.log + ".1")   # auditd 회전
        Path(self.log).write_text("c\n")
        lines, pos = mn.GuestSessions.read_audit(self.root, pos)
        self.assertEqual(lines, ["half-done", "b", "c"])
        Path(self.log).write_text("")   # 잘림 → 처음부터
        lines, pos = mn.GuestSessions.read_audit(self.root, pos)
        self.assertEqual((lines, pos["off"]), ([], 0))
        with open(self.log, "a") as f:
            f.write("d\n")
        self.assertEqual(mn.GuestSessions.read_audit(self.root, pos)[0], ["d"])

    def test_scan_builds_session_from_disk(self):
        import shutil
        shutil.copy(os.path.join(os.path.dirname(__file__), "fixtures", "session-audit.log"), self.log)
        body = b"#!/bin/sh\necho scan\n"
        for n in (".x.sh", ".z"):
            open(os.path.join(self.root, "tmp", n), "wb").write(body)
        g = mn.GuestSessions({"work_dir": os.path.join(self.d, "w"), "flag": os.path.join(self.d, "flag"),
                              "guest_env_dir": self.d, "image_dir": self.d, "file_settle_seconds": 0}, "farm")
        g._mount = lambda n: (self.root, lambda: None)
        g.offsets["stg-01"] = {"ino": os.stat(self.log).st_ino, "off": 0}
        g._scan("stg-01")
        out = g.tick()
        self.assertEqual(len(out), 1)
        e = out[0]
        self.assertEqual((e["host"], e["collector"], e["user"]), ("stg-01", "farm:disk", "backup"))
        self.assertTrue(e["session"]["end"])
        self.assertEqual({f["path"] for f in e["session"]["files"]}, {"/tmp/.x.sh", "/tmp/.y", "/tmp/.z"})
        self.assertEqual(g.offsets["stg-01"]["off"], os.path.getsize(self.log))
        self.assertTrue(os.path.exists(os.path.join(self.d, "w", "offsets.json")))

    def test_flag_on_resets_position(self):
        g = mn.GuestSessions({"work_dir": os.path.join(self.d, "w"), "flag": os.path.join(self.d, "flag"),
                              "guest_env_dir": self.d, "image_dir": self.d}, "farm")
        g.offsets["x"] = {"ino": 1, "off": 5}
        g.tick()
        self.assertEqual(g.offsets, {"x": {"ino": 1, "off": 5}})   # 꺼져 있음
        Path(os.path.join(self.d, "flag")).write_text("")
        g.tick()
        self.assertEqual(g.offsets, {})   # 켜짐: 꺼진 동안 기록은 안 읽음


class FollowerTest(unittest.TestCase):
    def test_append_truncate_rotate_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.log")
            Path(p).write_text("old\n")
            state = {}
            f = mn.Follower(p, state, "k")
            self.assertEqual(f.lines(), [])  # 처음엔 끝부터
            with open(p, "a") as fh:
                fh.write("a\npartial")
            self.assertEqual(f.lines(), ["a"])
            with open(p, "a") as fh:
                fh.write("-done\n")
            self.assertEqual(f.lines(), ["partial-done"])
            # copytruncate
            with open(p, "r+") as fh:
                fh.truncate(0)
            with open(p, "a") as fh:
                fh.write("b\n")
            self.assertEqual(f.lines(), ["b"])
            # 이름 바꾸기 rotate
            with open(p, "a") as fh:
                fh.write("c\n")
            os.rename(p, p + ".1")
            Path(p).write_text("d\n")
            self.assertEqual(f.lines(), ["c", "d"])
            # 다시 시작하면 저장한 위치부터
            with open(p, "a") as fh:
                fh.write("e\n")
            f2 = mn.Follower(p, state, "k")
            self.assertEqual(f2.lines(), ["e"])


class NotifierTest(unittest.TestCase):
    def test_post_and_rate_limit(self):
        got = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(204)
                self.end_headers()

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            n = mn.Notifier({"webhook_url": f"http://127.0.0.1:{srv.server_port}/", "format": "discord", "max_per_minute": 2})
            ev = {"host": "h", "source": "postgresql", "client": "c", "user": "u", "database": "d",
                  "result": "r", "log_ts": "t", "notified_at": "n", "lines": ["l"]}
            for _ in range(3):
                n.send(dict(ev))
            time.sleep(0.2)
            self.assertEqual(len(got), 2)
            self.assertIn("user=u", got[0]["content"])
            self.assertEqual(n.held, 1)
        finally:
            srv.shutdown()



class NotifierBadUrlTest(unittest.TestCase):
    """11/23: web-01 설정의 웹훅이 채워지지 않은 템플릿 값('{{ webhook_url }}')이라 경보 순간 ValueError로 데몬이 죽어 재시작 반복"""

    def test_bad_url_does_not_raise(self):
        n = mn.Notifier({"webhook_url": "{{ webhook_url }}", "format": "json"})
        with self.assertLogs(mn.log, level="ERROR"):
            n.send({"host": "web-01", "source": "test", "result": "x"})



class SshSessionsTest(unittest.TestCase):
    """디코이 SSH 목적지 탐지(11/23) — OpenSSH 9.6, LogLevel VERBOSE 로그 형식"""

    def feed(self, lines):
        w = mn.SshSessions({}, "lt-decoy")
        out = []
        for l in lines:
            out += w.feed(l)
        return out

    def test_bait_key_login_alerts_immediately_with_fingerprint(self):
        ev = self.feed([
            "2026-11-23T21:00:00.1+09:00 lt-decoy sshd[100]: Connection from 10.0.21.11 port 40000 on 10.0.20.15 port 22 rdomain \"\"",
            "2026-11-23T21:00:00.2+09:00 lt-decoy sshd[100]: Accepted key ED25519 SHA256:AAA found at /backup/.ssh/authorized_keys:2",
            "2026-11-23T21:00:00.3+09:00 lt-decoy sshd[100]: Accepted publickey for backup from 10.0.21.11 port 40000 ssh2: ED25519 SHA256:AAA"])
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["client"], "10.0.21.11:40000")
        self.assertEqual(ev[0]["user"], "backup")
        self.assertIn("SHA256:AAA", ev[0]["result"])
        self.assertTrue(ev[0]["result"].startswith("로그인 성공"))

    def test_end_line_alone_keeps_client_and_does_not_claim_preauth(self):
        # 12/1 AWS: 감시가 재시작되기 전에 열린 관리 세션의 끝 줄만 보임 → 출발 "알 수 없음"·"인증 전 끊김"으로 경보였음
        ev = self.feed(["2026-12-01T20:21:01.8+09:00 db-backup-01 sshd[1479]: Received disconnect from 127.0.0.1 port 48396:11: disconnected by user"])
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["client"], "127.0.0.1:48396")
        self.assertEqual(ev[0]["result"], "접속 끝(시작은 감시 전)")
        ev = self.feed(["2026-12-01T20:21:01.8+09:00 db-backup-01 sshd[1480]: Disconnected from user backup 10.0.1.50 port 40000"])
        self.assertEqual(ev[0]["client"], "10.0.1.50:40000")

    def test_retired_key_failure_carries_fingerprint(self):
        ev = self.feed([
            "2026-11-23T21:00:00.1+09:00 lt-decoy sshd[200]: Connection from 10.0.21.11 port 40001 on 10.0.20.15 port 22 rdomain \"\"",
            "2026-11-23T21:00:00.2+09:00 lt-decoy sshd[200]: Failed publickey for backup from 10.0.21.11 port 40001 ssh2: ED25519 SHA256:OLD",
            "2026-11-23T21:00:00.3+09:00 lt-decoy sshd[200]: Connection closed by authenticating user backup 10.0.21.11 port 40001 [preauth]"])
        self.assertEqual(len(ev), 1)
        self.assertIn("SHA256:OLD", ev[0]["result"])
        self.assertTrue(ev[0]["result"].startswith("인증 실패"))

    def test_lines_after_login_are_not_new_events(self):
        ev = self.feed([
            "2026-11-23T21:00:00.1+09:00 lt-decoy sshd[400]: Connection from 10.0.21.11 port 40003 on 10.0.20.15 port 22 rdomain \"\"",
            "2026-11-23T21:00:00.3+09:00 lt-decoy sshd[400]: Accepted publickey for backup from 10.0.21.11 port 40003 ssh2: ED25519 SHA256:AAA",
            "2026-11-23T21:00:01.0+09:00 lt-decoy sshd[400]: Received disconnect from 10.0.21.11 port 40003:11: disconnected by user",
            "2026-11-23T21:00:01.0+09:00 lt-decoy sshd[400]: Disconnected from user backup 10.0.21.11 port 40003"])
        self.assertEqual(len(ev), 1)

    def test_user_child_pid_lines_belong_to_login(self):
        """실제 로그(11/23 디코이): 로그인 뒤 종료 줄은 사용자 자식 pid에서 나온다"""
        ev = self.feed([
            'x lt-decoy sshd[9848]: Connection from 10.0.21.11 port 48824 on 10.0.20.15 port 22 rdomain ""',
            "x lt-decoy sshd[9848]: Postponed publickey for backup from 10.0.21.11 port 48824 ssh2 [preauth]",
            "x lt-decoy sshd[9848]: Accepted publickey for backup from 10.0.21.11 port 48824 ssh2: ED25519 SHA256:AAA",
            "x lt-decoy sshd[9848]: User child is on pid 9911",
            "x lt-decoy sshd[9911]: Received disconnect from 10.0.21.11 port 48824:11: disconnected by user",
            "x lt-decoy sshd[9911]: Disconnected from user backup 10.0.21.11 port 48824"])
        self.assertEqual(len(ev), 1)

    def test_banner_grab_is_one_event(self):
        ev = self.feed([
            "2026-11-23T21:00:00.1+09:00 lt-decoy sshd[300]: Connection from 10.0.21.11 port 40002 on 10.0.20.15 port 22 rdomain \"\"",
            "2026-11-23T21:00:00.2+09:00 lt-decoy sshd[300]: Connection closed by 10.0.21.11 port 40002 [preauth]"])
        self.assertEqual([e["result"] for e in ev], ["인증 전 끊김"])

    def test_unrelated_lines_ignored(self):
        self.assertEqual(self.feed(["2026-11-23T21:00:00+09:00 lt-decoy sshd[1]: Server listening on 0.0.0.0 port 22."]), [])


class ProjectionInTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        open(os.path.join(self.d, "stg-01.env"), "w").write("ADDR=10.0.21.12/24\nMEM=1024\n")
        self.w = mn.TunnelIn({"guest_env_dir": self.d, "prefix": "PROJ-IN"}, "farm")

    def test_tcp_new_connection_names_decoy(self):
        ev = self.w.feed("2026-11-23T21:30:00.000+09:00 farm kernel: PROJ-IN IN=relay OUT=ve-stg-01 SRC=10.0.21.11 DST=10.0.21.12 "
                         "LEN=60 TOS=0x00 PREC=0x00 TTL=64 ID=1 DF PROTO=TCP SPT=40000 DPT=22 WINDOW=64240 RES=0x00 SYN URGP=0")
        self.assertEqual(ev[0]["client"], "10.0.21.11:40000")
        self.assertIn("stg-01(10.0.21.12:22/TCP)", ev[0]["result"])

    def test_icmp_without_ports(self):
        ev = self.w.feed("2026-11-23T21:30:00.000+09:00 farm kernel: PROJ-IN IN=relay OUT=ve-stg-01 SRC=10.0.20.10 DST=10.0.21.12 "
                         "LEN=84 TOS=0x00 PREC=0x00 TTL=64 ID=1 DF PROTO=ICMP TYPE=8 CODE=0 ID=5 SEQ=1")
        self.assertIn("stg-01(10.0.21.12/ICMP)", ev[0]["result"])

    def test_other_prefix_ignored(self):
        self.assertEqual(self.w.feed("2026-11-23T21:30:00+09:00 farm kernel: IN-FWD SRC=1.1.1.1 DST=2.2.2.2 PROTO=TCP SPT=1 DPT=2"), [])


if __name__ == "__main__":
    unittest.main()


def audit_ev(serial, key, syscall, comm, exe, paths, cwd="/root", pid=4242, auid="ubuntu", success="yes", a0="ffffff9c", inode=1):
    ts = "1795439495.856"
    out = [f'type=SYSCALL msg=audit({ts}:{serial}): arch=c000003e syscall={syscall} success={success} a0={a0} exit=3 items={len(paths)} '
           f'ppid=100 pid={pid} auid=1000 uid=0 gid=0 ses=7 comm="{comm}" exe="{exe}" key="{key}"\x1dAUID="{auid}" UID="root"',
           f'type=CWD msg=audit({ts}:{serial}): cwd="{cwd}"']
    for i, (name, nametype, mode) in enumerate(paths):
        out.append(f'type=PATH msg=audit({ts}:{serial}): item={i} name="{name}" inode={inode} dev=fd:01 mode={mode} ouid=0 ogid=0 nametype={nametype}')
    out.append(f"type=PROCTITLE msg=audit({ts}:{serial}): proctitle=" + f"{comm}\x00x".encode().hex())
    return out


class AuditFilesTest(unittest.TestCase):
    def setUp(self):
        self.w = mn.AuditFiles({}, "app-01")

    def test_credentials_read_alerts_with_process(self):
        ev = feed_all(self.w, audit_ev(1, "secret-files", 257, "cat", "/usr/bin/cat",
                                       [("/var/lib/postgresql/.aws/credentials", "NORMAL", "0100600")]))
        self.assertEqual(len(ev), 1)
        self.assertIn("자격증명 파일 열람", ev[0]["result"])
        self.assertIn("/var/lib/postgresql/.aws/credentials", ev[0]["result"])
        self.assertEqual(ev[0]["audit"]["auid"], "ubuntu")
        self.assertEqual(ev[0]["audit"]["cmd"], "cat x")

    def test_relative_name_resolved_with_cwd(self):
        ev = feed_all(self.w, audit_ev(2, "secret-files", 257, "less", "/usr/bin/less", [("config", "NORMAL", "0100644")],
                                       cwd="/home/deploy/.ssh"))
        self.assertEqual(ev[0]["audit"]["paths"], ["/home/deploy/.ssh/config"])

    def test_dirfd_relative_name_resolved_by_inode_not_cwd(self):
        # grep -r·tar는 openat(dirfd, "credentials") — cwd(/home/ubuntu)를 붙이면 엉뚱한 파일(11/29 기준선)
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            aws = os.path.join(d, "pg", ".aws"); os.makedirs(aws)
            f = os.path.join(aws, "credentials"); open(f, "w").close()
            w = mn.AuditFiles({"watch_dirs": [os.path.join(d, "pg", ".aws")]}, "app-01")
            ev = feed_all(w, audit_ev(20, "secret-files", 257, "grep", "/usr/bin/grep", [("credentials", "NORMAL", "0100600")],
                                      cwd="/home/ubuntu", a0="5", inode=os.stat(f).st_ino))
            self.assertEqual(ev[0]["audit"]["paths"], [f])
            ev = feed_all(w, audit_ev(21, "secret-files", 257, "tar", "/usr/bin/tar", [("config", "NORMAL", "0100600")],
                                      cwd="/home/ubuntu", a0="7", inode=999999999))
            self.assertEqual(ev[0]["audit"]["paths"], ["?/config"])   # 위치를 모르면 모른다고(cwd로 꾸미지 않음)

    def test_dirfd_unresolved_authorized_keys_still_persistence(self):
        w = mn.AuditFiles({"watch_dirs": []}, "app-01")
        ev = feed_all(w, audit_ev(22, "persistence", 257, "python3", "/usr/bin/python3", [("authorized_keys", "CREATE", "0100600")],
                                  a0="3", inode=12345))
        self.assertEqual(len(ev), 1)
        self.assertIn("?/authorized_keys", ev[0]["result"])

    def test_directory_listing_and_sshd_and_auditctl_ignored(self):
        ev = feed_all(self.w, audit_ev(3, "secret-files", 257, "ls", "/usr/bin/ls", [("/root/.ssh", "NORMAL", "040700")])
                      + audit_ev(4, "secret-files", 257, "sshd", "/usr/sbin/sshd", [("/backup/.ssh/authorized_keys", "NORMAL", "0100600")])
                      + audit_ev(5, "persistence", 44, "auditctl", "/usr/sbin/auditctl", [("/etc/", "PARENT", "040755")]))
        self.assertEqual(ev, [])

    def test_same_process_same_file_once(self):
        ev = feed_all(self.w, audit_ev(6, "secret-files", 257, "aws", "/usr/bin/python3", [("/root/.aws/credentials", "NORMAL", "0100600")])
                      + audit_ev(7, "secret-files", 257, "aws", "/usr/bin/python3", [("/root/.aws/credentials", "NORMAL", "0100600")]))
        self.assertEqual(len(ev), 1)

    def test_authorized_keys_rename_and_preload_create(self):
        ev = feed_all(self.w, audit_ev(8, "persistence", 316, "mv", "/usr/bin/mv",
                                       [("/root/.ssh/", "PARENT", "040700"), ("/root/.ssh/", "PARENT", "040700"),
                                        ("/root/.ssh/tmpk", "DELETE", "0100644"), ("/root/.ssh/authorized_keys", "CREATE", "0100644")])
                      + audit_ev(9, "persistence", 257, "cp", "/usr/bin/cp", [("/etc/", "PARENT", "040755"), ("/etc/ld.so.preload", "CREATE", "0100644")]))
        self.assertEqual(len(ev), 2)
        self.assertIn("/root/.ssh/authorized_keys(CREATE)", ev[0]["result"])
        self.assertNotIn("tmpk", ev[0]["result"])
        self.assertIn("/etc/ld.so.preload", ev[1]["result"])

    def test_known_hosts_write_is_not_persistence_but_ssh_dir_create_is(self):
        ev = feed_all(self.w, audit_ev(10, "persistence", 257, "ssh", "/usr/bin/ssh", [("/home/deploy/.ssh/known_hosts", "CREATE", "0100644")])
                      + audit_ev(11, "persistence", 83, "mkdir", "/usr/bin/mkdir", [("/home/x/", "PARENT", "040750"), ("/home/x/.ssh", "CREATE", "040700")]))
        self.assertEqual(len(ev), 1)
        self.assertIn("/home/x/.ssh(CREATE)", ev[0]["result"])

    def test_crontab_and_unrelated_key(self):
        ev = feed_all(self.w, audit_ev(12, "persistence", 257, "crontab", "/usr/bin/crontab", [("/var/spool/cron/crontabs/tmp.Xy", "CREATE", "0100600"), ("/var/spool/cron/crontabs/deploy", "CREATE", "0100600")])
                      + audit_ev(13, "user-cmd", 59, "ls", "/usr/bin/ls", [("/usr/bin/ls", "NORMAL", "0100755")]))
        self.assertEqual(len(ev), 1)
        self.assertIn("crontabs/deploy", ev[0]["result"])


class DeflectTest(unittest.TestCase):
    """Attivo Deflect(12/1): 닫힌 TCP 포트의 새 연결만 터널로, 한 번 열린 포트는 영구 제외, 스캔은 출발지별로 묶어 경보"""

    def make(self, listening):
        from unittest import mock
        self.runs = []
        def fake_run(cmd, *a, **k):
            self.runs.append((cmd, k.get("input")))
            return mock.Mock(returncode=0, stdout="", stderr="")
        self.p = [mock.patch("subprocess.run", fake_run), mock.patch.object(mn, "listening_ports", lambda: set(listening)),
                  mock.patch("builtins.open", mock.mock_open(read_data="{}")), mock.patch("os.replace"), mock.patch("os.path.exists", lambda x: False)]
        for x in self.p:
            x.start()
        self.addCleanup(lambda: [x.stop() for x in self.p])
        return mn.ForwardedPorts({"address": "10.0.20.10", "iface": "enp0s3", "ports": [{"port": 6379}], "forward_closed": True,
                                  "closed_window": 0.2}, "app-01")

    def nft_text(self):
        return [i for c, i in self.runs if c[0].endswith("nft") and i][-1]

    def test_rules_keep_open_ports_and_dnat_new_connections_only(self):
        self.make({22, 5432})
        t = self.nft_text()
        self.assertIn("elements = { 22, 5432 }", t)
        self.assertIn("tcp dport 6379 log prefix \"IN-FWD \"", t)          # 정해진 트랩 포트는 그대로(먼저)
        self.assertIn("ct state new tcp dport != @keep dnat to 169.254.200.1", t)
        self.assertLess(t.index("dport 6379"), t.index("@keep dnat"))

    def test_port_once_open_is_never_deflected_again(self):
        w = self.make({22})
        with __import__("unittest").mock.patch.object(mn, "listening_ports", lambda: {22, 8000}):
            w.next_check = 0
            w.tick()
        self.assertIn(8000, w.keep)
        self.assertIn("22, 8000", self.nft_text())
        with __import__("unittest").mock.patch.object(mn, "listening_ports", lambda: {22}):   # 서비스가 내려가도 제외 유지
            w.next_check = 0
            w.tick()
        self.assertIn("22, 8000", self.nft_text())

    def test_scan_is_one_alert_then_summary(self):
        w = self.make({22})
        line = "2026-12-01T23:50:00+09:00 lt-app kernel: [1.0] IN-FWC IN=enp0s3 OUT= SRC=10.0.21.11 DST=10.0.20.10 LEN=60 PROTO=TCP SPT=5{0} DPT={0} SYN"
        ev = []
        for port in (21, 23, 3306, 8443):
            ev += w.feed(line.format(port))
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["source"], "전환")
        self.assertIn("10.0.20.10:21", ev[0]["result"])
        __import__("time").sleep(0.25)
        w.next_check = 0
        s = w.tick()
        self.assertEqual(len(s), 1)
        self.assertIn("닫힌 포트 4개", s[0]["result"])
