#!/usr/bin/env python3
"""GPU check of the 1.7 additions (branch dev/1.7), on full Tuned settings:

  H1  1D Cahn-Hilliard, Tuned: Exact periodicity as is (k = 1) vs harmonics "1,2,4,8"
  H2  2D Cahn-Hilliard (Wight & Zhao), Tuned: k = 1 vs harmonics "1,2,4"
  F2  2D Cahn-Hilliard (Wight & Zhao), Tuned, exact IC from a 64 x 64 grid file of its own IC formula
      (should match the formula's exact IC, H2 base)
  W1  start from saved weights: H1's base model, continued for 2000 Adam steps at lr 1e-4
      (its first test loss must equal H1 base's last test loss)

Each run is the example loaded as the GUI loads it, changed as above, written as the Solve script
(generate_script) and trained. Writes OUT/<run>/{run.py, log.txt, result.json} and OUT/summary.md.

    python benchmarks/dev17_check.py OUT_DIR [--jobs 2] [--smoke]"""
import argparse, dataclasses, glob, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
from study_runner import parse

K1, K2 = "1D Cahn-Hilliard", "2D Cahn-Hilliard (Wight & Zhao)"


def _window():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from pinnstudio.ui.main_window import MainWindow
    w = MainWindow(); app.processEvents(); w._maybe_save_changes = lambda: True
    return app, w


def _load(app, w, key):
    w.quick_examples_settings_combo.blockSignals(True)
    w.quick_examples_settings_combo.setCurrentText("Tuned")
    w.quick_examples_settings_combo.blockSignals(False)
    w.quick_examples_category_combo.setCurrentText("Forward")
    for _ in range(10): app.processEvents()
    i = w.quick_examples_combo.findData(key); assert i >= 0, key
    w.quick_examples_combo.setCurrentIndex(i); w.quick_examples_combo.activated.emit(i)
    for _ in range(30): app.processEvents()
    return w._build_config()


def _smoke(c):
    ph = [dict(p, iterations=min(int(p["iterations"]), 50)) for p in json.loads(c.scheduler_phases or "[]")]
    return dataclasses.replace(c, scheduler_phases=json.dumps(ph), num_domain=min(c.num_domain, 500),
                               num_boundary=min(c.num_boundary, 100), num_initial=min(getattr(c, "num_initial", 100), 200))


def _ic_grid_file(c, path, n=64):
    e = c.ic_expressions.split("|")[0]
    ns = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "tanh", "sqrt", "pi", "abs", "log")}
    xs = c.x_min + (c.x_max - c.x_min) * np.arange(n) / n
    ys = c.y_min + (c.y_max - c.y_min) * np.arange(n) / n
    X, Y = np.meshgrid(xs, ys)
    V = eval(e, dict(ns, x=X, y=Y)) * np.ones_like(X)
    np.savetxt(path, np.column_stack([X.ravel(), Y.ravel(), np.full(X.size, c.t_min), V.ravel()]), fmt="%.10f")
    return path


def _write(c, out, name, smoke):
    from pinnstudio.core.codegen import generate_script
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    c = dataclasses.replace(c, save_dir=d)
    if smoke:
        c = _smoke(c)
    errs = c.validate()
    json.dump({"name": name, "validate": errs, "periodic_input_harmonics": c.periodic_input_harmonics,
               "init_weights_path": c.init_weights_path, "ic_file": c.forward_ic_file if c.forward_ic_from_file else "",
               "ic_hard": c.ic_hard, "phases": c.scheduler_phases}, open(os.path.join(d, "meta.json"), "w"), indent=1)
    assert not errs, (name, errs)
    open(os.path.join(d, "run.py"), "w").write(generate_script(c))
    return d


def build(out, smoke, stage):
    app, w = _window()
    if stage == 1:
        c1 = _load(app, w, K1)
        _write(c1, out, "H1_base", smoke)
        _write(dataclasses.replace(c1, periodic_input_harmonics="1,2,4,8"), out, "H1_h1248", smoke)
        c2 = _load(app, w, K2)
        _write(c2, out, "H2_base", smoke)
        _write(dataclasses.replace(c2, periodic_input_harmonics="1,2,4"), out, "H2_h124", smoke)
        p = _ic_grid_file(c2, os.path.join(out, "ic_2d_ch_64.txt"))
        hard = c2.ic_hard.split(","); hard[0] = "True"
        _write(dataclasses.replace(c2, forward_ic_from_file=True, forward_ic_file=p, ic_hard=",".join(hard)),
               out, "F2_icfile", smoke)
    else:
        c1 = _load(app, w, K1)
        pts = sorted(glob.glob(os.path.join(out, "H1_base", "**", "*.pt"), recursive=True), key=os.path.getmtime)
        assert pts, "H1_base saved no model"
        ph = json.dumps([{"optimizer": "adam", "iterations": 2000 if not smoke else 50, "lr": 1e-4, "decay_type": "none"}])
        _write(dataclasses.replace(c1, init_weights_path=pts[-1], scheduler_phases=ph), out, "W1_continue", smoke)
    w.close()


def losses(log):
    """[(step, train loss sum, test loss sum)] from DeepXDE's loss lines (the test loss is evaluated on fixed
    points, so it shows a restart exactly; the training points are drawn again)."""
    rows = re.findall(r"^(\d+)\s+\[([^\]]*)\]\s+\[([^\]]*)\]", log, re.M)
    return [(int(s), sum(float(v) for v in a.split(",")), sum(float(v) for v in b.split(","))) for s, a, b in rows]


def run_one(d):
    t0 = time.time()
    p = subprocess.run([sys.executable, "run.py"], cwd=d, capture_output=True, text=True,
                       env={**os.environ, "MPLBACKEND": "Agg", "PINNSTUDIO_NO_SHOW": "1"})
    log = p.stdout + "\n--- stderr ---\n" + p.stderr
    open(os.path.join(d, "log.txt"), "w").write(log)
    ls = losses(p.stdout)
    res = dict(rc=p.returncode, seconds=round(time.time() - t0), l2=parse(p.stdout),
               first_loss=ls[0] if ls else None, last_loss=ls[-1] if ls else None,
               started_from_weights=("Starting from saved weights" in p.stdout))
    json.dump(res, open(os.path.join(d, "result.json"), "w"), indent=1)
    print(f"-- {os.path.basename(d)} rc={p.returncode} {res['seconds']} s", flush=True)
    if p.returncode:
        print(p.stderr[-1500:], flush=True)
    return res


def summary(out):
    L = ["| run | rc | time (s) | relative L2 at the last reference time, per output | test loss first / last |", "|---|---|---|---|---|"]
    for n in ("H1_base", "H1_h1248", "H2_base", "H2_h124", "F2_icfile", "W1_continue"):
        f = os.path.join(out, n, "result.json")
        if not os.path.exists(f):
            L.append(f"| {n} | not run | | | |"); continue
        r = json.load(open(f))
        l2 = ", ".join(f"{g}: {v[-1][1]:.3e}" for g, v in r["l2"].items() if v)
        fl = r["first_loss"][2] if r["first_loss"] else float("nan"); ll = r["last_loss"][2] if r["last_loss"] else float("nan")
        L.append(f"| {n} | {r['rc']} | {r['seconds']} | {l2} | {fl:.3e} / {ll:.3e} |")
    open(os.path.join(out, "summary.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--smoke", action="store_true"); ap.add_argument("--build", type=int, default=0, help=argparse.SUPPRESS)
    a = ap.parse_args(); out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    if a.build:
        build(out, a.smoke, a.build); os._exit(0)
    me = [sys.executable, os.path.abspath(__file__), out] + (["--smoke"] if a.smoke else [])
    assert subprocess.run(me + ["--build", "1"]).returncode == 0
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(run_one, [os.path.join(out, n) for n in ("H1_base", "H2_base", "H1_h1248", "H2_h124", "F2_icfile")]))
    assert subprocess.run(me + ["--build", "2"]).returncode == 0
    run_one(os.path.join(out, "W1_continue"))
    summary(out)


if __name__ == "__main__":
    main()
