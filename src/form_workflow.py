"""Offline internal completion worksheets. No publisher fields, legal approval or filing."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

from .json_input import load_file
from .review_service import digest

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'knowledge/forms/index.json'
INDEX_SHA256 = 'bef060ab88073ceb03e9708dce0a95f0469a2a19f283508a7683d7f5b083e111'
SINGLE = {'N210', 'N210A', 'N215', 'N9', 'N9A', 'N9B', 'N9C', 'N9D', 'N213'}
FIELDS = set('form_id workflow matter_id synthetic subject_ids documents facts hold '
             'required_attachments attachments edition'.split())


class Stop(ValueError):
    pass


def require(ok, reason='invalid_request'):
    if not ok:
        raise Stop(reason)


def token(value):
    return isinstance(value, str) and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}', value)


def text(value):
    return (isinstance(value, str) and 0 < len(value) <= 2000 and value == value.strip()
            and all(c.isprintable() or c == '\n' for c in value)
            and value.casefold() not in {'unknown', 'pending', 'tbc', 'n/a', 'unverified'})


def unique(values):
    return (isinstance(values, list) and all(map(token, values))
            and len(set(values)) == len(values))


def catalogue():
    rows = load_file(INDEX)
    require(digest(rows) == INDEX_SHA256, 'registry_changed')
    out = {}
    for row in rows:
        code = row['form_id']
        require(token(code) and code not in out and row['status'] == 'discovery_only'
                and row['edition'] is None and row['slots'] and unique(row['slots'])
                and row['workflows'] and unique(row['workflows'])
                and row['url'].startswith('https://www.gov.uk/government/publications/'),
                'registry_invalid')
        out[code] = row
    require(len(out) == 55, 'registry_incomplete')
    return out


def calendar_day(value):
    day = date.fromisoformat(value)
    require(day.isoformat() == value, 'invalid_date')
    return day


def preflight(profile, workflow, comparison):
    """Detect mismatches in supplied edition records. Neither record grants rights."""
    require(isinstance(comparison, dict) and comparison.keys() == {'reference','observed','as_of'},
            'edition_incomplete')
    reference = comparison['reference']
    observed = comparison['observed']
    schema = load_file(ROOT/'schemas/form-edition.json')
    for row in (reference, observed):
        require(isinstance(row, dict) and set(row) == set(schema['required'])
                and all(text(v) and '\n' not in v for k,v in row.items() if k != 'superseded_by'),
                'edition_incomplete')
        require(row['form_id'] == profile['form_id'] and row['url'] == profile['url']
                and row['workflow'] == workflow and row['publisher'] == profile['publisher']
                and row['territory'] in ('England','Wales','England and Wales')
                and row['language'] in ('en','cy','en-cy'), 'edition_scope')
        require(row['superseded_by'] is None and row['status'] in
                ('reviewed_link','mapped_for_preview','approved_for_draft'), 'edition_unavailable')
        require(row['rights'] == 'internal_review' and re.fullmatch(
            r'https://(?:assets\.publishing\.service\.gov\.uk|www\.gov\.uk)/[A-Za-z0-9_./-]+',
            row['attachment_url']), 'edition_rights_or_url')
        require(all(re.fullmatch('[0-9a-f]{64}',row[k]) for k in ('attachment_sha256','layout_sha256')),
                'edition_digest')
        day = calendar_day(comparison['as_of'])
        require(calendar_day(row['effective_from']) <= day <= calendar_day(row['effective_to'])
                and calendar_day(row['retrieved_on']) <= day <= calendar_day(row['review_until']),
                'edition_stale')
    require(reference == observed, 'edition_changed')
    return digest(reference)


def slots(profile, subjects):
    return [(slot, subject) for slot in profile['slots']
            for subject in (subjects if slot.startswith('respondent.') else
                            [subjects[0] if profile['form_id'] in SINGLE else None])]


def inventory(request):
    docs = {}
    require(isinstance(request['documents'],list) and 0 < len(request['documents']) <= 256)
    for doc in request['documents']:
        require(isinstance(doc,dict) and set(doc) == {
            'id','matter_id','version','status','text','sha256','pages','subject_id'}, 'document_shape')
        key = doc['id']
        require(token(key) and key not in docs and token(doc['version'])
                and doc['matter_id'] == request['matter_id'] and doc['status'] == 'current'
                and (doc['subject_id'] is None or doc['subject_id'] in request['subject_ids'])
                and type(doc['pages']) is int and doc['pages'] > 0, 'document_scope')
        require(isinstance(doc['text'],str) and doc['text'].strip()
                and sha256(doc['text'].encode()).hexdigest() == doc['sha256'], 'document_digest')
        docs[key] = doc
    return docs


def worksheet(profile, request, docs, blockers):
    needed = slots(profile, request['subject_ids'])
    facts = {}
    require(isinstance(request['facts'],list))
    for fact in request['facts']:
        require(isinstance(fact,dict) and set(fact) == {
            'slot','subject_id','document','version','sha256','start','quote','conflicts'}, 'fact_shape')
        key = fact['slot'],fact['subject_id']
        require(key in needed and key not in facts, 'unknown_or_duplicate_slot')
        facts[key] = fact
    rows = []
    for key in needed:
        fact = facts.get(key)
        slot, subject = key
        label = slot + ('.' + subject if subject else '')
        if not fact:
            blockers.append('missing.' + label)
            continue
        doc = docs.get(fact['document'])
        start, quote = fact['start'],fact['quote']
        if (not doc or doc['subject_id'] != subject or doc['version'] != fact['version']
                or doc['sha256'] != fact['sha256'] or fact['conflicts'] != []
                or type(start) is not int or start < 0 or not text(quote)
                or not doc['text'].startswith(quote,start)):
            blockers.append('evidence.' + label)
            continue
        if slot == 'date':
            calendar_day(quote)
        rows.append(dict(slot=slot,subject_id=subject,value=quote,document=doc['id'],
                         version=doc['version'],sha256=doc['sha256'],start=start,end=start+len(quote)))
    return rows


def schedule(request, docs, blockers):
    required, attached = request['required_attachments'], request['attachments']
    require(isinstance(required,list) and isinstance(attached,list))
    fields = {'document','version','sha256','recipient','pages','name'}
    def index(items):
        result = {}
        for row in items:
            require(isinstance(row,dict) and set(row) == fields and text(row['name'])
                    and '\n' not in row['name'] and type(row['pages']) is int
                    and row['recipient'] in request['subject_ids'], 'attachment_shape')
            key = row['document'],row['recipient']
            doc = docs.get(row['document'])
            require(key not in result and doc and doc['subject_id'] in (None,row['recipient'])
                    and all(doc[k] == row[k] for k in ('version','sha256','pages')), 'attachment_scope')
            result[key] = row
        return result
    if index(required) != index(attached):
        blockers.append('attachment_mismatch')
    if request['form_id'] == 'N215' and not required:
        blockers.append('served_documents_missing')
    return [dict(r) for r in required]


def prepare(request):
    result = dict(status='blocked', decision=None, human_review_required=True, worksheet=[],
                  schedule=[], blockers=[], edition_verified=False, official_form_generated=False,
                  filing_authorised=False, human_only=['signature','certification','declaration','payment'])
    blockers = result['blockers']
    try:
        require(isinstance(request,dict) and set(request) == FIELDS and request['synthetic'] is True
                and token(request['matter_id']))
        profile = catalogue().get(request['form_id'])
        require(profile and request['workflow'] in profile['workflows'], 'form_or_workflow')
        subjects = request['subject_ids']
        require(unique(subjects) and 1 <= len(subjects) <= 32
                and (profile['form_id'] not in SINGLE or len(subjects) == 1), 'subject_scope')
        result.update(form_id=profile['form_id'],workflow=request['workflow'],url=profile['url'],
                      purpose=profile['purpose'],edition_status=profile['status'],hold_check=profile['hold'],
                      request_sha256=digest(request),registry_sha256=INDEX_SHA256)
        if request['edition'] is not None:
            result['comparison_sha256'] = preflight(profile,request['workflow'],request['edition'])
        hold = request['hold']
        require(isinstance(hold,dict) and hold.keys() == {'form_id','triggered','review_ref'}
                and hold['form_id'] == profile['form_id'] and hold['triggered'] is False
                and token(hold['review_ref']) and text(hold['review_ref']), 'route_review')
        docs = inventory(request)
        rows = worksheet(profile,request,docs,blockers)
        enclosures = schedule(request,docs,blockers)
        if not blockers:
            result.update(worksheet=rows,schedule=enclosures,status='provisional_human_review_required')
    except Stop as exc:
        blockers.append(str(exc))
    except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError):
        blockers.append('invalid_input_or_registry')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    cmd = parser.add_subparsers(dest='command',required=True)
    cmd.add_parser('list')
    cmd.add_parser('prepare').add_argument('request')
    try:
        args = parser.parse_args()
        result = catalogue() if args.command == 'list' else prepare(load_file(args.request))
    except (ValueError, OSError, TypeError, KeyError):
        print('{"status":"blocked","error":"invalid input or registry"}')
        return 1
    print(json.dumps(result,indent=2))
    return 2 if args.command == 'prepare' and result['status'] == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
