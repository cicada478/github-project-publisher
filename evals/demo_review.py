"""Reproduce the README example using disposable, invented values."""
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    scanner = Path(__file__).resolve().parents[1] / "github-project-publisher/scripts/privacy_scan.py"
    with tempfile.TemporaryDirectory() as folder:
        sample = Path(folder) / "sample.txt"
        sample.write_text("API_" + "KEY=" + "F" * 26 + "\nC" + ":/Users/ExamplePrivate/test\n", encoding="utf8")
        result = subprocess.run([sys.executable, "-X", "utf8", str(scanner), "--file", str(sample),
                                 "--format", "markdown", "--lang", sys.argv[1] if len(sys.argv) > 1 else "zh"])
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
