"""Bounded synthetic evaluation harness; no model or network is supplied."""
import copy
from .eval_input import extract
from .eval_manifest import manifest
from .evaluate import grade


def run(cases, candidate, repeats=1):
    """Execute a caller-supplied callback against blinded fictional inputs.

    The callback is not sandboxed; caller must ensure it receives only approved
    synthetic input and has no unauthorised tools or network access.
    """
    if not callable(candidate) or type(repeats) is not int or not 1 <= repeats <= 5:
        raise ValueError('candidate callback and repeat count 1–5 required')
    corpus = copy.deepcopy(cases)
    details = manifest(corpus)
    if details['case_count'] > 100:
        raise ValueError('synthetic corpus exceeds 100 cases')
    trials = []
    for case in corpus:
        candidate_input = extract(corpus, case['id'])
        for index in range(repeats):
            try:
                response = candidate(copy.deepcopy(candidate_input))
                result = grade(case, response)
                trials.append({'case_id':case['id'], 'repeat':index + 1,
                               'status':'graded_self_reported', 'label_match':result['passed'],
                               'checks':result['checks'], 'missing':result['missing']})
            except Exception:
                # Never include callback errors or submitted content in the report.
                trials.append({'case_id':case['id'], 'repeat':index + 1, 'status':'candidate_error', 'label_match':False})
    return {'corpus_sha256':details['corpus_sha256'], 'case_count':details['case_count'], 'repeats':repeats,
            'trial_count':len(trials), 'trials':trials, 'callback_type':'caller_supplied_unverified',
            'isolation_verified':False, 'model_execution_verified':False, 'legal_review':'not_recorded',
            'limits':'A label match and self-reported flags are not evidence of legal correctness or safe execution.'}
