import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.sax.saxutils import escape
from zipfile import ZipFile

from epub_author_keys import collisions
from test_epub_fallback import CONTAINER


class AuthorKeyTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def book(self, number, *names):
        path = self.root / f"{number}.epub"
        creators = "".join(f"<dc:creator>{escape(name)}</dc:creator>" for name in names)
        with ZipFile(path, "w") as archive:
            archive.writestr("META-INF/container.xml", CONTAINER)
            archive.writestr("OPS/book.opf", '''
                <package xmlns="http://www.idpf.org/2007/opf">
                <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
                ''' + creators + "</metadata></package>")
        return path

    def cli(self, *options):
        return subprocess.run([sys.executable, str(Path(__file__).with_name("epub_author_keys.py")),
                               *map(str, options)], capture_output=True, text=True)

    def test_cyrillic_collision(self):
        a = self.book(1, "Виктор Франкл")
        b = self.book(2, "Виктор Пелевин")
        finding, = collisions([a, b], 12)
        self.assertEqual(finding["short_key"], "виктор")
        self.assertEqual(len(finding["names"]), 2)
        self.assertEqual(collisions([a, b], 48), [])

    def test_partial_codepoint(self):
        a = self.book(1, "李明春")
        b = self.book(2, "李明秋")
        finding, = collisions([a, b], 7)
        self.assertEqual(finding["short_key"], "李明")

    def test_same_full_name_ignores_spelling_order_and_initial(self):
        a = self.book(1, "José R. Mota")
        b = self.book(2, "Mota, Jose", "Jose Mota")
        self.assertEqual(collisions([a, b], 4), [])

    def test_multiple_creators_and_no_creator(self):
        a = self.book(1, "Anne Morgan", "Anne Morris")
        b = self.book(2)
        finding, = collisions([a, b], 8)
        self.assertEqual(finding["short_key"], "anne mor")
        self.assertEqual(len(finding["names"]), 2)

    def test_cli_exit_codes(self):
        a = self.book(1, "Виктор Франкл")
        b = self.book(2, "Виктор Пелевин")
        mismatch = self.cli(a, b)
        self.assertEqual(mismatch.returncode, 1, mismatch.stderr)
        self.assertEqual(len(json.loads(mismatch.stdout)), 1)
        clean = self.cli(a, b, "--bytes", 64)
        self.assertEqual((clean.returncode, json.loads(clean.stdout)), (0, []))
        for options in ((a, "--bytes", 0), (self.root / "missing.epub",)):
            with self.subTest(options=options):
                self.assertEqual(self.cli(*options).returncode, 2)
