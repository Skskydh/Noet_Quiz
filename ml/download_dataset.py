"""Download the Indonesian SQuAD v2.0 dataset files from the public Google Drive folder."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import requests

FOLDER_ID = "11wmePV1-rn_8VBkQWB2WbTrWA7Eo9B_7"
FOLDER_URL = f"https://drive.google.com/drive/folders/{FOLDER_ID}"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}


def discover_files(session: requests.Session) -> list[tuple[str, str]]:
    """Parse file IDs and filenames from the public Google Drive folder page."""
    resp = session.get(FOLDER_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    html = resp.text

    # Drive embeds metadata arrays containing [file_id, ..., filename]
    patterns = [
        r'\["([a-zA-Z0-9_-]{25,45})","([^"]+\.json)"',
        r'data-id="([a-zA-Z0-9_-]{25,45})"[^>]*>.*?([^<>\n"]+\.json)',
    ]
    found: dict[str, str] = {}
    for pat in patterns:
        for fid, fname in re.findall(pat, html, flags=re.S):
            if fname.endswith(".json") and len(fname) < 100 and "/" not in fname:
                found.setdefault(fname, fid)

    # Also try embedded escaped JSON format
    for m in re.finditer(r'\\x22([a-zA-Z0-9_-]{25,45})\\x22[^\\]{0,200}\\x22([a-zA-Z0-9_.-]+\.json)\\x22', html):
        fid, fname = m.group(1), m.group(2)
        found.setdefault(fname, fid)

    # Broader fallback matching filename near a Drive ID
    target_names = ["dev-v2.0.json", "test_squad_dataset.json", "train-v2.0.json"]
    for tname in target_names:
        if tname in found:
            continue
        for m in re.finditer(re.escape(tname), html):
            window = html[max(0, m.start() - 500): m.start() + 500]
            ids = re.findall(r'([a-zA-Z0-9_-]{28,44})', window)
            for cand in ids:
                if cand != FOLDER_ID and ("1" == cand[0] or cand.startswith("0B")):
                    found[tname] = cand
                    break

    return sorted([(name, fid) for name, fid in found.items()])


def download_file(session: requests.Session, file_id: str, dest: Path) -> None:
    """Download a file from Google Drive, handling large-file confirm pages."""
    url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
    with session.get(url, headers=HEADERS, stream=True, timeout=120) as r:
        r.raise_for_status()
        ctype = r.headers.get("Content-Type", "")
        if "text/html" in ctype.lower():
            # Fallback older endpoint with confirm extraction
            text = r.text
            confirm_m = re.search(r'name="confirm"\s+value="([^"]+)"', text)
            uuid_m = re.search(r'name="uuid"\s+value="([^"]+)"', text)
            params = {"id": file_id, "export": "download"}
            if confirm_m:
                params["confirm"] = confirm_m.group(1)
            else:
                params["confirm"] = "t"
            if uuid_m:
                params["uuid"] = uuid_m.group(1)
            with session.get(
                "https://drive.usercontent.google.com/download",
                params=params,
                headers=HEADERS,
                stream=True,
                timeout=120,
            ) as r2:
                r2.raise_for_status()
                if "text/html" in r2.headers.get("Content-Type", "").lower():
                    raise RuntimeError(f"Received HTML instead of JSON for {dest.name} ({file_id})")
                _stream_to_file(r2, dest)
        else:
            _stream_to_file(r, dest)


def _stream_to_file(resp: requests.Response, dest: Path) -> None:
    tmp = dest.with_suffix(".part")
    total = 0
    with open(tmp, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 256):
            if chunk:
                f.write(chunk)
                total += len(chunk)
    tmp.replace(dest)
    print(f"Saved {dest.name}: {total / (1024 * 1024):.2f} MB")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    print(f"Discovering files in folder {FOLDER_ID}...")
    files = discover_files(session)
    print(f"Discovered {len(files)} file(s): {files}")
    if not files:
        print("ERROR: No JSON files discovered. Trying embedded view...", file=sys.stderr)
        # Fallback embeddedfolderview
        r = session.get(
            f"https://drive.google.com/embeddedfolderview?id={FOLDER_ID}#list",
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        for fid, fname in re.findall(
            r'id="entry-([a-zA-Z0-9_-]{20,50})".*?flip-entry-title">([^<]+\.json)<',
            r.text,
            flags=re.S,
        ):
            files.append((fname.strip(), fid.strip()))
        print(f"Embedded view discovered {len(files)} file(s): {files}")

    if not files:
        return 1

    for fname, fid in files:
        dest = OUT_DIR / fname
        if dest.exists() and dest.stat().st_size > 100_000:
            print(f"Skipping existing {fname} ({dest.stat().st_size / (1024*1024):.2f} MB)")
            continue
        print(f"Downloading {fname} ({fid})...")
        download_file(session, fid, dest)

    print("All files ready in:", OUT_DIR)
    for p in sorted(OUT_DIR.glob("*.json")):
        with open(p, "rb") as f:
            head = f.read(120)
        print(f" - {p.name}: {p.stat().st_size / (1024*1024):.2f} MB | head={head!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
