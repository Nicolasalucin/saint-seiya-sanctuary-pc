"""Pruebas de .claude/hooks/context_guard.py con transcripts sintéticos (sin datos del juego)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK = os.path.join(os.path.dirname(__file__), "..", ".claude", "hooks", "context_guard.py")


def usage_line(cache_read, sidechain=False):
    return json.dumps({"type": "assistant", "isSidechain": sidechain,
                       "message": {"usage": {"input_tokens": 4, "cache_read_input_tokens": cache_read,
                                             "cache_creation_input_tokens": 100, "output_tokens": 50}}})


class ContextGuardTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.dir.name, ".claude"))
        self.transcript = os.path.join(self.dir.name, "t.jsonl")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, *lines, bom=False):
        with open(self.transcript, "w", encoding="utf-8-sig" if bom else "utf-8") as fh:
            fh.write("\n".join(lines) + "\n")

    def run_hook(self, event="PostToolUse", limit="1000", session="s1", extra=None):
        payload = {"hook_event_name": event, "transcript_path": self.transcript, "session_id": session}
        payload.update(extra or {})
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.dir.name, SS_CONTEXT_LIMIT=limit)
        return subprocess.run([sys.executable, HOOK], input=json.dumps(payload).encode(), capture_output=True, env=env)

    def test_below_limit_silent(self):
        self.write(usage_line(500))
        r = self.run_hook()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))

    def test_over_limit_posttooluse_injects_once(self):
        self.write(usage_line(5000))
        r = self.run_hook()
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertIn("5104 tokens", out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("HANDOFF", out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.run_hook().stdout, b"")  # segunda vez en la misma sesión: nada

    def test_new_session_warns_again(self):
        self.write(usage_line(5000))
        self.run_hook(session="a")
        self.assertNotEqual(self.run_hook(session="b").stdout, b"")

    def test_stop_blocks_once_and_respects_stop_hook_active(self):
        self.write(usage_line(5000))
        self.assertEqual(self.run_hook(extra={"stop_hook_active": True}, event="Stop").returncode, 0)
        r = self.run_hook(event="Stop")
        self.assertEqual(r.returncode, 2)
        self.assertIn("RETOMAR", r.stderr.decode("utf-8"))
        self.assertEqual(self.run_hook(event="Stop").returncode, 0)

    def test_sidechain_ignored_uses_last_main(self):
        self.write(usage_line(500), usage_line(9000, sidechain=True))
        self.assertEqual(self.run_hook().stdout, b"")

    def test_disabled_missing_and_broken_inputs(self):
        self.write(usage_line(5000))
        self.assertEqual(self.run_hook(limit="0").stdout, b"")
        self.write("no es json", "{\"usage\": roto", bom=True)
        r = self.run_hook()
        self.assertEqual((r.returncode, r.stdout), (0, b""))
        os.remove(self.transcript)
        self.assertEqual(self.run_hook().returncode, 0)

    def test_bom_transcript_read(self):
        self.write(usage_line(5000), bom=True)
        self.assertNotEqual(self.run_hook().stdout, b"")


if __name__ == "__main__":
    unittest.main()
