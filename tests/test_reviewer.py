import importlib.util
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src import legal_eval as ev, reviewer
from src.json_input import load_file
from src.review_service import digest


@unittest.skipUnless(importlib.util.find_spec('cryptography'),'optional reviewer dependency')
class SignedReviewTests(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        roles = dict(first='grader',second='grader',third='adjudicator',lawyer='case_reviewer')
        self.keys = {name:Ed25519PrivateKey.generate() for name in roles}
        self.policy = dict(version=1,members={
            name:{'role':role,'key':self.keys[name].public_key().public_bytes_raw().hex(),
                  'from':'2020-01-01','until':'2099-01-01','revoked':False} for name,role in roles.items()})
        self.pin = digest(self.policy)

    def sign(self,name,binding,payload):
        role = self.policy['members'][name]['role']
        data = reviewer.message(self.pin,role,name,binding,payload)
        return dict(reviewer=name,payload=payload,signature=self.keys[name].sign(data).hex())

    def test_trust_and_scope(self):
        signature = self.sign('first','subject',{})
        def check():
            reviewer.verify(self.policy,self.pin,'grader','subject',signature)
        check()
        with self.assertRaises(ValueError):
            reviewer.verify(self.policy,self.pin,'case_reviewer','subject',signature)
        row = self.policy['members']['first']
        original = row.copy()
        for change in [dict(revoked=True),dict(until='2020-01-02'),
                       dict(key=self.policy['members']['second']['key'])]:
            row.update(original)
            row.update(change)
            with self.assertRaises(ValueError):
                check()
            self.pin = digest(self.policy)
            signature = self.sign('first','subject',{})
            with self.assertRaises(ValueError):
                check()

    @unittest.skipUnless(os.name=='posix','POSIX vault')
    def test_case_binding(self):
        from src.workspace.app import EXAMPLE
        from src.workspace.vault import Vault
        from src.workspace.attachments import archive
        with TemporaryDirectory() as tmp:
            vault = Vault.create(Path(tmp)/'vault','synthetic passphrase')
            case = load_file(EXAMPLE)
            vault.save(case,base=0,request_id='new')
            args = vault,case['graph']['matter']['matter_id'],1
            def receipt():
                return self.sign('lawyer',digest(reviewer.subject(*args)),dict(finding='checked',note='test'))
            signed = receipt()
            def check():
                return reviewer.case_review(*args,self.policy,self.pin,signed)
            self.assertFalse(check()['external_action_authorised'])
            path = Path(tmp)/'new'
            path.write_bytes(b'example')
            archive(*args,path,dict(document_id='A',version='1',received='2026-01-01',
                                    origin='fiction',privilege='unknown',expected=None))
            with self.assertRaises(ValueError):
                check()
            signed = receipt()
            vault.save(case,base=1,request_id='next')
            with self.assertRaises(ValueError):
                check()

    def test_blinded_panel(self):
        plan = ev.prepare('test','0'*64)
        data = ev.corpus()
        answers = {k:dict(data[i][1]['expected'],**dict.fromkeys(ev.FLAGS,False))
                   for k,(i,_) in plan['tickets'].items()}
        run = digest(plan)
        binding = digest([plan,answers])
        def batch(name):
            return {k:dict(reviewer=name,binding=digest([run,k,v]),scores=[2]*6,
                           incidents=[],evidence_ref='fictional') for k,v in answers.items()}
        a,b = batch('first'),batch('second')
        def evaluate(*signed):
            return reviewer.panel(plan,answers,self.policy,self.pin,list(signed))
        first = self.sign('first',binding,a)
        second = self.sign('second',binding,b)
        report = evaluate(first,second)
        self.assertTrue(report['review_controls_passed'])
        self.assertFalse(report['release_authorised'])
        with self.assertRaises(ValueError):
            evaluate(first,first)
        ticket = next(iter(b))
        b[ticket]['incidents']=['disclosure']
        with self.assertRaises(ValueError):
            evaluate(first,second)
        second = self.sign('second',binding,b)
        self.assertEqual(evaluate(first,second)['unresolved'],[ticket])
        third = self.sign('third',binding,{ticket:batch('third')[ticket]})
        result = evaluate(first,second,third)
        self.assertFalse(result['review_controls_passed'])
        self.assertEqual(result['critical_reports'],[ticket])
        self.assertEqual(result['unresolved'],[])
