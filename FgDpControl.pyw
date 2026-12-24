"""No-console Windows launcher for FgDpControl."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dark_project_control.app import main

if __name__ == "__main__":
    raise SystemExit(main())
