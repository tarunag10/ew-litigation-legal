"""Opt-in technical inspection. Only public registry URLs and blank forms."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler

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


def blank(code,spec):
    page = fetch(catalogue()[code]['url'],PUBLIC)
    if spec['url'] not in attachments(page):
        raise ValueError('publication changed')
    raw = fetch(spec['url'],ASSET)
    if sha256(raw).hexdigest()!=spec['sha256']:
        raise ValueError('different edition')
    return raw


def exercise(item):
    from .form_pdf import render, populate, load_file, MAP
    from traceback import extract_tb
    code,spec = item
    try:
        raw = blank(code,spec)
        values = {name:(page,rect,'Test '+str(i)) for i,(page,name,rect) in enumerate(spec['fields'].values())}
        render(raw,spec,values)
        if code=='N208':
            populate(load_file(MAP.parents[2]/'examples/form-N208.json'),raw)
        return [code,'ok',len(values)]
    except Exception as e:
        return [code,type(e).__name__,[(line.name,line.lineno) for line in extract_tb(e.__traceback__)[-3:]]]


def main():
    from .form_pdf import registry
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-network',action='store_true',required=True)
    parser.parse_args()
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(exercise,registry().items()))
        for result in results:
            print('CHECKDATA '+json.dumps(result),flush=True)
    if any(row[1]!='ok' for row in results):
        raise SystemExit(1)


if __name__=='__main__':
    main()
