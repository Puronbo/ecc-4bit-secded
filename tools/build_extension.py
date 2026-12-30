#!/usr/bin/env python3
"""Build Chrome and Firefox extension packages in dist/."""
import json
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "extensions", "browser")
DIST = os.path.join(ROOT, "dist")

FILES = [
    "background.js",
    "codec-utils.js",
    "ecc.js",
    "options.html",
    "options.js",
    "popup.css",
    "popup.html",
    "popup.js",
    "result.html",
    "result.js",
    "worker.js",
    "icons/icon16.png",
    "icons/icon48.png",
    "icons/icon128.png",
]


def add(zf, path, arcname):
    if not os.path.exists(path):
        raise SystemExit(f"missing extension file: {arcname}")
    with open(path, "rb") as f:
        data = f.read()
    info = zipfile.ZipInfo(arcname, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def build(name, manifest_path):
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in FILES:
            add(zf, os.path.join(SRC, rel), rel)
        add(zf, os.path.join(SRC, manifest_path), "manifest.json")
    with zipfile.ZipFile(out) as zf:
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    print(f"{name}: {len(FILES) + 1} files, {os.path.getsize(out)} bytes, manifest {manifest['name']} {manifest['version']}")


def main():
    build("ecc-extension-chrome.zip", "manifest.json")
    build("ecc-extension-firefox.zip", "manifest.firefox.json")


if __name__ == "__main__":
    main()
