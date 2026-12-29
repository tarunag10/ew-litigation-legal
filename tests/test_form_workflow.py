from copy import deepcopy
from hashlib import sha256
import re
from unittest import TestCase
from unittest.mock import patch

from src import form_workflow as forms
from src.json_input import load_file


def example():
    return load_file(forms.ROOT/'examples/form-N208.json')


def candidate(profile):
    request = example()
    code = profile['form_id']
    request.update(form_id=code, workflow=profile['workflows'][0], subject_ids=['R1'],
                   documents=[], facts=[], required_attachments=[], attachments=[])
    request['hold']['form_id'] = code
    for i,(slot,subject) in enumerate(forms.slots(profile,['R1'])):
        value = '2027-01-20' if slot == 'date' else 'Fictional ' + slot
        doc = dict(id='F'+str(i),matter_id='SYN-001',version='v1',subject_id=subject,
                   status='current',text=value,sha256=sha256(value.encode()).hexdigest(),pages=1)
        request['documents'].append(doc)
        request['facts'].append(dict(slot=slot,subject_id=subject,document=doc['id'],
                                     version='v1',sha256=doc['sha256'],start=0,quote=value,conflicts=[]))
    enclosure = dict(document=doc['id'],version='v1',sha256=doc['sha256'],recipient='R1',
                     pages=1,name='Fictional exhibit')
    request.update(required_attachments=[enclosure],attachments=[dict(enclosure)])
    return request


def comparison(profile):
    row = dict.fromkeys(load_file(forms.ROOT/'schemas/form-edition.json')['required'],'fictional')
    row.update(form_id=profile['form_id'], url=profile['url'], publisher='GOV.UK',
               workflow=profile['workflows'][0], territory='Wales', language='cy',
               attachment_url='https://www.gov.uk/fictional', attachment_sha256='a'*64,
               layout_sha256='b'*64, status='reviewed_link', superseded_by=None,
               rights='internal_review', effective_from='2026-01-01', effective_to='2027-01-01',
               retrieved_on='2026-12-10', review_until='2026-12-24')
    return dict(reference=row,observed=dict(row),as_of='2026-12-23')


class FormTests(TestCase):
    def check(self,request,ok=False):
        result = forms.prepare(request)
        expected = 'provisional_human_review_required' if ok else 'blocked'
        self.assertEqual(result['status'],expected,result)
        self.assertEqual(bool(result['blockers']),not ok)
        self.assertEqual(bool(result['worksheet']),ok)
        self.assertFalse(result['official_form_generated'] or result['filing_authorised']
                         or result['edition_verified'])
        self.assertIsNone(result['decision'])
        if not ok:
            self.assertEqual(result['schedule'],[])
        return result

    def test_all_forms_and_adverse_transitions(self):
        catalogue=forms.catalogue()
        rows = re.findall(r'^\| \[(\w+)\]\(([^)]+)\)',(forms.ROOT/'docs/build/05-forms.md').read_text(),re.M)
        self.assertEqual(len(rows),55)
        self.assertEqual(dict(rows),{key:p['url'] for key,p in catalogue.items()})
        for code,profile in catalogue.items():
            with self.subTest(code=code):
                req=candidate(profile)
                self.check(req,True)
                self.check(dict(req,facts=req['facts'][:-1]))
                self.check(dict(req,hold=dict(req['hold'],triggered=True)))
                self.check(dict(req,workflow='W00'))
                req['edition']=comparison(profile)
                self.check(req,True)
                for change in [dict(edition='other'),dict(layout_sha256='f'*64),
                               dict(attachment_sha256='f'*64),dict(language='en')]:
                    edition=deepcopy(req['edition'])
                    edition['observed'].update(change)
                    self.check(dict(req,edition=edition))

    def test_n208_multiple_recipients(self):
        req=example()
        result=self.check(req,True)
        self.assertEqual(len(result['schedule']),4)
        self.assertEqual(len(result['worksheet']),11)
        self.assertIn('Siân Ffug',[r['value'] for r in result['worksheet']])
        self.assertTrue(any('\n' in r['value'] for r in result['worksheet']))
        self.check(dict(req,subject_ids=['R1']))
        self.check(dict(req,attachments=req['attachments'][:-1]))
        self.check(dict(req,attachments=req['attachments']*2))
        for change in (dict(pages=True),dict(pages=2),dict(recipient='R2'),dict(name='changed')):
            case=deepcopy(req)
            case['attachments'][0].update(change)
            self.check(case)

    def test_subject_and_provenance(self):
        for change in (dict(subject_id='R2'),dict(start=False),dict(version='v2'),dict(quote='new'),
                       dict(conflicts=['unresolved']),dict(slot='signature'),dict(sha256='a'*64)):
            req=example()
            req['facts'][1].update(change)
            self.check(req)
        for change in (dict(status='superseded'),dict(matter_id='SYN-002'),dict(text='altered')):
            req=example()
            req['documents'][0].update(change)
            self.check(req)
        for code in forms.SINGLE:
            req=candidate(forms.catalogue()[code])
            self.check(dict(req,subject_ids=['R1','R2']))

    def test_edition_and_registry(self):
        req=example()
        edition=comparison(forms.catalogue()['N208'])
        self.check(dict(req,edition=dict(edition,as_of='2026-12-25')))
        for change in (dict(superseded_by='v2'),dict(rights='pending'),dict(status='withdrawn'),
                       dict(status='stale'),dict(attachment_url='https://untrusted.invalid')):
            row=dict(edition['reference'],**change)
            self.check(dict(req,edition=dict(edition,reference=row,observed=row)))
        with patch.object(forms,'INDEX_SHA256','0'*64):
            self.check(req)

    def test_unknown_fields_or_actions(self):
        req=example()
        for change in (dict(form_id='UNKNOWN'),dict(verified=True),dict(synthetic=1),
                       dict(submit=True),dict(hold=False),dict(facts=[]),dict(edition={})):
            self.check(dict(req,**change))
