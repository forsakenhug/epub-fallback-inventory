"""Find EPUB creator names that collide after a normalized UTF-8 key is shortened."""
import argparse
import json
from pathlib import Path
import sys
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from epub_fallback import OPF, package_document

CREATOR = "{http://purl.org/dc/elements/1.1/}creator"


def normalized_name(name):
    decomposed = unicodedata.normalize("NFD", name.casefold())
    chars = []
    for char in decomposed:
        category = unicodedata.category(char)[0]
        if category != "M":
            chars.append(char if category in "LN" else " ")
    return " ".join(sorted(token for token in "".join(chars).split() if len(token) > 1))


def collisions(paths, limit):
    groups = {}
    for path in paths:
        package = package_document(path)
        for element in package.findall(f"{OPF}metadata/{CREATOR}"):
            name = "".join(element.itertext()).strip()
            full = normalized_name(name)
            if not full:
                continue
            shortened = full.encode("utf-8")[:limit].decode("utf-8", "ignore").rstrip()
            if shortened:
                group = groups.setdefault(shortened, {})
                group.setdefault(full, set()).add((name, str(path)))
    return [
        {"short_key": key, "names": [
            {"normalized": full, "creators": [
                {"name": name, "book": book} for name, book in sorted(records)
            ]} for full, records in sorted(group.items())
        ]} for key, group in sorted(groups.items()) if len(group) > 1
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path, nargs="+")
    parser.add_argument("--bytes", type=int, default=12, help="key size in UTF-8 bytes (default: 12)")
    args = parser.parse_args(argv)
    if args.bytes < 1:
        parser.error("--bytes must be positive")
    try:
        findings = collisions(args.book, args.bytes)
    except (KeyError, OSError, RuntimeError, ET.ParseError, ValueError, BadZipFile) as exc:
        print(f"epub-author-keys: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(findings, ensure_ascii=True, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
