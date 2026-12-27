"""Download the REAL videos of picekl/accident (CC BY-NC-SA 4.0) into ML/data/accident/. Never the synthetic part.

    python ML/src/collision_download.py      # safe to run again: finished files are skipped
"""
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

from kagglehub.clients import build_kaggle_client
from kagglesdk.datasets.types.dataset_api_service import ApiDownloadDatasetRequest

from inspect_accidents import DATA, listed_sizes

VERSION = 9
local = threading.local()


def fetch(path, size):
    target = DATA / path
    part = target.with_name(target.name + ".part")
    for attempt in range(5):
        try:
            if not hasattr(local, "client"):
                local.client = build_kaggle_client().__enter__()
            request = ApiDownloadDatasetRequest()
            request.owner_slug, request.dataset_slug = "picekl", "accident"
            request.file_name, request.dataset_version_number = path, VERSION
            response = local.client.datasets.dataset_api_client.download_dataset(request)
            response.raise_for_status()
            with open(part, "wb") as f:
                for chunk in response.iter_content(1 << 20):
                    f.write(chunk)
            if part.stat().st_size != size and zipfile.is_zipfile(part):  # Kaggle zips some single files
                with zipfile.ZipFile(part) as archive:
                    content = archive.read(archive.namelist()[0])
                part.write_bytes(content)
            if part.stat().st_size != size:
                raise IOError(f"got {part.stat().st_size} bytes, listed {size}")
            part.replace(target)
            return
        except Exception as error:  # retried; the last failure is shown as it is
            if attempt == 4:
                raise
            time.sleep(15 * (attempt + 1) if "429" in str(error) else 3)


def main():
    listed = listed_sizes()
    real = {p: s for p, s in listed.items() if p.startswith("real_videos/") and p.endswith(".mp4")}
    todo = {p: s for p, s in real.items() if not (DATA / p).exists() or (DATA / p).stat().st_size != s}
    print(f"{len(real)} real videos, {sum(real.values()) / 1e9:.2f} GB; to fetch: {len(todo)}", flush=True)
    (DATA / "real_videos").mkdir(parents=True, exist_ok=True)
    failed, start = [], time.time()
    with ThreadPoolExecutor(8) as pool:
        jobs = {pool.submit(fetch, p, s): p for p, s in todo.items()}
        for done, job in enumerate(as_completed(jobs), 1):
            if job.exception():
                failed.append((jobs[job], repr(job.exception())))
            if done % 100 == 0 or done == len(jobs):
                print(f"{done}/{len(jobs)} failed {len(failed)} after {time.time() - start:.0f} s", flush=True)
    for path, error in failed:
        print("FAILED", path, error)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
