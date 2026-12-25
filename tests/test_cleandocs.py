import io
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.dom.minidom import parseString

from cleandocs import parse, pdf, to_docx, to_pdf
from cleandocs.markdown import BOLD, ITAL, MONO, REG, inline

ROOT = Path(__file__).resolve().parent.parent


def pages(data):
    return len(re.findall(rb"/Type /Page ", data))


def shown(data):
    return b"".join(re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", data)).decode("latin-1")


def parts(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    return {n: z.read(n).decode() for n in z.namelist()}


class Reading(unittest.TestCase):
    def test_styles(self):
        self.assertEqual(inline("a **b** *c* `d`"), [(REG, "a "), (BOLD, "b"), (REG, " "), (ITAL, "c"), (REG, " "), (MONO, "d")])

    def test_names_and_math_are_left_alone(self):
        self.assertEqual(inline("snake_case_name and 2 * 3 * 4"), [(REG, "snake_case_name and 2 * 3 * 4")])

    def test_stars_inside_code_stay(self):
        self.assertEqual(inline("`a ** b`"), [(MONO, "a ** b")])

    def test_a_hashtag_is_not_a_heading(self):
        self.assertEqual(parse("#1 priority")[0][0], "p")

    def test_heading_right_after_text(self):
        self.assertEqual([b[0] for b in parse("text\n## Next")], ["p", "h"])

    def test_code_keeps_its_spacing(self):
        self.assertEqual(parse("```\n  x\n\n  # y\n```"), [("code", ["  x", "", "  # y"])])

    def test_links_keep_the_address(self):
        self.assertEqual(inline("[site](https://example.com/a)"), [(REG, "site (example.com/a)")])

    def test_pipe_inside_a_cell(self):
        self.assertEqual(parse("| a | b |\n|---|---|\n| 1 \\| 2 | 3 |")[0][1][1], ["1 | 2", "3"])


class Pdf(unittest.TestCase):
    def test_same_input_same_bytes(self):
        b = parse("# Hi\n\ntext")
        self.assertEqual(to_pdf(b), to_pdf(b))

    def test_nothing_is_dropped(self):
        words = [f"word{i}" for i in range(3000)]
        data = to_pdf(parse(" ".join(words)))
        self.assertGreater(pages(data), 1)
        got = shown(data)
        self.assertTrue(all(w in got for w in words))

    def test_offsets_are_right(self):
        data = to_pdf(parse("# Hi\n\n| a | b |\n|---|---|\n| 1 | 2 |"))
        table = data[int(re.search(rb"startxref\n(\d+)", data).group(1)):]
        for n, off in enumerate(re.findall(rb"(\d{10}) 00000 n", table), 1):
            self.assertTrue(data[int(off):].startswith(b"%d 0 obj" % n))

    def test_long_address_stays_on_the_page(self):
        url = "https://example.com/" + "a" * 400
        data = to_pdf(parse(url))
        for line in pdf.wrap(pdf.inline(url), pdf.CONTENT_W, pdf.BODY):
            self.assertLessEqual(sum(w for _, _, w in line), pdf.CONTENT_W + 0.01)
        self.assertIn("a" * 400, shown(data))

    def test_table_header_repeats(self):
        rows = "\n".join(f"| row{i} | x |" for i in range(120))
        data = to_pdf(parse("| Name | Val |\n|---|---|\n" + rows))
        self.assertEqual(shown(data).count("Name"), pages(data))

    def test_says_what_it_cannot_draw(self):
        to_pdf(parse("price 你好"))
        self.assertEqual(set(pdf.LOST), {"你", "好"})
        to_pdf(parse("plain"))
        self.assertEqual(pdf.LOST, {})

    def test_spanish(self):
        self.assertIn("ma\\361ana", shown(to_pdf(parse("mañana"))))

    def test_empty_file(self):
        self.assertEqual(pages(to_pdf(parse(""))), 1)


class Docx(unittest.TestCase):
    SAMPLE = "# T\n\n1. a\n2. b\n\ntext <&>\n\n1. c\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n> q\n\n```\nx = 1\n```\n\n你好"

    def test_every_part_is_valid_xml(self):
        for name, text in parts(to_docx(parse(self.SAMPLE), footer="A & B")).items():
            parseString(text.encode())

    def test_real_structure(self):
        d = parts(to_docx(parse(self.SAMPLE)))["word/document.xml"]
        for want in ('w:val="Heading1"', "<w:numPr>", "<w:tblHeader/>", 'w:val="Quote"', 'w:val="Code"', "你好"):
            self.assertIn(want, d)

    def test_a_new_list_starts_again_at_one(self):
        d = parts(to_docx(parse(self.SAMPLE)))["word/document.xml"]
        self.assertEqual(re.findall(r'<w:numId w:val="(\d+)"/>', d), ["2", "2", "3"])

    def test_same_input_same_bytes(self):
        b = parse(self.SAMPLE)
        self.assertEqual(to_docx(b), to_docx(b))


class Command(unittest.TestCase):
    def run_it(self, *a):
        return subprocess.run([sys.executable, "-m", "cleandocs", *map(str, a)], cwd=ROOT, capture_output=True, text=True)

    def test_makes_both_and_never_replaces_quietly(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "n.md"
            src.write_text("# Hi", encoding="utf-8")
            self.assertEqual(self.run_it(src).returncode, 0)
            self.assertTrue((Path(t) / "n.pdf").exists() and (Path(t) / "n.docx").exists())
            self.assertEqual(self.run_it(src).returncode, 2)
            self.assertEqual(self.run_it(src, "--force").returncode, 0)

    def test_missing_file(self):
        self.assertEqual(self.run_it("nope.md").returncode, 2)


if __name__ == "__main__":
    unittest.main()
