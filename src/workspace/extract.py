"""Local parsers for bounded fictional exhibits. Never follow document links."""
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PurePosixPath
import re
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

MAX_TEXT = 160000
MAX_PAGES = 100


def require(ok):
    if not ok:
        raise ValueError('unsupported or oversized source')


def checksum(data):
    return sha256(data).hexdigest()


def word(raw):
    gaps = ['logical_sections_only']
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(0<len(entries)<=200 and sum(e.file_size for e in entries)<=4_000_000)
        seen = set()
        for e in entries:
            name = e.filename.lower()
            require(name not in seen and not e.flag_bits & 1 and not name.startswith('/')
                    and '..' not in PurePosixPath(name).parts and '\\' not in name
                    and ':' not in name and not name.endswith(('.bin','.exe','.vba'))
                    and e.file_size<=max(65536,100*e.compress_size))
            seen.add(name)
            if name.endswith(('.xml','.rels')):
                data = archive.read(e)
                require(b'\0' not in data and b'<!DOCTYPE' not in data.upper()
                        and b'<!ENTITY' not in data.upper())
                data.decode('utf-8')
                if name.endswith('.rels'):
                    for link in ET.fromstring(data):
                        require(link.get('TargetMode','Internal')=='Internal'
                                and not re.match(r'^(?:[a-z]+:|//)',link.get('Target',''),re.I))
            if name.startswith(('word/media/','word/header','word/footer','word/comments','word/footnotes',
                                'word/endnotes','word/embeddings')):
                gaps.append('additional_parts')
        root = ET.fromstring(archive.read('word/document.xml'))
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    require(root.tag==w+'document' and root.find(w+'body') is not None)
    lines = []
    for node in root.iter():
        if node.tag in {w+x for x in ('ins','del','delText','moveFrom','moveTo')}:
            gaps.append('tracked_changes')
        if node.tag in {w+x for x in ('vanish','webHidden','instrText','fldSimple','drawing','object','altChunk')}:
            gaps.append('hidden_or_dynamic_content')
        if node.tag==w+'tbl':
            gaps.append('table_layout_review')
        if node.tag==w+'p':
            chunks = []
            for child in node.iter():
                if child.tag==w+'delText':
                    chunks.append('[Deleted: '+(child.text or '')+']')
                elif child.tag==w+'t':
                    chunks.append(child.text or '')
                elif child.tag in (w+'tab',w+'br'):
                    chunks.append(' ')
            lines.append(''.join(chunks))
    return ['\n'.join(lines)],gaps,[]


def mail(raw):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    require(msg.get('From') and (msg.get('To') or msg.get('Date')))
    gaps, attachments, bodies = ['email_headers_review'],[],[]

    def visit(part,depth):
        require(depth<=8 and not part.defects)
        if part.get_filename() or part.get_content_disposition()=='attachment':
            payload = part.get_payload(decode=True)
            require(isinstance(payload,bytes) and not part.defects)
            attachments.append(dict(index=len(attachments)+1,media_type=part.get_content_type(),
                                    size=len(payload),sha256=checksum(payload)))
            gaps.append('attachment_review')
        elif part.get_content_type()=='text/plain':
            bodies.append(part.get_content(errors='strict'))
            require(not part.defects)
        elif part.get_content_maintype()=='multipart':
            for child in part.iter_parts():
                visit(child,depth+1)
        else:
            gaps.append('omitted_mime_content')
        require(len(bodies)+len(attachments)<=100)

    visit(msg,0)
    return ['\n'.join(bodies)],gaps,attachments


def recognise(image):
    result = subprocess.run(['tesseract','stdin','stdout','-l','eng','tsv'],input=image,
                            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,check=True)
    require(len(result.stdout)<=2_000_000)
    words, scores = [],[]
    for line in result.stdout.decode().splitlines()[1:]:
        cells = line.split('\t',11)
        if len(cells)==12 and cells[0]=='5' and cells[11].strip():
            score = float(cells[10])
            require(0<=score<=100)
            words.append(cells[11])
            scores.append(score)
    text = ' '.join(words)
    require(len(text)<=MAX_TEXT)
    return dict(text=text,minimum_confidence=min(scores,default=0),image_sha256=checksum(image),
                text_sha256=checksum(text.encode()),engine='tesseract-eng')


def pdf(raw,ocr):
    import pymupdf as fitz
    import pypdf
    reader = pypdf.PdfReader(BytesIO(raw),strict=True)
    require(not reader.is_encrypted and 0<len(reader.pages)<=MAX_PAGES)
    root = reader.trailer['/Root']
    require(not any(key in root for key in ('/OpenAction','/AA','/Names')))
    pages, gaps, derivatives = [],['visual_review'],{}
    with fitz.open(stream=raw,filetype='pdf') as doc:
        require(not doc.needs_pass and len(doc)==len(reader.pages) and not doc.embfile_count())
        for i,page in enumerate(doc):
            require(0<page.rect.width<=2500 and 0<page.rect.height<=2500)
            if page.cropbox!=page.mediabox:
                gaps.append('cropped_page')
            if page.get_images() or page.first_widget or page.first_annot:
                gaps.append('non_text_content')
            require('/AA' not in reader.pages[i])
            native = reader.pages[i].extract_text() or ''
            pages.append(native)
            if ocr:
                require(len(doc)<=12 and page.rect.width*page.rect.height<=3_000_000)
                image = page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes('png')
                data = recognise(image)
                derivatives[str(i+1)] = data
                gaps.append('ocr_review')
                if data['minimum_confidence']<85:
                    gaps.append('low_confidence')
                if native.strip() and ' '.join(native.split())!=data['text']:
                    gaps.append('ocr_conflict')
    return pages,gaps,[],derivatives,'pypdf-'+pypdf.__version__+'/PyMuPDF-'+fitz.VersionBind


def parse(raw,kind,ocr):
    if kind=='pdf':
        return pdf(raw,ocr)
    require(not ocr)
    if kind=='text':
        require(b'\0' not in raw)
        return raw.decode('utf-8').split('\f'),[],[],{},'utf-8'
    pages,gaps,parts = {'docx':word,'eml':mail}[kind](raw)
    return pages,gaps,parts,{},kind+'-stdlib-v1'


def extract(raw,kind,ocr):
    # Keep parser failures and output away from the workspace and terminal.
    try:
        result = subprocess.run([sys.executable,'-I',__file__,kind,'yes' if ocr else 'no'],
                                input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                timeout=90 if ocr else 20,check=True)
        require(len(result.stdout)<=1_500_000)
        return json.loads(result.stdout)
    except (OSError,subprocess.SubprocessError,ValueError) as exc:
        raise ValueError('local extraction failed') from exc


if __name__=='__main__':
    if sys.platform.startswith('linux'):
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(20,22))
    data = sys.stdin.buffer.read(1_048_577)
    require(0<len(data)<=1_048_576)
    output = parse(data,sys.argv[1],sys.argv[2]=='yes')
    require(0<len(output[0])<=MAX_PAGES and sum(map(len,output[0]))<=MAX_TEXT)
    encoded = json.dumps(output,ensure_ascii=False).encode()
    require(len(encoded)<=1_500_000)
    sys.stdout.buffer.write(encoded)
