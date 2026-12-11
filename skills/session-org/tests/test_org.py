import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import org  # noqa: E402


class OrgTest(unittest.TestCase):
    def test_adds_once_then_replaces(self):
        t1, a1 = org.apply("# Project\n", "local_abc123", "Done")
        self.assertEqual(a1, "added")
        self.assertIn("`local_abc123`", t1)
        t2, a2 = org.apply(t1, "local_xyz789", "완료됨")
        self.assertEqual(a2, "replaced")
        self.assertEqual(t2.count(org.BEGIN), 1)
        self.assertNotIn("local_abc123", t2)
        self.assertIn("`완료됨`", t2)
        self.assertTrue(t2.startswith("# Project\n"))

    def test_keeps_crlf(self):
        t, _ = org.apply("# P\r\n", "local_abc123", "Done")
        self.assertNotIn("\n", t.replace("\r\n", ""))

    def test_empty_file(self):
        t, a = org.apply("", "local_abc123", "Done")
        self.assertEqual(a, "added")
        self.assertTrue(t.startswith(org.BEGIN))

    def test_cli_rejects_bad_id_and_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "CLAUDE.md"
            self.assertEqual(org.main(["rules", str(p), "--leader", "bad id!"]), 1)
            self.assertFalse(p.exists())
            self.assertEqual(org.main(["rules", str(p), "--leader", "local_abc123"]), 0)
            self.assertEqual(org.main(["rules", str(p), "--leader", "local_abc123"]), 0)
            self.assertEqual(p.read_text(encoding="utf-8").count(org.BEGIN), 1)


if __name__ == "__main__":
    unittest.main()
