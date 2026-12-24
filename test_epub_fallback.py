import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from epub_fallback import XHTML, inventory

CONTAINER = '''<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>'''
CHAPTER = '''<html xmlns="http://www.w3.org/1999/xhtml" lang="en">
<head><title>Example</title></head><body><p>FALLBACK CHAPTER MARKER</p></body></html>'''


def write_book(path, entries, spine, *, prefix=""):
    nodes = []
    for key, mime, href, fallback in entries:
        item = f"<item id={quoteattr(key)} media-type={quoteattr(mime)} href={quoteattr(href)}"
        if fallback is not None:
            item += f" fallback={quoteattr(fallback)}"
        nodes.append(item + "/>")
    refs = "".join(f"<itemref idref={quoteattr(key)}/>" for key in spine)
    opf = prefix + '''<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
      <dc:identifier id="id">urn:example:book</dc:identifier><dc:title>Example</dc:title>
      <dc:language>en</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
    </metadata><manifest>''' + "".join(nodes) + "</manifest><spine>" + refs + "</spine></package>"
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=ZIP_STORED)
        archive.writestr("META-INF/container.xml", CONTAINER)
        archive.writestr("OPS/book.opf", opf)
        archive.writestr("OPS/chapter.xhtml", CHAPTER)
        # A minimal 1x1, 24-bit BMP, built from file/DIB headers and one padded row.
        archive.writestr("OPS/photo.bmp", bytes.fromhex(
            "424d3a000000000000003600000028000000010000000100000001001800"
            "0000000004000000000000000000000000000000000000000000ff00"
        ))


HTML = ("chapter", XHTML, "chapter.xhtml", None)
IMAGE = ("photo", "image/bmp", "photo.bmp", "chapter")


class FallbackTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.book = Path(self.directory.name) / "fixture.epub"

    def cli(self, *options):
        return subprocess.run([sys.executable, str(Path(__file__).with_name("epub_fallback.py")),
                               str(self.book), *options], capture_output=True, text=True)

    def test_native(self):
        write_book(self.book, [HTML], ["chapter"])
        result = self.cli()
        self.assertEqual((result.returncode, json.loads(result.stdout)), (0, []))

    def test_fallback_entry(self):
        write_book(self.book, [IMAGE, HTML], ["chapter", "photo"])
        result = self.cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        found, = json.loads(result.stdout)
        self.assertEqual(found["spine_position"], 2)
        self.assertEqual(found["chain"], ["photo", "chapter"])
        self.assertEqual(found["declared_supported_fallback"]["href"], "chapter.xhtml")

    def test_native_override(self):
        write_book(self.book, [IMAGE, HTML], ["photo"])
        result = self.cli("--supports", "image/bmp")
        self.assertEqual((result.returncode, json.loads(result.stdout)), (0, []))

    def test_multi_hop(self):
        write_book(self.book, [("first", "image/bmp", "a.bmp", "photo"), IMAGE, HTML], ["first"])
        found, = inventory(self.book, {XHTML})
        self.assertEqual(found["chain"], ["first", "photo", "chapter"])

    def test_no_fallback(self):
        write_book(self.book, [IMAGE[:3] + (None,)], ["photo"])
        found, = inventory(self.book, {XHTML})
        self.assertIsNone(found["declared_supported_fallback"])

    def test_missing(self):
        write_book(self.book, [IMAGE], ["photo"])
        result = self.cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing fallback", result.stderr)

    def test_cycle(self):
        write_book(self.book, [IMAGE[:3] + ("photo",)], ["photo"])
        with self.assertRaisesRegex(ValueError, "cyclic fallback"):
            inventory(self.book, {XHTML})

    def test_duplicate_id(self):
        write_book(self.book, [HTML, HTML], ["chapter"])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            inventory(self.book, {XHTML})

    def test_dtd(self):
        write_book(self.book, [HTML], ["chapter"], prefix="<!DOCTYPE package>")
        result = self.cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("DTD", result.stderr)


if __name__ == "__main__":
    unittest.main()
