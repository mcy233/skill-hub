# -*- coding: utf-8 -*-
"""
audition.py - compatibility entry for the new generation-plan panel.

The old audition page only displayed pre-generated candidates from prompts.yml.
The project now uses generation-plan.json, so this entry delegates to panel.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel import main  # noqa: E402


if __name__ == "__main__":
    sys.exit(main())
