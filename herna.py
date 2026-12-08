#!/usr/bin/env python3
"""Herna – jednoduchý správce her a prefixů pro Proton(-GE)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herna.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv))
