"""Adds the 11 sample documents to the project Payment Platform V2.

Start the app, then run this in the main folder:
python scripts/load_sample_documents.py

It is safe to run it again. Only sample_data/documents/ is read, so the answer sheet
never gets into the app.
"""

import subprocess
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "sample_data" / "documents"
PROJECT = "Payment Platform V2"


def add(path: Path) -> bool:
    compose = ["docker", "compose", "exec", "-T", "backend"]
    command = [*compose, "python", "-m", "app.manage", "add-document", PROJECT]
    result = subprocess.run(
        [*command, path.name],
        check=False,
        capture_output=True,
        input=path.read_bytes(),
    )
    output = result.stdout if result.returncode == 0 else result.stderr
    print(f"{path.name}: {output.decode(errors='replace').strip()}", flush=True)
    return result.returncode == 0


def main() -> int:
    results = [add(path) for path in sorted(FOLDER.iterdir())]
    print(f"\n{sum(results)} of {len(results)} documents are in the app.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
