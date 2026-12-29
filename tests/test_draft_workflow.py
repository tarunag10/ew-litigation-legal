from pathlib import Path
import unittest

from src.draft_workflow import ROOT, binding, catalogue, example, render
from src.json_input import load_file

REPO = Path(__file__).resolve().parents[1]


class DraftTests(unittest.TestCase):
    def test_every_template_and_route(self):
        specs = catalogue()
        expected = load_file(ROOT/'expected.json')
        routes = load_file(REPO/'knowledge/workflows/practice.json')['workflows']
        self.assertEqual(set(specs), {f'D{n:02}' for n in range(1,61)})
        for key, spec in specs.items():
            with self.subTest(template_id=key):
                self.assertEqual(spec['workflows'], [k for k,v in routes.items() if key in v['products']])
                for workflow in spec['workflows']:
                    request = example(key,workflow)
                    preview = render(request)
                    self.assertEqual(preview['status'],'provisional_human_review_required')
                    self.assertEqual(preview['text_sha256'],expected[key])
                    self.assertEqual(render(request), preview)
                    self.assertFalse(preview['release_authorised'])
                    self.assertEqual([p['section'] for p in preview['provenance']],spec['sections'])
                    self.assertNotIn('fictional-reviewer',preview['text'])
                    request['reviews']['checks']['template_control'] = False
                    self.assertIn(spec['control'],self.blocked(request))
                    del request['evidence'][spec['sections'][0]]
                    self.assertIn(spec['sections'][0],' '.join(self.blocked(request)))

    def blocked(self, req):
        result = render(req)
        self.assertEqual(result['status'],'blocked')
        self.assertFalse(result['release_authorised'])
        self.assertIsNone(result['text'])
        self.assertFalse(result['provenance'])
        self.assertTrue(result['blockers'])
        return result['blockers']

    def test_adverse_documents(self):
        for change in (dict(version='2'),dict(current=1),dict(matter_id='OTHER'),
                       dict(audience='team'),dict(recipient='Morgan'),dict(date='2027-01-01'),
                       dict(locator='paragraph 1'),dict(text='changed'),dict(clearance='restricted'),
                       dict(type='legal_assertion'),dict(type='attributed'),dict(extra='forbidden')):
            req = example('D55')
            req['evidence']['neutral context'].update(change)
            req['reviews']['binding']=binding(req)
            self.blocked(req)

    def test_access_and_stale_decisions(self):
        req = example('D55')
        for change in (dict(workflow='W02'),dict(actor='client'),dict(release=True),
                       dict(audience='court'),dict(template_sha256='0'*64),dict(synthetic=1),
                       dict(conflicts=['unresolved']),dict(reviews={}),dict(as_of='2026-12-28')):
            self.blocked(dict(req,**change))
        req['evidence']['neutral context'].update(type='attributed',attribution='Alex')
        self.blocked(req)
        req['reviews']['binding']=binding(req)
        self.assertIn('According to Alex',render(req)['text'])

    def test_fictional_letter(self):
        request = load_file(REPO/'examples/draft-synthetic.json')
        self.assertEqual(request,example('D55'))
        text = render(request)['text']
        self.assertIn('Dear Alex,',text)
        self.assertIn('Exhibit B',text)
        self.assertNotIn('2027',text)
        self.assertNotIn('SYN-RECORD',text)
        self.assertNotIn('delivery account',render(example('D03'))['text'])
