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
