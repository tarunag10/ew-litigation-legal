"""Create bounded, source-bound page images and validate review attestations.

A record is a caller assertion, not proof of reviewer identity or performance.
PDF parsing/rendering should run in an isolated, resource-limited environment.
"""
import base64
import hashlib
import re
from datetime import date


def render_page(doc, page_number):
    if type(page_number) is not int or not 1 <= page_number <= 500:
        raise ValueError('page must be in range 1 to 500')
    encoded = doc.get('source_base64')
    if doc.get('source_format') != 'pdf' or not isinstance(encoded, str) or len(encoded) > 13_333_336:
        raise ValueError('bounded PDF source required')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise ValueError('invalid source bytes') from exc
    if len(raw) > 10_000_000 or hashlib.sha256(raw).hexdigest() != doc.get('source_sha256'):
        raise ValueError('source hash mismatch or size exceeded')
    try:
        import pymupdf as fitz
    except ImportError as exc:
        raise ValueError('PDF renderer unavailable') from exc
    with fitz.open(stream=raw, filetype='pdf') as pdf:
        if pdf.needs_pass or page_number > len(pdf):
            raise ValueError('encrypted PDF or nonexistent page')
        page = pdf[page_number - 1]
        if page.cropbox != page.mediabox:
            raise ValueError('cropped PDF pages require separate original-page review')
        if page.rect.width <= 0 or page.rect.height <= 0 or page.rect.width > 3000 or page.rect.height > 3000:
            raise ValueError('page dimensions exceed safe bounds')
        image = page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False).tobytes('png')
    return {'png': image, 'source_sha256': doc['source_sha256'], 'page': page_number,
            'image_sha256': hashlib.sha256(image).hexdigest()}


def review_blockers(doc, ref):
    """Require an attestation bound to the exact quotation and source version."""
    match = re.fullmatch(r'page ([1-9][0-9]*)', ref.get('locator', ''))
    if not match:
        return ['PDF visual coverage and extraction require human review']
    reviews = doc.get('visual_reviews')
    if not isinstance(reviews, list):
        return ['PDF visual coverage and extraction require human review']
    candidates = [r for r in reviews if isinstance(r, dict) and type(r.get('page')) is int and r.get('page') == int(match.group(1))
                  and r.get('quote') == ref.get('quote') and r.get('start') == ref.get('start') and r.get('end') == ref.get('end')]
    if len(candidates) != 1:
        return ['PDF visual coverage and extraction require human review']
    r = candidates[0]
    try:
        valid_date = isinstance(r.get('reviewed_on'), str) and date.fromisoformat(r['reviewed_on']).isoformat() == r['reviewed_on']
    except ValueError:
        valid_date = False
    if not (r.get('matter_id') == doc.get('matter_id') and r.get('document_id') == doc.get('id')
            and r.get('document_version') == doc.get('version') and r.get('source_sha256') == doc.get('source_sha256')
            and isinstance(r.get('reviewer'), str) and r['reviewer'].strip() and valid_date
            and r.get('outcome') == 'matches_complete_page' and r.get('full_page_inspected') is True
            and r.get('extraction_complete') is True and r.get('uncertainty') == 'none'):
        return ['PDF visual coverage and extraction require human review']
    try:
        rendering = render_page(doc, int(match.group(1)))
    except Exception:
        return ['PDF page rendering unavailable for review']
    if r.get('image_sha256') != rendering['image_sha256']:
        return ['PDF review image hash does not match rendered page']
    return []


def prepare_review(doc, ref):
    """Return a page image and an explicitly unreviewed attestation template."""
    if not isinstance(doc, dict) or not isinstance(ref, dict) or ref.get('document_id') != doc.get('id') or ref.get('document_version') != doc.get('version'):
        raise ValueError('anchor and document identity must match')
    match = re.fullmatch(r'page ([1-9][0-9]*)', ref.get('locator', ''))
    if not match or not isinstance(ref.get('quote'), str) or not ref['quote'].strip() or type(ref.get('start')) is not int or type(ref.get('end')) is not int:
        raise ValueError('page anchor and exact quote boundaries required')
    rendered = render_page(doc, int(match.group(1)))
    template = {'matter_id': doc.get('matter_id'), 'document_id': doc.get('id'), 'document_version': doc.get('version'),
                'source_sha256': rendered['source_sha256'], 'image_sha256': rendered['image_sha256'],
                'page': rendered['page'], 'quote': ref['quote'], 'start': ref['start'], 'end': ref['end'],
                'reviewer': '', 'reviewed_on': '', 'outcome': 'unreviewed', 'full_page_inspected': False,
                'extraction_complete': False, 'uncertainty': 'not reviewed'}
    return rendered['png'], template


def main():
    import argparse
    import json
    from .json_input import load_file
    parser = argparse.ArgumentParser(description='Render a PDF page into an approved private path for human inspection.')
    from .version import add_version
    add_version(parser)
    parser.add_argument('document_json', help='document record in approved private storage')
    parser.add_argument('anchor_json', help='anchor record in approved private storage')
    parser.add_argument('output_png', help='new output file in approved private storage')
    args = parser.parse_args()
    try:
        image, template = prepare_review(load_file(args.document_json), load_file(args.anchor_json))
        with open(args.output_png, 'xb') as target:
            target.write(image)
    except (OSError, TypeError, ValueError) as exc:
        raise SystemExit('unable to prepare review: ' + str(exc))
    print(json.dumps(template, indent=2))


if __name__ == '__main__':
    main()
