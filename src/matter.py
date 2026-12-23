"""Validate a bounded litigation matter record; never establishes legal readiness."""
import json
import sys
from datetime import date
from urllib.parse import urlsplit
from .evidence_anchor import validate_anchor
from .conflicts import compare_claims, finding_claims
from .rule_register import assess_authority

ROUTES = {"part7", "part8", "company-restoration", "company-charge", "unknown"}
STATUSES = {"evidenced", "asserted", "missing", "unverified", "conflicting"}
KINDS = {"fact", "legal", "issue", "recommendation"}


def _authority_url(value):
    """Check structure only. No network request or trust decision."""
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 or c == '\\' for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == 'https' and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None
                and not parsed.netloc.endswith(':') and parsed.port != 0)
    except ValueError:
        return False


def _date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _validate(record):
    """Return errors and unresolved items; input and quoted text remain caller-controlled."""
    errors, blockers = [], []
    if not isinstance(record, dict):
        return {"valid": False, "status": "blocked", "errors": ["record must be an object"], "blockers": [], "human_review_required": True}
    for key in ("matter_id", "court", "stage", "as_of"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            errors.append("missing " + key)
    if not _date(record.get("as_of")):
        errors.append("as_of must be an ISO date")
    if record.get("jurisdiction") != "england-and-wales":
        errors.append("jurisdiction must be england-and-wales")
    if record.get("route") not in ROUTES:
        errors.append("unrecognised route")
    elif record["route"] == "unknown":
        blockers.append("route unresolved")
    docs, authorities = {}, {}
    for field, target in (("documents", docs), ("authorities", authorities)):
        items = record.get(field)
        if not isinstance(items, list):
            errors.append(field + " must be an array")
            continue
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
                errors.append(field + " contains an invalid id")
                continue
            ident = item["id"]
            if ident in target:
                errors.append("duplicate " + field + " id: " + ident)
                continue
            target[ident] = item
            if field == "documents":
                if 'intake' in item:
                    from .workspace.intake import validate as validate_intake
                    validate_intake(item,record['matter_id'])
                if item.get("status") not in {"available", "partial", "missing", "unreadable"}:
                    errors.append("invalid document status: " + ident)
                if not isinstance(item.get("version"), str) or not item["version"].strip():
                    errors.append("missing document version: " + ident)
                if item.get("status") != "available":
                    blockers.append("incomplete document: " + ident)
                if not isinstance(item.get("text"), str):
                    errors.append("document text must be supplied explicitly: " + ident)
            else:
                if 'rule_version_id' in item and (not isinstance(item['rule_version_id'], str) or not item['rule_version_id'].strip()):
                    errors.append('invalid rule version id: ' + ident)
                if item.get("status") not in {"verified", "unverified", "superseded"}:
                    errors.append("invalid authority status: " + ident)
                if item.get("status") != "verified" or not _date(item.get("checked_on")) or item.get("checked_on") != record.get("as_of"):
                    blockers.append("authority not verified for as_of: " + ident)
                if not _authority_url(item.get("url")) or not isinstance(item.get("pinpoint"), str) or not item["pinpoint"].strip():
                    errors.append("authority needs https URL and pinpoint: " + ident)
    if not docs:
        blockers.append("no documents supplied")
    findings = record.get("findings")
    if not isinstance(findings, list) or not findings:
        errors.append("findings must be a nonempty array")
        findings = []
    keys = set()
    for finding in findings:
        if not isinstance(finding, dict):
            errors.append("invalid finding")
            continue
        key = finding.get("key")
        if not isinstance(key, str) or not key.strip():
            errors.append("finding missing key")
            continue
        if key in keys:
            errors.append("duplicate finding key: " + key)
        keys.add(key)
        status, kind = finding.get("status"), finding.get("kind")
        if status not in STATUSES or kind not in KINDS:
            errors.append("invalid finding status or kind: " + key)
        if not isinstance(finding.get("value"), str) or not finding["value"].strip():
            errors.append("finding missing value: " + key)
        if 'event_date' in finding and not _date(finding['event_date']):
            errors.append('invalid finding event date: ' + key)
        if finding.get("severity") not in {"routine", "material", "critical"} or finding.get("urgency") not in {"normal", "urgent", "unknown"}:
            errors.append("invalid severity or urgency: " + key)
        if status != "evidenced" or finding.get("severity") == "critical" or finding.get("urgency") in {"urgent", "unknown"}:
            blockers.append("finding requires review: " + key)
        refs = finding.get("evidence", [])
        auths = finding.get("authority_ids", [])
        if not isinstance(refs, list) or not isinstance(auths, list):
            errors.append("finding references must be arrays: " + key)
            continue
        if status == "evidenced" and kind in {"fact", "issue"} and not refs:
            errors.append("evidenced finding missing evidence: " + key)
        if status == "evidenced" and kind == "legal" and not auths:
            errors.append("legal finding missing authority: " + key)
        for ref in refs:
            if not isinstance(ref, dict) or not isinstance(ref.get("document_id"), str) or ref.get("document_id") not in docs:
                errors.append("unknown evidence document: " + key)
                continue
            anchor_errors, anchor_blockers = validate_anchor(ref, docs, record.get("matter_id"), finding.get("event_date") if kind in {"fact", "issue"} else None)
            errors.extend("finding " + key + ": " + x for x in anchor_errors)
            blockers.extend("finding " + key + ": " + x for x in anchor_blockers)
        for aid in auths:
            if not isinstance(aid, str) or aid not in authorities:
                errors.append("unknown authority: " + key)
            elif kind == "legal":
                assessment = assess_authority(authorities[aid], record, finding.get('event_date'))
                blockers.extend("finding " + key + ": " + b for b in assessment["blockers"])
    claim_errors, claim_blockers = compare_claims(finding_claims(record))
    errors.extend(claim_errors)
    blockers.extend(claim_blockers)
    return {"valid": not errors, "status": "blocked" if errors or blockers else "ready_for_human_review", "errors": errors, "blockers": sorted(set(blockers)), "human_review_required": True}


def validate(record):
    try:
        return _validate(record)
    except (TypeError, KeyError, ValueError):
        return {"valid": False, "status": "blocked", "errors": ["malformed record"], "blockers": [], "human_review_required": True}


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.matter /approved/private/matter.json")
    try:
        from .json_input import load_file
        result = validate(load_file(sys.argv[1]))
    except (OSError, ValueError) as exc:
        raise SystemExit("Unable to read JSON: " + str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()
