"""Single-user review of fictional workspaces. No network or external actions."""
import argparse
from contextlib import closing, contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import sys

from ..json_input import load_file
from ..review_changes import compare
from ..review_service import report
from .repository import Workspace, _private, _root

EXAMPLE = Path(__file__).resolve().parents[2] / 'examples/workspace-case-synthetic.json'
NOTICE = 'Offline  •  Fictional cases  •  Read only  •  Human review required'
UNAVAILABLE = 'Cannot verify this workspace. Check location, access, revision and installed version.'
FAILURES = (ImportError, OSError, sqlite3.Error, ValueError, KeyError, TypeError, OverflowError,
            AttributeError, RecursionError, IndexError)
SECTIONS = ('Review', 'Intake', 'Dates', 'Evidence', 'Research', 'Actions', 'Changes', 'Issues')


@contextmanager
def reader(path):
    from .vault import Vault
    if isinstance(path, Vault):
        with path._open() as db:
            db.execute('PRAGMA query_only=ON')
            yield db
        return
    if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
            or _root(path.parent) != path.parent):
        raise ValueError
    _private(path.parent)
    _private(path)
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN')
        if db.execute('PRAGMA user_version').fetchone() != (1,):
            raise ValueError
        yield db


def clean(value):
    # Escape line breaks, terminal commands and invisible direction controls in imported labels.
    return ''.join(c if c.isprintable() else ascii(c)[1:-1] for c in str(value))


def display(value):
    if value is None:
        return 'Unknown'
    if isinstance(value, (dict, list)):
        return '\n'.join(clean(line) for line in json.dumps(
            value, indent=2, ensure_ascii=False).split('\n'))
    return clean(value)


@dataclass(frozen=True)
class Entry:
    mid: str
    number: int
    checksum: str
    label: str
    earliest: str | None


def verified(db, mid, number):
    case = Workspace._read(db, mid, number)
    check = report(case)
    if not check['result']['valid']:
        raise ValueError
    return case, check


def portfolio(path, search=''):
    rows = []
    with reader(path) as db:
        for mid, number in db.execute('SELECT id,head FROM matter ORDER BY id'):
            if type(number) is not int or number < 1:
                raise ValueError
            case, check = verified(db, mid, number)
            matter = case['graph']['matter']
            intake = case['instructions']
            dates = list(intake['urgent_dates'] or [])
            dates.extend(o['due_date'] for o in case['obligations'] if o['due_date'])
            earliest = min(dates, default=None)
            risk = earliest or ('Dates unknown' if intake['urgent_dates'] is None else 'No risk date supplied')
            if any(o['due_date'] is None for o in case['obligations']) or (
                    earliest and intake['urgent_dates'] is None):
                risk += ' • Missing dates'
            label = '  |  '.join(display(v) for v in (mid, matter['route'], intake['decision_owner'],
                                                      risk, check['result']['status'], f'v{number}'))
            if search.casefold() in label.casefold():
                rows.append(Entry(mid, number, check['snapshot_sha256'], label, earliest))
    return sorted(rows, key=lambda r: (r.earliest is None, r.earliest or '', r.mid))


def detail(path, entry, section):
    if section not in SECTIONS:
        raise ValueError
    with reader(path) as db:
        head = db.execute('SELECT head FROM matter WHERE id=?', (entry.mid,)).fetchone()
        if head != (entry.number,):
            raise ValueError
        case, check = verified(db, entry.mid, entry.number)
        if check['snapshot_sha256'] != entry.checksum:
            raise ValueError
        if section=='Issues':
            from .issues import project
            queue = project(db,entry.mid,entry.number)
        changes = None
        if entry.number > 1:
            prior, _ = verified(db, entry.mid, entry.number - 1)
            changes = compare(prior, case)
    graph, context = case['graph'], case['instructions']
    matter = graph['matter']
    lines = [entry.label, 'Structural checks only. No approval or deadline certification.',
             'Supplied urgent dates: ' + display(context['urgent_dates'])]
    if changes and changes['changes']:
        lines.append('Changed revision. Recheck dependencies in Changes.')
    lines.extend(['', section.upper()])
    if section == 'Review':
        lines.extend(['Task: ' + display(context['current_task']),
                      'Review instant: ' + display(context['as_of_instant']),
                      'Snapshot SHA-256: ' + entry.checksum,
                      'Structural blockers: ' + display(check['result']['blockers']),
                      'Findings: ' + display(matter['findings'])])
    elif section == 'Intake':
        lines.extend([display({k: matter[k] for k in ('jurisdiction', 'court', 'route', 'stage', 'as_of')}),
                      display(context), 'Parties: ' + display(graph['parties'])])
    elif section == 'Dates':
        events = sorted(graph['events'], key=lambda e: e.get('date') or 'unknown')
        lines.extend(['Recorded events: ' + display(events), 'Conflicts: ' + display(graph['conflicts']),
                      'Obligations: ' + display(case['obligations'])])
    elif section == 'Evidence':
        lines.append('Untrusted document content. Verify every source and pinpoint.')
        from .intake import inventory, reviews
        lines.append('Exhibit inventory: '+display(inventory(case)))
        lines.append('Passage reviews: '+display(reviews(case)))
        for doc in matter['documents']:
            if 'intake' in doc:
                if doc['intake']['options']['privilege']!='internal' or doc['superseded']:
                    continue
                lines.append('OCR derivative, unverified: '+display(doc['intake']['ocr']))
            lines.append(display({key: doc.get(key) for key in (
                'id', 'version', 'status', 'superseded', 'source_format', 'source_sha256',
                'locations_complete', 'locations')}))
    elif section == 'Research':
        lines.extend(['Stored references only. Currency unchecked.', display(matter['authorities'])])
    elif section == 'Actions':
        lines.append(display(graph['actions']))
    elif section == 'Issues':
        lines.append(f"Pending reviews: {queue['pending']}. Local entries do not grant approval.")
        for item in queue['issues']:
            lines.append(' | '.join(display(item[k]) for k in
                         ('state','subject_type','subject_id','owner_id','review_by','next_action')))
            if 'dependency' in item:
                lines.append('Changed dependency: '+display(item['dependency']))
        lines.append('Recorded actions: '+display(queue['history']))
    elif section == 'Changes':
        lines.append(display(changes) if changes else 'First revision.')
    return '\n\n'.join(lines)


FIELDS = ('scope','client_objective','current_task','decision_owner','party_capacity','court_list')
EDIT_NOTICE = 'Fictional intake editing enabled. Saving creates a revision. Human review required.'


def edit(path, entry, field, value, confirm):
    import uuid
    store = Workspace(path.parent) if isinstance(path,Path) else path
    if (field not in FIELDS or not isinstance(value,str) or not value.isprintable()
            or not value.strip() or len(value)>500):
        raise ValueError('invalid intake change')
    case = store.read(entry.mid,entry.number)
    if report(case)['snapshot_sha256']!=entry.checksum:
        raise ValueError('stale selection')
    old = case['instructions'][field]
    if old==value.strip():
        return False
    case['instructions'][field] = value.strip()
    result = report(case)['result']
    if not result['valid']:
        raise ValueError('invalid revision')
    preview = '\n'.join([f'{clean(entry.mid)} v{entry.number} • {field}', 'From '+display(old),
                         'To '+display(value.strip()), 'New status '+display(result['status']),
                         'Recheck prior reviews, evidence and dates. Save a new revision?'])
    if confirm(preview) is not True:
        return False
    store.save(case,base=entry.number,request_id='edit-'+uuid.uuid4().hex)
    return True


def terminal(path, editing=False):
    search = ''
    print(EDIT_NOTICE if editing else NOTICE)
    if editing:
        print('Use NUMBER edit to change intake details.')
    while True:
        rows = portfolio(path, search)
        for i, row in enumerate(rows, 1):
            print(i, row.label)
        print('No matches.' if not rows else 'Select a number and optional section: ' + ', '.join(SECTIONS))
        try:
            value = input('Number, /search, / to clear or q to close > ').strip()
        except EOFError:
            return
        if value == 'q':
            return
        if value.startswith('/'):
            search = value[1:]
            continue
        number, _, section = value.partition(' ')
        section = section.strip().title() or 'Review'
        if editing and section=='Edit' and number.isdecimal() and len(number)<=9 and 1<=int(number)<=len(rows):
            try:
                field = input('Field ('+', '.join(FIELDS)+') > ').strip()
                value = input('New value > ')
                def confirm(preview):
                    print(preview)
                    return input('Type SAVE to confirm > ')=='SAVE'
                print('Revision saved.' if edit(path,rows[int(number)-1],field,value,confirm) else 'No changes.')
            except EOFError:
                return
            except FAILURES:
                print('Edit refused. Check the field, value and latest revision.')
            continue
        if (not number.isdecimal() or len(number) > 9 or not 1 <= int(number) <= len(rows)
                or section not in SECTIONS):
            print('Choose a listed number and section.')
            continue
        print(detail(path, rows[int(number)-1], section))


def desktop(path, editing=False):
    import tkinter as tk
    from tkinter import ttk
    from tkinter.scrolledtext import ScrolledText
    from tkinter.font import nametofont

    root = tk.Tk()
    root.title('Litigation review')
    root.geometry('1050x800')
    root.columnconfigure(0, weight=1)
    root.rowconfigure(5, weight=1)
    font = nametofont('TkDefaultFont')
    font.configure(size=16)
    rows = []
    ttk.Label(root, text=EDIT_NOTICE if editing else NOTICE, wraplength=600).grid(row=0, sticky='w', padx=12, pady=8)
    bar = ttk.Frame(root)
    bar.grid(row=1, sticky='ew', padx=12)
    bar.columnconfigure(1, weight=1)
    ttk.Label(bar, text='Search portfolio').grid(row=0, column=0)
    query = ttk.Entry(bar, font=font)
    query.grid(row=0, column=1, sticky='ew', padx=8)
    choices = tk.Listbox(root, height=5, font=font, exportselection=False, highlightthickness=3)
    choices.grid(row=2, sticky='ew', padx=12, pady=(10, 0))
    scroll = ttk.Scrollbar(root, orient='horizontal', command=choices.xview)
    scroll.grid(row=3, sticky='ew', padx=12)
    choices.configure(xscrollcommand=scroll.set)
    toolbar = ttk.Frame(root)
    toolbar.grid(row=4, sticky='ew', padx=12, pady=10)
    section = ttk.Combobox(toolbar, state='readonly', values=SECTIONS, font=font, width=12)
    section.current(0)
    section.pack(side='left')
    view = ScrolledText(root, wrap='word', font=font, padx=18, pady=12, width=20,
                        background='#ffffff', foreground='#142330', highlightthickness=3,
                        takefocus=True, state='disabled')
    view.grid(row=5, sticky='nsew', padx=12, pady=(0, 12))

    def show(value):
        view.configure(state='normal')
        view.delete('1.0', 'end')
        view.insert('1.0', value)
        view.yview_moveto(0)
        view.configure(state='disabled')

    def select(event=None):
        selected = choices.curselection()
        try:
            show(detail(path, rows[selected[0]], section.get()) if selected else 'Select a matter.')
        except FAILURES:
            show(UNAVAILABLE + ' Refresh the portfolio.')
            query.focus_set()

    def refresh(event=None):
        rows.clear()
        choices.delete(0, 'end')
        try:
            rows.extend(portfolio(path, query.get()))
        except FAILURES:
            show(UNAVAILABLE)
            query.focus_set()
            return
        for row in rows:
            choices.insert('end', row.label)
        show('Select a matter.' if rows else 'No matches. Clear the search or check your workspace.')

    def zoom(delta):
        font.configure(size=max(12, min(32, font.cget('size') + delta)))

    if editing:
        from tkinter import simpledialog, messagebox
        def change():
            choice = choices.curselection()
            if not choice:
                show('Select a matter first.')
                return
            entry = rows[choice[0]]
            field = simpledialog.askstring('Intake field',', '.join(FIELDS),parent=root)
            if field is None:
                return
            value = simpledialog.askstring('New value',clean(field),parent=root)
            if value is None:
                return
            def confirm(preview):
                return messagebox.askyesno('Confirm revision',preview,parent=root,default='no')
            try:
                if edit(path,entry,field,value,confirm):
                    refresh()
                    show('Revision saved. Select the matter to review changes.')
            except FAILURES:
                show('Edit refused. Refresh and check the field, value and revision.')
        ttk.Button(toolbar,text='Edit intake',command=change).pack(side='left')
    ttk.Button(bar, text='Refresh', command=refresh).grid(row=0, column=2)
    ttk.Button(toolbar, text='Larger text', command=lambda: zoom(2)).pack(side='left', padx=8)
    ttk.Button(toolbar, text='Smaller text', command=lambda: zoom(-2)).pack(side='left')
    ttk.Button(toolbar, text='Close', command=root.destroy).pack(side='right')
    choices.bind('<<ListboxSelect>>', select)
    section.bind('<<ComboboxSelected>>', select)
    query.bind('<Return>', refresh)
    root.bind('<Escape>', lambda event: root.destroy())
    root.report_callback_exception = lambda *_: show(UNAVAILABLE)
    refresh()
    query.focus_set()
    # End the encrypted session on inactivity. Unlock again in a fresh process.
    if not isinstance(path, Path):
        timer = None

        def touch(event=None):
            nonlocal timer
            if timer is not None:
                root.after_cancel(timer)
            timer = root.after(300000, root.destroy)

        for event in ('<KeyPress>', '<ButtonPress>', '<MouseWheel>'):
            root.bind_all(event, touch, add='+')
        touch()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from ..version import add_version
    add_version(parser)
    parser.add_argument('--root', type=Path, required=True, help='private workspace outside this checkout')
    parser.add_argument('--sample', action='store_true', help='create a fresh fictional workspace first')
    parser.add_argument('--terminal', action='store_true', help='use the text interface')
    parser.add_argument('--vault', action='store_true', help='require an encrypted workspace')
    parser.add_argument('--edit',action='store_true',help='enable confirmed intake revisions')
    args = parser.parse_args()
    try:
        if args.vault:
            from .vault import Vault, prompt
            password = prompt(confirm=args.sample)
            path = Vault.create(args.root,password) if args.sample else Vault(args.root,password)
            if args.sample:
                path.save(load_file(EXAMPLE), base=0, request_id='sample')
            path.verify()
        else:
            if args.sample:
                Workspace.create(args.root).save(load_file(EXAMPLE), base=0, request_id='sample')
            path = Workspace(args.root).path
        if not args.terminal:
            try:
                import tkinter
            except ImportError:
                print('Tk unavailable. Opening text interface.')
            else:
                try:
                    desktop(path,args.edit)
                    return 0
                except tkinter.TclError:
                    print('Display unavailable. Opening text interface.')
        terminal(path,args.edit)
        return 0
    except FAILURES:
        print(UNAVAILABLE, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
