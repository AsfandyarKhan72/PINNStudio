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
