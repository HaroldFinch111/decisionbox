"""验证离线提取不会覆盖已有修改，源码索引依据实际文件生成。"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import inspect_reference as audit


class ReferenceAuditTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.kit = self.root / "kit"
        self.source.mkdir()

    def test_exact_bytes_are_preserved(self):
        content = b"first\r\nsecond\r\n"
        (self.source / "demo.txt").write_bytes(content)
        with patch.multiple(audit, SOURCE=self.source, KIT=self.kit, COPY_FILES=["demo.txt"]):
            audit.extract()
            audit.extract()
        self.assertEqual((self.kit / "demo.txt").read_bytes(), content)

    def test_existing_changes_stop_entire_extraction(self):
        for name in ("first.txt", "second.txt"):
            (self.source / name).write_text("上游内容", encoding="utf-8")
        self.kit.mkdir()
        (self.kit / "second.txt").write_text("用户修改", encoding="utf-8")
        with patch.multiple(audit, SOURCE=self.source, KIT=self.kit, COPY_FILES=["first.txt", "second.txt"]):
            with self.assertRaisesRegex(ValueError, "目标已有修改"):
                audit.extract()
        self.assertFalse((self.kit / "first.txt").exists())
        self.assertEqual((self.kit / "second.txt").read_text(encoding="utf-8"), "用户修改")

    def test_marker_uses_actual_line(self):
        (self.source / "demo.py").write_text("# 示例\n\ndef selected():\n    pass\n", encoding="utf-8")
        with patch.object(audit, "SOURCE", self.source):
            result = audit.evidence("demo.py", "def selected", "test-commit")
        self.assertEqual(result["line"], 3)
        self.assertTrue(result["permalink"].endswith("/test-commit/demo.py#L3"))

    def test_missing_marker_is_an_error(self):
        (self.source / "demo.py").write_text("pass\n", encoding="utf-8")
        with patch.object(audit, "SOURCE", self.source):
            with self.assertRaisesRegex(ValueError, "源码标记不存在"):
                audit.evidence("demo.py", "absent", "test-commit")

    def test_static_imports_cover_type_imports(self):
        (self.source / "demo.ts").write_text(
            "import type { Item } from './types'\nimport { ref } from 'vue'\n", encoding="utf-8"
        )
        with patch.object(audit, "SOURCE", self.source):
            self.assertEqual(audit.imports("demo.ts"), ["./types", "vue"])


if __name__ == "__main__":
    unittest.main()
