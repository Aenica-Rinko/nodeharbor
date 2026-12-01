"""Desktop entry point without a console window."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from nodeharbor.desktop import launch

if __name__ == "__main__":
    raise SystemExit(launch())
