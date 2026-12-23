"""Synthetic scope and regression checks. No claim to independent factual review."""
from copy import deepcopy
import base64
import hashlib
from pathlib import Path
import re
from unittest import TestCase

from src.practice_workflow import REGISTRY, binding, plan, run, load_file

EXAMPLE = REGISTRY.parents[2] / 'examples/practice-workflow-synthetic.json'


def fixture(workflow, task='product', actor=None, product=None, notes=None):
    pack = plan(workflow)
    product = product or pack['products'][0]
    roles = pack.get('product_actors', {}).get(product, pack['actors'])
    req = dict(schema_version=1, synthetic=True, workflow=workflow,
               matter_id='SYN-001', actor=actor or roles[0], subject='R1',
               as_of='2026-12-23', next_review='2026-12-24', territory='england',
               forum='fictional court', authority_version='fictional-v1', task=task,
               product=product if task == 'product' else None, documents=[], reviews=[], risks=[])
    for i,(key, stage) in enumerate(pack['checks'].items(),1):
        if task == 'intake' and stage != task:
            continue
        text = notes[i-1] if notes else f'Fictional scope note on {key} for R1.'
        raw = text.encode()
        checksum = hashlib.sha256(raw).hexdigest()
        doc = dict(id=f'E{i}', version='1', matter_id=req['matter_id'], subject='R1', check_id=key,
                   status='available', superseded=False, text=text, text_sha256=checksum, locations_complete=True,
                   locations=[dict(locator='paragraph 1', text=text, coverage='complete')], source_format='text',
                   source_sha256=checksum, source_base64=base64.b64encode(raw).decode())
        review = dict(check_id=key, reviewer='fictional-reviewer', basis='Fictional task review',
                      outcome='supported', anchor=dict(document_id=doc['id'], document_version='1',
                      locator='paragraph 1', quote=text, start=0, end=len(text)))
        review['binding'] = binding(req, review, doc, pack)
        req['documents'].append(doc)
        req['reviews'].append(review)
    return req


class PracticeTests(TestCase):
    def test_all_workflows_and_controls(self):
        for i in range(1,20):
            w = f'W{i:02}'
            with self.subTest(workflow=w):
                req = fixture(w)
                key = req['reviews'][-6]['check_id']
                result = run(req)
                self.assertEqual(result['products'], [req['product']], result)
                self.assertEqual(result['status'], 'provisional_human_review_required')
                self.assertIsNone(result['decision'])
                self.assertFalse(result['external_action_authorised'])
                self.assertFalse(result['legal_currency_verified'])
                for reason in ('missing_document', 'wrong_scope', 'adverse', 'stale', 'unknown'):
                    bad = deepcopy(req)
                    if reason == 'missing_document':
                        bad['documents'].pop(-6)
                    elif reason == 'wrong_scope':
                        bad['documents'][-6]['subject'] = 'R2'
                    elif reason == 'adverse':
                        bad['reviews'][-6]['outcome'] = 'adverse'
                    elif reason == 'stale':
                        bad['documents'][-6]['version'] = '2'
                    else:
                        key = w+'.source_currency'
                        next(r for r in bad['reviews'] if r['check_id'] == key)['outcome'] = 'unknown'
                    denied = run(bad)
                    self.assertEqual(denied['status'],'blocked')
                    self.assertIn(key+'.'+reason, denied['blockers'])
                    self.assertEqual(denied['products'], [])
                    self.assertEqual(denied['actions'][0]['owner'], result['owner'])

    def test_all_products_have_profiles(self):
        guides = REGISTRY.parents[2]/'docs/build'
        forms = re.findall(r'^\| \[(.*?)\]\(.*?\) \| (W\d\d) ',(guides/'05-forms.md').read_text(),re.M)
        expected = {code for code,_ in forms} | {f'D{i:02}' for i in range(1,61)}
        packs = load_file(REGISTRY)['workflows']
        self.assertEqual(expected,{prod for p in packs.values() for prod in p['products']})
        for code,w in forms:
            self.assertIn(code,packs[w]['products'])
        for w,pack in packs.items():
            for code in pack['products']:
                self.assertEqual(run(fixture(w,product=code))['products'],[code])

    def test_controls_cannot_be_relabelled(self):
        sample = load_file(EXAMPLE)
        self.assertEqual(run(sample)['products'], ['D05'])
        for mutation in [dict(schema_version=True),dict(synthetic=False),dict(actor='defendant'),
                         dict(workflow='W20'),dict(authority_version='unknown'),dict(approved=True),
                         dict(product='D07'),dict(task='send'),dict(risks=['competing direction']),
                         dict(next_review='2026-12-20'),dict(as_of='2026-12-24')]:
            self.assertEqual(run(dict(sample,**mutation))['status'],'blocked')
        entry = sample['reviews'][0]
        doc = sample['documents'][0]
        entry['anchor']['quote'] = 'unsupported'
        entry['binding'] = binding(sample, entry, doc, plan('W01'))
        self.assertIn('W01.instructions.anchor',run(sample)['blockers'])
        sample['reviews'].append(entry)
        self.assertFalse(run(sample)['valid'])

    def test_narrow_scope_queues_future_work_and_retains_known_adverse(self):
        req = fixture('W11','intake')
        result = run(req)
        self.assertEqual(result['status'],'provisional_human_review_required')
        self.assertTrue(result['deferred'])
        self.assertFalse(result['products'])
        req['reviews'].append(dict(req['reviews'][0], check_id='W11.moratorium', outcome='adverse'))
        self.assertFalse(run(req)['valid'])
        req['reviews'][-1]['check_id']='W11.restrictions'
        self.assertIn('W11.restrictions.adverse',run(req)['blockers'])
