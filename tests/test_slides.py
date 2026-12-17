"""Checks for the Beamer defense deck docs/slides/TLS_Defense.pdf.

Needs PyMuPDF (``pip install pymupdf``); skipped without it. Does not
compile LaTeX: it checks the committed PDF against its sources of truth
(CSV medians, certificate results, capture facts) and the docs' links.

Run::

    py -m unittest -v tests.test_slides
"""

import csv
import re
import statistics
import unicodedata
import unittest
from pathlib import Path
from urllib.parse import unquote

try:
    import fitz
except ImportError:  # pragma: no cover
    fitz = None

REPO_ROOT = Path(__file__).resolve().parents[1]
PDF = REPO_ROOT / "docs" / "slides" / "TLS_Defense.pdf"
TEX = REPO_ROOT / "docs" / "slides" / "beamer" / "TLS_Defense.tex"
TITLES = [
    "TLS bảo vệ dữ liệu trên TCP",
    "ECDHE tạo bí mật; chữ ký xác thực server",
    "TLS 1.3 giảm một vòng chờ mạng",
    "Certificate, Private CA và PKI",
    "Handshake TLS 1.3",
]
PRESENTERS = ["Đức", "Đức", "Đức", "Vĩnh", "Vĩnh"]
APPENDIX_TITLES = [
    "Phụ lục Wireshark — TLS 1.3: flight và phiên bản",
    "Phụ lục Wireshark — TLS 1.3: trước và sau key log",
    "Phụ lục Wireshark — TLS 1.2: bốn flight",
    "Phụ lục Wireshark — TLS 1.2: trước và sau key log",
]
DOCS = ["README.md", "docs/Defense_Guide.md", "results/acceptance_tests.md"]


def norm(value):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", value))


def median_ms(version):
    with (REPO_ROOT / "results" / f"handshake_tls{version}.csv").open(encoding="utf-8", newline="") as f:
        return statistics.median(float(row["handshake_ms"]) for row in csv.DictReader(f))


@unittest.skipIf(fitz is None, "PyMuPDF not installed")
class SlideDeckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = fitz.open(PDF)
        cls.pages = [norm(page.get_text()) for page in cls.doc]
        cls.content = cls.pages[1:]  # page 1 is the cover

    def test_source_is_committed_next_to_pdf(self):
        self.assertTrue(TEX.is_file(), TEX)
        source = norm(TEX.read_text(encoding="utf-8"))
        for title in TITLES:
            self.assertIn(title, source)

    def test_cover_plus_five_slides_in_order(self):
        # Cover + 5 theory slides, then the Wireshark appendix frames.
        self.assertEqual(len(self.doc), 1 + len(TITLES) + len(APPENDIX_TITLES))
        cover = self.pages[0]
        for name in ("Lê Anh Đức", "Lê Đình Vĩnh", "Transport Layer Security"):
            self.assertIn(name, cover)
        for page, title in zip(self.content, TITLES):
            self.assertIn(title, page)
        for page, title in zip(self.pages[1 + len(TITLES):], APPENDIX_TITLES):
            self.assertIn(title, page)

    def test_each_slide_names_its_presenter(self):
        for number, (page, presenter) in enumerate(zip(self.content, PRESENTERS), 1):
            other = "Vĩnh" if presenter == "Đức" else "Đức"
            self.assertIn(presenter, page, f"slide {number}")
            self.assertNotIn(other, page, f"slide {number}")

    def test_benchmark_medians_match_csv(self):
        slide = self.content[2]
        for version in ("12", "13"):
            self.assertIn(f"{median_ms(version):.3f} ms", slide)
        for fact in ("2 RTT", "1 RTT", "30"):
            self.assertIn(fact, slide)

    def test_certificate_slide_matches_m5_results(self):
        slide = self.content[3]
        for fact in ("ca.crt", "server.crt", "expired.crt", "mismatched.crt",
                     "DNS:localhost", "wrong.local", "10", "62", "exit 4"):
            self.assertIn(fact, slide)

    def test_handshake_slide_matches_capture(self):
        slide = self.content[4]
        for fact in ("ClientHello", "ServerHello", "key_share", "EncryptedExtensions",
                     "CertificateVerify", "Finished", "0x0304", "0x0303", "Hello TLS"):
            self.assertIn(fact, slide)

    def test_uses_hust_brand_fonts(self):
        # HUST brand manual: Avant Garde (TeX Gyre Adventor) titles, Lato body.
        names = {font[3] for page in self.doc for font in page.get_fonts()}
        self.assertTrue(any("Adventor" in n for n in names), names)
        self.assertTrue(any("Lato" in n for n in names), names)
        self.assertFalse(any("Arial" in n for n in names), names)

    def test_fonts_are_embedded(self):
        for number, page in enumerate(self.doc, 1):
            for font in page.get_fonts():
                self.assertNotEqual(font[1], "n/a", f"page {number}: {font[3]} not embedded")

    def test_text_lines_do_not_overlap(self):
        for number, page in enumerate(self.doc, 1):
            lines = [(fitz.Rect(line["bbox"]), "".join(s["text"] for s in line["spans"]).strip())
                     for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]
            lines = [(rect, text) for rect, text in lines if text]
            for i, (a, ta) in enumerate(lines):
                for b, tb in lines[i + 1:]:
                    overlap = a & b
                    # 2pt tolerance: glyph boxes of adjacent lines may touch
                    self.assertFalse(overlap.width > 2 and overlap.height > 2,
                                     f"page {number}: {ta!r} overlaps {tb!r}")

    def test_filled_shapes_do_not_clip_text(self):
        # A filled box either holds a text line entirely or stays clear of it;
        # a partial overlap means a label background is cutting glyphs off.
        for number, page in enumerate(self.doc, 1):
            fills = [d["rect"] for d in page.get_drawings() if d.get("fill") is not None]
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(s["text"] for s in line["spans"]).strip()
                    box = fitz.Rect(line["bbox"])
                    if not text:
                        continue
                    for fill in fills:
                        cut = fill & box
                        if cut.width > 2 and cut.height > 0.5 and not box in fill + (-1, -1, 1, 1):
                            self.fail(f"page {number}: filled box {tuple(round(v, 1) for v in fill)} clips {text!r}")

    def test_text_stays_on_the_page(self):
        for number, page in enumerate(self.doc, 1):
            bounds = page.rect + (-1, -1, 1, 1)
            for block in page.get_text("blocks"):
                self.assertTrue(fitz.Rect(block[:4]) in bounds, f"page {number}: {block[4]!r}")


class SlideLinkTests(unittest.TestCase):
    def test_old_pptx_pipeline_removed(self):
        for old in ("docs/slides/TLS_Duc.pptx", "docs/slides/TLS_Duc.pdf",
                    "docs/slides/preview", "scripts/build_defense_slides.py"):
            self.assertFalse((REPO_ROOT / old).exists(), old)

    def test_doc_links_resolve(self):
        for name in DOCS:
            doc = REPO_ROOT / name
            text = doc.read_text(encoding="utf-8")
            if name != "results/acceptance_tests.md":  # historical record may name the old deck
                self.assertNotIn("TLS_Duc", text, name)
            for target in re.findall(r"\]\(([^)]+)\)", text):
                if "://" in target or target.startswith("#"):
                    continue
                path = unquote(target.split("#", 1)[0])
                self.assertTrue((doc.parent / path).exists(), f"{name}: {target}")


if __name__ == "__main__":
    unittest.main()
