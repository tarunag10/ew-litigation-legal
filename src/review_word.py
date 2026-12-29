"""Editable internal review copy, restricted to a rechecked draft pack."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo

from .json_input import load_file
from .practice_pack import preview
from .workspace.repository import _root, _private

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
TYPES = b'''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>'''
RELS = b'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''


def _word(text):
    """Write a minimal deterministic package with literal text and no dynamic fields."""
    document = ET.Element('w:document', {'xmlns:w':W})
    body = ET.SubElement(document,'w:body')
    lines = text.rstrip('\n').split('\n')
    for i,line in enumerate(lines):
        p = ET.SubElement(body,'w:p')
        props = ET.SubElement(p,'w:pPr')
        ET.SubElement(props,'w:spacing',{'w:after':'60'})
        run = ET.SubElement(p,'w:r')
        formatting = ET.SubElement(run,'w:rPr')
        ET.SubElement(formatting,'w:rFonts',{'w:ascii':'Arial','w:hAnsi':'Arial'})
        if not i:
            ET.SubElement(formatting,'w:b')
        ET.SubElement(formatting,'w:sz',{'w:val':'36' if not i else '32'})
        ET.SubElement(run,'w:t',{'xml:space':'preserve'}).text = line
    section = ET.SubElement(body,'w:sectPr')
    ET.SubElement(section,'w:pgSz',{'w:w':'11906','w:h':'16838'})
    ET.SubElement(section,'w:pgMar',{'w:'+k:'1440' for k in ('left','right','top','bottom')})
    buf = BytesIO()
    with ZipFile(buf,'w') as archive:
        for name, data in [('[Content_Types].xml',TYPES),('_rels/.rels',RELS),
                           ('word/document.xml',ET.tostring(document,encoding='utf-8',xml_declaration=True))]:
            archive.writestr(ZipInfo(name),data)
    with ZipFile(buf) as archive:
        xml = ET.fromstring(archive.read('word/document.xml'))
        if [node.text or '' for node in xml.iter('{'+W+'}t')] != lines:
            raise ValueError('document mismatch')
    return buf.getvalue()


def create(product, workflows, previous, destination):
    if not isinstance(previous,str) or 'template_id' not in product:
        raise ValueError('reviewed draft required')
    result = preview(product,workflows,previous=previous)
    if result['status'] != 'provisional_human_review_required':
        raise ValueError('recheck pack')
    doc = _word(result['preview']['text'])
    folder = _root(destination)
    if os.name != 'posix':
        raise ValueError('private POSIX storage required')
    folder.mkdir(mode=0o700)
    _private(folder)
    name = product['template_id']+'-internal-review.docx'
    path = folder/name
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as out:
        out.write(doc)
        out.flush()
        os.fsync(out.fileno())
    if path.read_bytes() != doc:
        raise ValueError('copy failed')
    return dict(filename=name, sha256=sha256(doc).hexdigest(), pack_sha256=previous,
                human_review_required=True, release_authorised=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('product')
    parser.add_argument('workflows', nargs='+')
    parser.add_argument('--previous',required=True)
    parser.add_argument('--destination',required=True)
    args = parser.parse_args()
    try:
        if len(args.workflows) > 32:
            raise ValueError
        result = create(load_file(args.product),[load_file(w) for w in args.workflows],
                        args.previous,args.destination)
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError):
        print('{"status":"blocked","error":"Recheck the draft pack and use a fresh private destination"}')
        return 1
    print(json.dumps(result,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
