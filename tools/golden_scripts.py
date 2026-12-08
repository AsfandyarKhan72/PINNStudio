"""Golden-script regression check (v1.7 development): every Quick Example, as the
GUI loads it (Forward and Inverse where it has both, Default and Tuned settings),
is turned into its settings file and its training scripts. `make` records them in
tests/golden_scripts.json (done once, from v1.6.0); tests/test_golden_scripts.py
regenerates them and compares, so a new option that is left at its default can
never change what an existing example runs.

The record (tests/golden_scripts.json) keeps a SHA-256 of each file, not the
files (about 80 MB); `make --full DIR` also writes the files, and
`check --full DIR` then shows the first line that differs.

Usage:  python tools/golden_scripts.py make [--full DIR]
        python tools/golden_scripts.py check [--full DIR]"""
import dataclasses, hashlib, json, os, re, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
GOLD = os.path.join(ROOT, "tests", "golden_scripts.json")


def _normalize(text):
    """Machine- and run-dependent parts: the repo/package location, the home folder, temporary folders and the time stamp of the results folder."""
    text = text.replace(ROOT, "<ROOT>")
    import pinnstudio
    text = text.replace(os.path.dirname(os.path.abspath(pinnstudio.__file__)), "<PKG>")
    text = text.replace(os.path.expanduser("~"), "<HOME>")
    text = re.sub(r"/tmp/[A-Za-z0-9_.-]+", "<TMP>", text)
    text = re.sub(r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}", "<TIME>", text)   # results-folder time stamp
    return text


# Settings added after v1.6.0, with the default that gives the v1.6.0 behaviour.
# A settings file gains these keys; at their default they are left out of the
# comparison (any other value is a change and is reported).
NEW_FIELDS = {
    "periodic_input_harmonics": "",      # 1.7, item 1
    "init_weights_path": "",             # 1.7, item 2
    "ic_file_fourier_modes": 0,          # 1.7, item 3
}


def _settings_text(cfg):
    d = dataclasses.asdict(cfg)
    for k, default in NEW_FIELDS.items():
        if k in d and d[k] == default:
            del d[k]
    return json.dumps(d, indent=1, sort_keys=True, default=str)


def _slug(category, key, mode):
    h = hashlib.sha1(f"{category}|{key}|{mode}".encode()).hexdigest()[:8]
    base = re.sub(r"[^A-Za-z0-9]+", "_", key).strip("_")[:48]
    return f"{category[0]}_{mode[0]}_{base}_{h}"


def generate():
    """{slug: {"name": .., "config": json text, "script": .., "clean": ..}} for every example."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from pinnstudio.ui.main_window import MainWindow
    from pinnstudio.core import example_catalog as cat, example_settings as es
    from pinnstudio.core.codegen import generate_script, generate_clean_script

    def settle(s):
        t = time.time()
        while time.time() - t < s:
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
            app.processEvents()

    w = MainWindow(); settle(0.3)
    w._maybe_save_changes = lambda: True
    out = {}
    for category in ("Forward", "Inverse"):
        for e in cat.for_category_all(category):
            for mode in es.MODES:
                inverse = category == "Inverse"
                if mode == es.TUNED and not es.has_tuned(e.key, inverse):
                    continue
                w.quick_examples_settings_combo.blockSignals(True)
                w.quick_examples_settings_combo.setCurrentText(mode)
                w.quick_examples_settings_combo.blockSignals(False)
                w.quick_examples_category_combo.setCurrentText(category); settle(0.05)
                combo = w.quick_examples_combo
                i = combo.findData(e.key)
                assert i >= 0, (category, e.key)
                combo.setCurrentIndex(i); combo.activated.emit(i); settle(0.15)
                cfg = w._build_config()
                slug = _slug(category, e.key, mode)
                out[slug] = {"name": f"{category} | {e.key} | {mode}",
                             "config": _normalize(_settings_text(cfg)),
                             "script": _normalize(generate_script(cfg)),
                             "clean": _normalize(generate_clean_script(cfg))}
    w.close()
    return out


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make(full_dir=None):
    """Write tests/golden_scripts.json (name and SHA-256 of each file). With
    full_dir, also write the files themselves there (about 80 MB, not kept in
    the repo; use it to look at a difference line by line)."""
    data = generate()
    rec = {}
    for slug, d in data.items():
        rec[slug] = {"name": d["name"], **{part: _digest(d[part]) for part in ("config", "script", "clean")}}
        if full_dir:
            os.makedirs(full_dir, exist_ok=True)
            for part in ("config", "script", "clean"):
                ext = "json" if part == "config" else "py"
                with open(os.path.join(full_dir, f"{slug}.{part}.{ext}"), "w", encoding="utf-8") as f:
                    f.write(d[part])
    with open(GOLD, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, sort_keys=True, ensure_ascii=False)
    print(f"wrote {len(rec)} examples to {GOLD}" + (f" (files in {full_dir})" if full_dir else ""))


def check(full_dir=None):
    """[(example, part, detail)] for every file whose content differs from the
    golden record; with full_dir (written by `make --full`), the first differing line."""
    with open(GOLD, encoding="utf-8") as f:
        rec = json.load(f)
    data = generate()
    diffs = []
    for slug in sorted(set(rec) | set(data)):
        if slug not in data or slug not in rec:
            diffs.append(((rec.get(slug) or data[slug])["name"], "missing" if slug not in data else "new example", ""))
            continue
        for part in ("config", "script", "clean"):
            if rec[slug][part] == _digest(data[slug][part]):
                continue
            detail = ""
            ext = "json" if part == "config" else "py"
            fp = os.path.join(full_dir, f"{slug}.{part}.{ext}") if full_dir else None
            if fp and os.path.exists(fp):
                a, b = open(fp, encoding="utf-8").read().splitlines(), data[slug][part].splitlines()
                n = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
                detail = f"line {n + 1}: {(a[n] if n < len(a) else '<end>')!r} -> {(b[n] if n < len(b) else '<end>')!r}"
            diffs.append((rec[slug]["name"], part, detail))
    return diffs


if __name__ == "__main__":
    args = sys.argv[1:]
    full = args[args.index("--full") + 1] if "--full" in args else None
    if args and args[0] == "make":
        make(full)
    else:
        d = check(full)
        for x in d:
            print(" | ".join(x))
        print(f"{len(d)} differences")
        sys.exit(1 if d else 0)
