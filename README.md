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
