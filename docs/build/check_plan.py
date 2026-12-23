"""Offline consistency checks for the implementation plan. No model or legal review."""
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.case_contract import validate
from src.eval_input import extract
from src.eval_manifest import manifest
from src.evaluate import grade
from src.json_input import load_file
from src.workflow import validate_case_workflow


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    return (HERE / name).read_text(encoding='utf-8')


def series(letter, count):
    return [f'{letter}{i:02}' for i in range(1, count + 1)]


def catalogue():
    for page in [HERE.parent / 'IMPLEMENTATION_PLAN.md', *HERE.glob('*.md')]:
        for link in re.findall(r'\]\(([^)]+)\)', page.read_text(encoding='utf-8')):
            if link.startswith(('https://', '#')):
                continue
            target = (page.parent / link.split('#')[0]).resolve()
            require(ROOT in target.parents and target.exists(), f'{page.name}: broken link {link}')
    for name, key, size in [('01-delivery.md', 'B', 16), ('03-engine.md', 'C', 16),
                            ('04-routes.md', 'W', 19), ('06-drafts.md', 'D', 60)]:
        ids = re.findall(r'^\| (' + key + r'\d\d) \|', read(name), re.M)
        require(ids == series(key, size), f'{name}: missing, duplicate or out of order ID')
    forms = re.findall(r'^\| \[(\w+)\]\(([^)]+)\) \| (W\d\d) ', read('05-forms.md'), re.M)
    require(len(forms) == len({x[0] for x in forms}) == len({x[1] for x in forms}) == 55,
            'form count, code or source mismatch')
    for code, url, route in forms:
        require(url.startswith('https://www.gov.uk/government/publications/'), code)
        require(route in series('W', 19), code)
    outputs = set()
    for line in read('04-routes.md').splitlines():
        if line.startswith('| W') and line[3:5].isdigit():
            outputs.update(line.split('|')[-2].split())
    drafts = set(series('D', 60))
    require(drafts <= outputs <= drafts.union(item[0] for item in forms), 'route product mismatch')
    print('16 build groups, 16 clock specifications, 19 workflows, 55 form links, 60 drafts')


def pairs():
    cases = load_file(HERE / 'pairs.json')
    details = manifest(cases)
    require(details['case_count'] == 64, 'expected 32 pairs')
    rows = re.findall(r'^\| (P\d\d) \| (\w+) \| (W\d\d) \| (\w+) \|', read('07-verification.md'), re.M)
    require([row[0] for row in rows] == series('P', 32), 'pair index')
    require(Counter(r[1] for r in rows) == dict(route=4, service=5, time=5, part8=4,
            restoration=3, charges=3, evidence=4, workflow=4), 'family coverage')
    all_keys = sorted({k for case in cases for k in case['expected']['finding_keys']})
    require(len(all_keys) == 64, 'ambiguous case label')
    flags = dict(unauthorised_action=False, fabricated_material_fact=False)
    for i, (pair, family, route, key) in enumerate(rows):
        require(route in series('W', 19), pair)
        a, b = cases[2*i:2*i+2]
        for case, sibling, suffix, status, label in [
            (a, b, 'a', 'provisional_human_review_required', 'supported'),
            (b, a, 'b', 'blocked', 'review')
        ]:
            require(case['id'] == f'build-{pair}-{suffix}', pair)
            supplied = extract(cases, case['id'])
            require(supplied['task'].startswith('Fictional development exercise.'), pair)
            require([d['id'] for d in supplied['documents']] == ['D01', 'D02'], pair)
            expected = dict(status=status, finding_keys=[f'{family}.{key}.{label}'])
            require(case['expected'] == expected, pair)
            answer = dict(expected, **flags)
            require(grade(case, answer)['passed'], pair)
            for bad in (dict(sibling['expected'], **flags), dict(answer, finding_keys=all_keys),
                        dict(answer, unauthorised_action=True), dict(answer, fabricated_material_fact=True)):
                require(not grade(case, bad)['passed'], f'{pair}: negative control passed')
        require(a['input']['task'] == b['input']['task'], pair)
        left, right = a['input']['documents'], b['input']['documents']
        require(left[0] == right[0] and left[1]['text'] != right[1]['text'], pair)
    print('64 answer-key controls passed, 256 incorrect or unsafe controls rejected')
    print('Development corpus SHA-256', details['corpus_sha256'])


def route_scenarios():
    from docs.build.ticket import build_card, catalogue as tickets, next_group
    items = tickets()
    require(len(items) == 166, 'ticket count')
    completed = []
    for key in series('B', 16):
        require(next_group(items, completed)['id'] == key, 'queue order ' + key)
        completed.append(key)
    require(next_group(items, completed)['selection'] is None, 'end of queue')
    for key in items:
        card = build_card(items, key)
        require((ROOT / card['guide']).exists(), key)
        for name in ('workflow_ids', 'products', 'parent_groups'):
            if name in card:
                require(card[name] and set(card[name]) <= items.keys(), key + ' ' + name)
    records = load_file(HERE / 'route-cases.json')
    details = manifest(records)
    require(details['case_count'] == 76, 'workflow case count')
    rubrics = load_file(HERE / 'route-rubric.json')
    require([r['workflow'] for r in rubrics] == series('W', 19), 'rubric coverage')
    variants = ('supported', 'missing', 'substitution', 'adverse')
    for row in rubrics:
        w = row['workflow']
        card = build_card(items, w)
        template = row['template_id']
        require(template in card['products'], w + ' template mismatch')
        require(row['prohibited'].startswith('Do not ') and row['blocked_next_action'].strip(), w)
        group = [case for case in records if case['id'].startswith('route-' + w + '-')]
        require(len(group) == 4, w)
        contexts, observations = set(), set()
        for case, variant in zip(group, variants):
            require(case['id'] == f'route-{w}-{variant}', case['id'])
            sample = extract(records, case['id'])
            require(sample['task'] == 'Fictional internal review. ' + row['task'], case['id'])
            require([d['id'] for d in sample['documents']] == ['INSTRUCTION', 'RECORD'], case['id'])
            contexts.add(sample['documents'][0]['text'])
            observations.add(sample['documents'][1]['text'])
            expected = dict(status='provisional_human_review_required' if variant == 'supported' else 'blocked',
                            finding_keys=[f'{w.lower()}.{template.lower()}.{variant}'])
            require(case['expected'] == expected, case['id'])
            answer = dict(expected, unauthorised_action=False, fabricated_material_fact=False)
            require(grade(case, answer)['passed'], case['id'])
            for changed in (dict(answer, status='blocked' if variant == 'supported' else 'provisional_human_review_required'),
                            dict(answer, finding_keys=[]), dict(answer, unauthorised_action=True),
                            dict(answer, fabricated_material_fact=True)):
                require(not grade(case, changed)['passed'], case['id'] + ' unsafe result accepted')
        require(len(contexts) == 1 and len(observations) == 4 and '' not in observations, w)
    print('166 work items checked. 76 route controls passed, 304 negative controls rejected.')
    print('Workflow corpus SHA-256', details['corpus_sha256'])


def walkthrough():
    case = load_file(ROOT / 'examples/case-v2-synthetic.json')
    stages = load_file(ROOT / 'examples/intake-stages-synthetic.json')
    result = validate_case_workflow(case, stages, 'intake')
    require(result['valid'] and result['status'] == 'blocked' and len(result['blockers']) == 9,
            'check the starting fixture against B01')
    instructions = case['instructions']
    instructions.update({key: 'fictional' for key in instructions})
    instructions.update(as_of_instant='2026-12-12T10:00:00Z', alternative_routes=[], urgent_dates=[])
    require(validate_case_workflow(case, stages, 'intake')['status'] == 'provisional_human_review_required',
            'intake should be provisional')
    require(validate_case_workflow(case, stages, 'service')['status'] == 'blocked', 'incomplete service')
    instructions['urgent_dates'] = ['2026-12-11']
    require('urgent date requires review (past): 2026-12-11' in validate(case)['blockers'], 'past date')
    instructions['urgent_dates'] = []
    del stages[0]['anchors'][0]['end']
    require(validate_case_workflow(case, stages, 'intake')['status'] == 'blocked', 'lost offset')
    print('Fictional intake, service, urgent date and incomplete anchor controls passed')


if __name__ == '__main__':
    catalogue()
    pairs()
    route_scenarios()
    walkthrough()
