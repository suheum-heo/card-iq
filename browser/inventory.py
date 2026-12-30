"""Generate pip-audit requirements from the actual static site wheels."""

from pathlib import Path

wheels = sorted(Path("guest-dist/runtime").glob("*.whl"))
if not wheels:
    raise SystemExit("Build the guest site before auditing dependencies")
for wheel in wheels:
    name, version, _ = wheel.name.split("-", 2)
    print(f"{name}=={version}")
