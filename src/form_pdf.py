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
    import pymupdf as fitz
    require(0 < len(raw) <= LIMIT and checksum(raw)==spec['sha256'])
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
