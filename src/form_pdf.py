"""Populate selected existing text widgets in exact official PDF editions for private review."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path

from .form_workflow import prepare, catalogue
from .json_input import load_file
from .workspace.repository import _root, _private

MAP = Path(__file__).resolve().parents[1]/'knowledge/forms/pdf.json'
LIMIT = 10_000_000


def require(condition):
    if not condition:
        raise ValueError('edition or appearance mismatch')


def checksum(raw):
    return sha256(raw).hexdigest()


def compare_pixels(before, after, boxes):
    """Require visible changes inside each intended widget and identical surrounding ink."""
    import pymupdf as fitz
    require(before.rect == after.rect and not before.rotation and not after.rotation)
    require(0 < before.rect.width <= 1600 and 0 < before.rect.height <= 1800)
    a, b = [page.get_pixmap(colorspace=fitz.csRGB, alpha=False) for page in (before,after)]
    for box in boxes:
        area = (fitz.Rect(box) + (-1,-1,1,1)).irect & a.irect
        require(not area.is_empty)
        require(before.get_pixmap(clip=area).samples != after.get_pixmap(clip=area).samples)
    for box in boxes:
        area = (fitz.Rect(box) + (-1,-1,1,1)).irect & a.irect
        a.set_rect(area,(255,255,255))
        b.set_rect(area,(255,255,255))
    require(a.samples == b.samples)


def verify(raw, output, changes):
    import pymupdf as fitz
    from pypdf import PdfReader
    readers = [PdfReader(io.BytesIO(data)) for data in (raw,output)]
    require(len(readers[0].pages) == len(readers[1].pages))
    old, new = [r.get_fields() or {} for r in readers]
    require(old.keys() == new.keys() and changes.keys() <= old.keys())
    for name, field in old.items():
        require(new[name].get('/FT') == field.get('/FT'))
        if name in changes:
            require(field['/FT']=='/Tx' and not field.get('/V') and new[name]['/V']==changes[name][2])
        else:
            require(str(new[name].get('/V'))==str(field.get('/V')))
    with fitz.open(stream=raw,filetype='pdf') as a, fitz.open(stream=output,filetype='pdf') as b:
        require(len(a)==len(b)==len(readers[0].pages))
        for i in range(len(a)):
            compare_pixels(a[i],b[i],[box for page,box,_ in changes.values() if page==i])
        b.bake(annots=False,widgets=True)
        for page,box,value in changes.values():
            extracted = b[page].get_text('text',clip=fitz.Rect(box)+(-1,-1,1,1))
            require(' '.join(value.split()) in ' '.join(extracted.split()))


def render(raw, spec, values):
    require(0 < len(raw) <= LIMIT and checksum(raw)==spec["sha256"])
    import pymupdf as fitz
    changes = {}
    with fitz.open(stream=raw,filetype='pdf') as pdf:
        require(not pdf.needs_pass and len(pdf)==spec['pages'] and pdf.is_form_pdf)
        require(pdf.permissions & fitz.PDF_PERM_FORM)
        for name, (number, rect, value) in values.items():
            page = pdf[number]
            matches = [w for w in page.widgets() if w.field_name==name]
            require(len(matches)==1)
            w = matches[0]
            require(list(map(round,w.rect))==rect and w.field_type_string=='Text'
                    and not w.field_value and not (w.field_flags & 1))
            require(not w.text_maxlen or len(value)<=w.text_maxlen)
            require(value and len(value)<=2000 and all(c.isprintable() or c=='\n' for c in value))
            require(all(ord(c)<=255 or c in '‘’“”–—£' for c in value))
            multi = bool(w.field_flags & (1<<12))
            require(multi or '\n' not in value)
            require(all(fitz.get_text_length(line,fontname='helv',fontsize=10)<=w.rect.width-5
                        for line in value.split('\n')))
            require(w.rect.height >= (len(value.split('\n'))-1)*13+10)
            w.text_font = 'Helv'
            w.text_fontsize = 10
            w.field_value = value
            w.update()
            changes[name] = (number,tuple(w.rect),value)
        require(changes)
        output = pdf.tobytes()
    verify(raw,output,changes)
    return output


def automatic(code, rows):
    """Only unambiguous worksheet projections. Caption facts are never inferred from party position."""
    def lines(*slots):
        return '\n'.join(r['value'] for slot in slots for r in rows if r['slot']==slot)

    if code=='N208':
        return dict(court=lines('forum'), claimant=lines('applicant.name'),
                    defendant=lines('respondent.name'),
                    details=lines('question','statutory_basis','relief','evidence'))
    if code=='N210':
        return dict(claim_number=lines('issued_reference'),respondent=lines('respondent'))
    if code=='N215':
        return dict(exact_documents=lines('exact_documents'),recipient=lines('recipient'))
    if code=='N1':
        return dict(claimant=lines('claimants'),defendant=lines('defendants'))
    if code=='N244':
        return dict(application=lines('order_sought','reasons'))
    if code=='N293A':
        return dict(court=lines('court'))
    return {}


def project(request, spec):
    """Additional court captions use the same checked document versions and exact quotes."""
    from .form_workflow import inventory, text
    req = dict(request)
    captions = req.pop('pdf_fields',{})
    territory = req.pop("pdf_territory", None)
    require(territory in (None, "England", "Wales", "England and Wales"))
    if req["form_id"] in ("N5", "N119"):
        require(territory == "England")
    worksheet = prepare(req)
    require(worksheet['status']=='provisional_human_review_required')
    if req['edition'] is not None:
        edition = req['edition']['observed']
        require(edition["language"] == "en" and (not territory or edition["territory"] == territory))
        require(edition['attachment_sha256']==spec['sha256'] and edition['attachment_url']==spec['url'])
    docs = inventory(req)
    data = automatic(req['form_id'], worksheet['worksheet'])
    require(isinstance(captions,dict) and not (captions.keys() & data.keys()))
    for slot, ref in captions.items():
        require(slot in spec['fields'] and isinstance(ref,dict) and
                set(ref)=={'document','version','sha256','start','quote','conflicts'})
        doc = docs[ref['document']]
        require(ref['version']==doc['version'] and ref['sha256']==doc['sha256']
                and ref['conflicts']==[] and doc['subject_id'] is None
                and type(ref['start']) is int and ref['start']>=0 and text(ref['quote'])
                and doc['text'].startswith(ref['quote'],ref['start']))
        data[slot]=ref['quote']
    require(data and data.keys() <= spec['fields'].keys())
    return data


def registry():
    from .json_input import load_bytes
    raw = MAP.read_bytes()
    require(checksum(raw)=='caa1de82155c913ea60d1f0ab45c300aeb7c1dfd2a9b329fcfefb08c573462ae')
    return load_bytes(raw)


def populate(request, raw, *, workflows=None, previous=None):
    from .review_service import digest
    code = request['form_id']
    spec = registry()[code]
    data = project(request, spec)
    if workflows is not None or previous is not None:
        from .practice_pack import preview
        require(previous and workflows and 'pdf_fields' in request)
        pack = preview(request, workflows, previous=previous)
        require(pack['status']=='provisional_human_review_required'
                and pack['preview']['pdf_projection']==data
                and pack['preview']['pdf_map_sha256']==digest(spec))
    values = {}
    for key, value in data.items():
        page, name, rect = spec['fields'][key]
        values[name] = (page, rect, value)
    require(len(values)==len(data))
    output = render(raw, spec, values)
    report = dict(form_id=code, source=catalogue()[code]['url'], attachment=spec['url'],
                  attribution='Contains public sector information licensed under the Open Government Licence v3.0.',
                  blank_sha256=checksum(raw), draft_sha256=checksum(output), request_sha256=digest(request),
                  populated=sorted(data), unused_mappings=sorted(spec['fields'].keys()-data.keys()),
                  status='partial_synthetic_draft', filing_authorised=False,
                  review='Check all entries, remaining boxes, declarations and attachments manually.')
    if previous is not None:
        report['pack_sha256'] = previous
    return output, report


def save(destination, name, raw):
    directory = _root(destination)
    directory.mkdir(mode=0o700,exist_ok=True)
    _private(directory)
    path = directory/name
    fd = os.open(path,os.O_CREAT | os.O_EXCL | os.O_WRONLY,0o600)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw)
    except Exception:
        path.unlink(missing_ok=True)
        raise


def example(code):
    """Create a fully anchored fictional exercise for every mapped field."""
    from .form_workflow import slots
    profile = catalogue()[code]
    spec = registry()[code]
    if code=='N208':
        return load_file(MAP.parents[2]/'examples/form-N208.json')
    docs, facts, captions = [], [], {}
    subjects = ['R1']
    request = dict(form_id=code, workflow=profile['workflows'][0], matter_id='SYN-001',
                   synthetic=True, subject_ids=subjects, documents=docs, facts=facts,
                   hold=dict(form_id=code,triggered=False,review_ref='SYN-REVIEW'),
                   required_attachments=[], attachments=[], edition=None, pdf_fields=captions)
    if code in ('N5','N119'):
        request['pdf_territory']='England'

    def anchor(value,subject):
        doc = dict(id='D'+str(len(docs)),matter_id=request['matter_id'],version='v1',
                   status='current',subject_id=subject,text=value,sha256=checksum(value.encode()),pages=1)
        docs.append(doc)
        return dict(document=doc['id'],version='v1',sha256=doc['sha256'],start=0,quote=value,conflicts=[])

    for i,(slot,subject) in enumerate(slots(profile,subjects)):
        value = '2027-01-20' if slot=='date' else 'Test '+str(i+1)
        facts.append(dict(slot=slot,subject_id=subject,**anchor(value,subject)))
    if code=='N215':
        ref = next(f for f in facts if f['slot']=='exact_documents')
        row = {key:ref[key] for key in ('document','version','sha256')}
        row.update(recipient='R1',pages=1,name=ref['quote'])
        request.update(required_attachments=[row],attachments=[dict(row)])
    direct = automatic(code,[dict(slot=f['slot'],value=f['quote']) for f in facts])
    for key in spec['fields']:
        if key not in direct:
            captions[key] = anchor('Test '+str(len(docs)+1),None)
    return request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    sub = parser.add_subparsers(dest='command',required=True)
    sub.add_parser('list')
    sub.add_parser('example').add_argument('code')
    fetch = sub.add_parser('fetch',help='Check publisher link and download public blank only')
    fetch.add_argument('code')
    fill = sub.add_parser('fill',help='Offline draft using a local blank and synthetic worksheet')
    fill.add_argument('request')
    fill.add_argument('blank')
    fill.add_argument('--workflow',nargs='+')
    fill.add_argument('--previous')
    for command in (fetch,fill):
        command.add_argument('--destination',required=True)
    args = parser.parse_args()
    try:
        if args.command=='list':
            report = {code:list(spec['fields']) for code,spec in registry().items()}
        elif args.command=='example':
            report = example(args.code)
        elif args.command=='fetch':
            from .form_audit import blank
            spec = registry()[args.code]
            raw = blank(args.code,spec)
            name = args.code+'-blank.pdf'
            save(args.destination,name,raw)
            report = dict(file=name,sha256=checksum(raw),url=spec['url'])
        else:
            request = load_file(args.request)
            workflows = None
            if args.workflow:
                require(len(args.workflow)<=32)
                workflows = [load_file(path) for path in args.workflow]
            with Path(args.blank).open('rb') as stream:
                output, report = populate(request,stream.read(LIMIT+1),
                                          workflows=workflows,previous=args.previous)
            report['file'] = report['form_id']+'-review.pdf'
            save(args.destination,report['file'],output)
        print(json.dumps(report,indent=2))
    except FileExistsError:
        parser.error('Output already exists. Choose a fresh destination.')
    except ImportError:
        parser.error('Install requirements-pdf-test.txt for PDF rendering.')
    except Exception:
        parser.error('Check the public edition, worksheet, mapped values, space and destination. Worksheet mode remains available.')


if __name__=='__main__':
    main()
