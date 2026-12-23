"""Synthetic service controls. No service or court finding is asserted."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from src.json_input import load_file
from src.review_service import digest
from src.service_matrix import validate, SCOPE
from test_service_matrix import evidence

ROOT = Path(__file__).resolve().parents[1]


def supported(document_class='other', method='email', timestamp='2026-07-01T11:00:00Z',
              as_of='2026-12-12', representative=False, received=None):
    case = load_file(ROOT/'examples/case-v2-synthetic.json')
    matter = case['graph']['matter']
    matter.update(synthetic=True, as_of=as_of)
    mid = matter['matter_id']
    case['instructions'] = dict.fromkeys(case['instructions'], 'fictional')
    case['instructions'].update(as_of_instant=as_of+'T12:00:00Z', alternative_routes=[], urgent_dates=[])
    evidence(case,'FORM',dict(fictional=document_class))
    evidence(case,'ANN',dict(fictional='annex'))
    exempt = dict(matter_id=mid,recipient='P1',capacity='claimant',record='excluded',court=matter['court'],
                  route=matter['route'],as_of=as_of)
    matrix = dict(schema_version=3,matter_id=mid,requirements=[],attempts=[],
                  inventory=[dict(recipient='P1',capacity='claimant',required=[],
                                  exclusion=evidence(case,'EX',exempt))],
                  checks=dict(requirements=[],attempts=[]))
    for suffix in ('1','2'):
        recipient, q, a = 'R'+suffix, 'Q'+suffix, 'A'+suffix
        case['graph']['parties'].append(dict(id=recipient,role='respondent'))
        scope = dict(recipient=recipient,capacity='respondent',purpose='service',actor='party',
                     territory='england-and-wales',document_class=document_class,method=method,
                     address=recipient+'@example.invalid' if method=='email' else 'Fictional address '+suffix,
                     documents={'FORM':'1','ANN':'1'},matter_id=mid,requirement_id=q)
        pack = dict(id=q,primary='FORM',annexes=['ANN'],documents=scope['documents'].copy())
        matrix['inventory'].append(dict(recipient=recipient,capacity='respondent',required=[pack],exclusion=None))
        req = {k:scope[k] for k in SCOPE+['documents']}
        req.update(id=q,orders=[],reviewer='fictional',basis=evidence(case,'B'+suffix,dict(scope,record='basis')))
        matrix['requirements'].append(req)
        step = dict(attempt_id=a,timestamp=timestamp,time_zone='UTC')
        attempt = dict(id=a,requirement_id=q,timestamp=timestamp,time_zone='UTC',status='recorded',
                       challenges=[],proof=evidence(case,'P'+suffix,dict(scope,**step,record='proof')),receipt=None)
        matrix['attempts'].append(attempt)
        agent = 'Fictional solicitor' if representative else None
        hashes = {d['id']:d['source_sha256'] for d in matter['documents'] if d['id'] in scope['documents']}
        binding = digest(dict(scope=scope,pack=pack,hashes=hashes,court=matter['court'],route=matter['route'],
                              representative=agent,orders=req['orders']))
        checks = dict(id=q,representative=agent,address_changed=False)
        for field,needed in [('address_review',True),('acceptance',representative),('consent',method=='email'),
                             ('issued_copy',document_class=='claim_form')]:
            checks[field] = evidence(case,field+suffix,dict(record=field,scope_sha256=binding)) if needed else None
        matrix['checks']['requirements'].append(checks)
        kind = dict(post='first_class_posted',email='sent',personal='delivered')[method]
        attempt_binding = dict(step,scope_sha256=binding,step_kind=kind)
        contents = evidence(case,'C'+suffix,dict(attempt_binding,record='contents'))
        if received:
            attempt['receipt'] = evidence(case,'L'+suffix,dict(attempt_binding,record='receipt',
                                          received=received,received_zone='UTC'))
        matrix['checks']['attempts'].append(dict(id=a,step_kind=kind,contents=contents,
                                            received=received,received_zone='UTC' if received else None))
    matrix['snapshot_sha256'] = digest(case)
    return case,matrix


class DetailedMatrixTests(TestCase):
    def test_methods_and_claim_forms(self):
        for method in ('email','post','personal'):
            case,matrix = supported('claim_form',method,representative=True)
            result = validate(case,matrix)
            self.assertTrue(result['valid'],result)
            self.assertEqual(result['inventory_gaps'],[])
            self.assertTrue(all(not r['blockers'] for r in result['rows']))
            self.assertFalse(result['deadline_calculated'])
            self.assertEqual(result['status'],'blocked')

    def test_omitted_recipient_and_omitted_requirement(self):
        case,matrix = supported()
        matrix['requirements'].pop()
        matrix['attempts'].pop()
        for rows in matrix['checks'].values():
            rows.pop()
        self.assertIn('R2: missing requirement Q2',validate(case,matrix)['inventory_gaps'])
        matrix['inventory'].pop()
        self.assertIn('R2: party not reconciled',validate(case,matrix)['inventory_gaps'])

    def test_evidence_cannot_cross_recipient_or_pack(self):
        case,original = supported('claim_form',representative=True)
        for key in ('address_review','consent','issued_copy','acceptance'):
            matrix = deepcopy(original)
            a,b = matrix['checks']['requirements']
            a[key] = b[key]
            first,second = validate(case,matrix)['rows']
            self.assertIn(key+' does not establish exact scope',first['blockers'])
            self.assertEqual(second['blockers'],[])
        matrix = deepcopy(original)
        matrix['requirements'][0]['documents'].pop('ANN')
        self.assertIn('primary or annex versions differ from expected inventory',
                      validate(case,matrix)['rows'][0]['blockers'])
        matrix = deepcopy(original)
        matrix['checks']['requirements'][0]['address_changed']=True
        self.assertIn('changed or unresolved address',validate(case,matrix)['rows'][0]['blockers'])

    def test_receipt_scope_and_chronology(self):
        case,matrix = supported(received='2026-07-01T12:00:00Z')
        row = validate(case,matrix)['rows'][0]
        self.assertEqual(row['london_receipt'],'2026-07-01T13:00:00+01:00')
        self.assertFalse(row['blockers'])
        first,second = matrix['attempts']
        first['receipt']=second['receipt']
        self.assertIn('receipt scope does not establish exact scope',validate(case,matrix)['rows'][0]['blockers'])
        case,matrix = supported(received='2026-07-01T10:00:00Z')
        self.assertIn('receipt predates step',validate(case,matrix)['rows'][0]['blockers'])
        matrix['attempts'][0]['receipt']=None
        self.assertIn('receipt scope missing',validate(case,matrix)['rows'][0]['blockers'])

    def test_bad_source_and_generic_step(self):
        case,matrix = supported(method='post')
        matrix['checks']['attempts'][0]['step_kind']='posted'
        self.assertIn('method-specific step unresolved',validate(case,matrix)['rows'][0]['blockers'])
        annex = next(d for d in case['graph']['matter']['documents'] if d['id']=='ANN')
        annex['source_base64']='eA=='
        matrix['snapshot_sha256']=digest(case)
        for row in validate(case,matrix)['rows']:
            self.assertIn('document source or coverage unknown: ANN',row['blockers'])

    def test_omissions_and_specialist_routes(self):
        case,original = supported()
        for field,value in [('purpose','notification'),('territory','overseas'),('method','alternative'),
                            ('orders',[original['requirements'][0]['basis']])]:
            matrix = deepcopy(original)
            matrix['requirements'][0][field]=value
            first,second = validate(case,matrix)['rows']
            self.assertEqual(first['inventory'],'incomplete')
            self.assertFalse(second['blockers'])
        original['checks']['requirements'].pop()
        self.assertIn('requirement checks missing',validate(case,original)['rows'][1]['blockers'])
        original['inventory'].append(original['inventory'][0])
        self.assertFalse(validate(case,original)['valid'])

    def test_documented_incomplete_example(self):
        result = validate(load_file(ROOT/'examples/workspace-case-synthetic.json'),
                          load_file(ROOT/'examples/workspace-matrix-v3.json'))
        self.assertTrue(result['valid'])
        self.assertIn('consent missing',result['rows'][0]['blockers'])
        self.assertIn('attempt missing',result['rows'][1]['blockers'])
        self.assertIn('P1: exclusion evidence missing',result['inventory_gaps'])
        self.assertNotIn('example.invalid',json.dumps(result))

    def test_pdf_pack_header_alone_is_not_source_evidence(self):
        from src.service_matrix import _source_integrity
        from hashlib import sha256
        from base64 import b64encode
        raw = b'%PDF-this-is-not-a-file'
        doc = dict(matter_id='SYN-001',source_base64=b64encode(raw).decode(),source_format='pdf',
                   locations_complete=True,source_sha256=sha256(raw).hexdigest(),text='A',
                   text_sha256=sha256(b'A').hexdigest())
        self.assertFalse(_source_integrity(doc,'SYN-001'))

    def test_pdf_pack_round_trip_and_encryption(self):
        from src.service_matrix import _source_integrity
        from hashlib import sha256
        from base64 import b64encode
        from io import BytesIO
        try:
            import pymupdf as fitz
            from pypdf import PdfReader
        except ImportError:
            self.skipTest('optional PDF dependencies')
        with fitz.open() as pdf:
            pdf.new_page().insert_text((40,70),'Fictional pack')
            plain = pdf.tobytes()
            locked = pdf.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw='owner',user_pw='reader')
        text = PdfReader(BytesIO(plain),strict=True).pages[0].extract_text()
        def pack(raw):
            return dict(matter_id='SYN-001',source_base64=b64encode(raw).decode(),source_format='pdf',
                        locations_complete=True,source_sha256=sha256(raw).hexdigest(),text=text,
                        locations=[dict(locator='page 1',coverage='complete',text=text)],
                        text_sha256=sha256(text.encode()).hexdigest())
        self.assertTrue(_source_integrity(pack(plain),'SYN-001'))
        self.assertFalse(_source_integrity(pack(locked),'SYN-001'))
        self.assertFalse(_source_integrity(dict(pack(plain),locations=[]),'SYN-001'))
