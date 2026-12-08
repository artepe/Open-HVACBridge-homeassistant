"""Stage a single-domain HACS candidate; no publishing or controller I/O.

Use a separate distribution repository after review. The development
monorepo itself is not a HACS repository. This tool does not deploy HA.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "openlvi"

def stage(output):
    output = Path(output).resolve()
    if output.exists():
        raise ValueError("Use a new empty staging path; existing files are never overwritten")
    source = ROOT / "custom_components" / DOMAIN
    files = []
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlink in integration")
        if not path.is_file():
            continue
        rel = path.relative_to(source)
        if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
            continue
        if path.suffix not in (".py", ".json", ".yaml", ".yml", ".md", ".png", ".svg"):
            raise ValueError(f"Unreviewed file type: {rel}")
        files.append((path, Path("custom_components") / DOMAIN / rel))
    manifest = json.loads((source / "manifest.json").read_text())
    if manifest["domain"] != DOMAIN or not all(k in manifest for k in (
            "documentation", "issue_tracker", "codeowners", "name", "version")):
        raise ValueError("Manifest is incomplete")
    if not (source / "ouman_usb_fallback.py").is_file():
        raise ValueError("Standalone USB dependency is missing")
    output.mkdir(parents=True)
    for src, rel in files:
        dest = output / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    shutil.copyfile(ROOT / "LICENSE", output / "LICENSE")
    (output / "hacs.json").write_text(json.dumps({"name": "OpenHVAC (OpenLVI Bridge)"}, indent=2) + "\n")
    (output / "README.md").write_text(
        "# OpenHVAC HACS distribution candidate\n\n"
        "Experimental source snapshot; not a published or validated HACS release.\n"
        "See https://github.com/artepe/Open-HVACBridge-homeassistant for source, "
        "compatibility and installation instructions. Do not deploy on production equipment.\n"
    )
    return output

def archive_tree(directory, archive):
    directory, archive = Path(directory), Path(archive)
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                info = ZipInfo(path.relative_to(directory).as_posix(), (2020, 1, 1, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                z.writestr(info, path.read_bytes())
    return hashlib.sha256(archive.read_bytes()).hexdigest()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    directory = stage(args.out)
    archive = directory.with_suffix(".zip")
    print(f"{archive_tree(directory, archive)}  {archive.name}")
