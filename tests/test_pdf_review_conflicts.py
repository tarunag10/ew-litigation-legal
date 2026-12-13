import base64
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from src.evidence_anchor import validate_anchor
from src.case_graph import validate as validate_graph
from src.case_contract import migrate_graph, validate as validate_case
from src.pdf_visual_review import render_page, prepare_review
from src.service import evidence_gated_service_date
from src import calendar_evidence
from test_evidence_anchor import GRAPH, EVENT, MATTER

try:
    import fitz
    from pypdf import PdfReader
    from io import BytesIO
except ImportError:
    fitz = PdfReader = None


def make_pdf(rotated=False, partial=False):
    pdf = fitz.open()
    page = pdf.new_page(width=300, height=300)
    page.insert_text((30, 50), 'Order dated 15 January 2027 at 10:00')
    if partial:
        # A raster rectangle simulates content absent from the text layer.
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 30, 30), False)
        pix.clear_with(100)
        page.insert_image(fitz.Rect(40, 80, 140, 180), pixmap=pix)
    if rotated:
        page.set_rotation(90)
    raw = pdf.tobytes(); pdf.close()
    text = PdfReader(BytesIO(raw), strict=True).pages[0].extract_text() or ''
    return raw, text


def pdf_case(rotated=False, partial=False):
    raw, text = make_pdf(rotated, partial)
    digest = hashlib.sha256(raw).hexdigest()
    doc = {'id':'D', 'version':'1', 'matter_id':'M', 'status':'available', 'superseded':False,
           'source_format':'pdf', 'source_base64':base64.b64encode(raw).decode(), 'source_sha256':digest,
           'text':text, 'text_sha256':hashlib.sha256(text.encode()).hexdigest(), 'locations_complete':True,
           'locations':[{'locator':'page 1', 'text':text, 'coverage':'complete'}]}
    quote = '15 January 2027'
    start = text.index(quote)
    ref = {'document_id':'D', 'document_version':'1', 'locator':'page 1', 'quote':quote, 'start':start, 'end':start+len(quote)}
    page = render_page(doc, 1)
    review = {'matter_id':'M', 'document_id':'D', 'document_version':'1', 'source_sha256':digest,
              'page':1, 'quote':quote, 'start':start, 'end':start+len(quote), 'reviewer':'reviewer',
              'reviewed_on':'2026-12-13', 'outcome':'matches_complete_page', 'full_page_inspected':True,
              'extraction_complete':True, 'uncertainty':'none', 'image_sha256':page['image_sha256']}
    return doc, ref, review


@unittest.skipUnless(fitz and PdfReader, 'optional PDF dependencies unavailable')
class PDFReviewTests(unittest.TestCase):
    def test_exact_page_attestation_and_rotation(self):
        for rotated in (False, True):
            doc, ref, review = pdf_case(rotated)
            self.assertTrue(validate_anchor(ref, {'D':doc}, 'M')[1])
            doc['visual_reviews'] = [review]
            self.assertEqual(validate_anchor(ref, {'D':doc}, 'M'), ([], []))
            self.assertTrue(render_page(doc, 1)['png'].startswith(b'\x89PNG'))
            with self.assertRaises(ValueError): render_page(doc, 2)

    def test_preparation_never_asserts_review_and_refuses_wrong_version(self):
        doc, ref, review = pdf_case()
        image, template = prepare_review(doc, ref)
        self.assertTrue(image.startswith(b'\x89PNG'))
        self.assertEqual(template['outcome'], 'unreviewed')
        self.assertFalse(template['full_page_inspected'])
        self.assertTrue(validate_anchor(ref, {'D':dict(doc, visual_reviews=[template])}, 'M')[1])
        with self.assertRaises(ValueError): prepare_review(doc, dict(ref, document_version='wrong'))

    def test_cli_writes_only_new_image_and_unreviewed_template(self):
        doc, ref, _ = pdf_case()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'document.json').write_text(json.dumps(doc))
            (root / 'anchor.json').write_text(json.dumps(ref))
            args = [sys.executable, '-m', 'src.pdf_visual_review', str(root / 'document.json'), str(root / 'anchor.json'), str(root / 'page.png')]
            result = subprocess.run(args, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)['outcome'], 'unreviewed')
            self.assertTrue((root / 'page.png').read_bytes().startswith(b'\x89PNG'))
            repeat = subprocess.run(args, capture_output=True, text=True)
            self.assertNotEqual(repeat.returncode, 0)

    def test_stale_altered_missing_or_conflicting_attestation_blocks(self):
        for field, value in [('source_sha256','0'*64), ('image_sha256','0'*64), ('reviewer',''),
                             ('document_version','2'), ('page',2), ('outcome','uncertain'),
                             ('extraction_complete',False), ('full_page_inspected',False),
                             ('reviewed_on','not-a-date'), ('uncertainty','illegible')]:
            with self.subTest(field=field):
                doc, ref, review = pdf_case(); review[field] = value; doc['visual_reviews'] = [review]
                self.assertTrue(validate_anchor(ref, {'D':doc}, 'M')[1])
        doc, ref, review = pdf_case(); doc['visual_reviews'] = [review, dict(review, outcome='does_not_match')]
        self.assertTrue(validate_anchor(ref, {'D':doc}, 'M')[1])

    def test_cropped_page_cannot_be_presented_as_complete(self):
        doc, ref, review = pdf_case()
        raw = base64.b64decode(doc['source_base64'])
        pdf = fitz.open(stream=raw, filetype='pdf')
        pdf[0].set_cropbox(fitz.Rect(0, 0, 100, 100))
        raw = pdf.tobytes(); pdf.close()
        doc['source_base64'] = base64.b64encode(raw).decode()
        doc['source_sha256'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaises(ValueError): render_page(doc, 1)

    def test_partial_scan_and_malformed_pdf_remain_blocked(self):
        doc, ref, review = pdf_case(partial=True)
        review['extraction_complete'] = False; review['uncertainty'] = 'image content requires inspection'
        doc['visual_reviews'] = [review]
        self.assertTrue(validate_anchor(ref, {'D':doc}, 'M')[1])
        raw = b'not a pdf'; doc['source_base64'] = base64.b64encode(raw).decode(); doc['source_sha256'] = hashlib.sha256(raw).hexdigest()
        self.assertTrue(any(validate_anchor(ref, {'D':doc}, 'M')))


class ConflictTests(unittest.TestCase):
    def test_different_kinds_same_claim_block_and_preserve_records(self):
        graph = copy.deepcopy(GRAPH)
        graph['events'][0]['claim_id'] = 'hearing-1.date'
        other = copy.deepcopy(graph['events'][0]); other.update(id='E2', kind='order', date='2027-01-16')
        graph['events'].append(other)
        before = copy.deepcopy(graph)
        result = validate_graph(graph)
        self.assertEqual(result['status'], 'blocked')
        self.assertTrue(any('conflicting supplied claim' in b for b in result['blockers']))
        self.assertEqual(graph, before)
        case = migrate_graph(graph)['case']
        self.assertTrue(any('conflicting supplied claim' in b for b in validate_case(case)['blockers']))

    def test_distinct_claims_avoid_kind_only_false_positive(self):
        graph = copy.deepcopy(GRAPH)
        graph['events'][0]['claim_id'] = 'hearing-1'
        other = copy.deepcopy(graph['events'][0]); other.update(id='E2', claim_id='hearing-2', date='2027-01-16')
        graph['events'].append(other)
        result = validate_graph(graph)
        self.assertFalse(any('possibly conflicting' in b or 'conflicting supplied claim' in b for b in result['blockers']))

    def test_finding_and_event_conflict_and_ungrounded_claim(self):
        graph = copy.deepcopy(GRAPH)
        graph['events'][0]['claim_id'] = 'hearing-date'
        graph['matter']['findings'][0].update(claim_id='hearing-date', claim_value='2027-01-16')
        self.assertTrue(any('conflicting supplied claim' in b for b in validate_graph(graph)['blockers']))
        graph['matter']['findings'][0].pop('claim_value')
        self.assertFalse(validate_graph(graph)['valid'])

    def test_calculation_requires_complete_matching_graph_and_blocks_conflict(self):
        event = dict(EVENT, event_type='service_step')
        args = dict(calendar_version=calendar_evidence.VERSION, checked_on=calendar_evidence.CHECKED_ON)
        with self.assertRaises(ValueError): evidence_gated_service_date(event, MATTER, **args)
        graph = copy.deepcopy(GRAPH); graph['matter'] = copy.deepcopy(MATTER)
        graph['events'][0].update(kind='service_step', date=event['timestamp'][:10], evidence=copy.deepcopy(event['evidence']))
        self.assertEqual(evidence_gated_service_date(event, MATTER, graph=graph, event_id='E1', **args)['status'], 'human_review_required')
        graph['events'].append(dict(graph['events'][0], id='E2', date='2027-01-16'))
        with self.assertRaises(ValueError): evidence_gated_service_date(event, MATTER, graph=graph, event_id='E1', **args)

if __name__ == '__main__': unittest.main()
