# EEG recordings and derived measurements

Henao Isaza and colleagues collected repeated resting-state EEG recordings of healthy adults. The analysis uses the eyes-closed task (CE) from OpenNeuro ds007176 version 1.0.2. The dataset README describes 43 adults over about two years and a mean interval of 7.2 months. The frozen file inventory contains 45 participant IDs with a CE header and 39 with two or more CE visits. These counts describe different sources. Individual return intervals were unavailable to this analysis. The dataset description designates the files CC0 and permits redistribution. [Dataset](https://doi.org/10.18112/openneuro.ds007176.v1.0.2) · [Study](https://doi.org/10.1016/j.bspc.2026.109484) · [Dataset description](https://s3.amazonaws.com/openneuro.org/ds007176/dataset_description.json)

## Observation and timing

Each of the 39 eligible participants contributes one final-return case. The reference is the immediately preceding visit. Earlier visits supply that participant's history. The raw files use a 1,000 Hz sampling rate. At each previous visit we extract seconds 10–70. At the final visit the probe covers seconds 10–70, accumulated in 20-second steps. A separate 60-second measurement covers seconds 80–140. The ten-second gap keeps samples distinct. The two pilot participants (sub-G2001 and sub-G2003) are identified in the analysis so they can be kept out of the independent test.

Across the 39 people, 2 had one earlier visit, 8 had two and 29 had three. The source excerpts cover 144 visits. Of 1,170 epochs in each final-case segment, 1,158 reference, 1,154 probe and 1,164 checking epochs passed signal quality checks. History contains 3,150 epochs across 105 earlier visits, of which 3,115 passed.

Each row in the epoch tables represents two consecutive seconds. Timestamps in those tables start at zero for each window. We scale BrainVision values to microvolts, subtract the mean of the scalp channels at each time point and use O1, Oz and O2. We reject an epoch if the rereferenced signal is nonfinite, any of the three channels exceeds 200 µV peak-to-peak, or any has a standard deviation below 0.5 µV. Remaining epochs are filtered independently at 1–40 Hz. For each channel we estimate a power spectrum using a two-second Welch window, divide integrated 8–13 Hz power by integrated 4–30 Hz power and multiply by 100. The epoch measurement averages the three percentages. A nonpositive denominator invalidates the epoch. The separate check contains biological variation and measurement noise. It approximates how the final visit differs from the stored reference.

## Release files

| File | Content |
|---|---|
| `epochs.csv` | One row per final-case reference, probe or checking epoch. The accepted flag records basic quality checks and rejected epochs have missing alpha values. |
| `history.csv` | Epochs from every earlier visit, including the immediately preceding reference. The reference rows are also in epochs.csv. |
| `raw_example.csv` | Original unfiltered Oz voltage for seconds 10–12 of sub-G2001 V0, with elapsed recording time and native reference. This pilot trace illustrates the signal. |
| `source_manifest.json` | Pinned inventory plus the source paths, object versions, byte ranges and SHA-256 hashes of all headers and signal excerpts used. |

Download the four analysis files from the release tagged `data` into the project’s `data/` directory. From the repository root:

```bash
gh release download data --repo Fundamental333/aii600-final-project --dir data
```

To reproduce the four files from the original public EEG, install the project requirements, then run:

```bash
python build_features.py --out data --cache .feature_cache
```

For an exact historical source rebuild, first download the released manifest, then run:

```bash
python build_features.py --out rebuilt_data --cache .feature_cache_pinned --manifest data/source_manifest.json
```

This second command requests each archived S3 object version and validates its downloaded bytes. Both builds download several gigabytes of public EEG excerpts. The usual notebook run only needs the small release files.

To publish the four files to the fork, the owner runs:

```bash
gh release create data data/epochs.csv data/history.csv data/raw_example.csv data/source_manifest.json --repo Fundamental333/aii600-final-project --title "EEG Drift Monitor analysis data" --notes "CC0 derivatives of OpenNeuro ds007176 v1.0.2. Source and checksums in data/README.md."
```

## SHA-256

```text
54f6a83e7c757c39060148003e9036ffae1ee4e562e8c9802c68ec4a9f3d1ab4  epochs.csv
cfe209aec9a0de7c185db92afd1bc9cfa180c98428930081fa52df3be64b5ba5  history.csv
bfdddc8ee42fd95c39e36a8da0b4494f71c3734a754feb39ae8f31dc0689cc46  raw_example.csv
c3612fcff971f73fd6c499cdb582297c3fe0515b1bd33b776e7e348255c2b9d8  source_manifest.json
```
