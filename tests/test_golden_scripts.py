"""v1.7 development: no example changes unless asked.

Every Quick Example, loaded as the GUI loads it (Forward and Inverse, Default and
Tuned settings), must give the same settings file and the same training scripts
as PINNStudio 1.6.0 (tests/golden_scripts.json, written by tools/golden_scripts.py
from the v1.6.0 code). A new option left at its default must not change them.

Linux only: the record was written on Linux, and paths and the Python executable
differ between systems. To see a difference line by line:
    python tools/golden_scripts.py make --full DIR    (on the v1.6.0 code)
    python tools/golden_scripts.py check --full DIR   (on the new code)"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="golden record written on Linux")
def test_examples_generate_the_v160_scripts():
    import golden_scripts as G
    diffs = G.check()
    assert not diffs, f"{len(diffs)} generated files differ from v1.6.0:\n" + "\n".join(
        " | ".join(d) for d in diffs[:30])
