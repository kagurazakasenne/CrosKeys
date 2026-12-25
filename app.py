# -*- coding: utf-8 -*-
"""CrosKeys launcher."""
import os
import sys

if getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(sys.executable))
else:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if "--diag" in sys.argv:
    from croskeys.diag import run_diag  # noqa: E402
    run_diag()
    sys.exit(0)

if "--diag-app" in sys.argv:
    from croskeys.diag import run_diag_app  # noqa: E402
    run_diag_app()
    sys.exit(0)

from croskeys.ui.main import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run())
