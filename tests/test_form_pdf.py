import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from src import form_audit as audit, form_pdf as pdf


class OfficialDraftTests(TestCase):
    def test_all_examples_and_mappings(self):
        specs = pdf.registry()
        self.assertEqual(set(specs),set(pdf.catalogue())-{'COMP1'})
        self.assertEqual(sum(len(v['fields']) for v in specs.values()),181)
        for code, spec in specs.items():
            with self.subTest(code=code):
                self.assertRegex(spec['url'],'^'+audit.ASSET+'$')
                self.assertRegex(spec['sha256'],'^[a-f0-9]{64}$')
                self.assertEqual(set(pdf.project(pdf.example(code),spec)),set(spec['fields']))
                names = set()
                for page,name,(x,y,u,v) in spec['fields'].values():
                    self.assertTrue(0<=page<spec['pages'] and 0<=x<u and 0<=y<v)
                    self.assertNotIn(name,names)
                    names.add(name)

    def test_form_scope_and_supplemental_sources(self):
        req = pdf.example('N119')
        spec = pdf.registry()['N119']
        for change in [dict(pdf_territory='Wales'),dict(synthetic=False),
                       dict(facts=[]),dict(pdf_fields={'signature':{}})]:
            with self.assertRaises(ValueError):
                pdf.project(dict(req,**change),spec)
        for change in [dict(start=True),dict(start=2),dict(version='v2'),dict(quote='altered'),
                       dict(sha256='1'*64),dict(conflicts=['disputed'])]:
            broken = pdf.example('N119')
            broken['pdf_fields']['court'].update(change)
            with self.assertRaises(ValueError):
                pdf.project(broken,spec)

    def test_offline_projection_no_override(self):
        req = pdf.example('N208')
        spec = pdf.registry()['N208']
        self.assertEqual(pdf.project(req,spec)['defendant'],'Afon Example Cyf\nSiân Ffug')
        with self.assertRaises(ValueError):
            pdf.project(dict(req,pdf_fields={'court':{}}),spec)
        with patch.object(audit,'fetch',side_effect=AssertionError):
            with self.assertRaises(ValueError):
                pdf.populate(req,b'wrong edition')

    def test_link_and_edition_drift(self):
        spec = pdf.registry()['N208']
        link = ('<a href="'+spec['url']+'">English</a>').encode()
        for page in [b'',link]:
            with patch.object(audit,'fetch',side_effect=[page,b'changed']) as fetch:
                with self.assertRaises(ValueError):
                    audit.blank('N208',spec)
                self.assertEqual(fetch.call_count,2 if page else 1)
        with self.assertRaises(ValueError):
            audit.fetch('https://example.com/blank.pdf',audit.ASSET)

    def test_private_no_overwrite(self):
        with TemporaryDirectory() as directory:
            pdf.save(directory,'draft.pdf',b'one')
            with self.assertRaises(FileExistsError):
                pdf.save(directory,'draft.pdf',b'two')
            self.assertEqual((Path(directory)/'draft.pdf').read_bytes(),b'one')

    @skipUnless(importlib.util.find_spec('pymupdf') and
                                      importlib.util.find_spec('pypdf'),'optional PDF libraries')
    def test_visible_round_trip_bounds_and_wrong_position(self):
        import pymupdf as fitz
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((20,25),'Original')
            w = fitz.Widget()
            w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
            w.field_name = 'court'
            w.rect = fitz.Rect(20,50,170,80)
            page.add_widget(w)
            raw = doc.tobytes()
        spec = dict(sha256=pdf.checksum(raw),pages=1)
        box = [20,50,170,80]
        output = pdf.render(raw,spec,{'court':(0,box,'Example')})
        self.assertNotEqual(raw,output)
        for value in ['x'*100,'line\nbreak','',chr(0),'中']:
            with self.assertRaises(ValueError):
                pdf.render(raw,spec,{'court':(0,box,value)})
        with self.assertRaises(ValueError):
            pdf.render(raw,spec,{'court':(0,[21,50,170,80],'Example')})

    def test_review_bound_to_values_and_edition(self):
        from test_practice_workflow import fixture
        from src.practice_pack import preview
        from src.practice_workflow import plan, binding
        from src.review_service import digest
        request = pdf.example('N244')
        route = request['workflow']
        workflow = fixture(route,product='N244')
        review = next(r for r in workflow['reviews'] if r['check_id'].endswith('.product_selection'))
        doc = next(d for d in workflow['documents'] if d['check_id']==review['check_id'])
        review['basis'] += ' product-sha256=' + digest(request)
        review['binding'] = binding(workflow,review,doc,plan(route))
        pack = preview(request,[workflow])
        self.assertIn('application',pack['preview']['pdf_projection'])
        previous = pack['pack_sha256']
        with patch.object(pdf,'render',return_value=b'draft') as renderer:
            _,report = pdf.populate(request,b'blank',workflows=[workflow],previous=previous)
            self.assertEqual(report['pack_sha256'],previous)
            for old,flows in [(previous,[]),('stale',[workflow]),(None,[workflow])]:
                with self.assertRaises(ValueError):
                    pdf.populate(request,b'blank',workflows=flows,previous=old)
            request['pdf_fields'].pop('court')
            with self.assertRaises(ValueError):
                pdf.populate(request,b'blank',workflows=[workflow],previous=previous)
            renderer.assert_called_once()
