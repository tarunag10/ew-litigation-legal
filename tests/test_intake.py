import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.json_input import load_file
from src.workspace.repository import Workspace
from src.workspace import intake


class IntakeTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = Workspace.create(self.root/'db')
        self.case = load_file(Path(__file__).resolve().parents[1]/'examples/workspace-case-synthetic.json')
        self.mid = 'SYN-001'
        self.db.save(self.case,base=0,request_id='seed')
        self.path = self.root/'fiction.txt'
        self.path.write_bytes('Siân 15 January\f\fSiân 16 January'.encode())

    def add(self,base=1,key='D02',**changes):
        options = dict(document_id=key,version='1',origin='Fictional bundle',received='2026-12-23',
                       privilege='internal',expected=4)
        return intake.ingest(self.db,self.mid,base,'load-'+key,self.path,dict(options,**changes))

    def test_original_and_incomplete_inventory(self):
        receipt = self.add()
        self.assertEqual(self.add(),receipt)
        doc = self.db.read(self.mid,2)['graph']['matter']['documents'][-1]
        self.assertEqual(base64.b64decode(doc['source_base64']),self.path.read_bytes())
        self.assertFalse(doc['locations_complete'])
        self.assertEqual(doc['locations'][1]['coverage'],'unreadable')
        self.assertIn('page_count_mismatch',doc['intake']['gaps'])
        self.assertIn('page_unreadable',doc['intake']['gaps'])

    def test_duplicate_and_unsafe_paths(self):
        self.add()
        with self.assertRaises(ValueError):
            self.add(2,'D03')
        real = self.path
        self.path = self.root/'link.txt'
        self.path.symlink_to(real)
        with self.assertRaises(ValueError):
            self.add(2,'D04')
        with self.assertRaises(ValueError):
            self.db.read(self.mid,3)

    def test_exact_search_and_wrong_matter_or_span(self):
        self.add()
        case = self.db.read(self.mid,2)
        a,b = intake.search(case,'Siân')['hits']
        self.assertEqual((a['page'],b['page'],a['end']),(1,3,4))
        self.assertIn('16 January',intake.resolve(case,b)['excerpt'])
        self.assertFalse(intake.search(case,'Sian')['hits'])
        for change in [dict(matter_id='x'),dict(start=False),dict(end=5),dict(page=999),
                       dict(version='2'),dict(quote='other'),dict(source_sha256='0'*64)]:
            with self.assertRaises(ValueError):
                intake.resolve(case,dict(a,**change))

    def test_conflicting_passages_and_replacement(self):
        self.add()
        case = self.db.read(self.mid,2)
        anchors = [intake.search(case,q)['hits'][0] for q in ['15 January','16 January']]
        review = dict(anchors=anchors,outcome='conflict',actor='Fictional',reason='Dates disagree',supersedes=None)
        intake.annotate(self.db,self.mid,2,'two-dates',review)
        self.assertIn('exhibit.conflict',{i['check_id'] for i in self.db.issues(self.mid,3)['issues']})
        self.path.write_bytes(b'Replacement order')
        self.add(3,'D03',version='2',replaces='D02',expected=1)
        new = self.db.read(self.mid,4)
        self.assertEqual(intake.reviews(new)[0]['state'],'stale')
        self.assertIn('exhibit_review',{i['subject_type'] for i in self.db.compare(self.mid,3,4)['stale']})
        self.assertFalse(intake.search(new,'Siân')['hits'])
        self.assertTrue(intake.resolve(case,anchors[0]))
        with self.assertRaises(ValueError):
            intake.resolve(new,anchors[0])
        with self.assertRaises(ValueError):
            intake.annotate(self.db,self.mid,4,'stale',dict(review,reason='reuse'))
        new.pop('exhibit_reviews')
        with self.assertRaises(ValueError):
            self.db.save(new,base=4,request_id='erase')

    def test_legacy_order_replacement_and_immutable_history(self):
        self.add(version='2',replaces='D01')
        changed = self.db.compare(self.mid,1,2)
        self.assertIn('E1',{i['subject_id'] for i in changed['stale']})
        case = self.db.read(self.mid,2)
        case['graph']['matter']['documents'][0]['superseded']=False
        with self.assertRaises(ValueError):
            self.db.save(case,base=2,request_id='reactivate')
        case = self.db.read(self.mid,2)
        case['graph']['matter']['documents'].pop()
        with self.assertRaises(ValueError):
            self.db.save(case,base=2,request_id='drop')

    def test_restricted_search_and_view(self):
        from src.workspace.app import detail,portfolio
        self.add(privilege='privileged')
        case = self.db.read(self.mid,2)
        self.assertEqual(intake.search(case,'Siân')['hits'],[])
        with self.assertRaises(ValueError):
            intake.passage(case,'D02',1,'native')
        screen = detail(self.db.path,portfolio(self.db.path)[0],'Evidence')
        self.assertIn('privileged',screen)
        self.assertNotIn('Siân',screen)

    def test_docx_changes_tables_and_external_relationship(self):
        from zipfile import ZipFile
        self.path = self.root/'test.docx'
        with ZipFile(self.path,'w') as z:
            z.writestr('word/document.xml','''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:body><w:tbl><w:tr><w:tc><w:p><w:del><w:r><w:delText>old</w:delText></w:r></w:del>
            <w:ins><w:r><w:t>new</w:t></w:r></w:ins></w:p></w:tc></w:tr></w:tbl></w:body></w:document>''')
        result = self.add(expected=None)
        self.assertTrue({'tracked_changes','table_layout_review'}<=set(result['gaps']))
        with ZipFile(self.path,'a') as z:
            z.writestr('word/_rels/document.xml.rels','<Relationships><Relationship TargetMode="External"/></Relationships>')
        with self.assertRaises(ValueError):
            self.add(2,'D03')

    def test_mime_parts_no_attachment_execution(self):
        from email.message import EmailMessage
        message = EmailMessage()
        message['From']='test@example.invalid'
        message['To']='recipient@example.invalid'
        message.set_content('Evidence attached')
        message.add_attachment(b'private body',maintype='application',subtype='octet-stream',filename='../bad')
        self.path = self.root/'letter.eml'
        self.path.write_bytes(message.as_bytes())
        self.add()
        case = self.db.read(self.mid,2)
        row = intake.inventory(case)[0]
        self.assertEqual(row['attachments'][0]['size'],12)
        self.assertIn('attachment_review',row['gaps'])
        self.assertFalse(intake.search(case,'private body')['hits'])
        self.assertFalse((self.root/'bad').exists())

    def test_invalid_inputs_do_not_advance_head(self):
        for option in (dict(expected=True),dict(ocr=True),dict(received='not-a-day'),dict(privilege='public')):
            with self.assertRaises(ValueError):
                self.add(**option)
        for raw in (b'', b'\xff', b'a'*(intake.MAX_SOURCE+1)):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.add()
        with self.assertRaises(ValueError):
            self.db.read(self.mid,2)

    def test_command_line(self):
        import json, subprocess, sys
        def run(*args):
            cmd = [sys.executable,'-m','src.workspace','--root',str(self.db.path.parent),*args]
            result = subprocess.run(cmd,text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stdout)
            return json.loads(result.stdout)
        request = self.root/'request.json'
        request.write_text(json.dumps(dict(document_id='D02',version='1',origin='Example',
                                          privilege='internal',received='2026-12-23',expected=3)))
        run('ingest',self.mid,'--base','1','--request-id','in','--source',str(self.path),'--input',str(request))
        self.assertEqual(run('inventory',self.mid,'--revision','2')['exhibits'][0]['document_id'],'D02')
        request.write_text(json.dumps({'query':'Siân'}))
        hit = run('search',self.mid,'--revision','2','--input',str(request))['hits'][0]
        request.write_text(json.dumps(hit))
        self.assertEqual(run('resolve',self.mid,'--revision','2','--input',str(request))['anchor'],hit)
        request.write_text(json.dumps(dict(actor='Example',reason='Fictional',outcome='checked',
                                           anchors=[hit],supersedes=None)))
        run('annotate',self.mid,'--base','2','--request-id','review','--input',str(request))

    def test_mixed_pdf_with_local_ocr(self):
        import shutil
        try:
            import pymupdf as fitz
            import pypdf  # noqa: F401 - optional dependency check
        except ImportError:
            self.skipTest('optional PDF dependencies')
        if not shutil.which('tesseract'):
            self.skipTest('optional Tesseract')
        self.path = self.root/'scan.pdf'
        with fitz.open() as doc:
            page = doc.new_page(width=440,height=160)
            page.insert_text((20,80),'Fictional order',fontsize=24)
            image = page.get_pixmap(matrix=fitz.Matrix(2,2)).tobytes('png')
            page = doc.new_page(width=440,height=160)
            page.insert_image(page.rect,stream=image)
            doc.save(str(self.path))
        result = self.add(expected=2,ocr=True)
        self.assertIn('page_unreadable',result['gaps'])
        case = self.db.read(self.mid,2)
        text,ref = intake.passage(case,'D02',2,'ocr')
        self.assertIn('order',text.lower())
        self.assertEqual(intake.passage(case,'D02',2,'native')[0].strip(),'')
        self.assertEqual(ref['layer'],'ocr')

    def test_review_supersession_and_injected_manifest(self):
        self.add()
        case = self.db.read(self.mid,2)
        anchors = [intake.search(case,'January')['hits'][0]]
        row = dict(actor='Reader',outcome='uncertain',anchors=anchors,reason='Needs comparison',supersedes=None)
        first = intake.annotate(self.db,self.mid,2,'initial',row)
        changed = dict(row,outcome='checked',reason='Compared the text',supersedes=first['review_id'])
        intake.annotate(self.db,self.mid,3,'followup',changed)
        self.assertEqual([r['state'] for r in intake.reviews(self.db.read(self.mid,4))],['superseded','checked'])
        with self.assertRaises(ValueError):
            intake.annotate(self.db,self.mid,4,'reuse',dict(changed,reason='Override'))
        other = Workspace.create(self.root/'other')
        with self.assertRaises(ValueError):
            other.save(case,base=0,request_id='inject')

    def test_repeated_spans_and_bounds(self):
        self.path.write_text('aaa'+' order'*105)
        self.add(expected=1)
        case = self.db.read(self.mid,2)
        self.assertEqual([a['start'] for a in intake.search(case,'aa')['hits']],[0,1])
        result = intake.search(case,'order')
        self.assertTrue(result['truncated'])
        self.assertEqual(len(result['hits']),100)

    def test_disallowed_archive_entries(self):
        from zipfile import ZipFile
        self.path = self.root/'unsafe.docx'
        for name in ('../outside','word/vbaProject.bin'):
            with ZipFile(self.path,'w') as z:
                z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>')
                z.writestr(name,b'empty')
            with self.assertRaises(ValueError):
                self.add()
        with self.assertRaises(ValueError):
            self.db.read(self.mid,2)

    def test_checked_pair_retires_only_its_conflict(self):
        self.add()
        anchors = intake.search(self.db.read(self.mid,2),'January')['hits']
        row = dict(anchors=anchors,outcome='conflict',actor='Reader',reason='Two dates',supersedes=None)
        saved = intake.annotate(self.db,self.mid,2,'conflict',row)
        checked = dict(row,outcome='checked',reason='Separate hearings confirmed by reviewer',
                       supersedes=saved['review_id'])
        for bad in (anchors[:1],anchors[::-1],[anchors[1],anchors[1]]):
            with self.assertRaises(ValueError):
                intake.annotate(self.db,self.mid,3,'review',dict(checked,anchors=bad))
        intake.annotate(self.db,self.mid,3,'review',checked)
        case = self.db.read(self.mid,4)
        self.assertEqual([i['state'] for i in intake.reviews(case)],['superseded','checked'])
        issue = next(i for i in self.db.issues(self.mid,4)['issues'] if i['check_id']=='exhibit.conflict')
        self.assertEqual(issue['state'],'retired')
        self.assertEqual(intake.reviews(self.db.read(self.mid,3))[0]['state'],'conflict')
        self.assertFalse(any('exhibit review required' in b for b in self.db.issues(self.mid,4)['blockers']))
        self.path.write_bytes(b'New hearing date')
        self.add(4,'D03',version='2',replaces='D02')
        self.assertEqual(intake.reviews(self.db.read(self.mid,5))[-1]['state'],'stale')
