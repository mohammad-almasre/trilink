"""Run the TriLink Streamlit app."""

from __future__ import annotations

import subprocess
import sys

subprocess.run([sys.executable, "-m", "streamlit", "run", "ui/Home.py"], check=True)
