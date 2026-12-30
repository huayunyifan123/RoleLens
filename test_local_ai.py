"""Offline regression tests. Nothing here installs or calls a real model."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

import agents
import local_ai as ai
import package_windows


class Response(io.BytesIO):
    def __init__(self, content, start=0, total=None):
        super().__init__(content)
        self.status = 206 if start else 200
        self.headers = {"Content-Length": str(len(content))}
        if start:
            self.headers["Content-Range"]=f"bytes {start}-{start+len(content)-1}/{total}"
        elif total:
            self.headers["Content-Length"]=str(total)

    def geturl(self):
        return ai.URL


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        directory = ai.scratch_dir(Path.cwd())
        self.root = directory.__enter__()
        self.addCleanup(directory.__exit__,None,None,None)
        self.dest = self.root / "release.zip"
        self.partial = self.dest.with_suffix(".part")

    def fetch(self, responses, payload=b"abcdef"):
        seen = []
        def get(req, timeout):
            seen.append(req.get_header("Range"))
            return responses.pop(0)
        with contextlib.redirect_stdout(io.StringIO()):
            ai.fetch_archive(self.dest,expected=hashlib.sha256(payload).hexdigest(),
                             attempts=len(responses),opener=get,delay=lambda _:None)
        self.assertEqual(self.dest.read_bytes(),payload)
        return seen

    def test_resume_after_short_read(self):
        self.assertEqual(self.fetch([Response(b"abc",total=6),Response(b"def",3,6)]),[None,"bytes=3-"])

    def test_more_ranges_than_retry_budget(self):
        payload = b"0123456789"
        parts = [Response(payload[i:i+1], i, len(payload)) for i in range(len(payload))]
        with contextlib.redirect_stdout(io.StringIO()):
            ai.fetch_archive(self.dest, expected=hashlib.sha256(payload).hexdigest(),
                             attempts=2, opener=lambda req, timeout: parts.pop(0), delay=lambda _: None)
        self.assertEqual(self.dest.read_bytes(), payload)
        self.assertEqual(parts, [])

    def test_stalled_connection_keeps_partial_file(self):
        self.partial.write_bytes(b"ab")
        with patch.object(ai.urllib.request, "urlopen", side_effect=TimeoutError) as get, \
             contextlib.redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
            ai.fetch_archive(self.dest, attempts=3, delay=lambda _: None)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(self.partial.read_bytes(), b"ab")

    def test_declared_range_overrun_rejected(self):
        self.partial.write_bytes(b"abc")
        reply = Response(b"def", 3, 6)
        reply.headers["Content-Range"] = "bytes 3-4/6"
        with self.assertRaises(RuntimeError):
            self.fetch([reply])
        self.assertFalse(self.dest.exists())

    def test_distribution_excludes_runtime_and_private_files(self):
        first = package_windows.build(self.dest)
        self.assertEqual(first, package_windows.build(self.dest))
        with zipfile.ZipFile(self.dest) as archive:
            self.assertIn("RoleLens-Windows/本机运行说明.md", archive.namelist())
            self.assertIn(b"@echo off\r\n", archive.read("RoleLens-Windows/RoleLens-AI.cmd"))
            for name in archive.namelist():
                self.assertEqual(len(Path(name).parts), 2)
                self.assertFalse(name.endswith((".log", ".json", ".pdf", ".docx", ".env", ".exe")))

    def test_ignored_range_is_safe(self):
        self.partial.write_bytes(b"abc")
        self.assertEqual(self.fetch([Response(b"abcdef")]),["bytes=3-"])

    def test_drop_corrupt_archive(self):
        with self.assertRaises(RuntimeError):
            self.fetch([Response(b"abc000")])
        self.assertFalse(self.dest.exists())

    def test_no_unverified_install(self):
        self.dest.write_bytes(b"example")
        with self.assertRaises(RuntimeError):
            ai.extract_verified(self.dest,self.root/"new")
        self.assertFalse((self.root/"new").exists())

    def test_wrong_range_is_rejected(self):
        self.partial.write_bytes(b"abc")
        with self.assertRaises(RuntimeError):
            self.fetch([Response(b"ef",4,6)])
        self.assertEqual(self.partial.read_bytes(),b"abc")

    def test_validated_extraction(self):
        with zipfile.ZipFile(self.dest,"w") as z:
            z.writestr("ollama.exe",b"test data, never executed")
            z.writestr("lib/data",b"lib test data")
        path = ai.extract_verified(self.dest,self.root/"new",ai.checksum(self.dest))
        self.assertEqual(path.read_bytes(),b"test data, never executed")
        self.assertTrue((path.parent/"lib"/"data").is_file())

    def test_no_parent_writes(self):
        with zipfile.ZipFile(self.dest,"w") as z:
            z.writestr("../escape",b"test")
        with self.assertRaises(RuntimeError):
            ai.extract_verified(self.dest,self.root/"new",ai.checksum(self.dest))


class StateTests(unittest.TestCase):
    def test_disconnected(self):
        with patch.object(agents,"ollama",side_effect=ConnectionRefusedError):
            self.assertFalse(agents.status()["service"])
            self.assertFalse(agents.ready())

    def test_missing_model(self):
        with patch.object(agents,"ollama",return_value={"models":[]}):
            self.assertTrue(agents.status()["service"])
            self.assertFalse(agents.ready())

    def test_no_remote_models(self):
        with patch.object(agents,"ollama",return_value={"models":[{"name":agents.MODEL,"remote_host":"remote"}]}):
            self.assertFalse(agents.ready())

    def test_local_model(self):
        with patch.object(agents,"ollama",return_value={"models":[{"name":agents.MODEL}]}):
            self.assertTrue(agents.ready())

    def test_dont_fetch_existing(self):
        with patch.object(agents,"ready",return_value=True),patch.object(ai,"HTTPConnection") as connection:
            ai.pull_model()
            connection.assert_not_called()

    def test_dont_start_if_already_running(self):
        with patch.object(ai,"version",return_value="test"),patch.object(ai,"portable") as install:
            with contextlib.redirect_stdout(io.StringIO()),ai.inference():
                install.assert_not_called()

    def test_setup_test_exits_after_verification(self):
        with patch.object(ai.sys, "argv", ["local_ai.py", "--setup-test"]), \
             patch.object(ai, "inference") as inference, patch.object(ai, "pull_model") as pull, \
             patch.object(ai, "webserver") as web, patch.object(ai, "verify") as verify, \
             patch.object(ai.webbrowser, "open") as browser, patch.object(ai.time, "sleep", side_effect=AssertionError):
            ai.main()
            inference.return_value.__exit__.assert_called_once()
            web.return_value.__exit__.assert_called_once()
            pull.assert_called_once()
            verify.assert_called_once()
            browser.assert_not_called()

    def test_check_only_never_installs(self):
        with patch.object(ai.sys, "argv", ["local_ai.py", "--test-only"]), \
             patch.object(ai.agents, "ready", return_value=False), patch.object(ai, "inference") as install, \
             patch.object(ai, "pull_model") as pull, self.assertRaises(RuntimeError):
            ai.main()
        install.assert_not_called()
        pull.assert_not_called()

    def test_no_success_for_missing_or_repeated_second_turn(self):
        for second in [{}, {"focus":"验证", "model":ai.MODEL, "trace":["原句核对"]}]:
            with ai.scratch_dir(Path.cwd()) as temp, patch.object(ai, "CACHE", temp), \
                 patch.object(ai, "endpoint", return_value={"models":[{"name":ai.MODEL}]}), \
                 patch.object(ai.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
                run.return_value.returncode = 0
                row = {"model":ai.MODEL, "focus":"验证", "next_turn":second}
                run.return_value.stdout = (json.dumps(row)+"\n") * 3
                with self.assertRaisesRegex(RuntimeError, "第二轮"):
                    ai.verify()
                self.assertFalse((temp/"last-success.json").exists())

    def test_no_success_without_resident_model(self):
        with ai.scratch_dir(Path.cwd()) as temp,patch.object(ai,"CACHE",Path(temp)), \
             patch.object(ai,"endpoint",return_value={"models":[]}),patch.object(ai.subprocess,"run") as run:
            run.return_value.returncode=0
            run.return_value.stdout=(json.dumps({"model":ai.MODEL})+"\n")*3
            with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(RuntimeError):
                ai.verify()
            self.assertFalse((Path(temp)/"last-success.json").exists())


if __name__=="__main__":
    unittest.main()
