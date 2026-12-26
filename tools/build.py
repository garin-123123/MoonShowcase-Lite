# SPDX-License-Identifier: GPL-3.0-or-later
# Run from any folder with Python 3.9 or newer.
from pathlib import Path
import re
import zipfile
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
FILES = ['__init__.py', 'badges.py', 'blender_manifest.toml', 'frame.py', 'framing.py', 'groups.py', 'image_deps.py', 'languages.json', 'layouts.py', 'limits.py', 'locale15.py', 'output.py', 'pngclean.py', 'preview.py', 'safety.py', 'studio.py', 'visibility.py']

def validate():
    files = {p.name for p in SRC.iterdir() if not p.name.startswith(".") and p.name != "__pycache__"}
    if files != set(FILES):
        raise ValueError(f"Review the Lite file list before packaging: {files ^ set(FILES)}")
    manifest = (SRC / "blender_manifest.toml").read_text(encoding="utf-8")
    if not re.search(r'(?m)^id = "moonshowcase_free"$', manifest):
        raise ValueError("Expected the Lite extension ID")
    version = re.search(r'(?m)^version = "([0-9]+[.][0-9]+[.][0-9]+(?:-[a-z0-9.-]+)?)"$', manifest)
    if version is None:
        raise ValueError("Invalid version")
    for name in FILES:
        f = SRC / name
        if f.is_symlink() or not f.is_file():
            raise ValueError(f"Invalid source path: {name}")
        if f.suffix == ".py":
            compile(f.read_bytes(), name, "exec")
    json.loads((SRC / "languages.json").read_text(encoding="utf-8"))
    return version.group(1)


def build():
    version = validate()
    folder = ROOT / "download"
    folder.mkdir(exist_ok=True)
    target = folder / f"MoonShowcase-Lite-v{version}.zip"
    files = {name: (SRC / name).read_bytes() for name in FILES}
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    # Match the ordering and Windows ZIP metadata of the published Beta 8 build.
    beta8 = version == "0.10.0-beta.8"
    order = sorted(files)
    if beta8:
        # The published Windows build expanded LF in these six edited files.
        # Keep the repository's line endings so only the code changes in Git.
        for name in ("__init__.py", "blender_manifest.toml", "groups.py",
                     "languages.json", "output.py", "preview.py"):
            files[name] = files[name].replace(b"\n", b"\r\n")
        middle = sorted(set(files) - {"blender_manifest.toml", "__init__.py"}, key=str.casefold)
        order = ["blender_manifest.toml", *middle, "__init__.py"]
    stamp = (2026, 12, 25, 22, 45, 50) if beta8 else (1980, 1, 1, 0, 0, 0)
    with zipfile.ZipFile(target, "w") as z:
        for name in order:
            data = files[name]
            info = zipfile.ZipInfo(name, stamp)
            info.create_system = 0 if beta8 else 3
            info.external_attr = (0o100666 if beta8 else 0o100644) << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as z:
        if z.testzip() or {n: z.read(n) for n in z.namelist()} != files:
            raise ValueError("ZIP verification failed")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (folder / "SHA256SUMS.txt").write_bytes(f"{digest}  {target.name}\n".encode("ascii"))
    print(target.name, digest)

if __name__ == "__main__":
    build()
