import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

DATASET = Path(__file__).with_name("dataset.json")


def document_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def source_objects(manifest):
    for feed in manifest["schedules"].values():
        yield feed
    for day in manifest["days"]:
        yield day["observation"]


def allowed(url):
    parsed = urlsplit(url)
    paths = {
        "cdn.mbtace.com": r"/archive/[0-9]{8}\.zip",
        "cdn.mbta.com": r"/archive/[0-9]{8}\.zip",
        "performancedata.mbta.com": r"/lamp/subway-on-time-performance-v1/[0-9-]{10}-subway-on-time-performance-v1\.parquet",
    }
    if (parsed.scheme != "https" or parsed.netloc not in paths or parsed.query or parsed.fragment
            or not re.fullmatch(paths[parsed.netloc], parsed.path)):
        raise ValueError("Source URL is outside the pinned MBTA archive paths.")


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, message, headers, newurl):
        allowed(newurl)
        return super().redirect_request(req, fp, code, message, headers, newurl)


def verify(path, spec):
    with path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if path.stat().st_size != spec["bytes"] or checksum != spec["sha256"]:
        raise ValueError(f"Input no longer matches the pinned bytes: {spec['url']}")


def canonical_path(root, spec):
    if not re.fullmatch(r"[0-9a-f]{64}", spec["sha256"]) or not 0 < spec["bytes"] <= 32 * 1024 * 1024:
        raise ValueError("Invalid input digest or size.")
    return root / spec["sha256"]


def fetch(root, manifest):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    opener = build_opener(Redirect())
    for spec in source_objects(manifest):
        path = canonical_path(root, spec)
        allowed(spec["url"])
        if path.exists():
            verify(path, spec)
            continue
        request = Request(spec["url"], headers={"User-Agent": "TransitReconcile/0.1"})
        with NamedTemporaryFile(dir=root, delete=False) as temp:
            temporary = Path(temp.name)
            try:
                with opener.open(request, timeout=30) as response:
                    remaining = spec["bytes"]
                    while chunk := response.read(min(65536, remaining + 1)):
                        remaining -= len(chunk)
                        if remaining < 0:
                            raise ValueError("Source exceeded its pinned size.")
                        temp.write(chunk)
                temp.flush()
                os.fsync(temp.fileno())
                verify(temporary, spec)
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)


def load_manifest():
    with DATASET.open() as stream:
        return json.load(stream)
