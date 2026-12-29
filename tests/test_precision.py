import tempfile
import unittest
from pathlib import Path

from precision import align, export, terms
from revise import revise


class Workflow(unittest.TestCase):
    def test_domain(self):
        self.assertIn("Kafka", terms("消息队列"))
        self.assertNotIn("Kafka", terms("文学"))
        self.assertIn("G1", terms("JVM", "G1"))

    def test_evidence_and_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "OCR.tsv").write_text("000002\t1.0\t一次事务\n")
            rows = align(d, [(1, 3, "一次事物"), (12, 14, "某种事物")], ["Kafka"])
            self.assertEqual(rows[0][2], "一次事务")
            self.assertEqual(rows[1][2], "某种事物")
            export(d, rows)
            revise(d, {"1": "完成事务。"})
            self.assertIn("完成事务。", (d / "校对后完整文字稿.md").read_text())
            self.assertIn(
                "00:00:01,000 --> 00:00:03,000", (d / "校对后字幕.srt").read_text()
            )
            with self.assertRaises(ValueError):
                revise(d, {"3": "无效"})

    def test_no_mq_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(align(Path(tmp), [(0, 1, "卡夫卡")], [])[0][2], "卡夫卡")
