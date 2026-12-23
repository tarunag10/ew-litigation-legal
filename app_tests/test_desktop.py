"""Exercise real Tk widgets under an isolated display in CI."""
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
from unittest import TestCase, mock

from src.workspace.app import desktop, EXAMPLE, SECTIONS, detail, portfolio
from src.workspace.repository import Workspace
from src.json_input import load_file


def children(widget):
    for w in widget.winfo_children():
        yield w
        yield from children(w)


class DesktopTests(TestCase):
    def test_window(self):
        with tempfile.TemporaryDirectory() as parent:
            store = Workspace.create(Path(parent)/'sample')
            store.save(load_file(EXAMPLE), base=0, request_id='fixture')
            entry, = portfolio(store.path)

            def exercise(window):
                try:
                    window.update()
                    widgets = list(children(window))
                    cases, = [w for w in widgets if isinstance(w, tk.Listbox)]
                    section, = [w for w in widgets if isinstance(w, ttk.Combobox)]
                    view, = [w for w in widgets if isinstance(w, tk.Text)]
                    search, = [w for w in widgets if isinstance(w, ttk.Entry) and w is not section]
                    buttons = {w.cget('text'):w for w in widgets if isinstance(w, ttk.Button)}
                    self.assertEqual(cases.size(), 1)
                    cases.selection_set(0)
                    for i, name in enumerate(SECTIONS):
                        section.current(i)
                        section.event_generate('<<ComboboxSelected>>')
                        window.update()
                        self.assertEqual(view.get('1.0','end-1c'),detail(store.path,entry,name))
                        self.assertEqual(str(view.cget('state')), 'disabled')
                    buttons['Larger text'].invoke()
                    buttons['Smaller text'].invoke()
                    search.insert(0,'unmatched')
                    buttons['Refresh'].invoke()
                    self.assertEqual(cases.size(),0)
                    self.assertIn('No matches',view.get('1.0','end'))
                finally:
                    window.destroy()

            with mock.patch.object(tk.Tk, 'mainloop', exercise):
                desktop(store.path)

    def test_edit(self):
        with tempfile.TemporaryDirectory() as parent:
            store = Workspace.create(Path(parent)/'sample')
            store.save(load_file(EXAMPLE),base=0,request_id='fixture')

            def exercise(window):
                try:
                    window.update()
                    widgets = list(children(window))
                    cases, = [w for w in widgets if isinstance(w,tk.Listbox)]
                    cases.selection_set(0)
                    buttons = {w.cget('text'):w for w in widgets if isinstance(w,ttk.Button)}
                    with mock.patch('tkinter.simpledialog.askstring',side_effect=['scope','Review appeal']), \
                            mock.patch('tkinter.messagebox.askyesno',return_value=True):
                        buttons['Edit intake'].invoke()
                    entry, = portfolio(store.path)
                    self.assertEqual(entry.number,2)
                    self.assertEqual(store.read(entry.mid,2)['instructions']['scope'],'Review appeal')
                finally:
                    window.destroy()

            with mock.patch.object(tk.Tk,'mainloop',exercise):
                desktop(store.path,editing=True)
