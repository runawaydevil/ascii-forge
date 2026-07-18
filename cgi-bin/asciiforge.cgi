#!/usr/bin/env python3
"""
ASCIIForge 0.0.1 - Pablo Murad 2026 <pablomurad@pm.me>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from asciiforge.web import run_cgi

if __name__ == "__main__":
    run_cgi()
