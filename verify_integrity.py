"""Check publication files and all 13 scientific input hashes, offline."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    errors = []
    checked = 0
    for line in (ROOT / "MANIFEST.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
            errors.append("unsafe path: " + name)
        elif not path.is_file() or digest(path) != expected:
            errors.append("missing or changed: " + name)
        checked += 1
    freeze = json.loads((ROOT / "experiment/freeze_v4.json").read_text())
    for name, expected in freeze["files"].items():
        path = ROOT / "experiment" / name
        if not path.is_file() or digest(path) != expected:
            errors.append("frozen scientific input changed: " + name)
    report = {"checked_publication_files": checked,
              "checked_frozen_scientific_inputs": len(freeze["files"]),
              "errors": errors, "passed": not errors}
    print(json.dumps(report, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
