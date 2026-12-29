"""Read-only, local check of one specific PDF bundle layout."""
import argparse
import hashlib
import re
import sys
from pathlib import Path

from .json_input import load_file

MAX_PDF_BYTES = 100 * 1024 * 1024
MODES = ("index", "main-content")


def check(pdf, spec, numbering_start="index"):
    """Return the exact PDF hash and findings without modifying either input."""
    if numbering_start not in MODES:
        raise ValueError("Choose index or main-content numbering.")
    if not isinstance(spec, dict):
        raise ValueError("Manifest must be an object.")
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("PyMuPDF is unavailable; see requirements-pdf-test.txt.") from exc
    front = spec["index_pages"]
    expected = spec["links"]
    bookmarks = spec.get("bookmarks", {})
    if type(front) is not int or not isinstance(expected, list) or not isinstance(bookmarks, dict):
        raise ValueError("Invalid index_pages, links, or bookmarks.")
    offset = 0 if numbering_start == "index" else front
    issues = []
    with Path(pdf).open("rb") as source:
        raw = source.read(MAX_PDF_BYTES + 1)
    if not raw or len(raw) > MAX_PDF_BYTES:
        raise ValueError("Empty PDF or larger than 100 MiB.")
    identity = hashlib.sha256(raw).hexdigest()
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or not doc.is_pdf or not 1 <= front < len(doc) <= 1000:
            raise ValueError("Expected an unlocked PDF with index pages and 1–1000 total pages.")
        if not expected:
            raise ValueError("List the expected index references before running the check.")
        def target_sheet(number):
            return offset + number - 1

        def valid_reference(number):
            return type(number) is int and number >= 1 and front <= target_sheet(number) < len(doc)

        links_by_page = {}
        rotate = set()
        for i, page in enumerate(doc):
            if page.rotation or page.rect.height <= page.rect.width:
                issues.append(f"PDF sheet {i+1}: rotated or non-portrait; check visually.")
                rotate.add(i)
                continue
            rect = page.rect
            if rect.width <= 0 or rect.height <= 0 or max(rect.width, rect.height) > 3000:
                issues.append(f"PDF sheet {i+1}: unsupported page dimensions.")
                continue
            # Only inspect the footer on main sheets. Split range punctuation in
            # the index so independent hotspots can cover each printed endpoint.
            clip = rect if i < front else fitz.Rect(0, rect.height*.92, rect.width, rect.height)
            words = page.get_text("words", clip=clip, delimiters="-–—")
            footer = [w[4] for w in words
                      if w[1] >= rect.height*.92
                      and abs((w[0]+w[2])/2 - rect.width/2) <= rect.width*.10
                      and re.fullmatch(r"[0-9]+", w[4])]
            want = [] if i < offset else [str(i-offset+1)]
            if footer != want:
                issues.append(f"PDF sheet {i+1}: centred footer expected {sorted(want)}, found {sorted(footer)}.")
            if i < front:
                links_by_page[i] = []
                for lnk in page.get_links():
                    hot = lnk["from"]
                    if lnk["kind"] != fitz.LINK_GOTO:
                        issues.append(f"Index sheet {i+1}: link not resolved to a local page.")
                        continue
                    hits = [
                        w for w in words
                        if hot.contains(fitz.Point((w[0]+w[2])/2, (w[1]+w[3])/2))
                    ]
                    numbers = [w[4] for w in hits if re.fullmatch(r"[0-9]+", w[4])]
                    if len(numbers) != 1:
                        issues.append(f"Index sheet {i+1}: link does not cover exactly one standalone page number.")
                        continue
                    links_by_page[i].append(int(numbers[0]))
                    wanted = target_sheet(int(numbers[0]))
                    if not valid_reference(int(numbers[0])) or lnk.get("page") != wanted:
                        issues.append(f"Index sheet {i+1}: link marked {numbers[0]} points to PDF sheet {lnk.get('page', -1)+1}; expected sheet {wanted+1}.")
        required_sheets = set()
        for row in expected:
            if not isinstance(row, dict):
                raise ValueError("Each links entry must be an object.")
            sheet, numbers = row["index_sheet"], row["printed_pages"]
            if type(sheet) is not int or not 1 <= sheet <= front or not isinstance(numbers, list) or not numbers or sheet in required_sheets:
                raise ValueError("Each index sheet needs its own nonempty manifest entry.")
            if not all(valid_reference(n) for n in numbers):
                raise ValueError("Manifest page references must be numbered substantive pages.")
            required_sheets.add(sheet)
            if sheet-1 not in rotate and sorted(numbers) != sorted(links_by_page.get(sheet-1, [])):
                issues.append(f"Index sheet {sheet}: observed linked references do not match the manifest.")
        if required_sheets != set(range(1, front+1)):
            raise ValueError("Manifest must cover every index sheet for this layout.")
        toc = doc.get_toc()
        if bookmarks:
            for title, number in bookmarks.items():
                pages = [p for _, t, p in toc if t == title]
                if not isinstance(title, str) or not title.strip() or not valid_reference(number):
                    raise ValueError("Bookmark targets must be numbered substantive pages.")
                target = target_sheet(number) + 1
                if pages != [target]:
                    issues.append(f"Bookmark {title!r}: expected one target at PDF sheet {target}; found {pages}.")
        return identity, issues


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf", type=Path)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--numbering-start", choices=MODES, default="index",
                     help="index: first PDF sheet is 1 (default); main-content: leave index unnumbered")
    args = cli.parse_args()
    try:
        identity, problems = check(args.pdf, load_file(args.manifest), args.numbering_start)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"Not checked: {exc}", file=sys.stderr)
        return 2
    print(f"PDF SHA-256: {identity}; numbering: {args.numbering_start}")
    print("\n".join(problems) if problems else "No issues in the covered checks.")
    print("Review visible page numbers, index wording, and substantive contents separately.")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
