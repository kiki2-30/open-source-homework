import sys
import tempfile
import unittest
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_submission_docx import SOURCE, build  # noqa: E402


class SubmissionDocxTests(unittest.TestCase):
    """The Word submission must stay in sync with its Markdown source."""

    def test_markdown_source_exists_and_links_the_repository(self) -> None:
        markdown = SOURCE.read_text(encoding="utf-8")
        self.assertIn("https://github.com/kiki2-30/open-source-homework", markdown)
        self.assertIn("LangChain", markdown)

    def test_generated_docx_keeps_headings_tables_and_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "submission.docx"
            path = build(target)
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 10_000)

            document = Document(str(path))
            headings = [
                paragraph.text
                for paragraph in document.paragraphs
                if paragraph.style.name.startswith(("Title", "Heading"))
            ]
            body = "\n".join(paragraph.text for paragraph in document.paragraphs)

        self.assertIn("一、作业信息", headings)
        self.assertIn("二、作业要求对照表", headings)
        self.assertIn("十一、已知边界", headings)
        self.assertGreaterEqual(len(document.tables), 4)
        self.assertIn("https://github.com/kiki2-30/open-source-homework", body)
        self.assertTrue(
            any(
                run.font.name == "Consolas"
                for paragraph in document.paragraphs
                for run in paragraph.runs
            )
        )


if __name__ == "__main__":
    unittest.main()
