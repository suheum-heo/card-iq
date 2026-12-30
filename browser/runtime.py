"""Fetch pinned Pyodide distribution and verify its locked wheels for static hosting."""

import hashlib, json, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

root = Path(".runtime")
root.mkdir(exist_ok=True)


def fetch(file, checksum=None):
    path = root / file
    if not path.exists():
        subprocess.run(
            [
                "curl",
                "--fail",
                "-sSL",
                "--retry",
                "3",
                (
                    "https://raw.githubusercontent.com/pyodide/pyodide/0.29.3/LICENSE"
                    if file == "LICENSE"
                    else "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/" + file
                ),
                "-o",
                str(path) + ".tmp",
            ],
            check=True,
        )
        Path(str(path) + ".tmp").replace(path)
    if checksum and hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError(file)


pinned = {
    "pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac",
    "pyodide.js": "718d40f1c015dd25ec724cc8fc4e2325d6a45a92ae225121ff6953f224a16f72",
    "pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91",
    "pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480",
    "python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b",
    "LICENSE": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5",
}
fetch("pyodide-lock.json", pinned["pyodide-lock.json"])
packages = json.loads((root / "pyodide-lock.json").read_text())["packages"]
files = pinned.copy()


def include(name):
    p = packages[name.replace("_", "-")]
    if p["file_name"] in files:
        return
    files[p["file_name"]] = p["sha256"]
    for dep in p["depends"]:
        include(dep)


for name in [
    "highspy",
    "python-dateutil",
    "fastapi",
    "httpcore",
    "h11",
    "certifi",
    "idna",
    "typing-extensions",
]:
    include(name)
with ThreadPoolExecutor(6) as pool:
    list(pool.map(lambda f: fetch(f, files[f]), files))

Path(".runtime/files.json").write_text(json.dumps(sorted(files)))
