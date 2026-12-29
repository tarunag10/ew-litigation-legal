"""Print one implementation work item. Planning aid only, never a matter processor."""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from src.json_input import load_file

GUIDES = {
    'B': ('01-delivery.md', 4),
    'C': ('03-engine.md', 3),
    'W': ('04-routes.md', 5),
    'F': ('05-forms.md', 4),
    'D': ('06-drafts.md', 4),
}
TARGETS = {
    'B': 'Use the targets in the selected queue row and the relevant guide. Pick one acceptance case.',
    'C': 'Read src/deadline_record.py, src/service.py, src/rule_register.py and tests/test_time_calendar.py.',
    'W': 'Read src/workflow.py, knowledge/workflows/profiles.json, knowledge/workflows/DOCUMENT_MATRIX.md and tests/test_case_workflow.py.',
    'F': 'Start with the proposed knowledge/forms/index.json and schemas/form-edition.json. Discovery only until approved.',
    'D': 'Start in the proposed templates/drafts/{id}/ with manifest.json, body.md, fictional-input.json, expected.md and adverse.json.',
}
CHECKS = {
    'B': ['Demonstrate one supported input and its nearest failing counterpart.'],
    'C': ['Trace the trigger, applicable rule version, calendar and exclusions.',
          'Test before, at and after a threshold. Remove one required input and withhold the date.',
          'Show that an unreviewed preview cannot trigger another clock.'],
    'W': ['Exercise all four case variants in the selected workflow.',
          'Verify issue owner, preserved evidence, permitted output and prohibited action.',
          'Repeat after replacing one source and after losing network access.'],
    'F': ['Record exact current official edition, territory, channel and reuse decision.',
          'Test missing authority, wrong edition, changed layout, long fields and withheld signature.',
          'Keep discovery-only entries out of automated filling.'],
    'D': ['Render a supported fictional example and check its ordered sections and evidence map.',
          'Remove one required fact. Require a specific question instead of a guessed value.',
          'Test superseded sources, privileged material and an edited draft before any export.'],
}


def catalogue():
    result = {}
    for prefix, (name, width) in GUIDES.items():
        for line in (HERE / name).read_text(encoding='utf-8').splitlines():
            if not line.startswith('| '):
                continue
            cells = [s.strip() for s in line.strip('|').split('|')]
            source = None
            if prefix == 'F':
                match = re.fullmatch(r'\[(\w+)\]\((https://[^)]+)\)', cells[0])
                if not match:
                    continue
                code, source = match.groups()
                ident = 'F.' + code
            elif re.fullmatch(prefix + r'\d{2}', cells[0]):
                ident = cells[0]
            else:
                continue
            if ident in result or len(cells) != width:
                raise ValueError('Ambiguous planning row: ' + ident)
            result[ident] = (prefix, cells[1:], source)
    return result


def build_card(items, ident):
    kind, fields, url = items[ident]
    headings = {'B': ('prerequisites', 'work', 'acceptance'),
                'C': ('work', 'adverse_test'),
                'W': ('workflow_owner', 'work', 'adverse_test', 'products'),
                'F': ('purpose', 'facts_to_establish', 'adverse_test'),
                'D': ('product', 'ordered_sections', 'adverse_test')}
    card = {'id': ident, 'guide': 'docs/build/' + GUIDES[kind][0],
            'start': TARGETS[kind].format(id=ident), **dict(zip(headings[kind], fields)),
            'tests': CHECKS[kind]}
    if url:
        card['discovery_url'] = url
        card['workflow_ids'] = [fields[0].split()[0]]
    if kind == 'D':
        card['workflow_ids'] = [w for w, (k, row, _) in items.items() if k == 'W' and ident in row[-1].split()]
    if kind == 'W':
        card['workflow_ids'] = [ident]
        card['products'] = [x if x.startswith('D') else 'F.' + x for x in fields[-1].split()]
    if 'workflow_ids' in card:
        groups = sorted({'B11' if w == 'W01' else 'B14' if w in ('W02', 'W03') else 'B15'
                         for w in card['workflow_ids']})
        card['parent_groups'] = groups
        card['scope'] = 'Select one applicable workflow and party. Check its parent group first.'
    if kind == 'C':
        card['parent_groups'] = ['B09']
    if kind == 'W':
        card['fixture_ids'] = [c['id'] for c in load_file(HERE / 'route-cases.json')
                               if c['id'].startswith('route-' + ident + '-')]
        card['review_scope'] = next(c for c in load_file(HERE / 'route-rubric.json')
                                    if c['workflow'] == ident)
    card['limits'] = 'Planning only. Preserve human review. Do not send, sign, file, serve or infer approval.'
    return card


def next_group(items, completed):
    """Use only explicit completion assertions. No inference from file presence."""
    groups = {key: re.findall(r'B\d{2}', row[0]) for key, (kind, row, _) in items.items() if kind == 'B'}
    if len(completed) != len(set(completed)) or set(completed) - groups.keys():
        raise ValueError('Supply distinct B group IDs only')
    for key in completed:
        if set(groups[key]) - set(completed):
            raise ValueError('Missing prerequisite for ' + key)
    for key, needs in groups.items():
        if key not in completed and set(needs) <= set(completed):
            return build_card(items, key)
    if set(completed) != groups.keys():
        raise ValueError('No group available. Check dependency cycle or unknown group.')
    return {'selection': None, 'reason': 'All groups supplied by caller. Verify evidence independently.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ticket', help='B01, C03, W01, F.N208, D55, list or next')
    parser.add_argument('--completed', nargs='*', default=[])
    args = parser.parse_args()
    records = catalogue()
    try:
        if args.completed and args.ticket != 'next':
            raise ValueError('--completed applies only to next')
        if args.ticket == 'list':
            result = list(records)
        elif args.ticket == 'next':
            result = next_group(records, args.completed)
        else:
            result = build_card(records, args.ticket)
    except (ValueError, KeyError) as exc:
        parser.error('Invalid selection: ' + str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
