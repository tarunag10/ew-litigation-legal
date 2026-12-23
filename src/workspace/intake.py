"""Immutable fictional exhibits inside the existing bounded case revision."""
import base64
from datetime import date
import os
from pathlib import Path
import re
import stat

from ..review_service import digest, canonical_bytes
from ..json_input import MAX_BYTES
from .extract import extract, checksum, require

FORMATS = {'.txt':'text','.pdf':'pdf','.docx':'docx','.eml':'eml'}
MAX_SOURCE = 1_048_576


def source(path, *, limit=MAX_SOURCE):
    path = Path(path).absolute()
    require(not any(p.is_symlink() for p in (path,*path.parents) if str(p) not in ('/tmp','/var')))
    require(stat.S_ISREG(path.lstat().st_mode))
    fd = os.open(path,os.O_RDONLY | getattr(os,'O_NOFOLLOW',0) | getattr(os,'O_NONBLOCK',0))
    with os.fdopen(fd,'rb') as stream:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and 0<info.st_size<=limit)
        raw = stream.read(limit+1)
        require(len(raw)==info.st_size)
    return raw


def metadata(options):
    fields = {'document_id','version','origin','received','privilege','expected'}
    require(isinstance(options,dict) and fields<=options.keys()<=fields|{'ocr','replaces','translation'})
    for key in ('document_id','version','replaces'):
        if key in options:
            require(isinstance(options[key],str) and re.fullmatch('[a-zA-Z0-9_.-]{1,80}',options[key]))
    require(options['privilege'] in ('internal','privileged','unknown'))
    require(isinstance(options['origin'],str) and options['origin'].isprintable()
            and 0<len(options['origin'].strip())<=200)
    require(isinstance(options['received'],str) and date.fromisoformat(options['received']).isoformat()==options['received'])
    require(options['expected'] is None or type(options['expected']) is int and 1<=options['expected']<=100)
    require(all(type(options.get(k,False)) is bool for k in ('ocr','translation')))


def documents(case):
    return case['graph']['matter']['documents']


def build(mid,raw,kind,options):
    metadata(options)
    texts,gaps,parts,ocr,engine = extract(raw,kind,options.get('ocr',False))
    if options['expected'] is None:
        gaps.append('unknown_page_count')
    elif options['expected']!=len(texts):
        gaps.append('page_count_mismatch')
    if options.get('translation'):
        gaps.append('translation_required')
    if options['privilege']!='internal':
        gaps.append('restricted_access')
    locations = []
    for i,text in enumerate(texts,1):
        if not text.strip():
            gaps.append('page_unreadable')
        locations.append(dict(locator='page '+str(i),text=text,
                              coverage='partial' if text.strip() else 'unreadable'))
    manifest = dict(options=options,engine=engine,gaps=sorted(set(gaps)),attachments=parts,
                    page_hashes=[checksum(t.encode()) for t in texts],ocr=ocr,size=len(raw))
    text = '\f'.join(texts)
    return dict(id=options['document_id'],version=options['version'],matter_id=mid,
                superseded=False,status='partial',text=text,text_sha256=checksum(text.encode()),
                source_format=kind,source_sha256=checksum(raw),source_base64=base64.b64encode(raw).decode(),
                locations=locations,locations_complete=False,intake=manifest)


def validate(doc,mid):
    m = doc['intake']
    require(isinstance(m,dict) and set(m)=={'options','engine','gaps','attachments','page_hashes','ocr','size'})
    options = m['options']
    metadata(options)
    require(isinstance(doc.get('text'),str) and isinstance(doc.get('source_format'),str))
    require(doc['matter_id']==mid and doc['id']==options['document_id'] and doc['version']==options['version']
            and doc['source_format'] in FORMATS.values() and doc['status']=='partial'
            and type(doc['superseded']) is bool and doc['locations_complete'] is False)
    require(isinstance(doc['source_base64'],str) and len(doc['source_base64'])<=1_398_104)
    raw = base64.b64decode(doc['source_base64'],validate=True)
    require(0<len(raw)<=MAX_SOURCE and len(raw)==m['size'] and checksum(raw)==doc['source_sha256'])
    locations = doc['locations']
    require(isinstance(locations,list) and 0<len(locations)<=100 and all(isinstance(p,dict) for p in locations))
    texts = [page['text'] for page in locations]
    require(all(isinstance(t,str) for t in texts) and doc['text']=='\f'.join(texts)
            and doc['text_sha256']==checksum(doc['text'].encode())
            and m['page_hashes']==[checksum(t.encode()) for t in texts])
    for n,page in enumerate(locations,1):
        require(page['locator']=='page '+str(n) and page['coverage']==('partial' if page['text'].strip() else 'unreadable'))
    require(type(m['size']) is int and len(texts)<=100)
    require(isinstance(m['gaps'],list) and all(isinstance(g,str) for g in m['gaps'])
            and isinstance(m['engine'],str) and isinstance(m['attachments'],list) and isinstance(m['ocr'],dict))
    for part in m['attachments']:
        require(isinstance(part,dict) and set(part)=={'index','media_type','size','sha256'}
                and type(part['index']) is int and type(part['size']) is int
                and isinstance(part['media_type'],str) and re.fullmatch('[0-9a-f]{64}',part['sha256']))
    require(set(m['ocr'])==({str(n+1) for n in range(len(texts))} if options.get('ocr') else set()))
    for entry in m['ocr'].values():
        require(isinstance(entry,dict) and isinstance(entry['text'],str)
                and checksum(entry['text'].encode())==entry['text_sha256']
                and 0<=entry['minimum_confidence']<=100)
    if doc['source_format']=='text':
        require(raw.decode()==doc['text'])


def preserve(before,after):
    """Generic revision imports may not replace, delete or reactivate an exhibit."""
    history = before.get('exhibit_reviews',[])
    require(after.get('exhibit_reviews',[])[:len(history)]==history)
    current = {d['id']:d for d in documents(after)}
    linked = {d['intake']['options']['replaces'] for d in current.values()
              if 'intake' in d and 'replaces' in d['intake']['options']}
    for key in linked:
        require(key in current and current[key]['superseded'] is True)
    for old in documents(before):
        if old['id'] in linked:
            require(current[old['id']]==dict(old,superseded=True))
        if 'intake' in old:
            new = current.get(old['id'])
            require(new and (new==old or (not old['superseded'] and new==dict(old,superseded=True)
                    and any(d.get('intake',{}).get('options',{}).get('replaces')==old['id']
                            for d in current.values()))))


def ingest(store,mid,base,request_id,path,options):
    metadata(options)
    case = store.read(mid,base)
    docs = documents(case)
    existing = {d['id']:d for d in docs}
    require(options['document_id'] not in existing)
    if 'replaces' in options:
        previous = existing[options['replaces']]
        require(previous.get('superseded') is False and options['version']!=previous['version'])
        previous['superseded'] = True
    kind = FORMATS.get(Path(path).suffix.lower())
    require(kind and (kind=='pdf' or not options.get('ocr')))
    raw = source(path)
    require(checksum(raw) not in {doc.get('source_sha256') for doc in docs})
    item = build(mid,raw,kind,options)
    docs.append(item)
    require(len(canonical_bytes(case))<=MAX_BYTES)
    receipt = store._commit(case,base=base,request_id=request_id,intake_id=item['id'])
    return dict(receipt,document_id=item['id'],source_sha256=item['source_sha256'],
                gaps=item['intake']['gaps'],review_required=True)


def inventory(case):
    rows = []
    for doc in documents(case):
        if 'intake' not in doc:
            continue
        validate(doc,case['graph']['matter']['matter_id'])
        m = doc['intake']
        rows.append(dict(document_id=doc['id'],version=doc['version'],superseded=doc['superseded'],
                         source_sha256=doc['source_sha256'],format=doc['source_format'],
                         expected=m['options']['expected'],privilege=m['options']['privilege'],
                         replaces=m['options'].get('replaces'),received=m['options']['received'],
                         pages=[dict(number=i+1,coverage=p['coverage'],text_sha256=m['page_hashes'][i],
                                     ocr_confidence=m['ocr'].get(str(i+1),{}).get('minimum_confidence'))
                                for i,p in enumerate(doc['locations'])],
                         attachments=m['attachments'],engine=m['engine'],gaps=m['gaps']))
    return rows


def passage(case,key,page,layer,*,historical=False):
    doc = next((d for d in documents(case) if d['id']==key),None)
    require(doc and 'intake' in doc and (historical or not doc['superseded']) and layer in ('native','ocr'))
    mid = case['graph']['matter']['matter_id']
    validate(doc,mid)
    require(doc['intake']['options']['privilege']=='internal')
    require(type(page) is int and 1<=page<=len(doc['locations']))
    text = (doc['locations'][page-1] if layer=='native' else doc['intake']['ocr'][str(page)])['text']
    return text,dict(matter_id=mid,document_id=key,version=doc['version'],page=page,layer=layer,
                     source_sha256=doc['source_sha256'],text_sha256=checksum(text.encode()),
                     extraction_sha256=digest(doc['intake']))


def search(case,query):
    require(isinstance(query,str) and query.strip() and 0<len(query)<=500)
    hits = []
    for row in inventory(case):
        if row['superseded'] or row['privilege']!='internal':
            continue
        for page in row['pages']:
            for layer in (['native','ocr'] if page['ocr_confidence'] is not None else ['native']):
                text,ref = passage(case,row['document_id'],page['number'],layer)
                start = text.find(query)
                while start>=0:
                    if len(hits)>=100:
                        return dict(hits=hits,truncated=True)
                    hits.append(dict(ref,start=start,end=start+len(query),quote=query))
                    start = text.find(query,start+1)
    return dict(hits=hits,truncated=False)


def resolve(case,anchor,*,historical=False):
    text,ref = passage(case,anchor['document_id'],anchor['page'],anchor['layer'],historical=historical)
    start,end = anchor['start'],anchor['end']
    require(type(start) is int and type(end) is int and 0<=start<end<=len(text) and end-start<=500)
    require(anchor==dict(ref,start=start,end=end,quote=text[start:end]) and anchor['quote'].strip())
    return dict(anchor=anchor,anchor_id=digest(anchor),excerpt=text[max(0,start-80):end+80],
                status='human_review_required',decision=None)


def reviews(case):
    """Revalidate both sides. Prior records remain visible when a source is retired."""
    history = case.get('exhibit_reviews',[])
    require(isinstance(history,list) and len(history)<=128)
    results = {}
    current = {d['id']:d for d in documents(case)}
    for row in history:
        require(isinstance(row,dict) and set(row)=={'actor','reason','outcome','anchors','supersedes'})
        for key in ('actor','reason'):
            require(isinstance(row[key],str) and row[key].strip() and row[key].isprintable() and len(row[key])<=500)
        anchors = row['anchors']
        prior = row['supersedes']
        require(row['outcome'] in ('checked','uncertain','conflict') and isinstance(anchors,list))
        if prior is None:
            require(len(anchors)==(2 if row['outcome']=='conflict' else 1))
        else:
            # A recheck must preserve both sides of a dispute, even after resolution.
            require(isinstance(prior,str) and prior in results and results[prior]['state']!='superseded')
            require(results[prior]['anchors']==anchors)
            require(row['outcome']!='conflict' or len(anchors)==2)
        require(len(set(map(digest,anchors)))==len(anchors))
        stale = False
        for anchor in anchors:
            require(isinstance(anchor,dict))
            doc = current[anchor['document_id']]
            stale |= doc['superseded']
            resolve(case,anchor,historical=True)
        if prior is not None:
            results[prior]['state']='superseded'
        key = digest(row)
        require(key not in results)
        results[key] = dict(row,id=key,state='stale' if stale else row['outcome'],
                            trust='local_attestation',decision=None)
    return list(results.values())


def annotate(store,mid,base,request_id,record):
    case = store.read(mid,base)
    case.setdefault('exhibit_reviews',[]).append(record)
    result = reviews(case)[-1]
    require(result['state']!='stale')
    return dict(store.save(case,base=base,request_id=request_id),review_id=result['id'])
