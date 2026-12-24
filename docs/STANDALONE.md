# Standalone fictional litigation review

Use this single-user viewer on an approved private computer for synthetic cases only. Python 3.10–3.12, SQLite and London timezone data are required. Tk is optional. The viewer opens a native window or a text interface with the same eight sections. It opens no browser or socket and requires no API, plugin or account. It uses the existing case review service.

## First use

From the repository root in a POSIX shell, create a new fictional workspace under a private folder outside the checkout.

```sh
ROOT="$(mktemp -d)/review"
python3 -m src.workspace.app --root "$ROOT" --sample
```

The sample option creates a directory, database and first fictional revision. It refuses to reuse any existing destination. Omit that flag when reopening. The temporary folder is for demonstration only and can disappear after reboot. To inspect a pre-existing synthetic workspace use the same root as in the [revision pilot](WORKSPACE_PILOT.md).

```sh
python3 -m src.workspace.app --root "$ROOT" --terminal
```

The viewer opens the SQLite database in read-only mode, checks permissions on POSIX, refuses unsupported schema versions and rechecks each selected snapshot. A change of revision between portfolio and detail requires refreshing the list. A screen already open remains a snapshot. Refresh before each review.

## Walkthrough

1. Search for SYN-001 or part8. Search matches reference, route, decision owner, earliest supplied risk, review state or revision. Dates supplied as urgent or due appear first in ascending order. Missing dates remain visible. Event dates are separate.
2. In the window press Enter to refresh. Tab to the list, choose with the arrow keys, then use the section selector. Use the text size controls or the terminal for zoom. Escape closes the window.
3. In text mode use `/part8`, then `1 Dates`, `1 Evidence`, `1 Research` and `1 Changes`. Use `/` to reset and `q` to quit. Numbers refer to the current filtered list.
4. Review shows the structural result, findings, task and snapshot digest. Intake contains supplied instructions. Dates preserves conflicting events and obligations. Evidence shows document versions, location coverage and stored text as untrusted input. Research shows cached references. Actions shows supplied ownership and statuses. Changes compares the current and immediately preceding revisions. A prior decision can require review even when structural checks pass.
5. For a negative test revise a fictional case via the existing CLI, adding a past urgent date. Refresh and search for blocked. Verify the past date on Review and the changed dependencies on Changes. An invalid snapshot or unknown schema should produce an access or verification message without case details.

## Limits

The application defaults to read-only review. Enable [confirmed intake edits](REVIEW_OPERATIONS.md) with --edit. It does not verify legal currency, calculate deadlines, approve tasks, connect to live communications, or release documents. Use separate supervised commands for specific checks. SQLite and terminal scrollback are unencrypted by default. Use [the optional encrypted revision store](PROTECTED_WORKSPACE.md) with --vault for local storage protection. No guarantees are made about reviewer identity, backup, retention, OS clipboard, shared screens or storage protection. Do not import client material. Close the viewer before changing the installation. This is a source distribution without a signed installer or database migration.

Run `python3 -m unittest discover -s tests -p test_workspace_app.py -v` for the shared view, SQLite controls and terminal walkthrough. Verify graphical layout, keyboard interaction, screen reader navigation and scaling manually on each target with Tk installed. Headless tests do not verify those behaviours.
