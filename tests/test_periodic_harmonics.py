"""1.7: harmonics for Exact periodicity (config.periodic_input_harmonics).

Empty (the default) gives exactly the 1.6 input features, cos/sin(2 pi x / L);
a list "1,2,4" gives cos/sin(2 pi k x / L) for each k on every periodic axis,
and the network's first layer follows the number of features. The GUI box,
saving and loading keep the value; a project saved without it loads as empty."""
import dataclasses
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from pinnstudio.core.config import PINNConfig, parse_periodic_harmonics, _periodic_axes
from pinnstudio.core.codegen import _exact_constraints, generate_script, generate_clean_script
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


# ---- parsing ----------------------------------------------------------------

@pytest.mark.parametrize("text, ks", [("", [1]), ("  ", [1]), ("1", [1]), ("1,2,4,8", [1, 2, 4, 8]),
                                       ("1 2 3", [1, 2, 3]), ("1; 6;12", [1, 6, 12]), ("4,1", [4, 1]), ("2.0", [2])])
def test_parse_good(text, ks):
    assert parse_periodic_harmonics(text) == (ks, "")


@pytest.mark.parametrize("text, word", [("0", "positive"), ("-1", "positive"), ("1.5", "whole"), ("a", "number"),
                                         ("1,2,2", "twice")])
def test_parse_bad(text, word):
    ks, err = parse_periodic_harmonics(text)
    assert ks == [] and word in err


def test_defaults_and_old_projects():
    assert PINNConfig().periodic_input_harmonics == ""
    # a 1.6 project file has no such key: the field keeps its default
    d = dataclasses.asdict(PINNConfig()); d.pop("periodic_input_harmonics")
    assert PINNConfig(**d).periodic_input_harmonics == ""


# ---- validation and generated features ---------------------------------------

KEYS = {"1D": "1D Cahn-Hilliard", "2D": "2D Cahn-Hilliard (Wight & Zhao)", "3D": "3D Allen-Cahn (Wight & Zhao)"}


@pytest.mark.parametrize("dim", ["1D", "2D", "3D"])
def test_features_follow_the_harmonics(dim):
    cfg = _load(KEYS[dim])
    assert cfg.periodic_inputs and cfg.problem_dim == dim
    axes = _periodic_axes(cfg)
    assert axes
    base = _exact_constraints(cfg).input_feature_formula
    # "", "1" and the default give the same features and the same scripts
    one = dataclasses.replace(cfg, periodic_input_harmonics="1")
    assert _exact_constraints(one).input_feature_formula == base
    assert generate_script(one) == generate_script(cfg)
    assert generate_clean_script(one) == generate_clean_script(cfg)
    # three harmonics: two features per harmonic and periodic axis, in order
    many = dataclasses.replace(cfg, periodic_input_harmonics="1,2,4")
    assert many.validate() == cfg.validate()
    feats = [f.strip() for f in _exact_constraints(many).input_feature_formula.split(";")]
    base_feats = [f.strip() for f in base.split(";")]
    assert len(feats) == len(base_feats) + 4 * len(axes)
    for a in axes:
        lo, hi = (cfg.x_min, cfg.x_max) if a == "x" else (getattr(cfg, f"{a}_min"), getattr(cfg, f"{a}_max"))
        L = float(hi) - float(lo)
        for h in (1, 2, 4):
            k = 2.0 * h / L
            arg = f"pi*{a}" if k == 1.0 else f"{(repr(int(k)) if k == int(k) else repr(k))}*pi*{a}"
            assert f"cos({arg})" in feats and f"sin({arg})" in feats, (a, h, feats)
    # the scripts carry the features (the first layer is sized from them)
    s, c = generate_script(many), generate_clean_script(many)
    for txt in (s, c):
        compile(txt, "<generated>", "exec")
    assert s != generate_script(cfg)


def test_validation_messages():
    cfg = _load(KEYS["1D"])
    assert not [e for e in cfg.validate() if "harmonics" in e]
    bad = dataclasses.replace(cfg, periodic_input_harmonics="1,0")
    assert any("harmonics" in e and "positive" in e for e in bad.validate())
    off = dataclasses.replace(cfg, periodic_inputs=False, periodic_input_harmonics="1,2")
    assert any("harmonics need 'Exact periodicity'" in e for e in off.validate())
    # empty harmonics never add a message, with or without periodicity
    assert not [e for e in dataclasses.replace(cfg, periodic_inputs=False).validate() if "harmonics" in e]


# ---- GUI -----------------------------------------------------------------------

def test_gui_box_round_trip_and_reset():
    w = _win()
    cfg = _load(KEYS["2D"])
    assert w.periodic_harmonics_edit.isEnabled() == bool(cfg.periodic_inputs)
    w.periodic_harmonics_edit.setText("1, 2, 4")
    c2 = w._build_config()
    assert c2.periodic_input_harmonics == "1, 2, 4"
    # applying a config sets the box
    w.periodic_harmonics_edit.setText("")
    w._apply_config(c2); _settle(0.1)
    assert w.periodic_harmonics_edit.text() == "1, 2, 4"
    # the next example does not inherit it
    _load(KEYS["1D"])
    assert w.periodic_harmonics_edit.text() == ""
    # unticking Exact periodicity greys the box out
    w.periodic_inputs_cb.setChecked(False); _settle(0.05)
    assert not w.periodic_harmonics_edit.isEnabled()
    w.periodic_inputs_cb.setChecked(True); _settle(0.05)
    assert w.periodic_harmonics_edit.isEnabled()


def test_save_and_open_keep_the_harmonics(tmp_path):
    import json
    w = _win()
    _load(KEYS["2D"])
    w.periodic_harmonics_edit.setText("1,2,6")
    p = str(tmp_path / "h.pinn.json")
    assert w._save_problem(p)
    assert json.load(open(p))["config"]["periodic_input_harmonics"] == "1,2,6"
    _load(KEYS["1D"])
    w._open_problem(p); _settle(0.2)
    assert w.periodic_harmonics_edit.text() == "1,2,6"
    assert w._build_config().periodic_input_harmonics == "1,2,6"
    # the same file without the key (as 1.6 writes it) opens with the box empty
    d = json.load(open(p)); d["config"].pop("periodic_input_harmonics")
    q = str(tmp_path / "old.pinn.json"); json.dump(d, open(q, "w"))
    w._open_problem(q); _settle(0.2)
    assert w.periodic_harmonics_edit.text() == ""
