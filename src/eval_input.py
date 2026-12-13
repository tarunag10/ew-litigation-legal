"""Extract candidate inputs from a synthetic evaluation corpus, without labels."""
import copy
import json
import sys


def extract(cases, case_id):
    if not isinstance(cases, list) or not isinstance(case_id, str):
        raise ValueError('invalid corpus or case id')
    matches = [item for item in cases if isinstance(item, dict) and item.get('id') == case_id]
    if len(matches) != 1 or not isinstance(matches[0].get('input'), dict):
        raise ValueError('unknown, duplicate or invalid case')
    candidate = matches[0]['input']
    if set(candidate) != {'task', 'documents'} or not isinstance(candidate['task'], str) or not isinstance(candidate['documents'], list):
        raise ValueError('invalid candidate input')
    for doc in candidate['documents']:
        if not isinstance(doc, dict) or not set(doc).issubset({'id', 'text', 'status'}) or not isinstance(doc.get('id'), str) or not isinstance(doc.get('text'), str):
            raise ValueError('invalid candidate document')
    return copy.deepcopy(candidate)


if __name__ == '__main__':
    from .json_input import load_file
    if len(sys.argv) != 3:
        raise SystemExit('usage: python -m src.eval_input CORPUS.json CASE_ID')
    try:
        corpus = load_file(sys.argv[1])
        print(json.dumps(extract(corpus, sys.argv[2]), indent=2))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
