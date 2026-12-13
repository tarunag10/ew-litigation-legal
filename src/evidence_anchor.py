"""Validate caller-supplied anchored extracts, not authenticity or legal significance.

Offsets are zero-based Python Unicode code-point indices, end exclusive, in the
exact location text. No Unicode, case or whitespace normalization is performed.
Source bytes are caller-supplied; page text is independently extracted from those bytes.
"""
import base64
import binascii
import hashlib
import io
import re
from datetime import date
from .pdf_visual_review import review_blockers

_LOC = re.compile(r'^(page|paragraph) ([1-9][0-9]*)$')


def _source_location(doc, locator):
    """Resolve from the original supplied bytes. Extraction is not authenticity."""
    encoded, expected = doc.get('source_base64'), doc.get('source_sha256')
    if encoded is None or expected is None:
        return None, 'source bytes or source hash missing'
    if not isinstance(encoded, str) or len(encoded) > 13_333_336:
        return None, 'source exceeds size limit'
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError, binascii.Error):
        return None, 'invalid source encoding'
    if len(raw) > 10_000_000:
        return None, 'source exceeds size limit'
    if hashlib.sha256(raw).hexdigest() != expected:
        return None, 'source bytes hash mismatch'
    try:
        if doc.get('source_format') == 'text':
            decoded = raw.decode('utf-8')
            if decoded != doc.get('text'):
                return None, 'source and extracted text mismatch'
            pages = decoded.split('\f')
        elif doc.get('source_format') == 'pdf':
            try:
                from pypdf import PdfReader
            except ImportError:
                return None, 'PDF extractor unavailable'
            reader = PdfReader(io.BytesIO(raw), strict=True)
            pages = [page.extract_text() or '' for page in reader.pages]
            if '\f'.join(pages) != doc.get('text'):
                return None, 'source and extracted text mismatch'
        else:
            return None, 'source format unsupported'
        match = _LOC.fullmatch(locator)
        if not match:
            return None, 'locator cannot be resolved'
        kind, number = match.group(1), int(match.group(2))
        if kind == 'page':
            return (pages[number - 1] if number <= len(pages) else None), None
        if doc.get('source_format') != 'text':
            return None, 'PDF paragraph mapping requires review'
        paragraphs = re.split(r'\n\s*\n', decoded)
        return (paragraphs[number - 1] if number <= len(paragraphs) else None), None
    except Exception:
        return None, 'source cannot be parsed reliably'


def validate_anchor(ref, documents, matter_id, evidenced_date=None):
    errors, blockers = [], []
    if not isinstance(ref, dict) or not isinstance(ref.get('document_id'), str) or ref['document_id'] not in documents:
        return ['unknown evidence document'], []
    doc = documents[ref['document_id']]
    quote, locator = ref.get('quote'), ref.get('locator')
    if not isinstance(quote, str) or not quote.strip() or len(quote) > 500 or not isinstance(locator, str) or not locator.strip():
        return ['invalid evidence quote or locator'], []
    if not isinstance(doc.get('text'), str) or quote not in doc['text']:
        errors.append('quotation absent from document text')
    if doc.get('status') != 'available':
        blockers.append('document coverage incomplete')
    if doc.get('superseded') is not False:
        blockers.append('current document version not established')
    if ref.get('document_version') != doc.get('version'):
        if ref.get('document_version') is None:
            blockers.append('anchor document version missing')
        else:
            errors.append('anchor document version mismatch')
    if doc.get('matter_id') != matter_id:
        if doc.get('matter_id') is None:
            blockers.append('document matter identity not established')
        else:
            errors.append('document matter identity mismatch')
    # A hash of the supplied extracted text detects accidental snapshot changes;
    # it is deliberately not represented as a hash of original document bytes.
    digest = hashlib.sha256(doc.get('text', '').encode('utf-8')).hexdigest() if isinstance(doc.get('text'), str) else None
    if not doc.get('text_sha256'):
        blockers.append('document text snapshot hash missing')
    elif doc['text_sha256'] != digest:
        errors.append('document text snapshot hash mismatch')
    source_location, source_problem = _source_location(doc, locator)
    if source_problem:
        if source_problem in {'source bytes hash mismatch', 'source and extracted text mismatch', 'invalid source encoding'}:
            errors.append(source_problem)
        else:
            blockers.append(source_problem)
    elif source_location is None:
        errors.append('specified location does not exist in source')
    if doc.get('source_format') == 'pdf':
        blockers.extend(review_blockers(doc, ref))
    match = _LOC.fullmatch(locator)
    locations = doc.get('locations')
    if not match:
        blockers.append('locator cannot be resolved')
    elif not isinstance(locations, list):
        blockers.append('reliable location mapping unavailable')
    else:
        entries = [x for x in locations if isinstance(x, dict) and x.get('locator') == locator]
        if len(entries) > 1:
            errors.append('duplicate location mapping')
        elif not entries:
            if doc.get('locations_complete') is True:
                errors.append('specified location does not exist')
            else:
                blockers.append('location coverage incomplete')
        else:
            loc = entries[0]
            text = loc.get('text')
            if source_location is not None and text != source_location:
                errors.append('location text inconsistent with source location')
            if loc.get('coverage') != 'complete' or not isinstance(text, str):
                blockers.append('location text incomplete or unreadable')
            elif text not in doc.get('text', ''):
                errors.append('location text inconsistent with document snapshot')
            else:
                starts = [m.start() for m in re.finditer('(?=' + re.escape(quote) + ')', text)]
                if not starts:
                    errors.append('quotation absent from specified location')
                elif 'start' not in ref or 'end' not in ref:
                    if len(starts) > 1:
                        blockers.append('repeated quotation requires offsets')
                    else:
                        blockers.append('quotation boundaries missing')
                elif type(ref['start']) is not int or type(ref['end']) is not int or ref['start'] < 0 or ref['end'] <= ref['start'] or ref['end'] > len(text) or text[ref['start']:ref['end']] != quote:
                    errors.append('quotation boundaries do not match')
    if evidenced_date is not None:
        try:
            parsed = date.fromisoformat(evidenced_date)
            patterns = [parsed.isoformat(), f'{parsed.day} {parsed.strftime("%B")} {parsed.year}', f'{parsed.day:02d}/{parsed.month:02d}/{parsed.year}']
            if not any(re.search(r'(?<![\w\d])' + re.escape(p) + r'(?![\w\d])', quote, re.IGNORECASE) for p in patterns):
                blockers.append('full event date not evidenced in quotation')
        except (ValueError, TypeError):
            errors.append('invalid event date for evidence')
    return errors, blockers
