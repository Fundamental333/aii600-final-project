"""Rebuild the EEG features from the public BrainVision data (OpenNeuro ds007176)."""

import argparse
import configparser
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from scipy import signal

INVENTORY = "https://api.github.com/repos/OpenNeuroDatasets/ds007176/git/trees/5578877aa48b7094df79e11d6058c5b0c072d149?recursive=1"
BASE = "https://s3.amazonaws.com/openneuro.org/ds007176"
CHANNELS = ["O1", "OZ", "O2"]


def fetch(url, bounds=None, pinned=None):
    request_url = url
    if pinned is not None:
        request_url += (
            ("&" if "?" in url else "?")
            + "versionId="
            + quote(pinned["version_id"], safe="")
        )
    headers = {"User-Agent": "AII600 EEG Drift Monitor"}
    if bounds:
        headers["Range"] = f"bytes={bounds[0]}-{bounds[1]}"
    for attempt in range(4):
        try:
            with urlopen(Request(request_url, headers=headers), timeout=120) as r:
                content_range = r.headers.get("Content-Range")
                if bounds and (
                    r.status != 206
                    or not (content_range or "").startswith(
                        f"bytes {bounds[0]}-{bounds[1]}/"
                    )
                ):
                    raise ValueError(f"Wrong byte range from {url}: {content_range}")
                data = r.read()
                if bounds and len(data) != bounds[1] - bounds[0] + 1:
                    raise ValueError("Incomplete data")
                digest = hashlib.sha256(data).hexdigest()
                if pinned is not None and digest != pinned["sha256"]:
                    raise ValueError(f"Source checksum changed for {url}")
                return data, dict(
                    url=url,
                    sha256=digest,
                    bytes=len(data),
                    content_range=content_range,
                    version_id=r.headers.get("x-amz-version-id"),
                )
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def encode_segment(samples, fs, names, scales):
    """Apply the pilot's artifact and spectral rules within each independent 2-s epoch."""
    selected = [names.index(c) for c in CHANNELS]
    eeg = [i for i, c in enumerate(names) if "EO" not in c]
    stride = int(2 * fs)
    sos = signal.butter(4, [1, 40], btype="bandpass", fs=fs, output="sos")
    rows = []
    for offset in range(0, len(samples), stride):
        epoch = samples[offset : offset + stride].astype(float) * scales
        reref = epoch[:, selected] - epoch[:, eeg].mean(axis=1)[:, None]
        accepted = (
            np.isfinite(reref).all()
            and np.max(np.ptp(reref, axis=0)) <= 200
            and np.min(np.std(reref, axis=0)) >= 0.5
        )
        alpha = np.nan
        if accepted:
            cleaned = signal.sosfiltfilt(sos, reref, axis=0)
            freq, psd = signal.welch(cleaned, fs=fs, nperseg=stride, axis=0)
            band = (freq >= 4) & (freq <= 30)
            total = np.trapezoid(psd[band], freq[band], axis=0)
            band = (freq >= 8) & (freq <= 13)
            if np.all(total > 0):
                alpha = np.mean(
                    100 * np.trapezoid(psd[band], freq[band], axis=0) / total
                )
            accepted = np.isfinite(alpha)
        rows.append(
            dict(
                epoch_start_seconds=offset / fs,
                alpha_percent=alpha,
                accepted=bool(accepted),
            )
        )
    return rows


def process(case, cache, pins):
    subject, visits = case
    old, new = visits[-2:]
    destination = cache / subject
    saved = destination / "final_case.json"
    if saved.exists():
        result = json.loads(saved.read_text())
        if pins:
            for row in result["manifest"]:
                if row["sha256"] != pins[row["url"]]["sha256"]:
                    raise ValueError(
                        f"Source provenance differs in {saved}. Use an empty cache directory."
                    )
        return result
    destination.mkdir(exist_ok=True, parents=True)
    records, history, manifest, example = [], [], [], []
    for session in visits:
        segments = (
            [("probe", 10), ("check", 80)]
            if session == new
            else [("baseline" if session == old else "history", 10)]
        )
        stem = f"{subject}_{session}_task-CE_eeg"
        parent = f"{BASE}/{subject}/{session}/eeg"
        header_url = f"{parent}/{stem}.vhdr"
        header, meta = fetch(header_url, pinned=pins[header_url] if pins else None)
        meta.update(subject=subject, session=session, segment="header")
        manifest.append(meta)
        txt = header.decode("utf-8-sig")
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read_string(txt[txt.index("[Common Infos]") :])
        info = cfg["Common Infos"]
        if (
            info["DataOrientation"] != "MULTIPLEXED"
            or cfg["Binary Infos"]["BinaryFormat"] != "IEEE_FLOAT_32"
        ):
            raise ValueError("Unsupported binary arrangement")
        fs = 1e6 / float(info["SamplingInterval"])
        n = int(info["NumberOfChannels"])
        names, scales = [], []
        for i in range(n):
            name, _, scale, unit, *_ = cfg["Channel Infos"][f"Ch{i + 1}"].split(",")
            names.append(name.upper())
            scales.append(
                float(scale)
                * {"uV": 1, "mV": 1000, "V": 1e6}[
                    unit.strip().replace("µ", "u").replace("μ", "u")
                ]
            )
        for label, start in segments:
            first, end = int(start * fs) * n * 4, int((start + 60) * fs) * n * 4
            # Distinguish overlapping ranges even on HTTP proxies that cache by URL.
            url = f"{parent}/{info['DataFile']}?x-window={start}-{start + 60}"
            data, meta = fetch(url, (first, end - 1), pins[url] if pins else None)
            meta.update(
                subject=subject,
                session=session,
                segment=label,
                start_seconds=start,
                duration_seconds=60,
                sample_rate_hz=fs,
                channels=n,
            )
            manifest.append(meta)
            samples = np.frombuffer(data, dtype="<f4").reshape(-1, n)
            if subject == "sub-G2001" and session == visits[0]:
                oz = names.index("OZ")
                example = [
                    dict(
                        subject=subject,
                        session=session,
                        time_seconds=start + i / fs,
                        oz_uv=float(x) * scales[oz],
                    )
                    for i, x in enumerate(samples[: int(2 * fs), oz])
                ]
            for row in encode_segment(samples, fs, names, np.array(scales)):
                if session != new:
                    history.append(dict(subject=subject, session=session, **row))
                if label != "history":
                    records.append(
                        dict(
                            subject=subject,
                            baseline_session=old,
                            later_session=new,
                            segment=label,
                            **row,
                        )
                    )
    result = dict(records=records, history=history, manifest=manifest, example=example)
    tmp = saved.with_suffix(".tmp")
    tmp.write_text(json.dumps(result))
    tmp.replace(saved)
    print("Processed", subject, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data"))
    parser.add_argument("--cache", type=Path, default=Path(".feature_cache"))
    parser.add_argument(
        "--tree", type=Path, help="Optional local copy of the pinned Git tree"
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Released source_manifest.json to pin S3 versions and verify SHA-256.",
    )
    args = parser.parse_args()
    pins = (
        {r["url"]: r for r in json.loads(args.manifest.read_text())["source_files"]}
        if args.manifest
        else {}
    )
    inv = json.loads(args.tree.read_bytes() if args.tree else fetch(INVENTORY)[0])
    if inv["sha"] != "5578877aa48b7094df79e11d6058c5b0c072d149" or inv.get("truncated"):
        raise ValueError("Unexpected source inventory")
    visits = {}
    for entry in inv["tree"]:
        m = re.fullmatch(
            r"(sub-[^/]+)/(ses-V\d+)/eeg/[^/]+_task-CE_eeg.vhdr", entry["path"]
        )
        if m:
            visits.setdefault(m[1], []).append(m[2])
    cases = [
        (s, sorted(v, key=lambda a: int(a[5:])))
        for s, v in sorted(visits.items())
        if len(v) >= 2
    ]
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        results = list(
            executor.map(lambda case: process(case, args.cache, pins), cases)
        )
    args.out.mkdir(parents=True, exist_ok=True)
    for field, file in [
        ("records", "epochs.csv"),
        ("history", "history.csv"),
        ("example", "raw_example.csv"),
    ]:
        pd.DataFrame([row for case in results for row in case[field]]).to_csv(
            args.out / file, index=False
        )
    manifest = dict(
        dataset="ds007176",
        doi="10.18112/openneuro.ds007176.v1.0.2",
        license="CC0",
        inventory=INVENTORY,
        all_eyes_closed_visits=visits,
        source_files=[r for case in results for r in case["manifest"]],
    )
    (args.out / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
