import base64
import copy
import hashlib
import unittest
from src.evidence_anchor import validate_anchor
from src.case_graph import validate as validate_graph
from src.service import evidence_gated_service_date
from test_case_graph import GRAPH
from test_deadline_record import EVENT, MATTER
from src import calendar_evidence

TEXT = 'First hearing on 15 January 2027. Second hearing on 15 January 2027.'
DOC = {'id':'D', 'version':'v1', 'matter_id':'M', 'status':'available', 'superseded':False,
       'text':TEXT, 'source_format':'text', 'source_base64':base64.b64encode(TEXT.encode()).decode(), 'source_sha256':hashlib.sha256(TEXT.encode()).hexdigest(), 'text_sha256':hashlib.sha256(TEXT.encode()).hexdigest(), 'locations_complete':True,
       'locations':[{'locator':'page 1', 'text':TEXT, 'coverage':'complete'}]}
QUOTE = '15 January 2027'
REF = {'document_id':'D', 'document_version':'v1', 'locator':'page 1', 'quote':QUOTE,
       'start':TEXT.index(QUOTE), 'end':TEXT.index(QUOTE)+len(QUOTE)}

class EvidenceAnchorTests(unittest.TestCase):
    def check(self, ref=REF, doc=DOC, date='2027-01-15'):
        return validate_anchor(ref, {'D':doc}, 'M', date)

    def test_matching_span_is_structural_only(self):
        self.assertEqual(self.check(), ([], []))

    def test_nonexistent_page_and_wrong_location(self):
        self.assertTrue(self.check(dict(REF, locator='page 999'))[0])
        doc = copy.deepcopy(DOC)
        doc['locations'].append({'locator':'page 2','text':'First hearing', 'coverage':'complete'})
        self.assertTrue(self.check(dict(REF, locator='page 2'), doc)[0])

    def test_repeated_quote_needs_offsets_and_exact_boundaries(self):
        ref = dict(REF); ref.pop('start'); ref.pop('end')
        self.assertIn('repeated quotation requires offsets', self.check(ref)[1])
        self.assertTrue(self.check(dict(REF, end=REF['end']-1))[0])

    def test_version_identity_and_supersession(self):
        self.assertTrue(self.check(dict(REF, document_version='v2'))[0])
        doc = dict(DOC, matter_id='other')
        self.assertTrue(self.check(doc=doc)[0])
        self.assertTrue(self.check(doc=dict(DOC, superseded=True))[1])

    def test_wrong_date_and_partial_scan_block(self):
        self.assertTrue(self.check(date='2034-12-02')[1])
        doc = copy.deepcopy(DOC); doc['locations'][0]['coverage'] = 'partial'
        self.assertTrue(self.check(doc=doc)[1])
        self.assertTrue(self.check(doc=dict(DOC, locations_complete=False, locations=[]))[1])

    def test_conflicting_orders_and_legacy_anchors_block(self):
        graph = copy.deepcopy(GRAPH)
        other = copy.deepcopy(graph['events'][0]); other['id'] = 'E2'; other['date'] = '2027-01-16'
        graph['events'].append(other)
        graph['conflicts'] = [{'id':'C1','description':'conflicting orders','event_ids':['E1','E2']}]
        result = validate_graph(graph)
        self.assertEqual(result['status'], 'blocked')
        self.assertTrue(any('conflict' in x for x in result['blockers']))
        self.assertTrue(any('date' in x for x in result['blockers']))

    def test_source_bytes_hash_and_forged_location(self):
        self.assertTrue(self.check(doc=dict(DOC, source_sha256='0' * 64))[0])
        doc = copy.deepcopy(DOC)
        doc['locations'][0]['text'] = 'First hearing on 15 January 2027.'
        self.assertTrue(self.check(doc=doc)[0])
        self.assertTrue(self.check(dict(REF, end=len(TEXT) + 100))[0])

    def test_repeated_quote_on_different_pages_uses_actual_page(self):
        text = 'Page one: ' + QUOTE + '\f' + 'Page two: ' + QUOTE
        raw = text.encode()
        doc = dict(DOC, text=text, text_sha256=hashlib.sha256(raw).hexdigest(),
                   source_base64=base64.b64encode(raw).decode(), source_sha256=hashlib.sha256(raw).hexdigest(),
                   locations=[{'locator':'page 1', 'text':text.split('\f')[0], 'coverage':'complete'},
                              {'locator':'page 2', 'text':text.split('\f')[1], 'coverage':'complete'}])
        ref = dict(REF, locator='page 2', start=10, end=10 + len(QUOTE))
        self.assertEqual(self.check(ref, doc), ([], []))
        doc['locations'][1]['text'] = doc['locations'][0]['text']
        self.assertTrue(self.check(ref, doc)[0])

    def test_unrecorded_conflicting_event_dates_still_block(self):
        graph = copy.deepcopy(GRAPH)
        other = copy.deepcopy(graph['events'][0]); other.update(id='E2', date='2027-01-16')
        graph['events'].append(other)
        self.assertTrue(any('possibly conflicting' in x for x in validate_graph(graph)['blockers']))

    def test_legacy_arithmetic_explicitly_blocked(self):
        from src.service import provisional_service_date
        from datetime import date
        result = provisional_service_date(date(2027, 1, 15), calendar_version=calendar_evidence.VERSION,
                                          checked_on=calendar_evidence.CHECKED_ON)
        self.assertEqual(result['status'], 'blocked')
        self.assertFalse(result['anchor_structurally_verified'])

    def test_validated_service_step_is_still_human_review_required(self):
        event = copy.deepcopy(EVENT)
        event['event_type'] = 'service_step'
        graph = copy.deepcopy(GRAPH)
        graph['matter'] = copy.deepcopy(MATTER)
        graph['events'][0].update(kind='service_step', date=event['timestamp'][:10], evidence=copy.deepcopy(event['evidence']))
        result = evidence_gated_service_date(event, MATTER, graph=graph, event_id='E1', calendar_version=calendar_evidence.VERSION,
                                              checked_on=calendar_evidence.CHECKED_ON)
        self.assertEqual(result['status'], 'human_review_required')
        self.assertTrue(result['anchor_structurally_verified'])

    def test_pdf_without_extractable_text_stays_blocked(self):
        try:
            import io
            from pypdf import PdfWriter
        except ImportError:
            self.skipTest('optional pypdf is unavailable')
        writer = PdfWriter(); writer.add_blank_page(width=100, height=100)
        stream = io.BytesIO(); writer.write(stream); raw = stream.getvalue()
        doc = dict(DOC, source_format='pdf', source_base64=base64.b64encode(raw).decode(),
                   source_sha256=hashlib.sha256(raw).hexdigest())
        errors, blockers = self.check(doc=doc)
        self.assertTrue(errors or blockers)
        self.assertIn('PDF visual coverage and extraction require human review', blockers)

    def test_ungrounded_event_cannot_enter_gated_calculation(self):
        with self.assertRaises(ValueError):
            evidence_gated_service_date(EVENT, MATTER, calendar_version=calendar_evidence.VERSION,
                                        checked_on=calendar_evidence.CHECKED_ON)

if __name__ == '__main__': unittest.main()
