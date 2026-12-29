import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import docx_extract
import crop_figures
import extract_paper
import insert_figures
import md_to_pdf
import pymupdf
import verify_figure_positions


class TranslationFlowTests(unittest.TestCase):
    def test_caption_separators_match_in_source_crop_and_word(self):
        for title in ("Fig. 1∣Intensity", "Fig. 1｜Intensity", "Fig. 1 | Intensity",
                      "Figure 1 Intensity"):
            with self.subTest(title=title):
                for pattern in (extract_paper.CAPTION_START_RE, crop_figures.CAPTION,
                                docx_extract.CAPTION_START_RE):
                    self.assertEqual(pattern.match(title)[1], "1")
        for pattern in (extract_paper.CAPTION_START_RE, crop_figures.CAPTION,
                        docx_extract.CAPTION_START_RE):
            self.assertIsNone(pattern.match("Fig. 1 shows a peak."))

    def test_supplementary_figure_does_not_move_with_main_figure(self):
        for label in ("补充图 1", "扩展数据图 1", "图 S1", "Supplementary Fig. 1"):
            extra = f"![{label}](supp/fig01.png)"
            main = "![图 1](fig01.png)"
            text = f"见图 1。\n\n正文。\n\n{main}\n\n## 附录\n\n{extra}\n"
            result, _ = insert_figures.relocate(text)
            self.assertEqual(result, f"见图 1。\n\n{main}\n\n正文。\n\n## 附录\n\n{extra}\n")

    def test_pdf_positions_include_panels_and_intervening_supplement(self):
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp) / "figs.md"
            md.write_text("![图 1a](a.png)\n\n![图 1b](b.png)\n\n"
                          "![补充图 2](s.png)\n\n![图 2](c.png)", encoding="utf-8")
            with pymupdf.open() as doc:
                for i in range(4):
                    page = doc.new_page()
                    pix = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 20, 20), False)
                    pix.clear_with(i * 50)
                    page.insert_image((40, 40, 60, 60), pixmap=pix)
                doc.save(md.with_suffix(".pdf"))
            rows, _, total = verify_figure_positions.translation_anchors(md)
            verify_figure_positions.translation_pages(md.with_suffix(".pdf"), rows, total)
            self.assertEqual([(r["figure"], r["page"]) for r in rows], [(1, 1), (2, 4)])

    def test_installed_headless_shell_is_used_without_downloading_a_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rev in (999, 1000):
                exe = Path(tmp) / f"chromium_headless_shell-{rev}/chrome-headless-shell-win64/chrome-headless-shell.exe"
                exe.parent.mkdir(parents=True)
                exe.touch()
            with patch.dict(os.environ, {"PLAYWRIGHT_BROWSERS_PATH": tmp}), \
                    patch.object(md_to_pdf.sys, "platform", "win32"), \
                    patch.object(md_to_pdf.shutil, "which", return_value=None):
                self.assertEqual(Path(md_to_pdf.find_browser()), exe)

    def test_appendix_resumes_translation_after_back_matter(self):
        records = docx_extract.classify([
            ("text", "References to earlier work are discussed here."),
            ("heading", (1, "Data availability")), ("text", "All data are archived."),
            ("heading", (1, "Appendix A: Derivation")), ("text", "We derive the bound."),
            ("heading", (1, "References")), ("text", "Doe, J. (2024)."),
        ])
        self.assertEqual([r["translate"] for r in records],
                         [True, False, False, True, True, False, False])

    def test_figures_sharing_a_paragraph_follow_the_complete_display_equation(self):
        text = ("见图 1 和图 2，结果如下：\n\n$$\na=b\n\n+c\n$$\n\n后文。\n\n"
                "![图 1](fig01.png)\n\n![图 2](fig02.png)\n")
        result, report = insert_figures.relocate(text)
        self.assertTrue(all(r["placed"] for r in report))
        self.assertEqual(result, "见图 1 和图 2，结果如下：\n\n$$\na=b\n\n+c\n$$\n\n"
                         "![图 1](fig01.png)\n\n![图 2](fig02.png)\n\n后文。\n")

    def test_two_column_captions_follow_page_flow_not_height_or_figure_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "columns.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page(width=600, height=800)
                page.insert_text((55, 310), "Figure 6. Left column.")
                page.insert_text((320, 280), "Figure 7. Right column.")
                page = doc.new_page(width=600, height=800)
                page.insert_text((55, 200), "Figure 9. First caption.")
                page.insert_text((55, 360), "Figure 8. Second caption.")
                doc.save(path)
            rows, _ = verify_figure_positions.source_anchors(path)
            self.assertEqual([r["figure"] for r in rows], [6, 7, 9, 8])

    def test_browser_failure_cannot_publish_an_existing_pdf_as_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp) / "paper.md"
            out = md.with_suffix(".pdf")
            md.write_text("# Title\n\n## Section\n", encoding="utf-8")
            out.write_bytes(b"old output")

            def run(cmd, **kwargs):
                if cmd[0] == "pandoc":
                    Path(cmd[cmd.index("-o") + 1]).write_text("<h1>Title</h1>", encoding="utf-8")
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                return subprocess.CompletedProcess(cmd, 1, "", "print failed")

            with patch.object(sys, "argv", ["md_to_pdf", str(md)]), \
                    patch.object(md_to_pdf, "find_browser", return_value="browser"), \
                    patch.object(md_to_pdf.shutil, "which", return_value="pandoc"), \
                    patch.object(md_to_pdf.subprocess, "run", side_effect=run), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertNotEqual(md_to_pdf.main(), 0)
            self.assertEqual(out.read_bytes(), b"old output")
