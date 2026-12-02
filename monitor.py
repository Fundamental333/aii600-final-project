"""Choose the next recording action from historical EEG references and a current probe."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from drift_model import calibrate, make_split, recommend, summarize_visits


def percentages(values):
    arr = np.asarray(values, dtype=float)
    if not np.isfinite(arr).all() or (arr < 0).any() or (arr > 100).any():
        raise ValueError("Every relative alpha power must be a finite percentage between 0 and 100.")
    return arr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", required=True, type=float, nargs="+",
                        help="Quality-accepted prior visit percentages, oldest to newest. Last is the stored reference.")
    parser.add_argument("--probe-blocks", required=True, type=float, nargs="+",
                        help="One mean percentage per new 20-second block, in time order (one to three).")
    args = parser.parse_args()
    try:
        references = percentages(args.references)
        probe = percentages(args.probe_blocks)
        if not 1 <= len(probe) <= 3:
            raise ValueError("Use one, two or three consecutive 20-second blocks.")
    except ValueError as exc:
        parser.error(str(exc))

    folder = Path(__file__).resolve().parent / "data"
    hashes = {name: digest for digest, name in
              (line.split() for line in (folder / "SHA256SUMS").read_text().splitlines() if line.strip())}
    for name in ("epochs.csv", "history.csv"):
        path = folder / name
        if not path.is_file():
            parser.exit(1, f"Missing {name}. Download the release files as described in data/README.md.\n")
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[name]:
            parser.exit(1, f"Checksum mismatch for {name}. Restore it from the data release.\n")
    cohort = summarize_visits(pd.read_csv(folder / "epochs.csv"), pd.read_csv(folder / "history.csv"))
    training, validation, _ = make_split(cohort)
    model, _ = calibrate(cohort.loc[training], cohort.loc[validation])
    decision = recommend(model, np.diff(references), probe - references[-1])
    mean, sd = decision["mu"], decision["sd"]
    actions = {"record": "Record another 20 seconds", "replace": "Replace the reference", "keep": "Keep the reference"}
    print(f"Model recommendation: {actions[decision['action']]}")
    print(f"Estimated shift: {mean:+.2f} percentage points (95% predictive interval {mean-1.96*sd:+.2f} to {mean+1.96*sd:+.2f}).")
    print(f"Chance the shift exceeds 5 points in either direction: {decision['risk']:.1%}.")
    print("Expected cost from this point (penalty points):")
    for action, loss in decision["expected_costs"].items():
        print(f"  {actions[action]}: {loss:.3f}")


if __name__ == "__main__":
    main()
