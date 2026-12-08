"""1.7: exact initial condition from an IC file (output 1, periodic 1D/2D box).

The file's values at t_min on a regular grid become a Fourier series c0 and
output 1 = c0 + tau * network. Checks: the series reproduces the data and
its derivatives, modes > 0 smooths, bad grids stop with a message; validation;
the generated scripts (live, exported) carry the function and compile, and
nothing changes for configs without the option; the GUI; a short CPU run."""
import dataclasses
import json
import os
import subprocess
import sys
import textwrap
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pytest
import torch
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from pinnstudio.core import codegen as cg
from pinnstudio.core.config import PINNConfig
from pinnstudio.ui.main_window import MainWindow


def _fn():
    ns = {"np": np, "torch": torch}
    exec(textwrap.dedent(cg._IC_FILE_CODE), ns)
    return ns["_ps_ic_file"]


def _write(path, xs, ys, f, t0=0.0, closing=False):
    rows = []
    if ys is None:
        for x in xs:
            rows.append(f"{x:.10f} {t0} {f(x):.12f}")
    else:
        for y in ys:
            for x in xs:
                rows.append(f"{x:.10f} {y:.10f} {t0} {f(x, y):.12f}")
    path.write_text("\n".join(rows) + "\n")
    return str(path)


# ---- the Fourier series --------------------------------------------------------

@pytest.mark.parametrize("closing", [False, True])
def test_2d_series_reproduces_data_and_derivatives(tmp_path, closing):
    lx, ly = 2.0, 1.0                     # box [-1, 1] x [0, 1]
    n = 32
    xs = -1 + lx * np.arange(n + int(closing)) / n
    ys = ly * np.arange(n + int(closing)) / n
    f = lambda x, y: 0.5 + 0.2 * np.cos(2 * np.pi * x / lx) * np.sin(4 * np.pi * y / ly)
    p = _write(tmp_path / "ic.txt", xs, ys, f)
    g = _fn()
    torch.manual_seed(0)
    x = (torch.rand(200, 1, dtype=torch.float64) * 2 - 1).requires_grad_(True)
    y = torch.rand(200, 1, dtype=torch.float64).requires_grad_(True)
    c = g(x, y, p, 0.0, (-1.0, 1.0, 0.0, 1.0), 0)
    ref = 0.5 + 0.2 * torch.cos(np.pi * x) * torch.sin(4 * np.pi * y)
    assert torch.allclose(c, ref, atol=1e-10)
    cx, = torch.autograd.grad(c.sum(), x, create_graph=True)
    assert torch.allclose(cx, -0.2 * np.pi * torch.sin(np.pi * x) * torch.sin(4 * np.pi * y), atol=1e-8)
    # modes = 1 keeps |n| <= 1 per axis: the sin(4 pi y) term (n_y = 2) goes, the mean stays
    c1 = g(x, y, p, 0.0, (-1.0, 1.0, 0.0, 1.0), 1)
    assert torch.allclose(c1, torch.full_like(c1, 0.5), atol=1e-10)


def test_1d_series_and_float32(tmp_path):
    n = 64
    xs = np.arange(n) / n
    f = lambda x: np.tanh(4 * np.sin(2 * np.pi * x))
    p = _write(tmp_path / "ic1.txt", xs, None, f, t0=0.25)
    g = _fn()
    x = torch.tensor(xs[:, None], dtype=torch.float32)
    c = g(x, None, p, 0.25, (0.0, 1.0), 0)
    assert c.dtype == torch.float32 and torch.allclose(c, torch.tensor(f(xs)[:, None], dtype=torch.float32), atol=1e-5)


def test_bad_files_stop_with_a_message(tmp_path):
    g = _fn()
    x = torch.zeros(3, 1, dtype=torch.float64)
    p = _write(tmp_path / "a.txt", np.arange(16) / 16, None, lambda x: x, t0=0.0)
    with pytest.raises(SystemExit, match="no rows at t = 0.5"):
        g(x, None, p, 0.5, (0.0, 1.0), 0)
    q = _write(tmp_path / "b.txt", np.sort(np.random.default_rng(1).random(16)), None, lambda x: x)
    with pytest.raises(SystemExit, match="regular grid"):
        g(x, None, q, 0.0, (0.0, 1.0), 0)
    r = _write(tmp_path / "c.txt", np.arange(16) / 32, None, lambda x: x)        # covers only half the box
    with pytest.raises(SystemExit, match="regular grid"):
        g(x, None, r, 0.0, (0.0, 1.0), 0)


# ---- config, validation, scripts ---------------------------------------------------

def _settle(s=0.2):
    t = time.time()
    while time.time() - t < s:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
        app.processEvents()


_W = None


def _win():
    global _W
    if _W is None:
        _W = MainWindow(); _settle(0.3)
        _W._maybe_save_changes = lambda: True
    return _W


def _load(key, mode="Tuned"):
    w = _win()
    w.quick_examples_settings_combo.blockSignals(True)
    w.quick_examples_settings_combo.setCurrentText(mode)
    w.quick_examples_settings_combo.blockSignals(False)
    w.quick_examples_category_combo.setCurrentText("Forward"); _settle(0.05)
    i = w.quick_examples_combo.findData(key)
    assert i >= 0, key
    w.quick_examples_combo.setCurrentIndex(i); w.quick_examples_combo.activated.emit(i); _settle(0.2)
    return w._build_config()


KEY2 = "2D Cahn-Hilliard (Wight & Zhao)"


def _grid_file_from_formula(cfg, path, n=32):
    """The example's IC formula (output 1) sampled on an n x n periodic grid at t_min."""
    from pinnstudio.core.codegen import _simplify_pde_expr  # noqa: F401  (formula uses numpy names below)
    e = cfg.ic_expressions.split("|")[0]
    xs = cfg.x_min + (cfg.x_max - cfg.x_min) * np.arange(n) / n
    ys = cfg.y_min + (cfg.y_max - cfg.y_min) * np.arange(n) / n
    ns = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "tanh", "sqrt", "pi", "abs", "log")}
    f = lambda x, y: float(eval(e, dict(ns, x=x, y=y)))
    return _write(path, xs, ys, f, t0=cfg.t_min)


def _file_exact(cfg, path, modes=0):
    hard = cfg.ic_hard.split(",")
    hard[0] = "True"
    return dataclasses.replace(cfg, forward_ic_from_file=True, forward_ic_file=path, ic_hard=",".join(hard),
                               ic_file_fourier_modes=modes)


def test_defaults_and_old_projects():
    assert PINNConfig().ic_file_fourier_modes == 0
    d = dataclasses.asdict(PINNConfig()); d.pop("ic_file_fourier_modes")
    assert PINNConfig(**d).ic_file_fourier_modes == 0


def test_validation(tmp_path):
    cfg = _load(KEY2)
    p = _grid_file_from_formula(cfg, tmp_path / "ic.txt")
    ok = _file_exact(cfg, p)
    assert not [e for e in ok.validate() if "Exact initial condition" in e], ok.validate()
    assert any("0 (all) or more" in e for e in dataclasses.replace(ok, ic_file_fourier_modes=-1).validate())
    # not periodic: refused (1D Heat has Dirichlet ends)
    heat = _load("1D Heat", "Default")
    h = _write(tmp_path / "h.txt", np.arange(8) / 8, None, lambda x: x, t0=heat.t_min)
    bad = dataclasses.replace(heat, forward_ic_from_file=True, forward_ic_file=h, ic_hard="True")
    assert any("every spatial axis periodic" in e for e in bad.validate())
    # a file without 'Exact' is the 1.6 IC loss, no new message
    plain = dataclasses.replace(heat, forward_ic_from_file=True, forward_ic_file=h, ic_hard="False")
    assert not [e for e in plain.validate() if "Exact initial condition" in e]


def test_scripts(tmp_path):
    cfg = _load(KEY2)
    for txt in (cg.generate_script(cfg), cg.generate_clean_script(cfg)):
        assert "_ps_ic_file" not in txt
    p = _grid_file_from_formula(cfg, tmp_path / "z_dir_ic.txt")     # a 'z' in the path must not look like a coordinate
    c = _file_exact(cfg, p, modes=12)
    eff = cg._exact_constraints(c)
    outs = eff.output_transform_formula.split("|")
    assert outs[0].startswith("(_ps_ic_file(x, y, ") and f"{p!r}" in outs[0] and ", 12)" in outs[0]
    assert "_ps_ic_file" not in "|".join(outs[1:])
    for txt in (cg.generate_script(c), cg.generate_clean_script(c)):
        compile(txt, "<generated>", "exec")
        assert "def _ps_ic_file_coeffs(" in txt
        head = txt.split("def _output_transform(X, N):")[1].split("return")[0]
        assert "z = X" not in head and "x = X[:, 0:1]" in head and "y = X[:, 1:2]" in head


# ---- GUI -------------------------------------------------------------------------

def test_gui_round_trip(tmp_path):
    w = _win()
    cfg = _load(KEY2)
    p = _grid_file_from_formula(cfg, tmp_path / "ic.txt")
    w.ic_from_file[0].setChecked(True); _settle(0.05)
    assert w.ic_hard[0].isEnabled() and not w.ic_hard[0].isChecked()   # the file tick clears Exact, as in 1.6
    w.ic_file_paths[0].setText(p)
    w.ic_hard[0].setChecked(True)
    w.ic_file_modes_spin.setValue(16)
    c = w._build_config()
    assert c.forward_ic_from_file and c.ic_hard.split(",")[0] == "True" and c.ic_file_fourier_modes == 16
    assert not [e for e in c.validate() if "Exact initial condition" in e]
    f = str(tmp_path / "e.pinn.json")
    assert w._save_problem(f)
    _load("1D Heat", "Default")
    w._open_problem(f); _settle(0.3)
    c2 = w._build_config()
    assert c2.forward_ic_from_file and c2.ic_hard.split(",")[0] == "True" and c2.ic_file_fourier_modes == 16
    # a 1.6 file without the key opens with modes 'all'
    d = json.load(open(f)); d["config"].pop("ic_file_fourier_modes")
    g = str(tmp_path / "old.pinn.json"); json.dump(d, open(g, "w"))
    w._open_problem(g); _settle(0.3)
    assert w._build_config().ic_file_fourier_modes == 0
    # another example starts with modes 'all'
    w.ic_file_modes_spin.setValue(5)
    _load(KEY2)
    assert w._build_config().ic_file_fourier_modes == 0


# ---- a short real run --------------------------------------------------------------

@pytest.mark.slow
def test_short_cpu_run(tmp_path):
    cfg = _load(KEY2)
    p = _grid_file_from_formula(cfg, tmp_path / "ic.txt")
    c = dataclasses.replace(_file_exact(cfg, p), optimizer_scheduler=False, scheduler_phases="", iterations=30,
                            optimizer2="none", num_domain=200, num_boundary=40, num_initial=100,
                            save_dir=str(tmp_path / "out"))
    s = tmp_path / "s.py"
    s.write_text(cg.generate_clean_script(c))
    r = subprocess.run([sys.executable, str(s)], cwd=str(tmp_path), capture_output=True, text=True, timeout=900,
                       env={**os.environ, "MPLBACKEND": "Agg"})
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
