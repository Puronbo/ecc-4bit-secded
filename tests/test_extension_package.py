#!/usr/bin/env python3
"""Check extension packages are reproducible and contain only runtime files."""
import hashlib
import json
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "tools", "build_extension.py")
NAMES = ["ecc-extension-chrome.zip", "ecc-extension-firefox.zip"]

def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_build():
    subprocess.run([sys.executable, BUILD], check=True, cwd=ROOT)
    return {name: digest(os.path.join(DIST, name)) for name in NAMES}


def main():
    first = run_build()
    second = run_build()
    assert first == second, "extension build is not reproducible"
    for name in NAMES:
        with zipfile.ZipFile(os.path.join(DIST, name)) as zf:
            names = zf.namelist()
            assert len(names) == len(set(names)), f"duplicate entry in {name}"
            for info in zf.infolist():
                assert info.date_time == (1980, 1, 1, 0, 0, 0), info.filename
                base = os.path.basename(info.filename)
                assert not base.endswith(".md"), f"doc file in {name}: {base}"
                assert "test" not in info.filename.lower(), info.filename
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            assert manifest["manifest_version"] == 3, name
            assert manifest["permissions"] == ["contextMenus", "storage"], name
            for rel in names:
                if rel == "manifest.json":
                    continue
                assert os.path.exists(
                    os.path.join(ROOT, "extensions", "browser", rel)
                ), f"unknown file in {name}: {rel}"
            referenced = [
                manifest["background"].get("service_worker")
                or manifest["background"]["scripts"][0],
                manifest["action"]["default_popup"],
                manifest["icons"]["16"],
                manifest["icons"]["48"],
                manifest["icons"]["128"],
            ]
            options = manifest.get("options_page")
            if not options:
                options = manifest["options_ui"]["page"]
            referenced.append(options)
            for rel in referenced:
                assert rel in names, f"missing {rel} in {name}"
    print("PASS: extension packages are reproducible and complete")


if __name__ == "__main__":
    main()
