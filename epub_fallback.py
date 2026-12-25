"""Inventory EPUB spine entries that a converter can read only via manifest fallbacks."""
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import zipfile

OPF = "{http://www.idpf.org/2007/opf}"
OCF = "{urn:oasis:names:tc:opendocument:xmlns:container}"
PACKAGE_MIME = "application/oebps-package+xml"
XHTML = "application/xhtml+xml"
LIMIT = 2 * 1024 * 1024


def xml_member(book, name):
    member = book.getinfo(name)
    if member.file_size > LIMIT:
        raise ValueError("container or package XML exceeds 2 MiB")
    with book.open(member) as source:
        data = source.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("container or package XML exceeds 2 MiB")
    if "\0".encode() in data:
        raise ValueError("only UTF-8 container and package XML are supported")
    decoded = data.decode("utf-8-sig")
    if "<!DOCTYPE" in decoded or "<!ENTITY" in decoded:
        raise ValueError("DTD declarations are not supported")
    return ET.fromstring(data)


def package_document(path):
    with zipfile.ZipFile(path) as book:
        container = xml_member(book, "META-INF/container.xml")
        packages = [
            node.get("full-path") for node in container.findall(f"{OCF}rootfiles/{OCF}rootfile")
            if node.get("media-type") == PACKAGE_MIME
        ]
        if len(packages) != 1 or not packages[0]:
            raise ValueError("exactly one package rootfile is needed")
        package = xml_member(book, packages[0])
        if package.tag != OPF + "package":
            raise ValueError("invalid EPUB package root")
        return package


def inventory(path, supported):
    package = package_document(path)
    manifest = package.find(OPF + "manifest")
    spine = package.find(OPF + "spine")
    if manifest is None or spine is None:
        raise ValueError("package needs a manifest and spine")
    entries = {}
    for item in manifest.findall(OPF + "item"):
        key, mime, href = (item.get(attr) for attr in ("id", "media-type", "href"))
        if not key or not mime or not href or key in entries:
            raise ValueError("invalid or duplicate manifest item")
        entries[key] = (mime, href, item.get("fallback"))

    findings = []
    for index, ref in enumerate(spine.findall(OPF + "itemref"), 1):
        start = ref.get("idref")
        if start not in entries:
            raise ValueError(f"spine item {index} references a missing id")
        media_type, href, current = entries[start]
        if media_type in supported:
            continue
        chain = [start]
        visited = {start}
        result = None
        while current:
            if current in visited:
                raise ValueError(f"cyclic fallback at spine item {index}: {current}")
            if current not in entries:
                raise ValueError(f"missing fallback at spine item {index}: {current}")
            chain.append(current)
            visited.add(current)
            fallback_type, fallback_href, next_id = entries[current]
            if fallback_type in supported:
                result = {"id": current, "href": fallback_href, "media_type": fallback_type}
                break
            current = next_id
        findings.append({
            "spine_position": index,
            "source": {"id": start, "href": href, "media_type": media_type},
            "chain": chain,
            "declared_supported_fallback": result,
        })
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path)
    parser.add_argument("--supports", action="append", metavar="MIME",
                        help="native media type (repeat; default: application/xhtml+xml)")
    args = parser.parse_args(argv)
    try:
        findings = inventory(args.book, set(args.supports or [XHTML]))
    except (KeyError, OSError, RuntimeError, ET.ParseError, ValueError, zipfile.BadZipFile) as exc:
        print(f"epub-fallback: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(findings, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
