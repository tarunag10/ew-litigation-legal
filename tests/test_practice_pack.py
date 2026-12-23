from pathlib import Path
from unittest import TestCase
from src import draft_workflow, form_workflow, practice_workflow
from src.json_input import load_file
from src.practice_pack import preview
from src.review_service import digest
from test_practice_workflow import fixture
from test_form_workflow import candidate

EXAMPLES = Path(__file__).resolve().parents[1]/'examples'


class CombinedTests(TestCase):
    def test_all_workflow_product_links(self):
        drafts, forms = draft_workflow.catalogue(), form_workflow.catalogue()
        seen = set()
        for i in range(1,20):
            workflow = f'W{i:02}'
            profile = practice_workflow.plan(workflow)
            for code in profile['products']:
                with self.subTest(workflow=workflow, code=code):
                    seen.add(code)
                    if code in forms:
                        self.assertIn(workflow,forms[code]['workflows'])
                        product = dict(candidate(forms[code]),workflow=workflow)
                    else:
                        product = draft_workflow.example(code,workflow)
                    req = fixture(workflow, product=code)
                    self.assertIsNone(preview(product,[req])['preview'])
                    review = next(r for r in req['reviews'] if r['check_id'].endswith('.product_selection'))
                    doc = next(d for d in req['documents'] if d['check_id']==review['check_id'])
                    review['basis'] += ' product-sha256=' + digest(product)
                    review['binding'] = practice_workflow.binding(req,review,doc,profile)
                    report = preview(product,[req])
                    self.assertEqual(report['status'],'provisional_human_review_required',report['blockers'])
                    self.assertFalse(report['external_action_authorised'])
                    self.assertIsNotNone(report['preview'])
                    self.assertIsNone(preview(product,[req],previous='0'*64)['preview'])
                    req['risks'] = ['outstanding']
                    self.assertIsNone(preview(product,[req])['preview'])
        self.assertEqual(seen,set(forms)|set(drafts))

    def test_example_and_substitution(self):
        req = load_file(EXAMPLES/'practice-workflow-synthetic.json')
        product = load_file(EXAMPLES/'draft-D05.json')
        report = preview(product,[req])
        self.assertIn('North Quay',report['preview']['text'])
        self.assertIsNone(preview(product,[req,req])['preview'])
        self.assertIsNone(preview(dict(product,matter_id='other'),[req])['preview'])
        self.assertEqual(preview(draft_workflow.example('D05'),[req])['blockers'],['product_binding_required'])

    def test_private_word_preview(self):
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        from src.review_word import create, W
        req = load_file(EXAMPLES/'practice-workflow-synthetic.json')
        product = load_file(EXAMPLES/'draft-D05.json')
        report = preview(product,[req])
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)/'preview'
            with self.assertRaises(ValueError):
                create(product,[req],'0'*64,dest)
            self.assertFalse(dest.exists())
            output = create(product,[req],report['pack_sha256'],dest)
            self.assertFalse(output['release_authorised'])
            with ZipFile(dest/output['filename']) as doc:
                self.assertEqual(len(doc.namelist()),3)
                self.assertNotIn(b'fictional-reviewer',doc.read('word/document.xml'))
                xml = ET.fromstring(doc.read('word/document.xml'))
                lines = [t.text or '' for t in xml.iter('{'+W+'}t')]
                self.assertEqual(lines,report['preview']['text'].splitlines())
            with self.assertRaises(FileExistsError):
                create(product,[req],report['pack_sha256'],dest)
