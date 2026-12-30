from pathlib import Path
import shutil

out = Path("guest-dist")
import json

(out / "runtime").mkdir(exist_ok=True)
for name in json.loads(Path(".runtime/files.json").read_text()):
    shutil.copy(Path(".runtime") / name, out / "runtime")
sources = """optimizer_backend.py cards.json travel.json engine.py errors.py planning.py billing.py
reconcile.py cash_replay.py classification.py imports.py browser/solver.py
browser/dispatch.py browser/reviews.json browser/worker.js"""
for name in sources.split():
    shutil.copy(name, out)
(out / ".nojekyll").touch()
