"""Opt-in technical inspection. Only public registry URLs and blank forms."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
import re
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

from .form_workflow import catalogue

PUBLIC = r'https://www\.gov\.uk/government/publications/[a-zA-Z0-9-]+'
ASSET = r'https://assets\.publishing\.service\.gov\.uk/[A-Za-z0-9_.%/()+-]+\.pdf'


class Direct(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def fetch(url, pattern):
    if not re.fullmatch(pattern,url,re.I):
        raise ValueError('unregistered host')
    req = Request(url, headers={'User-Agent':'LitigationFormReview/1.0'})
    with build_opener(Direct()).open(req,timeout=15) as r:
        data = r.read(10_000_001)
        if len(data)>10_000_000 or r.status!=200 or r.geturl()!=url:
            raise ValueError('unexpected response')
        return data


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pdf = []

    def handle_starttag(self,tag,attrs):
        url = dict(attrs).get('href') or ''
        if tag=='a' and re.fullmatch(ASSET,url,re.I) and url not in self.pdf:
            self.pdf.append(url)


def attachments(page):
    links = Links()
    links.feed(page.decode())
    return links.pdf


def inspect(raw):
    import pymupdf as fitz
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw))
    with fitz.open(stream=raw,filetype='pdf') as doc:
        fields = []
        for page in doc:
            for w in page.widgets():
                if w.field_type_string=='Text':
                    fields.append([page.number, w.field_name, w.field_label or '',list(map(round,w.rect))])
        return dict(sha=sha256(raw).hexdigest(),pages=len(doc),encrypted=reader.is_encrypted,
                    fields=fields,count=len(reader.get_fields() or {}),permissions=doc.permissions)


def exercise(item):
    from .form_pdf import render
    from traceback import extract_tb
    code,spec = item
    try:
        raw = fetch(spec['url'],ASSET)
        values = {name:(page,rect,'Test '+str(i)) for i,(page,name,rect) in enumerate(spec['fields'].values())}
        render(raw,spec,values)
        return [code,'ok',len(values)]
    except Exception as e:
        return [code,type(e).__name__,[(line.name,line.lineno) for line in extract_tb(e.__traceback__)[-3:]]]


def main():
    from concurrent.futures import ThreadPoolExecutor
    from .form_pdf import MAP, load_file
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-network',action='store_true',required=True)
    parser.parse_args()
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=3) as pool:
        for result in pool.map(exercise,load_file(MAP).items()):
            print('CHECKDATA '+json.dumps(result),flush=True)


if __name__=='__main__':
    main()
