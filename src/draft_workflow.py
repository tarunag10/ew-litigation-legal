"""Deterministic, evidence-bound plain text previews for fictional drafting exercises."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from .json_input import load_file
from .review_service import digest

ROOT = Path(__file__).resolve().parents[1] / 'templates/drafts'
CATALOGUE = '0101100944fc51934637351e443a0ceca51d8e6225db460fbe106aee588c1bbf'
REQUEST = set('template_id workflow matter_id synthetic actor audience recipient template_sha256 '
              'evidence conflicts as_of reviews'.split())
ANCHOR = set('document_id version matter_id audience recipient section date locator text text_sha256 '
             'current clearance type attribution'.split())
CHECKS = ('scope', 'recipient', 'privilege', 'accuracy', 'currency', 'enclosures', 'template_control')
RECIPIENTS = dict(client='Alex', court='Court Office', team='Review team', expert='Dr Green',
                  counsel='Counsel', registrar='Companies House', opponent='Case team',
                  recipient='Alex Morgan', custodian='Depot manager')


def catalogue():
    rows = load_file(ROOT/'catalogue.json')
    if digest(rows) != CATALOGUE:
        raise ValueError('unreviewed catalogue')
    return rows


def _line(s):
    return (isinstance(s, str) and 0 < len(s) <= 1000 and s.isprintable() and s.strip() == s
            and s.casefold() not in {'unknown', 'tbc', 'tbd', 'pending', 'n/a'}
            and not re.search(r'[{}<>\[\]]|https?://|www\.|\$\(|\x60', s, flags=re.I))


def _identifier(s):
    return _line(s) and re.fullmatch(r'[\w.-]{1,96}', s)


def _date(s):
    return isinstance(s, str) and date.fromisoformat(s).isoformat() == s


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def binding(request):
    """Any change to content, template, audience, date or context invalidates the check record."""
    return digest({k:v for k,v in request.items() if k != 'reviews'})


def example(template_id, workflow=None, matter_id='SYN-001'):
    spec = catalogue()[template_id]
    who = RECIPIENTS[spec['audience']]
    if template_id == 'D43':
        who = 'Fen Studio'
    facts = load_file(ROOT/'examples.json')[template_id]
    evidence = {}
    for i, (section, text) in enumerate(zip(spec['sections'], facts),1):
        evidence[section] = dict(document_id='SYN-RECORD', version='1', matter_id=matter_id,
                                 audience=spec['audience'], recipient=who, section=section,
                                 date='2026-12-22', locator=f'paragraph {i}', text=text,
                                 text_sha256=_sha(text), current=True, clearance='preview',
                                 type='approved_wording', attribution=None)
    req = dict(template_id=template_id, workflow=workflow or spec['workflows'][0], matter_id=matter_id,
               synthetic=True, actor=spec['actor'], audience=spec['audience'], recipient=who,
               template_sha256=digest(spec), evidence=evidence, conflicts=[], as_of='2026-12-23')
    req['reviews'] = dict(binding=binding(req), reviewer='fictional-reviewer',
                          checked_on=req['as_of'], checks=dict.fromkeys(CHECKS, True))
    return req


def _check(anchor, section, req):
    if not isinstance(anchor, dict) or set(anchor) != ANCHOR:
        return False
    if any(anchor[k] != req[k] for k in ('matter_id','audience','recipient')):
        return False
    if not (anchor['section'] == section and anchor['current'] is True and anchor['clearance'] == 'preview'
            and _identifier(anchor['document_id']) and _identifier(anchor['version'])
            and _line(anchor['locator']) and _date(anchor['date']) and anchor['date'] <= req['as_of']
            and _line(anchor['text']) and anchor['text_sha256'] == _sha(anchor['text'])):
        return False
    if anchor['type'] == 'attributed':
        return _line(anchor['attribution'])
    return anchor['type'] == 'approved_wording' and anchor['attribution'] is None


def _preview(req, spec):
    letter = spec['style'] == 'letter'
    heading = f"Dear {req['recipient']}," if letter else spec['title']
    lines = [heading, spec['opening']]
    proof = []
    for i, section in enumerate(spec['sections'],1):
        anchor = req['evidence'][section]
        body = anchor['text']
        if anchor['type'] == 'attributed':
            body = f"According to {anchor['attribution']}, {body}"
        if body[-1] not in '.?!':
            body += '.'
        if not letter:
            body = f'{i}. {section[0].upper() + section[1:]}\n{body}'
        if section.casefold() != 'recipient':
            lines.append(body)
        proof.append(dict(paragraph_id=f"{spec['id']}.{i}", section=section,
                          support={k:v for k,v in anchor.items() if k != 'text'},
                          contrary=[], review='supplied_unverified'))
    if letter:
        lines.append('Kind regards')
    return '\n\n'.join(lines) + '\n', proof


def render(request):
    result = dict(status='blocked', blockers=[], text=None, provenance=[], human_review_required=True,
                  decision=None, release_authorised=False, request_sha256=None)
    req = request
    errors = result['blockers']
    try:
        if (not isinstance(req,dict) or set(req) != REQUEST or req['synthetic'] is not True
                or not _identifier(req['matter_id']) or not _date(req['as_of'])):
            raise ValueError
        spec = catalogue()[req['template_id']]
        if (req['actor'] != spec['actor'] or req['audience'] != spec['audience']
                or req['workflow'] not in spec['workflows'] or not _line(req['recipient'])
                or req['template_sha256'] != digest(spec)):
            errors.append('draft.scope_or_version')
            return result
        if req['conflicts'] != []:
            errors.append('draft.conflict')
        evidence = req['evidence']
        if not isinstance(evidence,dict) or set(evidence)-set(spec['sections']):
            raise ValueError
        versions = {}
        locators = set()
        for section in spec['sections']:
            anchor = evidence.get(section)
            if not _check(anchor, section, req):
                errors.append('Supply current, audience-cleared evidence for ' + section)
                continue
            doc, version = anchor['document_id'], anchor['version']
            identity = (doc, anchor['locator'])
            if identity in locators or versions.setdefault(doc,version) != version:
                errors.append('draft.duplicate_or_mixed_version')
            locators.add(identity)
            if section.casefold() == 'recipient' and anchor['text'] != req['recipient']:
                errors.append('draft.recipient_mismatch')
        reviews = req['reviews']
        if (not isinstance(reviews,dict) or set(reviews) != {'binding','reviewer','checked_on','checks'}
                or not _identifier(reviews['reviewer']) or reviews['binding'] != binding(req)
                or reviews['checked_on'] != req['as_of'] or not isinstance(reviews['checks'], dict)
                or set(reviews['checks']) != set(CHECKS)):
            errors.append('draft.review_missing_or_stale')
        else:
            for check in CHECKS:
                if reviews['checks'][check] is not True:
                    errors.append(spec['control'] if check == 'template_control' else 'draft.'+check)
        if not errors:
            text, proof = _preview(req,spec)
            result.update(status='provisional_human_review_required', text=text, provenance=proof,
                          request_sha256=digest(req), text_sha256=_sha(text), template_id=spec['id'],
                          template_sha256=digest(spec), review_control=spec['control'])
    except (KeyError, TypeError, OSError, ValueError, OverflowError, RecursionError):
        errors.append('draft.invalid_input')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--example')
    group.add_argument('--request')
    group.add_argument('--catalogue',action='store_true')
    args = parser.parse_args()
    try:
        if args.catalogue:
            report = catalogue()
        elif args.example:
            report = example(args.example)
        else:
            report = render(load_file(args.request))
    except (KeyError, TypeError, ValueError, OSError):
        print('{"status":"blocked","blockers":["draft.invalid_input"]}')
        return 1
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 2 if report.get('status') == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
