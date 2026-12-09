# PINNStudio 1.7 development record (branch `dev/1.7`)

Started 2026-12-07 from `main` at 3edec4c (application code identical to v1.6.0).
Rule for this branch: every change is a new option whose default gives exactly the
v1.6.0 behaviour; existing projects (.pinn.json) load and run unchanged. Nothing here
is merged, tagged, released or deployed until the owner decides.

Each item lists: why, what changed (files), how it was tested, and what the website /
README / CHANGELOG need when the branch is merged.

## Item 0 -- golden-script regression check (test only)

**Why.** PINNStudio's results come from the script it generates. A new feature that
changed one line of the generated script for an existing example (a default, a weight,
the order of the losses) would change users' results without warning.

**What changed.**
- `tools/golden_scripts.py`: loads every Quick Example as the GUI loads it (Forward and
  Inverse lists, Default and Tuned settings: 149 cases), builds the settings
  (`dataclasses.asdict(config)`), `generate_script()` and `generate_clean_script()`,
  normalizes machine/run-dependent text (repo and package paths, home folder, /tmp
  folders, the results-folder time stamp) and stores a SHA-256 of each in
  `tests/golden_scripts.json` (51 kB). `make --full DIR` also writes the files (~80 MB,
  not in the repo) so `check --full DIR` can show the first differing line.
- `tests/test_golden_scripts.py`: regenerates and compares (Linux only; ~2 min, no
  training). Listed in `tests/conftest.py` SLOW_FILES, so it runs in the platform tests
  and is skipped by the `-m "not slow"` matrix.
- No application code changed.

**Tests.** Record made from the v1.6.0 code; `check` in a new process: 0 differences
(deterministic). Deliberate change (a comment added to the clean script's
`import deepxde` line): 145 of 149 cases flagged with the right line; change reverted.

**Website / docs on merge.** Developer page / CONTRIBUTING: "a new option must keep
`tests/test_golden_scripts.py` passing; regenerate the record only for a change that
is meant to alter existing examples, and say so in the CHANGELOG." No user-facing change.

## Item 1 -- harmonics for Exact periodicity (`periodic_input_harmonics`)

**Why.** Exact periodicity (1.6) feeds the network cos(2πx/L), sin(2πx/L) only (k = 1).
The solution is exactly periodic, but every finer pattern has to be built from that
slowest mode. In the Fe–Cr Cahn–Hilliard study (about 4 nm wavelength in a 25 nm box,
sharp interfaces) k = 1 alone could not resolve the microstructure; k = 1, 2, 4, 6, 8, 12
was the change that made the forward and inverse runs work (local `pinnstudio_ext.py`,
used for every Fe–Cr result). This makes it a normal PINNStudio option.

**What changed.**
- `core/config.py`: field `periodic_input_harmonics: str = ""` (empty = k = 1 only, as
  1.6); `parse_periodic_harmonics(text)` (commas, spaces or semicolons; distinct positive
  whole numbers; at most 64); `validate()` messages for a bad list and for harmonics
  without Exact periodicity. An empty box never adds a message.
- `core/codegen.py` (`_exact_constraints`): for each periodic axis and each k,
  cos(2πk x/L), sin(2πk x/L), in the order given; non-periodic coordinates and t as
  before. The first layer is sized from the feature count (unchanged mechanism), so
  both the live and the exported (clean) script follow. Empty or "1" gives the 1.6 text.
- `ui/main_window.py`: "Harmonics k:" box under "Exact periodicity (periodic inputs)" on
  the Boundary Conditions page (greyed out while the tick is off, tooltip); read in
  `_build_config`, set in `_apply_config` (open/apply) and reset by `_tpl_set_extras`
  (so an example never inherits the previous example's harmonics).
- `tools/golden_scripts.py`: `NEW_FIELDS` lists the new key with its default; settings
  files gain the key, which at its default is left out of the comparison.

**Tests.**
- `tests/test_periodic_harmonics.py` (20 tests, ~13 s): parsing (good and bad lists),
  default and a 1.6 settings dict without the key; on 1D Cahn–Hilliard, 2D Cahn–Hilliard
  (Wight & Zhao) and 3D Allen–Cahn (Wight & Zhao) (Tuned, periodic): "" and "1" give
  byte-identical live and clean scripts, "1,2,4" gives two features per harmonic and
  periodic axis with the right 2πk/L, both scripts compile; validation messages; GUI
  box round trip, enable/disable with the tick, no carry-over to the next example; save
  to .pinn.json and open again, and a file without the key opens with the box empty.
- Golden check: 0 differences against v1.6.0 (149 cases).
- CPU smoke run, 2D Cahn–Hilliard (Wight & Zhao) clean script, 50 Adam + 50 L-BFGS,
  400 points: default and "1,2,4" (13 input features) both train to the end, no errors.
- Fast suite (`pytest -m "not slow"`, run file by file because one process for the whole
  suite ran out of memory in this 7 GB container; not checked whether `main` does the same): all 122
  files pass (0 failures).

**Not done (later, if wanted).** Parameter Sweep entry for the harmonics; the Fe–Cr
3D case is untested on GPU (1D/2D/3D generation is covered by the tests).

**Website / docs on merge.**
- User guide, Boundary Conditions page → "Exact periodicity": add the Harmonics box:
  what it does (cos/sin(2πk x/L) per k), when to use it (several wavelengths in the
  domain, sharp interfaces, phase-field), example "1,2,4,8", empty = previous behaviour,
  the first layer grows by 4 per extra k per periodic axis in 2D (2 per axis).
- Math/methods page: input transform formula with harmonics.
- CHANGELOG 1.7: "New: harmonics for Exact periodicity (Boundary Conditions page)."
- Optionally cite the Fe–Cr paper as the use case once it is public.

## Item 2 -- start from saved weights (`init_weights_path`)

**Why.** To continue a run, or start a related problem (the next time window, a changed
parameter, forward → inverse) from a trained network instead of random weights. 1.6 has
this only inside IC pre-training (restore) and Time-Adaptive transfer learning. The Fe–Cr
time-marching used it (local `pinnstudio_ext.py`) to carry the network between windows.

**What changed.**
- `core/config.py`: field `init_weights_path: str = ""` (empty = random start, as 1.6).
  `validate()`: the file must exist; not with Time-Adaptive training (each step builds
  its own network); not together with IC pre-training (both set the starting network).
- `core/codegen.py`: `_init_weights_code()` -- right after `model = dde.Model(data, net)`
  in the live script and in the exported (clean) script; loads a DeepXDE/PINNStudio
  checkpoint (`model_state_dict`) or a bare state_dict onto the network's device; a
  network that does not fit stops with "... does not fit this network (layers, inputs,
  outputs or network type differ)" and the PyTorch detail; prints "Starting from saved
  weights: <file>". Empty path -> no code at all (scripts unchanged).
- `ui/main_window.py`: "Start from weights:" field + Browse on the Training page (under
  IC pre-training), tooltip; read/applied with the config; cleared when another example
  is loaded (a saved network never carries over).
- In an inverse problem only the network is loaded; the unknown parameters start from
  their initial values (said in the tooltip).

**Tests.** `tests/test_init_weights.py` (5 tests, ~36 s with the slow one):
default/old projects; no load code when empty, load code after the model is built and
before training in both scripts (both compile); validation messages; GUI field, save,
open, a 1.6 file without the key, no carry-over; slow: a real CPU run of 1D Heat (200
Adam steps) saves `model-200.pt`, a second run started from it begins at the first
run's final loss (74.6 → 1.77 in run 1; run 2 starts at 1.77) and a wider network stops
with the "does not fit" message. Golden check: 0 differences.

**Not done.** Parameter Sweep over the weights file; Time-Adaptive and the sweep's
per-value networks are left alone (validation refuses Time-Adaptive).

**Website / docs on merge.** User guide → Training page: "Start from weights" (what file,
when to use it, must match the network, not with Time-Adaptive / IC pre-training, inverse
parameters not loaded); a short "continue a run" how-to. CHANGELOG 1.7 line.

## Item 3 -- exact initial condition from an IC file (`ic_file_fourier_modes`)

**Why.** 1.6's exact IC (output = IC + τ·network) takes the IC only as a formula, and
refused an IC file. Real and simulated initial states are usually data on a grid (the
Fe–Cr time windows start from a computed field). For a periodic box the gridded data can
be turned into a smooth, exactly differentiable Fourier series, so the IC holds exactly
and the PDE derivatives exist. The Fe–Cr study did this locally (`fecr_ic.py`).

**What changed.**
- `core/config.py`: field `ic_file_fourier_modes: int = 0` (0 = every mode, the series
  passes through the data; K > 0 keeps |n| ≤ K per axis, a smoothed IC). `validate()`:
  the old "needs a formula, not a file" message is replaced, for output 1 with its IC
  from the file and 'Exact' ticked, by: 1D/2D only; every spatial axis periodic; a file
  given; modes ≥ 0. Other outputs with 'Exact' still need formulas. A file without
  'Exact' is the 1.6 IC loss, unchanged.
- `core/codegen.py`:
  - `_exact_constraints`: output 1's exact IC becomes
    `_ps_ic_file(x, y|None, <file>, <t_min>, <box>, <modes>)`, everything as literals in
    the output formula, so model_config.json and Restore & Visualize carry it.
  - `_IC_FILE_CODE`, written into `_apply_net_transforms` only when the output formula
    calls `_ps_ic_file` (so every script that attaches the transforms -- live, exported,
    Restore & Visualize -- defines it, and no other script changes). It reads the file's
    rows at t_min, checks a regular grid that covers the periodic box (with or without
    the closing row/column), FFTs it, keeps the modes, caches torch coefficients per
    device/dtype and evaluates the real series (autograd works). Clear SystemExit
    messages for no rows at t_min, an irregular or partial grid, a missing grid value.
  - The file's IC loss row stays in the loss list (it is ~0 with the exact IC; with
    modes > 0 it is a constant with no gradient) so the loss-weight order is unchanged.
- `ui/main_window.py`: with "Load IC from file" ticked, 'Exact' stays available (ticking
  the file still clears it, as in 1.6); an "Exact: modes" box (0 shown as "all") in the
  IC file row with a tooltip; read/applied with the config (the file tick is applied
  before 'Exact' so opening a project keeps both); reset to "all" when another example
  is loaded; 'Exact' tooltip mentions the file option. With the file on, the formula's
  "IC for" box stays off whether 'Exact' is ticked or not.
- **Visible GUI change:** 1.6 greyed 'Exact' out while the file was ticked; now it stays
  available (still cleared when the file is ticked). The existing test
  `tests/test_ic_file_choice.py` asserted the old greying and was updated on purpose,
  with checks that the formula box stays off.

**Tests.** `tests/test_exact_ic_file.py` (9 tests, ~50 s with the slow one): the series
reproduces a 2D field on a [-1, 1] × [0, 1] box (with and without closing points) to
1e-10 and its x-derivative to 1e-8; modes = 1 removes the |n| = 2 term; 1D in float32;
bad files (no rows at t_min, irregular grid, grid covering half the box) stop with the
message; default/old projects; validation (periodic 2D Cahn–Hilliard accepted, 1D Heat
with Dirichlet ends refused, a file without 'Exact' unchanged); scripts: no
`_ps_ic_file` without the option, with it only output 1's formula calls it, both scripts
compile, a 'z' in the file path does not become a coordinate; GUI: file tick clears
'Exact' but leaves it available, Exact + file + modes 16 survive save/open, a 1.6 file
without the key opens with "all", another example resets it; slow: a short CPU run of
2D Cahn–Hilliard (Wight & Zhao) with its IC sampled to a 32 × 32 file trains to the end.
Golden check: 0 differences. Fast suite, file by file: all files pass (after the
intended update of `test_ic_file_choice.py`).

**Not done.** 3D; non-periodic boxes (would need another smooth interpolant); the IC file
for outputs other than output 1 (1.6 reads the file into output 1 only).

**Website / docs on merge.** User guide → Initial Conditions: "Exact" now also works with
"Load IC from file" for output 1 in a periodic 1D/2D box (regular grid, x[,y],t,c rows at
t_min), the "Exact: modes" box (all / K), when to smooth (noisy data), the IC loss row
staying in the list; methods page: c0 as a Fourier series. CHANGELOG 1.7 line.

## Next items (not started; to be discussed one at a time)

- **4 -- data weight from the noise level.** Estimate the noise of gridded observations
  (Immerkær Laplacian, median absolute value) and set the data weight
  w = w0 / (1 + (σ̂/σ0)²). Open question before coding: σ0 is problem-specific (Fe–Cr
  used the rms change between the two snapshots, 6.5 at.%); the option needs a clear,
  user-set σ0 and gridded data. Waits for the Fe–Cr measurement-like runs.
- **5 -- measurement blur in the data terms.** Compare data with the Gaussian-smoothed
  prediction (5 × 5 Gauss–Hermite). Written locally (`pinnstudio_ext.py obs_blur_sigma`)
  and queued in the Fe–Cr measurement-like runs; brought here only once those show it
  works.
- **6 -- time-marching chain.** Several windows, filtered hand-over with mass correction,
  start-from-weights between windows (item 2 is the first piece). Larger design; needs
  its own discussion.

## Testing of items 0–3 on the GPU machine (queued 2026-12-08)

Runner job `fecr_vZN4c3_pinnstudio17_check` (after the Fe–Cr partial-domain runs), commit 5af65a7, own
venv in the job folder (owner's installs untouched): fast suite, the new tests with their slow parts
(golden check, start-from-weights restart, exact-IC-from-file run, `test_ic_file_choice.py`), and
`benchmarks/dev17_check.py` on the GPU with full Tuned settings:
H1 1D Cahn–Hilliard k = 1 vs "1,2,4,8"; H2 2D Cahn–Hilliard (Wight & Zhao) k = 1 vs "1,2,4"; F2 exact IC
from a 64 × 64 grid file of its own IC formula (vs H2 base); W1 H1's model continued 2000 Adam steps
(first test loss must equal H1's last). CPU smoke of the same script here: all six run; W1 starts at
H1's last test loss exactly (0.03741). Results go here when the job is done.

### Results (job finished 2026-12-09 01:27 MST, exit 0; Python 3.11.5, PyTorch 2.5.1+cu121, CUDA, DeepXDE 1.15.0, PySide6 6.11.3)

- **Fast suite, one process:** 404 passed, 9 skipped, 0 failed (19 min).
- **New tests incl. slow parts** (golden check, harmonics, start from weights, exact IC from file,
  IC-file GUI): 36 passed. The golden record (made here with Python 3.13 / PySide6 6.12) matches on that
  machine too.
- **GPU, full Tuned settings** (relative L2 at the last reference time; test loss first / last):

| run | L2 | time (s) | test loss |
|---|---|---|---|
| H1 1D CH, k = 1 | u 7.85e-4, μ 2.04e-3 | 1218 | 2.3e-1 / 1.8e-7 |
| H1 1D CH, "1,2,4,8" | **u 2.50e-4, μ 1.50e-3** | 1163 | 5.1e-1 / 1.2e-7 |
| H2 2D CH (W&Z), k = 1 | φ 1.43e-2, μ 2.38e-2 | 1579 | 8.6e1 / 3.3e-5 |
| H2 2D CH (W&Z), "1,2,4" | **φ 1.20e-2, μ 1.28e-2** | 2339 | 6.0e2 / 3.5e-5 |
| F2 2D CH, exact IC from 64² file | φ 3.08e-2, μ 1.90e-2 | 1871 | 1.2 / 2.4e-4 |
| W1 H1's model + 2000 Adam (lr 1e-4) | u 2.97e-3, μ 2.08e-3 | 19 | **1.805e-7** / 1.4e-5 |

- **Harmonics:** better on both examples (1D: u error 3.1× lower; 2D: φ 16 % and μ 46 % lower), 2D run 48 %
  longer (wider first layer). Works as intended.
- **Start from weights:** the continued run starts at exactly H1's final test loss (1.805e-7 both), so the
  network is restored exactly. The later rise (Adam at lr 1e-4 after an L-BFGS minimum) is the usual effect
  of switching back to Adam, not the option.
- **Exact IC from file:** runs and trains, but φ error 3.1e-2 against 1.4e-2 with the formula's exact IC.
  Not the interpolation itself: a 64² file represents this IC to rel. L2 8.3e-4 (max 7.5e-3); 128²: 9.3e-5;
  256²: 4.5e-6 (CPU check here). Likely cause (not yet tested): the highest modes of a 64² grid give noisy
  second derivatives of c0 at off-grid residual points (the PDE needs ∇²c), which the network then has to
  compensate. Open: rerun F2 with a 128² file, and 64² with modes 24, before calling item 3 finished;
  guidance in the docs: the grid should resolve the interfaces well (or use modes to smooth).
