"""A tiny fake of tkinter for tests (owner: M5).

It lets tests/test_ui.py build the REAL panels.py / app.py code and drive it
(type text, press Run, poll the queue) on a machine with no display and no
Tk installed, e.g. a CI server. It stores values (Text, Entry, Var, Treeview
rows) and records calls; it draws nothing.
"""
from __future__ import annotations

import sys
import types


class FakeVar:
    def __init__(self, master=None, value=""):
        self._v = value
        self._traces = []

    def get(self):
        return self._v

    def set(self, v):
        self._v = v
        for cb in list(self._traces):
            cb()

    def trace_add(self, _mode, cb):
        self._traces.append(lambda: cb())


class FakeWidget:
    def __init__(self, master=None, **kw):
        self.master = master
        self.options = dict(kw)
        self.children = []
        self.destroyed = False
        self.bindings = {}
        self.after_jobs = {}
        self.grid_info_set = False
        if master is not None and hasattr(master, "children"):
            master.children.append(self)
        self._var = kw.get("textvariable")
        self._text = kw.get("text", "")

    # --- configuration ---
    def configure(self, cnf=None, **kw):
        self.options.update(cnf or {})
        self.options.update(kw)
        if "text" in kw:
            self._text = kw["text"]

    config = configure

    def cget(self, key):
        return self.options.get(key)

    def __getitem__(self, key):
        return self.options.get(key)

    # --- layout / misc: all no-ops ---
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: None

    def bind(self, seq, fn, add=None):
        self.bindings[seq] = fn

    def after(self, ms, fn=None, *args):
        job = f"after{len(self.after_jobs)}"
        self.after_jobs[job] = (ms, fn)
        return job

    def after_cancel(self, job):
        self.after_jobs.pop(job, None)

    def destroy(self):
        self.destroyed = True

    def winfo_rootx(self):
        return 0

    winfo_rooty = winfo_height = winfo_rootx

    def get_children(self, *a):
        return tuple(getattr(self, "rows", {}).keys())


class FakeEntry(FakeWidget):
    def get(self):
        return self._var.get() if self._var is not None else self._text


class FakeCombobox(FakeEntry):
    def current(self):
        values = list(self.options.get("values", []))
        v = self.get()
        return values.index(v) if v in values else -1


class FakeText(FakeWidget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.content = ""
        self.tags = {}

    def get(self, a="1.0", b="end"):
        return self.content

    def insert(self, index, s, *tags):
        self.content += s

    def delete(self, a, b=None):
        self.content = ""

    def tag_add(self, name, a, b):
        self.tags.setdefault(name, []).append((a, b))

    def tag_remove(self, name, a, b):
        self.tags.pop(name, None)

    def edit_modified(self, flag=None):
        return False


class FakeTreeview(FakeWidget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.rows = {}
        self.headings = {}
        self._n = 0

    def insert(self, parent, index, values=(), **kw):
        self._n += 1
        iid = f"I{self._n}"
        self.rows[iid] = tuple(values)
        return iid

    def delete(self, *items):
        for i in items:
            self.rows.pop(i, None)

    def heading(self, col, **kw):
        self.headings.setdefault(col, {}).update(kw)


class FakeToplevel(FakeWidget):
    pass


class FakeFont:
    def copy(self):
        return FakeFont()

    def configure(self, **kw):
        pass


class FakeCanvas(FakeWidget):
    def __init__(self, figure=None, master=None):
        super().__init__(master)
        self.figure = figure
        self.draw_count = 0

    def get_tk_widget(self):
        return FakeWidget(self.master)

    def draw_idle(self):
        self.draw_count += 1


def install(monkeypatch, dialogs: dict):
    """Put fake tkinter modules into sys.modules; returns the fake `tk`."""
    tk = types.ModuleType("tkinter")
    ttk = types.ModuleType("tkinter.ttk")
    font = types.ModuleType("tkinter.font")
    fd = types.ModuleType("tkinter.filedialog")
    mb = types.ModuleType("tkinter.messagebox")
    backend = types.ModuleType("matplotlib.backends.backend_tkagg")

    for name in ("Frame", "Label", "Button", "Menu", "Scrollbar"):
        setattr(tk, name, FakeWidget)
    tk.Text, tk.Toplevel, tk.Widget = FakeText, FakeToplevel, FakeWidget
    tk.StringVar = tk.IntVar = FakeVar
    tk.Tk = FakeWidget
    for name in ("Frame", "Label", "Button", "LabelFrame", "Radiobutton",
                 "Scrollbar", "Notebook", "Progressbar", "Panedwindow"):
        setattr(ttk, name, FakeWidget)
    ttk.Entry, ttk.Combobox, ttk.Treeview = FakeEntry, FakeCombobox, FakeTreeview
    font.nametofont = lambda name: FakeFont()
    font.Font = FakeFont
    tk.font = font

    def record(kind, result=None):
        def f(*a, **k):
            dialogs.setdefault(kind, []).append((a, k))
            return dialogs.get(kind + "_return", result)
        return f
    for n in ("showerror", "showinfo", "showwarning"):
        setattr(mb, n, record(n))
    fd.askopenfilename = record("askopenfilename", "")
    fd.asksaveasfilename = record("asksaveasfilename", "")
    tk.filedialog, tk.messagebox, tk.ttk = fd, mb, ttk
    backend.FigureCanvasTkAgg = FakeCanvas

    for name, mod in (("tkinter", tk), ("tkinter.ttk", ttk),
                      ("tkinter.font", font), ("tkinter.filedialog", fd),
                      ("tkinter.messagebox", mb),
                      ("matplotlib.backends.backend_tkagg", backend)):
        monkeypatch.setitem(sys.modules, name, mod)
    for name in ("src.ui.panels", "src.ui.app"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    return tk
