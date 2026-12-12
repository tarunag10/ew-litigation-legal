import unittest
from src.github_review_issue import BEGIN, END, BOT, plan, sync

QUEUE = [{'source_id':'CPR2','url':'https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part02',
          'status':'changed_review_required','retrieval_status':'ok'}]

class ReviewIssueTests(unittest.TestCase):
    def test_create_only_on_observation(self):
        self.assertIsNone(plan([], []))
        self.assertEqual(plan(QUEUE, [])['method'], 'POST')
    def test_only_bot_issue_is_updated_and_reviewer_notes_preserved(self):
        existing = [{'number':12,'user':{'login':BOT}, 'body':BEGIN+'\nold\n'+END+'\nHuman notes'}]
        action = plan(QUEUE, existing)
        self.assertEqual(action['method'], 'PATCH')
        self.assertTrue(action['data']['body'].endswith('Human notes'))
        self.assertIn('CPR2', action['data']['body'])
        self.assertIsNone(plan([], existing))
        retained = [{'number':12,'user':{'login':BOT},'body':action['data']['body']}]
        extra = [dict(QUEUE[0], source_id='CPR6', url='https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part06')]
        combined = plan(extra, retained)['data']['body']
        self.assertIn('CPR2', combined)
        self.assertIn('CPR6', combined)
        self.assertTrue(combined.endswith('Human notes'))
        self.assertEqual(plan(QUEUE, [{'number':13,'user':{'login':'other'},'body':BEGIN+END}])['method'],'POST')
    def test_sync_uses_one_issue_and_skips_empty_queue(self):
        import io
        class FakeOpener:
            def __init__(self): self.calls = []
            def open(self, request, timeout):
                self.calls.append(request.get_method())
                return io.BytesIO(b'[]' if request.get_method() == 'GET' else b'{}')
        client = FakeOpener()
        self.assertEqual(sync(QUEUE, 'owner/repo', 'test-token', opener=client)['action'], 'POST')
        self.assertEqual(client.calls, ['GET','POST'])
        client = FakeOpener()
        self.assertEqual(sync([], 'owner/repo', 'test-token', opener=client)['action'], 'none')
        self.assertEqual(client.calls, ['GET'])
        with self.assertRaises(ValueError): sync(QUEUE, 'invalid repo', 'test-token', opener=client)

    def test_injection_and_broken_markers_fail_closed(self):
        evil = [dict(QUEUE[0], url='https://evil.example/steal')]
        with self.assertRaises(ValueError): plan(evil, [])
        with self.assertRaises(ValueError): plan(QUEUE,[{'number':1,'user':{'login':BOT},'body':BEGIN+'broken'}])

if __name__ == '__main__': unittest.main()
