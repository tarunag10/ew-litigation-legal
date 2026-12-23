"""Rebuild review queues from immutable case revisions and local attestations."""
from datetime import date, datetime, timezone

from ..json_input import load_bytes
from ..review_changes import compare
from ..review_service import canonical_bytes, digest, report
from .repository import Conflict, Workspace

TABLE = """CREATE TABLE IF NOT EXISTS issue_event (
    matter_id TEXT NOT NULL, number INTEGER NOT NULL, seq INTEGER NOT NULL,
    payload BLOB NOT NULL, checksum TEXT NOT NULL,
    PRIMARY KEY(matter_id,number,seq),
    FOREIGN KEY(matter_id,number) REFERENCES revision(matter_id,number))"""
LIMIT = 256


def require(condition):
    if not condition:
        raise ValueError('invalid issue record')


def events(db, mid, number):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='issue_event'").fetchone():
        return []
    rows = db.execute('SELECT seq,payload,checksum FROM issue_event WHERE matter_id=? AND number=? '
                      'ORDER BY seq LIMIT ?', (mid,number,LIMIT+1))
    result = []
    for seq,raw,checksum in rows:
        require(seq==len(result)+1 and seq<=LIMIT and isinstance(raw,bytes) and len(raw)<=6000)
        event = load_bytes(raw)
        require(isinstance(event,dict) and digest(event)==checksum)
        result.append(event)
    return result


def insert(db, mid, number, seq, event):
    require(1<=seq<=LIMIT and len(canonical_bytes(event))<=6000)
    db.execute(TABLE)
    db.execute('INSERT INTO issue_event VALUES (?,?,?,?,?)',
               (mid,number,seq,canonical_bytes(event),digest(event)))


def _structural(case):
    for key,value in case['instructions'].items():
        if value is None:
            yield 'instruction.missing','instruction',key,'Obtain instructions and save a new revision'
    graph = case['graph']
    matter = graph['matter']
    if not graph['parties']:
        yield 'party.missing','context','parties','Establish party roles'
    if not matter['documents']:
        yield 'document.missing','context','documents','Obtain original evidence'
    if matter['route']=='unknown':
        yield 'route.unknown','context','route','Request a route assessment'
    if case.get('exhibit_reviews'):
        from .intake import reviews
        for row in reviews(case):
            if row['state'] in ('uncertain','conflict','stale'):
                yield 'exhibit.'+row['state'],'review',row['id'],'Compare original passages and recheck versions'
    for doc in matter['documents']:
        if 'intake' in doc:
            if not doc['superseded']:
                yield 'exhibit.coverage','document',doc['id'],'Inspect original, coverage and derivative gaps'
            continue
        if doc['status']!='available':
            yield 'document.incomplete','document',doc['id'],'Obtain a complete original'
    for authority in matter['authorities']:
        if authority['status']!='verified' or authority.get('checked_on')!=matter['as_of']:
            yield 'authority.review','authority',authority['id'],'Check current source and applicability'
    for finding in matter['findings']:
        if (finding['status']!='evidenced' or finding['severity']=='critical'
                or finding['urgency']!='normal'):
            yield 'finding.review','finding',finding['key'],'Reconcile the finding with its evidence'
    for event in graph['events']:
        if event['status']!='evidenced' or not event.get('date'):
            yield 'event.unresolved','event',event['id'],'Verify the event and date'
    for conflict in graph['conflicts']:
        yield 'conflict.review','conflict',conflict['id'],'Compare competing accounts with the originals'
    for action in graph['actions']:
        if action['status']!='human_reviewed':
            yield 'action.pending','action',action['id'],'Check progress and record a reviewed revision'
    for row in case['obligations']:
        yield 'obligation.review','obligation',row['id'],'Check obligation against the source event'
    if case['instructions']['urgent_dates']:
        yield 'urgent.review','instruction','urgent_dates','Review every supplied urgent date immediately'


def _advance(items, before, case, number, snapshot):
    mid = case['graph']['matter']['matter_id']
    active = {}
    for check,kind,key,action in _structural(case):
        identity = digest([mid,check,'review',kind,key])
        active[identity] = dict(issue_id=identity,check_id=check,task='review',severity='material',
                                subject_type=kind,subject_id=key,state='open',next_action=action,
                                dependency_digests={'snapshot':snapshot})
    if before:
        delta = compare(before,case)
        for row in delta['stale']:
            active[row['issue_id']] = row
        for change in delta['changes']:
            if change['change'] in ('removed','added'):
                key = digest([mid,'dependency.changed','review',change['subject_type'],change['subject_id']])
                if key in items:
                    if change['change']=='removed':
                        items[key]['state']='retired'
                    else:
                        row = dict(items[key],state='stale',owner_id=None,review_by=None,
                                   next_action='Recheck reintroduced subject',
                                   dependency=dict(subject_type=change['subject_type'],subject_id=change['subject_id']),
                                   dependency_digests=dict(before=None,after=change['after_sha256']))
                        active[key] = row
    for key,item in items.items():
        if item['check_id']!='dependency.changed' and key not in active:
            item['state']='retired'
    for key,row in active.items():
        prior = items.get(key,{})
        item = dict(matter_id=mid,owner_id=None,review_by=None,supporting_anchor_ids=[],
                    contrary_anchor_ids=[],rule_version_ids=[],last_event=None)
        item.update(row)
        item['last_event'] = prior.get('last_event')
        if prior.get('owner_id') and prior['state']!='retired':
            for field in ('owner_id','next_action','review_by'):
                item[field] = prior[field]
        items[key] = item
    matter = case['graph']['matter']
    sources = {('finding',r['key']):r for r in matter['findings']}
    sources.update({('event',r['id']):r for r in case['graph']['events']})
    rules = {r['id']:r['rule_version_id'] for r in matter['authorities'] if 'rule_version_id' in r}
    for item in items.values():
        source = sources.get((item['subject_type'],item['subject_id']))
        if source:
            item['supporting_anchor_ids'] = sorted(digest(ref) for ref in source.get('evidence',[]))
            if item['subject_type']=='finding':
                item['severity'] = source['severity']
                item['rule_version_ids'] = sorted(rules[k] for k in source.get('authority_ids',[]) if k in rules)
        if item['check_id']=='urgent.review':
            item['severity']='critical'
        item.update(revision=number,snapshot_sha256=snapshot)
        item.pop('version',None)
        item['version'] = digest(item)


def apply(items, event):
    required = {'issue_id','expected','action','actor','reason','created_utc'}
    action = event.get('action')
    require(action in ('assign','recheck','reopen'))
    if action=='assign':
        required.update(('owner_id','next_action','review_by'))
    require(set(event)==required and all(isinstance(v,str) and v.strip()==v and
                                        0<len(v)<=300 and v.isprintable() for v in event.values()))
    require(datetime.fromisoformat(event['created_utc']).tzinfo==timezone.utc)
    item = items.get(event['issue_id'])
    if not item or item['version']!=event['expected']:
        raise Conflict('issue changed')
    require(item['state']!='retired')
    if action=='assign':
        require(date.fromisoformat(event['review_by']).isoformat()==event['review_by'])
        for field in ('owner_id','next_action','review_by'):
            item[field] = event[field]
    elif action=='recheck':
        require(item['state']=='stale' and item['owner_id'])
        item['state']='rechecked'
    else:
        require(item['state']=='rechecked')
        item['state']='stale'
    item['last_event'] = digest(event)
    item.pop('version')
    item['version'] = digest(item)


def project(db, mid, number):
    require(type(number) is int and number>0)
    items, history = {}, []
    before = None
    for n in range(1,number+1):
        case = Workspace._read(db,mid,n)
        audit = report(case)
        require(audit['result']['valid'])
        _advance(items,before,case,n,audit['snapshot_sha256'])
        for event in events(db,mid,n):
            apply(items,event)
            history.append(dict(event,revision=n,trust='local_attestation',event_id=digest(event)))
        before = case
    rows = [items[key] for key in sorted(items)]
    pending = sum(row['state'] in ('open','stale') for row in rows)
    return dict(revision=number,issues=rows,history=history,pending=pending,
                report_sha256=audit['report_sha256'],blockers=audit['result']['blockers'],
                status='blocked' if pending else audit['result']['status'],
                human_review_required=True,decision=None,external_action_authorised=False)


def record(db, mid, number, request):
    require(type(number) is int and number>0 and isinstance(request,dict) and 'created_utc' not in request)
    db.execute('BEGIN IMMEDIATE')
    if db.execute('SELECT head FROM matter WHERE id=?',(mid,)).fetchone()!=(number,):
        raise Conflict('revision changed')
    view = project(db,mid,number)
    event = dict(request,created_utc=datetime.now(timezone.utc).isoformat())
    items = {row['issue_id']:row for row in view['issues']}
    apply(items,event)
    insert(db,mid,number,len(events(db,mid,number))+1,event)
    return dict(revision=number,event_id=digest(event),issue=items[event['issue_id']],
                trust='local_attestation',decision=None,external_action_authorised=False)
