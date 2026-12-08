"""Results viewer for the unbounded knapsack study.   Run:  python app.py [results.csv]

This app is a VIEWER. It never times anything itself:
  - Charts tab:    draws results.csv (written by bench.py). No algorithm runs here.
  - Benchmark tab: launches bench.py as a separate process (same child process, RAM cap and
                   perf_counter as a command-line run), then sits idle until it finishes.
  - Live tab:      quick runs with a budget slider. One run in this process, so the times are
                   INDICATIVE only. States and profit do not depend on the machine.

Needs matplotlib:  pip install matplotlib
"""

import os
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from functools import reduce
from math import gcd
from tkinter import filedialog, messagebox, ttk

try:
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure
except ImportError:
    sys.exit("This app needs matplotlib. Install it with:  pip install matplotlib")

import charts

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ITEMS = os.path.join(HERE, "items.csv")

CHART_CHOICES = [
    ("Time against budget", "vsW", "time_ms"),
    ("Peak memory against budget", "vsW", "peak_kb"),
    ("DP states against budget", "vsW", "states"),
    ("Proposed vs others: times faster", "speed", "time_ms"),
    ("Proposed vs others: times less memory", "speed", "peak_kb"),
    ("Ablation at one budget", "abl", None),
    ("Pure greedy vs optimal profit", "gap", None),
    ("Table: time (ms)", "table", "time_ms"),
    ("Table: peak memory (KB)", "table", "peak_kb"),
    ("Table: DP states", "table", "states"),
    ("Table: profit", "table", "profit"),
    ("Findings from the data", "find", None),
]


# ---------------------------------------------------------------------------
# Charts tab
# ---------------------------------------------------------------------------

class ChartsTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=6)
        self.app = app
        self.lookup = {label: (kind, metric) for label, kind, metric in CHART_CHOICES}

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Button(top, text="Open results...", command=app.open_results).pack(side="left")
        ttk.Button(top, text="Export HTML report...", command=app.export_report).pack(side="left", padx=6)
        self.info = ttk.Label(top, text="No results loaded", foreground="#555")
        self.info.pack(side="left", padx=10)

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(6, 4))
        ttk.Label(bar, text="Chart").pack(side="left")
        self.chart_var = tk.StringVar(value=CHART_CHOICES[0][0])
        self.chart_box = ttk.Combobox(bar, textvariable=self.chart_var, state="readonly", width=36,
                                      values=[c[0] for c in CHART_CHOICES])
        self.chart_box.pack(side="left", padx=(4, 14))
        ttk.Label(bar, text="Items n").pack(side="left")
        self.n_var = tk.StringVar()
        self.n_box = ttk.Combobox(bar, textvariable=self.n_var, state="readonly", width=6)
        self.n_box.pack(side="left", padx=(4, 14))
        ttk.Label(bar, text="Budget W (ablation)").pack(side="left")
        self.W_var = tk.StringVar()
        self.W_box = ttk.Combobox(bar, textvariable=self.W_var, state="readonly", width=12)
        self.W_box.pack(side="left", padx=4)
        for box in (self.chart_box, self.n_box, self.W_box):
            box.bind("<<ComboboxSelected>>", self.render)

        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.render()

    def refresh_choices(self):
        rows = self.app.rows
        ns = [str(n) for n in charts.item_counts(rows)]
        self.n_box["values"] = ns
        if ns and self.n_var.get() not in ns:
            self.n_var.set(ns[-1])
        self.update_W_choices()

    def update_W_choices(self):
        rows = self.app.rows
        if not rows or not self.n_var.get():
            return
        Ws = [f"{w:,}" for w in charts.budgets(rows, int(self.n_var.get()))]
        self.W_box["values"] = Ws
        if Ws and self.W_var.get() not in Ws:
            self.W_var.set(Ws[-1])

    def set_info(self, text):
        self.info.config(text=text)

    def render(self, event=None):
        if event is not None and event.widget is self.n_box:
            self.update_W_choices()
        for child in self.body.winfo_children():
            child.destroy()
        rows = self.app.rows
        if not rows:
            ttk.Label(self.body, text="No results loaded.\nClick 'Open results...' or run the benchmark.",
                      justify="center").pack(pady=60)
            return
        kind, metric = self.lookup[self.chart_var.get()]
        self.n_box.state(["disabled"] if kind in ("gap", "find") else ["!disabled"])
        self.W_box.state(["!disabled"] if kind == "abl" else ["disabled"])
        n = int(self.n_var.get()) if self.n_var.get() else None
        if kind == "vsW":
            self.show_figure(charts.fig_vs_W(rows, n, metric))
        elif kind == "speed":
            self.show_figure(charts.fig_speedup(rows, n, metric))
        elif kind == "abl":
            self.show_figure(charts.fig_ablation(rows, n, int(self.W_var.get().replace(",", ""))))
        elif kind == "gap":
            self.show_figure(charts.fig_gap(rows))
        elif kind == "table":
            self.show_table(*charts.table_rows(rows, n, metric))
        else:
            self.show_findings(charts.findings(rows))

    def show_figure(self, fig):
        canvas = FigureCanvasTkAgg(fig, master=self.body)
        toolbar = NavigationToolbar2Tk(canvas, self.body, pack_toolbar=False)
        toolbar.update()
        toolbar.pack(side="bottom", fill="x")
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()

    def show_table(self, header, body):
        cols = [f"c{i}" for i in range(len(header))]
        tree = ttk.Treeview(self.body, columns=cols, show="headings", height=14)
        for c, h in zip(cols, header):
            tree.heading(c, text=h)
            tree.column(c, width=150 if c != "c0" else 100, anchor="e", stretch=True)
        for line in body:
            tree.insert("", "end", values=line)
        tree.pack(fill="both", expand=True)

    def show_findings(self, items):
        text = tk.Text(self.body, wrap="word", font=("TkDefaultFont", 11), padx=10, pady=10)
        text.insert("1.0", "\n\n".join("- " + s for s in items) or "No findings yet.")
        text.config(state="disabled")
        text.pack(fill="both", expand=True)


# ---------------------------------------------------------------------------
# Benchmark tab: launches bench.py, then stays idle
# ---------------------------------------------------------------------------

class BenchTab(ttk.Frame):
    N_CHOICES = (10, 30, 100, 150)
    V_CHOICES = (2, 3, 4, 5, 6, 7, 8)

    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.proc = None
        self.log_path = None

        ttk.Label(self, text="Runs bench.py in a separate process, so the measurements are the same as from the "
                             "command line. While it runs this window stays idle on purpose.\n"
                             "Close other programs first and do not use the computer until it finishes.",
                  justify="left", foreground="#444").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))

        ttk.Label(self, text="Item counts n").grid(row=1, column=0, sticky="w")
        self.n_vars = {}
        f = ttk.Frame(self)
        f.grid(row=1, column=1, columnspan=3, sticky="w")
        for n in self.N_CHOICES:
            var = tk.BooleanVar(value=True)
            self.n_vars[n] = var
            ttk.Checkbutton(f, text=str(n), variable=var, command=self.update_estimate).pack(side="left", padx=4)

        ttk.Label(self, text="Budgets W (pesos)").grid(row=2, column=0, sticky="w", pady=4)
        self.budgets = tk.StringVar(value="2000,5000,10000,100000,1000000,10000000")
        e = ttk.Entry(self, textvariable=self.budgets, width=60)
        e.grid(row=2, column=1, columnspan=3, sticky="we")
        e.bind("<KeyRelease>", lambda _e: self.update_estimate())

        ttk.Label(self, text="Variants").grid(row=3, column=0, sticky="w")
        self.v_vars = {}
        f = ttk.Frame(self)
        f.grid(row=3, column=1, columnspan=3, sticky="w")
        for v in self.V_CHOICES:
            var = tk.BooleanVar(value=True)
            self.v_vars[v] = var
            ttk.Checkbutton(f, text=f"{v}. {charts.SHORT[v]}", variable=var,
                            command=self.update_estimate).pack(side="left", padx=4)

        grid = ttk.Frame(self)
        grid.grid(row=4, column=0, columnspan=4, sticky="w", pady=8)
        self.repeats = tk.StringVar(value="3")
        self.cap = tk.StringVar(value="500")
        self.timeout = tk.StringVar(value="300")
        for i, (label, var) in enumerate((("Repeats", self.repeats), ("RAM cap (MB)", self.cap),
                                          ("Timeout per run (s)", self.timeout))):
            ttk.Label(grid, text=label).grid(row=0, column=2 * i, padx=(0 if i == 0 else 16, 4))
            ttk.Entry(grid, textvariable=var, width=7).grid(row=0, column=2 * i + 1)
            var.trace_add("write", lambda *_: self.update_estimate())

        ttk.Label(self, text="Items file").grid(row=5, column=0, sticky="w")
        self.items = tk.StringVar(value=DEFAULT_ITEMS if os.path.exists(DEFAULT_ITEMS) else "")
        ttk.Entry(self, textvariable=self.items, width=60).grid(row=5, column=1, sticky="we")
        ttk.Button(self, text="Browse...", command=lambda: self.pick(self.items)).grid(row=5, column=2, padx=6)

        ttk.Label(self, text="Save results as").grid(row=6, column=0, sticky="w", pady=4)
        self.out = tk.StringVar(value=os.path.join(HERE, "results_run.csv"))
        ttk.Entry(self, textvariable=self.out, width=60).grid(row=6, column=1, sticky="we")

        self.estimate = ttk.Label(self, foreground="#444")
        self.estimate.grid(row=7, column=0, columnspan=4, sticky="w", pady=6)
        btns = ttk.Frame(self)
        btns.grid(row=8, column=0, columnspan=4, sticky="w")
        self.run_btn = ttk.Button(btns, text="Run benchmark", command=self.start)
        self.run_btn.pack(side="left")
        self.stop_btn = ttk.Button(btns, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=8)
        self.status = ttk.Label(self, text="", font=("TkDefaultFont", 11, "bold"))
        self.status.grid(row=9, column=0, columnspan=4, sticky="w", pady=6)
        self.log = tk.Text(self, height=14, wrap="none", state="disabled", font=("Courier", 9))
        self.log.grid(row=10, column=0, columnspan=4, sticky="nsew")
        self.columnconfigure(1, weight=1)
        self.rowconfigure(10, weight=1)
        self.bind("<<BenchDone>>", self.finished)
        self.update_estimate()

    def pick(self, var):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if path:
            var.set(path)

    def _ints(self, text):
        return [int(x) for x in text.replace(" ", "").split(",") if x]

    def update_estimate(self):
        try:
            ns = [n for n, v in self.n_vars.items() if v.get()]
            vs = [v for v, var in self.v_vars.items() if var.get()]
            Ws = self._ints(self.budgets.get())
            runs = len(ns) * len(Ws) * len(vs)
            per = int(self.repeats.get()) + 1
            self.estimate.config(text=f"{runs} measurements, each timed {per - 1} times plus one memory run. "
                                      f"A run that hits the timeout can take up to {self.timeout.get()} s, so large "
                                      "budgets can take a long time.")
        except ValueError:
            self.estimate.config(text="Check the numbers: budgets are comma-separated whole numbers.")

    def start(self):
        try:
            ns = [n for n, v in self.n_vars.items() if v.get()]
            vs = [v for v, var in self.v_vars.items() if var.get()]
            Ws = self._ints(self.budgets.get())
            repeats, cap, timeout = int(self.repeats.get()), int(self.cap.get()), int(self.timeout.get())
        except ValueError:
            messagebox.showerror("Benchmark", "Please check the numbers you entered.")
            return
        if not (ns and vs and Ws):
            messagebox.showerror("Benchmark", "Pick at least one item count, one variant and one budget.")
            return
        if self.items.get() and not os.path.exists(self.items.get()):
            messagebox.showerror("Benchmark", "The items file was not found.")
            return
        cmd = [sys.executable, os.path.join(HERE, "bench.py"),
               "--items", *map(str, ns), "--budgets", *map(str, Ws), "--variants", *map(str, vs),
               "--repeats", str(repeats), "--cap-mb", str(cap), "--timeout", str(timeout),
               "--out", self.out.get()]
        if self.items.get():
            cmd += ["--data", self.items.get()]
        self.log_path = tempfile.mktemp(suffix=".log")
        log = open(self.log_path, "w", encoding="utf-8")
        self.started = time.time()
        self.proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=HERE,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        log.close()
        self.run_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status.config(text="Running... the app is idle on purpose. Results load automatically when done.")
        self._set_log("")
        self.handled = False
        threading.Thread(target=self._wait, daemon=True).start()
        self.after(30000, self._safety)         # backup only: a check every 30 s costs nothing

    def _wait(self):
        self.proc.wait()                       # blocked, uses no CPU
        try:
            self.event_generate("<<BenchDone>>", when="tail")
        except (tk.TclError, RuntimeError):
            pass                                # the 30 s backup check will notice

    def _safety(self):
        if self.handled:
            return
        if self.proc.poll() is not None:
            self.finished()
        else:
            self.after(30000, self._safety)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()

    def _set_log(self, text):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("1.0", text)
        self.log.config(state="disabled")

    def finished(self, _event=None):
        if self.handled:
            return
        self.handled = True
        code = self.proc.returncode
        try:
            with open(self.log_path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            text = ""
        self._set_log(text)
        self.run_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        mins = (time.time() - self.started) / 60
        if code == 0 and os.path.exists(self.out.get()):
            self.status.config(text=f"Finished in {mins:.1f} min. Loaded {os.path.basename(self.out.get())}.")
            self.app.load(self.out.get())
            self.app.notebook.select(0)
        else:
            self.status.config(text=f"The benchmark stopped (exit code {code}). See the log below.")


# ---------------------------------------------------------------------------
# Live tab: indicative runs with a budget slider
# ---------------------------------------------------------------------------

class LiveTab(ttk.Frame):
    CAP_2D, CAP_1D = 4_000_000, 8_000_000     # skip live runs bigger than this many DP cells

    def __init__(self, parent, app):
        super().__init__(parent, padding=8)
        self.app = app
        self.req = 0
        self.pending = None

        ttk.Label(self, text="INDICATIVE ONLY: one run inside this app, not the benchmark. States and profit do not "
                             "depend on the machine. Times do. Use the Benchmark tab for numbers you report.",
                  foreground="#B00020").pack(anchor="w")

        top = ttk.Frame(self)
        top.pack(fill="x", pady=6)
        ttk.Label(top, text="Items file").grid(row=0, column=0, sticky="w")
        self.items = tk.StringVar(value=DEFAULT_ITEMS if os.path.exists(DEFAULT_ITEMS) else "")
        ttk.Entry(top, textvariable=self.items, width=48).grid(row=0, column=1, padx=4)
        ttk.Button(top, text="Browse...", command=self.pick).grid(row=0, column=2)
        ttk.Label(top, text="Items n").grid(row=0, column=3, padx=(16, 4))
        self.n = tk.IntVar(value=30)
        ttk.Spinbox(top, from_=1, to=150, textvariable=self.n, width=5, command=self.run).grid(row=0, column=4)

        ttk.Label(top, text="Budget W").grid(row=1, column=0, sticky="w", pady=6)
        self.W = tk.StringVar(value="10000")
        self.slider = ttk.Scale(top, from_=2.0, to=6.0, orient="horizontal", length=380, command=self.on_slide)
        self.slider.set(4.0)
        self.slider.grid(row=1, column=1, columnspan=2, sticky="we")
        self.slider.bind("<ButtonRelease-1>", lambda _e: self.run())
        e = ttk.Entry(top, textvariable=self.W, width=12)
        e.grid(row=1, column=3, columnspan=2, sticky="w", padx=(16, 0))
        e.bind("<Return>", lambda _e: self.run())
        ttk.Button(top, text="Run", command=self.run).grid(row=1, column=4, sticky="e")

        self.status = ttk.Label(self, text="", foreground="#444")
        self.status.pack(anchor="w")
        cols = ("variant", "result", "time", "states", "profit", "exact")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=8)
        for c, text, w in (("variant", "Variant", 240), ("result", "Result", 90), ("time", "Time (ms), 1 run", 120),
                           ("states", "DP states", 120), ("profit", "Profit", 90), ("exact", "Against the best exact", 200)):
            self.tree.heading(c, text=text)
            self.tree.column(c, width=w, anchor="w" if c in ("variant", "exact") else "e")
        self.tree.pack(fill="x")
        self.fig = Figure(figsize=(9, 3.2), layout="constrained")
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, pady=(6, 0))
        self.bind("<<LiveDone>>", self.done)

    def pick(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if path:
            self.items.set(path)

    def on_slide(self, value):
        self.W.set(f"{int(round(10 ** float(value))):d}")

    @staticmethod
    def estimate_cells(core, variant, W, w, v):
        n = len(w)
        if variant in (2, 3):
            return n * (W + 1)
        if variant == 6:
            return 0
        if variant == 4:
            b = core.best_ratio_index(w, v)
            T = core.threshold(w, b)
            Wp = W - ((W - T) // w[b]) * w[b] if W > T else W
            return n * (Wp + 1)
        keep = core.prune_dominated(w, v)
        kw, kv = [w[i] for i in keep], [v[i] for i in keep]
        g = reduce(gcd, kw)
        sw, Ws = [c // g for c in kw], W // g
        if variant == 5:
            return len(sw) * (Ws + 1)
        b = core.best_ratio_index(sw, kv)
        T = core.threshold(sw, b)
        Wp = Ws - ((Ws - T) // sw[b]) * sw[b] if Ws > T else Ws
        return len(sw) * (Wp + 1)

    def run(self):
        try:
            W, n = int(self.W.get().replace(",", "")), int(self.n.get())
        except ValueError:
            return
        path = self.items.get()
        if not os.path.exists(path):
            self.status.config(text="Pick the items file first (items.csv).")
            return
        self.req += 1
        self.status.config(text=f"Running n = {n}, W = {W:,} ...")
        self.pending = None
        threading.Thread(target=self._work, args=(self.req, path, n, W), daemon=True).start()
        self.after(300, self._poll, self.req)

    def _work(self, req, path, n, W):
        import core
        import data
        out = []
        try:
            names, w, v = data.load_csv(path, n)
            for var in (2, 3, 4, 5, 6, 7, 8):
                label = f"{var}. {charts.SHORT[var]}"
                est = self.estimate_cells(core, var, W, w, v)
                cap = self.CAP_2D if var in (2, 4) else self.CAP_1D
                if est > cap:
                    out.append(dict(var=var, label=label, result=f"skipped (about {est:,} cells)"))
                    continue
                t0 = time.perf_counter()
                res = core.VARIANTS[var][1](W, w, v)
                out.append(dict(var=var, label=label, result="OK", time=(time.perf_counter() - t0) * 1000,
                                states=res.states, profit=res.profit))
        except Exception as exc:                       # bad file, n larger than the file, ...
            out = [dict(var=0, label=str(exc), result="error")]
        self.pending = (req, W, n, out)
        try:
            self.event_generate("<<LiveDone>>", when="tail")
        except (tk.TclError, RuntimeError):
            pass                                        # _poll will pick it up

    def _poll(self, req):
        if req != self.req:
            return
        if self.pending is not None:
            self.done()
        else:
            self.after(300, self._poll, req)

    def done(self, _event=None):
        if self.pending is None:
            return
        req, W, n, out = self.pending
        self.pending = None
        if req != self.req:
            return                                      # a newer run was started
        best = max((r["profit"] for r in out if r["result"] == "OK" and r["var"] in charts.EXACT), default=None)
        for item in self.tree.get_children():
            self.tree.delete(item)
        for r in out:
            if r["result"] == "OK":
                gap = best - r["profit"] if best is not None else 0
                exact = "exact" if gap == 0 else f"loses ₱{gap:,}"
                self.tree.insert("", "end", values=(r["label"], "OK", f"{r['time']:.3f}", f"{r['states']:,}",
                                                    f"{r['profit']:,}", exact))
            else:
                self.tree.insert("", "end", values=(r["label"], r["result"], "", "", "", ""))
        self.status.config(text=f"n = {n}, W = ₱{W:,}. Indicative single run.")
        self.draw(out)

    def draw(self, out):
        self.fig.clear()
        ax1, ax2 = self.fig.subplots(1, 2)
        ok = [r for r in out if r["result"] == "OK"]
        for ax, key, title in ((ax1, "states", "DP states (same on every machine)"),
                               (ax2, "time", "Time of one run (ms, indicative)")):
            data_ = [(r["var"], r[key]) for r in ok if r[key] and r[key] > 0]
            if not data_:
                ax.set_title(title)
                continue
            ax.barh([f"{v}" for v, _ in data_], [x for _, x in data_],
                    color=[charts.STYLE[v][0] for v, _ in data_])
            ax.set_xscale("log")
            ax.invert_yaxis()
            ax.set_title(title, fontsize=10)
            ax.set_ylabel("variant")
        self.canvas.draw_idle()


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class App(tk.Tk):
    def __init__(self, results=None):
        super().__init__()
        self.title("Unbounded Knapsack for Sari-Sari Restocking: results viewer")
        self.geometry("1220x800")
        self.minsize(980, 640)
        self.rows = []
        self.path = None
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)
        self.charts_tab = ChartsTab(self.notebook, self)
        self.bench_tab = BenchTab(self.notebook, self)
        self.live_tab = LiveTab(self.notebook, self)
        self.notebook.add(self.charts_tab, text="Charts")
        self.notebook.add(self.bench_tab, text="Run benchmark")
        self.notebook.add(self.live_tab, text="Live (indicative)")
        start = results or next((p for p in (os.path.join(HERE, "results.csv"),) if os.path.exists(p)), None)
        if start:
            self.load(start)

    def load(self, path):
        try:
            rows = charts.load_results(path)
        except OSError as exc:
            messagebox.showerror("Open results", str(exc))
            return
        if not rows:
            messagebox.showerror("Open results", "No usable rows found in that file.")
            return
        self.rows, self.path = rows, path
        first = rows[0]
        machine = " | ".join(str(first[k]) for k in ("cpu", "python", "os") if first.get(k))
        self.charts_tab.set_info(f"{os.path.basename(path)}: {len(rows)} rows" + (f"   ({machine})" if machine else ""))
        self.charts_tab.refresh_choices()
        self.charts_tab.render()

    def open_results(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("All files", "*.*")], initialdir=HERE)
        if path:
            self.load(path)

    def export_report(self):
        if not self.rows:
            messagebox.showinfo("Export", "Load results first.")
            return
        dst = filedialog.asksaveasfilename(defaultextension=".html", initialfile="report.html",
                                           filetypes=[("HTML", "*.html")])
        if not dst:
            return
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            charts.export_html(self.rows, dst)
        finally:
            self.config(cursor="")
        messagebox.showinfo("Export", f"Saved {dst}\nOpen it in a browser. It is one self-contained file.")


if __name__ == "__main__":
    App(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
