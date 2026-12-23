# Local exhibit intake and review

This is a fictional, single-user exercise for B07. The new commands run in the existing workspace. The desktop Evidence and Issues views read the same revisions. Use the [encrypted workspace](PROTECTED_WORKSPACE.md) for recovery exercises. The walkthrough below uses temporary plaintext storage.

## Exercise a changed order

Run at repository root. Keep all private outputs outside the checkout.

```sh
D="$(mktemp -d)"
W="$D/work"
python3 -m src.workspace --root "$W" init
python3 -m src.workspace --root "$W" import --case examples/workspace-case-synthetic.json --request-id seed
printf 'Fictional hearing 15 January 2027\fFictional hearing 16 January 2027' > "$D/order.txt"
echo '{"document_id":"ORD1","version":"1","origin":"Fictional hearing pack","received":"2026-12-23","privilege":"internal","expected":2}' > "$D/new.json"
python3 -m src.workspace --root "$W" ingest SYN-001 --base 1 --request-id receive --source "$D/order.txt" --input "$D/new.json"
python3 -m src.workspace --root "$W" inventory SYN-001 --revision 2
echo '{"query":"January 2027"}' > "$D/query.json"
python3 -m src.workspace --root "$W" search SYN-001 --revision 2 --input "$D/query.json" > "$D/matches.json"
python3 - "$D" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
refs = json.loads((d/'matches.json').read_text())['hits']
assert len(refs)==2
(d/'first.json').write_text(json.dumps(refs[0]))
(d/'review.json').write_text(json.dumps(dict(actor='Example reader',reason='Dates differ across the two pages',
                                              outcome='conflict',anchors=refs,supersedes=None)))
PY
python3 -m src.workspace --root "$W" resolve SYN-001 --revision 2 --input "$D/first.json"
python3 -m src.workspace --root "$W" annotate SYN-001 --base 2 --request-id compare --input "$D/review.json"
echo '{"document_id":"ORD2","version":"2","origin":"Fictional correction","received":"2026-12-24","privilege":"internal","expected":1,"replaces":"ORD1"}' > "$D/next.json"
printf 'Fictional correction awaiting confirmation' > "$D/next.txt"
python3 -m src.workspace --root "$W" ingest SYN-001 --base 3 --request-id replace --source "$D/next.txt" --input "$D/next.json"
python3 -m src.workspace --root "$W" inventory SYN-001 --revision 4
```

Revision 4 retains both originals and marks the conflict stale. Resolving first.json against revision 4 now fails. The earlier revision still resolves. A repeated write with identical inputs and request ID returns the original receipt. A stale base or conflicting request ID exits 3. Invalid or unsupported input exits 1 and leaves the head unchanged. Successful storage does not establish completeness.

## Ten engineering checks

1. **Originals.** Use one new ID per exhibit version. The original bytes, size, SHA-256, supplied origin, received day and access class travel inside a private revision. No source filename is used as a storage key. Identical content is rejected even under a different ID. Preserve separate receipt evidence outside this pilot.
2. **Text and page inventory.** UTF-8 .txt uses a form feed between pages. Empty pages remain visible. Expected is the supplied page count or null. A mismatch identifies a count discrepancy. It cannot locate a missing sheet. Set translation to true when needed.
3. **PDF.** Install requirements-pdf-test.txt. Local pypdf and PyMuPDF compare page counts, inspect page geometry and retain native text. Cropping, images and annotations require visual checking. Encrypted or unsupported files can fail before storage.
4. **OCR.** Set ocr to true for a PDF and install Tesseract with English data on PATH. Each rendered page has a separate text and image hash. OCR confidence below 85 or a discrepancy with native text raises a warning. OCR never replaces the native text. Inspect every page.
5. **Word.** The .docx reader extracts main-part paragraphs including table cells. Tracked deletions are labelled. Insertions, layout, hidden content and other parts need separate inspection. One logical segment does not represent printed pagination. External relationships and macro binaries are rejected.
6. **Email.** The .eml reader inventories attachment digests, types and sizes without writing or executing them. Only plain text bodies are extracted. Inspect headers, HTML alternatives and omitted parts in the original. Import individual attachments separately.
7. **Retrieval.** Search is case-sensitive with exact Unicode code-point offsets and exclusive ends. It returns at most 100 hits with a truncation flag. Review the surrounding text with resolve. References bind the matter, source, version, extraction, page, text layer and offsets.
8. **Conflicts.** Record checked or uncertain with one reference, or conflict with two distinct references. The reviewer supplies the assessment. For a follow-up assessment set supersedes to the previous review ID. To resolve a conflict, set outcome to checked, keep both original references in order and record the basis. Replacing either exhibit makes the checked assessment stale. This local assertion confers no approval. No automatic reconciliation occurs.
9. **Replacement.** Supply replaces with the previous active document ID and a different version. Dependent reviews become stale. Recheck against the new source. The Issues view retains unresolved tasks. Imported material remains partial until a separate complete review process is available.
10. **Privacy and recovery.** Privileged and unknown exhibits are excluded from normal search and text preview. The workspace owner still controls the underlying data. Use the vault for encrypted migration, backup and restore. The single-user pilot provides no multi-user access control, retention or secure deletion.

## Bounds

The current envelope accepts sources up to 1 MiB, with a 2 MiB total canonical case limit including base64, text copies, derivatives and reviews. The vault retains its 32 MiB history limit. Intake allows up to 100 pages, 12 with OCR, and 160,000 native characters. The parser runs in a separate timed process with additional Linux CPU and memory limits. This is not an operating system sandbox. Use trusted fictional fixtures only. Larger files, protected content and unsupported formats need separate handling. No filing, network retrieval or external model is involved.
