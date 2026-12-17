# Court bundle navigation and pagination

Record the court, its current bundle guide, and any case-specific direction before choosing pagination. The [Judiciary’s general guidance for electronic court bundles, paragraphs 2–5](https://www.judiciary.uk/general-guidance-on-electronic-court-bundles/) starts at page 1 on the first PDF sheet, including the index if it is first. This guidance is subject to court-specific guidance and individual directions, and does not cover tribunal bundles. Do not infer permission for a different layout from this tool.

| Mode | When to choose | Two index sheets followed by the first substantive sheet |
| --- | --- | --- |
| `index` (default) | First-sheet numbering, unless applicable directions require otherwise. | 1, 2, 3 |
| `main-content` | Use only where consistent with the applicable guidance or directions; record the basis. | Unnumbered, unnumbered, 1 |

When preparing a bundle, confirm the selected mode first. Build the index references, links and bookmarks from that same numbering map. Keep substantive pages intact and do not add annotations, caveats or a cover note to the bundle unless instructed. Keep the quality-control report separate. The checker below **does not prepare or renumber** a PDF.

## Run the offline check

Use a firm-approved local environment and the optional PyMuPDF dependency in `requirements-pdf-test.txt`. Parse untrusted PDFs in an isolated, resource-limited environment. Do not upload a case PDF to a public or unapproved service.

```bash
python -m src.bundle_navigation bundle.pdf index-manifest.json --numbering-start index
python -m src.bundle_navigation bundle.pdf index-manifest.json --numbering-start main-content
```

Use only the command for the chosen layout. Copy [the fictional manifest](../examples/bundle-navigation-index.json). Build your manifest from the reviewer-approved index, not by copying the candidate PDF’s links. `index_sheet` means physical PDF sheet number (one-based), while `printed_pages` and bookmark values mean printed page numbers under the chosen mode. Record one expected reference per hotspot; include repeated references separately. For an index designed with individual links on each end of a page range, enter both ends. Under `main-content`, subtract the count of the unnumbered index sheets from the example’s printed page and bookmark numbers, not from `index_sheet`.

On completion, the tool reports the SHA-256 of the bytes it checked and any findings. Exit 0 means no issues in the covered checks; 1 means findings; 2 means the review could not run. Keep the selected mode, source/direction, output hash and review result in the separate internal handoff. Never treat a passing result as approval to file.

## Manual checks and limits

The checker covers an index at the front with centre-bottom text page numbers and separately defined numeric hotspots. It flags rotated or landscape pages for review because they are outside this prototype’s layout, not because landscape is prohibited. It does not check an alternative design in which the document title is the hyperlink, PDF viewer labels, content preserved against an original, visible numbers on screen or print, OCR quality, or the legal completeness of the bundle. It only checks named bookmark targets listed in the manifest. Check those limits separately, click the index links in the intended viewer, compare the final against the approved index and source documents, and obtain supervising lawyer approval.
