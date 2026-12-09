"""Test path setup: make the skill's scripts/ directory importable."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
