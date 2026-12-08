"""1.7: Start from saved weights (config.init_weights_path).

Empty (the default) adds nothing to the scripts. A path loads a saved model
(DeepXDE/PINNStudio checkpoint or a bare state_dict) right after the model is
built, in the live and the exported script; a network that does not fit stops
with a clear message. Validation, GUI field, saving/opening, no carry-over."""
import dataclasses
import glob
import json
import os
import re
import subprocess
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from pinnstudio.core.config import PINNConfig
from pinnstudio.core.codegen import generate_script, generate_clean_script
from pinnstudio.ui.main_window import MainWindow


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


def _load(key, category="Forward", mode="Default"):
    w = _win()
    w.quick_examples_settings_combo.blockSignals(True)
    w.quick_examples_settings_combo.setCurrentText(mode)
    w.quick_examples_settings_combo.blockSignals(False)
    w.quick_examples_category_combo.setCurrentText(category); _settle(0.05)
    i = w.quick_examples_combo.findData(key)
    assert i >= 0, key
    w.quick_examples_combo.setCurrentIndex(i); w.quick_examples_combo.activated.emit(i); _settle(0.2)
    return w._build_config()


KEY = "1D Heat"


def _pt(tmp_path, name="w.pt"):
    p = tmp_path / name
    p.write_bytes(b"x")
    return str(p)


def test_default_and_old_projects():
    assert PINNConfig().init_weights_path == ""
    d = dataclasses.asdict(PINNConfig()); d.pop("init_weights_path")
    assert PINNConfig(**d).init_weights_path == ""


def test_scripts_carry_the_load_only_when_set(tmp_path):
    cfg = _load(KEY)
    assert "_iw_path" not in generate_script(cfg) and "_iw_path" not in generate_clean_script(cfg)
    p = _pt(tmp_path)
    c = dataclasses.replace(cfg, init_weights_path=p)
    for txt in (generate_script(c), generate_clean_script(c)):
        compile(txt, "<generated>", "exec")
        assert f"_iw_path = {p!r}" in txt and "load_state_dict(_iw)" in txt
        # loaded after the model is built and before any training
        assert txt.index("model = dde.Model(data, net)") < txt.index("_iw_path =") < txt.index(".train(")


def test_validation(tmp_path):
    cfg = _load(KEY)
    assert not [e for e in cfg.validate() if "saved weights" in e]
    missing = dataclasses.replace(cfg, init_weights_path=str(tmp_path / "none.pt"))
    assert any("does not exist" in e for e in missing.validate())
    p = _pt(tmp_path)
    assert not [e for e in dataclasses.replace(cfg, init_weights_path=p).validate() if "saved weights" in e]
    ta = dataclasses.replace(cfg, init_weights_path=p, time_adaptive=True)
    assert any("Time-Adaptive" in e for e in ta.validate())
    icp = dataclasses.replace(cfg, init_weights_path=p, ic_pretrain=True)
    assert any("IC pre-training" in e and "saved weights" in e for e in icp.validate())


def test_gui_field_round_trip_and_reset(tmp_path):
    w = _win()
    _load(KEY)
    p = _pt(tmp_path)
    w.init_weights_path.setText(p)
    assert w._build_config().init_weights_path == p
    f = str(tmp_path / "x.pinn.json")
    assert w._save_problem(f)
    assert json.load(open(f))["config"]["init_weights_path"] == p
    _load("2D Heat")
    assert w.init_weights_path.text() == ""            # not carried to another example
    w._open_problem(f); _settle(0.2)
    assert w.init_weights_path.text() == p
    d = json.load(open(f)); d["config"].pop("init_weights_path")
    g = str(tmp_path / "old.pinn.json"); json.dump(d, open(g, "w"))
    w._open_problem(g); _settle(0.2)
    assert w.init_weights_path.text() == ""


def _short(cfg, out, **kw):
    """The example as a short CPU run of the exported script."""
    c = dataclasses.replace(cfg, optimizer_scheduler=False, scheduler_phases="", iterations=200, optimizer2="none", iterations2=0,
                            num_domain=200, num_boundary=40, num_initial=40, save_dir=out, **kw)
    return generate_clean_script(c)


def _run(script, cwd):
    p = os.path.join(cwd, "s.py")
    open(p, "w").write(script)
    r = subprocess.run([sys.executable, p], cwd=cwd, capture_output=True, text=True, timeout=600,
                       env={**os.environ, "MPLBACKEND": "Agg"})
    return r.returncode, r.stdout + r.stderr


def _losses(log):
    rows = re.findall(r"^(\d+)\s+\[([^\]]*)\]", log, re.M)
    return [(int(s), sum(float(v) for v in vals.split(","))) for s, vals in rows]


@pytest.mark.slow
def test_restart_continues_from_the_saved_network(tmp_path):
    cfg = _load(KEY)
    a = tmp_path / "a"; a.mkdir()
    rc, log = _run(_short(cfg, str(a)), str(a))
    assert rc == 0, log[-2000:]
    pts = sorted(glob.glob(str(a / "**" / "*.pt"), recursive=True))
    assert pts, "the first run saved a model"
    first = _losses(log)
    b = tmp_path / "b"; b.mkdir()
    rc, log2 = _run(_short(cfg, str(b), init_weights_path=pts[-1]), str(b))
    assert rc == 0, log2[-2000:]
    assert "Starting from saved weights" in log2
    second = _losses(log2)
    # the restarted run begins near where the first ended, far below a random start
    assert second[0][1] < 0.2 * first[0][1], (first[:2], second[:2])
    # a different network does not fit: clear message, no traceback soup
    c = tmp_path / "c"; c.mkdir()
    wide = dataclasses.replace(cfg, layers=[cfg.layers[0]] + [cfg.layers[1] + 7] * (len(cfg.layers) - 2) + [cfg.layers[-1]])
    rc, log3 = _run(_short(wide, str(c), init_weights_path=pts[-1]), str(c))
    assert rc != 0 and "does not fit this network" in log3
