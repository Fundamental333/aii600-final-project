# EEG Drift Monitor

Should an EEG operator buy 20 more seconds of recording before deciding whether to replace a person's stored reference? This project estimates the change in relative alpha power between two eyes-closed visits. A change from 40% to 50% alpha power is a rise of 10 percentage points. The model predicts what a separate minute at the return visit will show.

## Finding

**With the proposed costs, skip the Bayesian probe and replace the reference at return.** In ten previously unseen participants, the adaptive model replaced all ten references after its first 20 seconds. It made the same ten decisions as immediate replacement and added 0.05 penalty points per visit. The proposal's claim of beating both blanket policies was unsupported.

| Policy on the same ten people | Mean penalty points per visit | Average probe length |
|---|---:|---:|
| Always keep the old reference | 3.00 | 0 s |
| Immediately replace it | 1.00 | 0 s |
| Adaptive Bayesian monitor | 1.05 | 20 s |
| Use the 40-second probe alone | 0.90 | 40 s |
| Free, perfect knowledge of the later minute (theoretical bound) | 0.60 | 0 s |

Lower cost is better. Replacing costs 1 point, each 20 seconds costs 0.05, and keeping a reference when the absolute shift exceeds 5 percentage points costs 5. The 40-second comparison is worth testing on a new cohort. It cost 1.10 on validation. The probe-only duration with the best validation score was 60 seconds, which cost 1.35 on test. Choosing a duration from these ten outcomes and quoting the same score as a prospective advantage would overstate the evidence.

At the first 20-second decision, the model’s 95% prediction interval covered the separate checking minute in 9 of 10 cases. Its typical uncertainty was large relative to the five-point tolerance. Even after a full minute, a predicted shift of zero left about a 64% chance of exceeding the tolerance. The cost rule calls for replacement above 20%. That is why more recording could not change its decision at the stated costs.

The [individual predictions and uncertainty](fig/01_heldout_predictions.png) and the [cost breakdown by decision rule](fig/02_heldout_decision_cost.png) show the ten held-out returns. The final notebook section regenerates both figures.

## Who

**Siddharth Das Sarkar (SDS)** · GitHub **Fundamental333** · Sole project member and presenter, AII 600, George Mason University.

## Reproduce the analysis

Download and open [presentation.html](presentation.html) in a browser to play the five-slide course presentation offline. The [PowerPoint](SDS_EEG_Drift_Monitor.pptx) contains the same talk and presenter notes. The [illustrated walkthrough](fig/model-walkthrough.png) shows how the model turns a short EEG recording into a decision. Open `analysis.ipynb` to inspect the saved tables, plots and participant-level outcomes. The notebook fits the model on 22 people, chooses the uncertainty scaling on five others, then evaluates the frozen rule on ten. The original two pilot participants are excluded from all three sets.

1. Use the Python version in `.python-version` and install the analysis packages with `python -m pip install -r requirements.txt`. To run locally in a notebook interface, install JupyterLab and ipykernel in the same environment.
2. From a fresh GitHub clone, fetch the data with `gh release download data --repo Fundamental333/aii600-final-project --dir data`. For an extracted submission ZIP, copy the four files from `02-Data-release` into `data/` to rerun locally. The notebook verifies their hashes. The source and exact rebuild commands are in [the data notes](data/README.md).
3. From the repository root, run `python -m jupyterlab analysis.ipynb`. Select the Python environment above and restart the kernel and run all cells. To rebuild the slides after editing their source, run `quarto render presentation.qmd --to revealjs`.

### Google Colab

After publishing the fork and data release, open the notebook in Colab. In a setup cell before the analysis, clone the repository and set the working directory so Python can import the project module. The notebook downloads missing release files. Colab provides its own Python runtime. The pinned local environment is the exact reference run. [Open the published notebook in Colab](https://colab.research.google.com/github/Fundamental333/aii600-final-project/blob/main/analysis.ipynb)

```python
!git clone --depth 1 https://github.com/Fundamental333/aii600-final-project.git /content/eeg-drift
%cd /content/eeg-drift
```

## Try a new recording

`monitor.py` exposes the fitted three-action rule for a research demonstration. It refits on the designated training/validation participants and accepts prior visit percentages plus quality-checked current probe blocks. This illustrative command supplies prior visits of 58%, 62% and 60%, followed by a first 20-second block of 61%. The last prior visit is the reference.

```bash
python monitor.py --references 58 62 60 --probe-blocks 61
```

The output gives the predicted change, its 95% interval, the probability of exceeding 5 percentage points in either direction, and the expected cost of each available action. For 40 or 60 seconds, supply the mean of each successive 20-second block separately. Use the same processing and quality criteria as the notebook. A low-quality block needs a repeat recording.

## Scope and files

The target is a later minute of eyes-closed scalp EEG. Changes in arousal, electrodes or artifact can move the reading. The dataset contains no authentication attempts or clinical outcomes. A decision here concerns recording maintenance under stated penalty costs.

- `analysis.ipynb` and `drift_model.py` contain the evaluation, equations, simulation, uncertainty checks and decision rule.
- `build_features.py`, `data/README.md` and `data/SHA256SUMS` document the source and how to recreate the dataset.
- `PROPOSAL.md` records the original hypothesis. `decisions.md` traces the choices through the final action. `CHECKLIST.md` maps the work to the course requirements.
- `presentation.qmd` and `presentation.html` contain the five-slide talk; `fig/` contains figures from the notebook.

**AI assistance.** ChatGPT (Codex) helped plan the project, inspect the data, implement and run the pilot and final analysis, verify results, and draft the slides and documentation. GitHub Copilot helped with earlier commit descriptions.
