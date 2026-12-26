"""Fetch exact inference artifacts from the public model sources."""

import hashlib
import json
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import ZipFile


def checksum(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def download(source: str, target: Path) -> None:
    for attempt in range(3):
        try:
            with urlopen(source, timeout=120) as reply, target.open("wb") as destination:
                shutil.copyfileobj(reply, destination)
            return
        except (URLError, TimeoutError) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code < 500 and exc.code != 429):
                raise
            time.sleep(2 ** attempt)


def fetch(item: dict, destination: Path, cache: Path, seed: Path) -> None:
    relative = PurePosixPath(item["path"])
    url = urlparse(item["url"])
    expected = item["sha256"]
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or not re.fullmatch(r"[0-9a-f]{64}", expected)
        or url.scheme != "https"
        or url.netloc not in {"huggingface.co", "github.com", "openaipublic.blob.core.windows.net"}
    ):
        raise ValueError(f"Invalid model pin for {relative}")
    target = destination.joinpath(*relative.parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    cached = cache / expected
    partial = target.with_name(target.name + ".download")
    try:
        seeded = seed.joinpath(*relative.parts)
        if seeded.is_file():
            shutil.copyfile(seeded, target)
        elif cached.is_file():
            shutil.copyfile(cached, target)
        else:
            print(f"Downloading {relative}", flush=True)
            download(item["url"], partial)
            if "zip_member" in item:
                with ZipFile(partial) as archive, archive.open(item["zip_member"]) as source, target.open("wb") as sink:
                    shutil.copyfileobj(source, sink)
            else:
                partial.replace(target)
        if checksum(target) != expected:
            raise ValueError(f"Model SHA-256 mismatch for {relative}")
        if not cached.exists():
            with NamedTemporaryFile(dir=cache, delete=False) as stream:
                temporary = Path(stream.name)
                with target.open("rb") as source:
                    shutil.copyfileobj(source, stream)
            temporary.replace(cached)
    finally:
        partial.unlink(missing_ok=True)


def main() -> None:
    manifest, destination, cache, seed = map(Path, sys.argv[1:])
    entries = json.loads(manifest.read_bytes())
    if not entries or len({item["path"] for item in entries}) != len(entries):
        raise ValueError("Model manifest must have distinct file paths")
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(fetch, item, destination, cache, seed) for item in entries]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
