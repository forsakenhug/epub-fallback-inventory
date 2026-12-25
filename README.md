# EPUB Fallback Inventory

Before converting an EPUB, flag spine entries whose media type your converter doesn't handle natively. See the declared fallback chain and the first compatible candidate, instead of discovering missing content after conversion.

Requires Python 3.10+; no dependencies or installation.

```sh
python epub_fallback.py book.epub
python epub_fallback.py book.epub --supports application/xhtml+xml --supports text/html
python -m unittest -v
```

The default profile models an XHTML-only converter. Supply one or more `--supports` options to replace it. The JSON report lists affected positions (1-based), primary items, and declared compatible fallbacks, or `null` where none was declared. Exit 0 means no affected positions, 1 means at least one, and 2 means the inspector could not finish.

This is a preflight check, not an EPUB validator or repair utility. It reads only the container and package metadata from one EPUB package; it doesn't extract, convert, edit, or confirm that a declared resource actually renders. Use EPUBCheck for format validation.

## Reproduced on Windows

On Pandoc 3.15, a synthetic book with a BMP spine item and an XHTML fallback converted with exit 0 but omitted the fallback chapter's marker. A control that referenced the XHTML directly included the marker. This CLI flagged the original spine item and reported `chapter.xhtml` as its declared fallback. No input files were modified.

- [Reported Pandoc behavior](https://github.com/jgm/pandoc/issues/12269)
- [EPUB 3.3 manifest fallbacks](https://www.w3.org/TR/epub-33/#sec-manifest-fallbacks)

## Audit shortened author keys

Run `python epub_author_keys.py book1.epub book2.epub --bytes 12` to find
distinct normalized creator names that collapse to the same UTF-8 prefix.
The report gives the unshortened names and source book paths; it reads package
metadata only, does not extract archives, and never changes any book.
Exit codes: 0 for no collisions, 1 for findings, 2 for invalid input.

The candidate key folds case, strips combining marks, keeps letters and numbers,
drops single-character tokens, and sorts the remaining words. This deliberately
isn't a firmware emulator: readers can use different cleanup and Unicode tables.
Equal normalized names are not reported as distinct, so the result is a
diagnostic for truncation, not an author-identity check. It reports all
`dc:creator` entries without interpreting role or file-as refinements.
Keep the report local if it contains private book names or paths.

In [CrossInk #1055](https://github.com/uxjulia/CrossInk/issues/1055), the
12-byte key groups distinct Cyrillic names. A Linux host harness linked the
unmodified `LibraryText.cpp` and `Utf8.cpp` at CrossInk `4eefdc6`:
five names produced only two keys (`Виктор` and `Алекса`).
The EPUB audit independently detects the first pair with package-only fixtures.
This is not a firmware build or a device test.
