#!/usr/bin/env python3
"""Publish the built extension packages to the Chrome Web Store and Firefox Add-ons.

The script skips a store when its required secrets are missing. It exits 0 in
that case so release workflows can run on every tag.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


def env(name):
    return os.environ.get(name, "").strip()


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def json_dumps(value):
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


def http(method, url, headers=None, data=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return response.status, raw, dict(response.headers)
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, raw, dict(error.headers)


def parse_json(raw):
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def fail(store, message, raw=None):
    print(f"{store}: {message}")
    if raw:
        print(raw.decode("utf-8", "replace"))
    raise SystemExit(1)


def skip_if_missing(store, names):
    missing = [name for name in names if not env(name)]
    if missing:
        print(f"{store}: skip, missing secrets: {', '.join(missing)}")
        return True
    return False


def chrome_token():
    data = urllib.parse.urlencode({
        "client_id": env("CHROME_CLIENT_ID"),
        "client_secret": env("CHROME_CLIENT_SECRET"),
        "refresh_token": env("CHROME_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }).encode("utf-8")
    status, raw, _ = http(
        "POST",
        "https://oauth2.googleapis.com/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data=data,
    )
    result = parse_json(raw)
    if status != 200 or not result or "access_token" not in result:
        fail("chrome", f"token request failed with HTTP {status}", raw)
    return result["access_token"]


def chrome_fetch_status(access_token, publisher, item):
    url = (
        "https://chromewebstore.googleapis.com/v2/publishers/"
        f"{urllib.parse.quote(publisher, safe='')}/items/"
        f"{urllib.parse.quote(item, safe='')}:fetchStatus"
    )
    status, raw, _ = http(
        "GET",
        url,
        headers={"Authorization": f"Bearer {access_token}"},
    )
    return status, parse_json(raw), raw


def publish_chrome(path):
    store = "chrome"
    required = [
        "CHROME_PUBLISHER_ID",
        "CHROME_EXTENSION_ID",
        "CHROME_CLIENT_ID",
        "CHROME_CLIENT_SECRET",
        "CHROME_REFRESH_TOKEN",
    ]
    if skip_if_missing(store, required):
        return

    publisher = env("CHROME_PUBLISHER_ID")
    item = env("CHROME_EXTENSION_ID")
    access_token = chrome_token()
    package = open(path, "rb").read()

    upload_url = (
        "https://chromewebstore.googleapis.com/upload/v2/publishers/"
        f"{urllib.parse.quote(publisher, safe='')}/items/"
        f"{urllib.parse.quote(item, safe='')}:upload?uploadType=media"
    )
    status, raw, _ = http(
        "POST",
        upload_url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/zip",
        },
        data=package,
    )
    result = parse_json(raw)
    if status not in (200, 201) or not result:
        fail(store, f"upload failed with HTTP {status}", raw)

    for _ in range(60):
        if result.get("uploadState") == "SUCCESS":
            break
        if result.get("uploadState") in ("FAILED", "INVALID"):
            fail(store, f"upload state {result.get('uploadState')}", raw)
        time.sleep(5)
        status, result, raw = chrome_fetch_status(access_token, publisher, item)
        if status not in (200, 201) or not result:
            fail(store, f"status check failed with HTTP {status}", raw)

    if result.get("uploadState") != "SUCCESS":
        fail(store, f"upload did not finish: {result.get('uploadState')}", raw)
    print(f"chrome: uploaded {path}, version {result.get('crxVersion')}")

    publish_url = (
        "https://chromewebstore.googleapis.com/v2/publishers/"
        f"{urllib.parse.quote(publisher, safe='')}/items/"
        f"{urllib.parse.quote(item, safe='')}:publish"
    )
    status, raw, _ = http(
        "POST",
        publish_url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        data=json_dumps({"publishType": "DEFAULT_PUBLISH"}),
    )
    result = parse_json(raw)
    if status not in (200, 201):
        fail(store, f"publish failed with HTTP {status}", raw)
    print(f"chrome: publish submitted: {result}")


def firefox_jwt():
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": env("FIREFOX_JWT_ISSUER"),
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + 300,
    }
    signing_input = (
        b64url(json_dumps(header)) + b"." + b64url(json_dumps(payload))
    )
    signature = hmac.new(
        env("FIREFOX_JWT_SECRET").encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return (signing_input + b"." + b64url(signature)).decode("ascii")


def build_multipart(fields, file_field, filename, file_bytes):
    boundary = "----ecc-" + uuid.uuid4().hex
    body = bytearray()
    for name, value in fields.items():
        body += f"--{boundary}\r\n".encode("ascii")
        body += (
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("ascii")
        )
        body += str(value).encode("utf-8") + b"\r\n"
    body += f"--{boundary}\r\n".encode("ascii")
    body += (
        f'Content-Disposition: form-data; name="{file_field}"; '
        f'filename="{filename}"\r\n'.encode("ascii")
    )
    body += b"Content-Type: application/zip\r\n\r\n"
    body += file_bytes + b"\r\n"
    body += f"--{boundary}--\r\n".encode("ascii")
    return bytes(body), f"multipart/form-data; boundary={boundary}"


def publish_firefox(path):
    store = "firefox"
    required = ["FIREFOX_JWT_ISSUER", "FIREFOX_JWT_SECRET", "FIREFOX_ADDON_ID"]
    if skip_if_missing(store, required):
        return

    token = firefox_jwt()
    package = open(path, "rb").read()
    body, content_type = build_multipart(
        {"channel": "listed"},
        "upload",
        os.path.basename(path),
        package,
    )
    status, raw, _ = http(
        "POST",
        "https://addons.mozilla.org/api/v5/addons/upload/",
        headers={
            "Authorization": f"JWT {token}",
            "Content-Type": content_type,
        },
        data=body,
    )
    result = parse_json(raw)
    if status not in (200, 201, 202) or not result or "uuid" not in result:
        fail(store, f"upload failed with HTTP {status}", raw)
    upload_uuid = result["uuid"]
    print(f"firefox: uploaded {path}, uuid {upload_uuid}")

    addon_id = env("FIREFOX_ADDON_ID")
    for _ in range(120):
        status, raw, _ = http(
            "GET",
            f"https://addons.mozilla.org/api/v5/addons/upload/{upload_uuid}/",
            headers={"Authorization": f"JWT {firefox_jwt()}"},
        )
        result = parse_json(raw)
        if status != 200 or not result:
            fail(store, f"upload status failed with HTTP {status}", raw)
        if result.get("valid") is True:
            break
        if result.get("valid") is False:
            fail(store, "upload validation failed", raw)
        time.sleep(5)
    else:
        fail(store, "upload validation timed out", raw)

    status, raw, _ = http(
        "POST",
        f"https://addons.mozilla.org/api/v5/addons/addon/{urllib.parse.quote(addon_id, safe='')}/versions/",
        headers={
            "Authorization": f"JWT {firefox_jwt()}",
            "Content-Type": "application/json",
        },
        data=json_dumps({"upload": upload_uuid}),
    )
    result = parse_json(raw)
    if status not in (200, 201, 202):
        fail(store, f"version creation failed with HTTP {status}", raw)
    print(f"firefox: version submitted: {result}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", choices=("chrome", "firefox"), required=True)
    parser.add_argument("--file", required=True)
    args = parser.parse_args()

    if args.store == "chrome":
        publish_chrome(args.file)
    else:
        publish_firefox(args.file)


if __name__ == "__main__":
    main()
