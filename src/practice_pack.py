"""Recheck every subject before unlocking a single internal product preview."""
import argparse
import json
from . import practice_workflow, form_workflow, draft_workflow
from .json_input import load_file
from .review_service import digest


def preview(product, workflows, *, previous=None):
    result = dict(status='blocked', human_review_required=True, decision=None,
                  external_action_authorised=False, preview=None, blockers=[])
    try:
        if not isinstance(workflows,list) or not 1 <= len(workflows) <= 32:
            raise ValueError
        form = 'form_id' in product
        code = product['form_id' if form else 'template_id']
        reports = [practice_workflow.run(w) for w in workflows]
        if any(r['products'] != [code] for r in reports):
            result['blockers'] = ['product_review_required'] + sorted({b for r in reports for b in r['blockers']})
            return result
        common = ('actor','as_of','authority_version','forum','territory','workflow','matter_id')
        first = workflows[0]
        if (any(w[k] != first[k] for w in workflows for k in common)
                or any(product[k] != first[k] for k in ('workflow','matter_id'))):
            raise ValueError
        subjects = [w['subject'] for w in workflows]
        if len(set(subjects)) != len(subjects) or (form and subjects != product['subject_ids']):
            result['blockers'].append('subject_inventory_mismatch')
            return result
        if not form and product['as_of'] != first['as_of']:
            raise ValueError
        # Each selection review explicitly names the precise product input, including its evidence.
        suffix = ' product-sha256=' + digest(product)
        for workflow in workflows:
            selection = next(r for r in workflow['reviews']
                             if r['check_id'] == first['workflow'] + '.product_selection')
            if not selection['basis'].endswith(suffix):
                result['blockers'].append('product_binding_required')
                return result
        if form and product.get('edition') is not None and product['edition']['as_of'] != first['as_of']:
            raise ValueError
        if form and ('pdf_fields' in product or 'pdf_territory' in product):
            from .form_pdf import project, registry
            spec = registry()[code]
            territory = product.get('pdf_territory')
            if territory and territory.lower().replace(' ', '-') != first['territory']:
                raise ValueError
            fields = project(product, spec)
            output = form_workflow.prepare({k:v for k,v in product.items()
                                            if k not in ('pdf_fields','pdf_territory')})
            output.update(pdf_projection=fields, pdf_map_sha256=digest(spec))
        else:
            output = form_workflow.prepare(product) if form else draft_workflow.render(product)
        if output['status'] != 'provisional_human_review_required':
            result['blockers'] = ['product_blocked', *output['blockers']]
            return result
        checksum = digest([reports, product, output])
        if previous is not None and checksum != previous:
            result['blockers'].append('stale_product')
            return result
        result.update(status=output['status'], preview=output, pack_sha256=checksum,
                      subject_count=len(subjects), owner=reports[0]['owner'],
                      next_review=min(r['next_review'] for r in reports))
    except (StopIteration, ValueError, KeyError, OSError, TypeError, AttributeError, RecursionError, OverflowError):
        result['blockers'].append('invalid_or_mismatched_inputs')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from .version import add_version
    add_version(parser)
    parser.add_argument('product')
    parser.add_argument('workflow', nargs='+')
    parser.add_argument('--previous')
    args = parser.parse_args()
    try:
        if len(args.workflow) > 32:
            raise ValueError
        result = preview(load_file(args.product), [load_file(w) for w in args.workflow], previous=args.previous)
    except (OSError, ValueError):
        result = preview(None, [])
    print(json.dumps(result, indent=2))
    return 2 if result['status'] == 'blocked' else 0


if __name__ == '__main__':
    raise SystemExit(main())
