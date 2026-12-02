# Decisions

This file is the history of the project. Append an entry when a choice changes the work: the quantity, the data, the split, the model, the loss, or the action. Leave old entries in place. A later entry can reverse an earlier one. If a result depends on a random draw, record the seed under Why. The split entry records the cutoff date, or the seed and the fraction. The pull request that merges the code names this entry.

## 2026-10-30: Choose the EEG Drift Monitor project

- Decision. Build an EEG Drift Monitor that estimates changes in relative alpha power between recording visits and recommends keeping the baseline, replacing it, or collecting more EEG.

- Why. This connects probability, Bayesian estimation, uncertainty, and decision costs to a practical task. OpenNeuro ds007176 provides repeated recordings. A two-person development pilot successfully processed real EEG, but also showed that a short probe can give a misleading estimate. These participants will be excluded from final testing. The planned random seed for participant splitting and resampling is 600; exact split details will be recorded when implemented.

- Alternative. Building a complete EEG authentication system was set aside because enrollment, impostor testing, and security evaluation would substantially expand the project. Authentication remains a possible future application.

- Revisit. Revise the model, probe duration, or update rule if testing on new participants shows unreliable estimates, inaccurate uncertainty intervals, or no benefit over simpler rules. The initial drift threshold and penalty values are assumptions to test.

- AI assistance. ChatGPT helped in polishing the text and proposal for Github.

## 2026-12-01 — Choose one chronological final return per participant

- Decision. Compare the last eyes-closed visit with the immediately preceding reference. Use older visits only for history. Use the first three nonoverlapping 20-second probe blocks starting at second 10 and a separate minute starting at second 80 as the outcome.
- Why. These windows allow a decision at 20, 40 or 60 seconds while keeping future samples out of the inputs. One final return per person gives each held-out person equal weight.
- Alternative. Treating all 2-second epochs or all visit pairs as independent test cases would inflate the effective sample size. Using only the first two visits would discard useful prior history.
- Revisit. With more repeated visits and reliable dates, evaluate how time between visits changes prediction error. Two distinct windows in one session still share recording conditions.
- AI assistance. ChatGPT (Codex) inspected source files, wrote and ran the two-person pilot described in October, and implemented and verified the full EEG extraction.

## 2026-12-01 — Split by person before fitting

- Decision. Sort eligible IDs, remove both development pilots (sub-G2001 and sub-G2003), permute using NumPy seed 600, then take floor(60% of 37) for training, floor(15% of 37) for validation, and the remaining 10 for testing. The realized counts are 22/5/10. All visits from a person belong to that person's set. Pre-return measurements for a test person are permitted inputs at prediction time.
- Why. Seeing another visit from the same person during population fitting would weaken the claim about an unseen person. The two pilot cases already influenced the design.
- Alternative. A random epoch or visit split could put measurements from the same recording session on both sides.
- Revisit. An independent site with a larger cohort would support a stronger transport test. The exact memberships appear in the executed notebook.
- AI assistance. ChatGPT (Codex) implemented the subject grouping, split and checks.

## 2026-12-01 — Use a hierarchical Gaussian prior and a duration-dependent likelihood

- Decision. Estimate a population mean shift, between-person variance and within-person variance from training shifts. Combine each individual's previous shifts with that population prior, then update with their current probe. Calibrate the probe error scale on validation participants by predictive negative log likelihood. Assign both shared session noise and block-specific noise to the probe so that a longer recording can remain imperfect.
- Why. The instructor requested a personal prior and a probe likelihood that tightens as recording time increases. The fitted between-person variance reached zero. The data support complete pooling for the mean shift in this fit; the individual's stored reference still sets the origin for the predicted change.
- Alternative. A probe-only rule ignores historical population variability. A fixed nonzero personal effect would force evidence of persistent individual drift. Retain probe-only estimates as comparators.
- Revisit. Check the model against more independent visits per person, participant-level residual patterns and alternate likelihoods with heavier tails.
- AI assistance. ChatGPT (Codex) implemented the fitting, calibration, simulation and diagnostic plots.

## 2026-12-01 — Price recording and freeze the sequential decision rule

- Decision. Charge 1 point for replacement, 5 for keeping a reference when the absolute change exceeds 5 percentage points, and 0.05 per 20-second block. Before 60 seconds, compare the expected costs of keeping, replacing and buying the next block. Learn continuation costs by simulation under the fitted model and backward induction, seed 600. Apply the frozen policy to new participants.
- Why. A missed large shift is assumed five times as costly as a replacement. Even a cheap extra block must improve the expected decision enough to pay for itself. With only the two terminal actions, replace if the posterior chance of a large shift exceeds 1/5.
- Alternative. Always buying a full minute would incur time cost even when the action is settled. The immediate blanket policies require zero probe time.
- Revisit. The prices and the five-point drift tolerance are engineering assumptions. Elicit operator costs and repeat the analysis if these assumptions change.
- AI assistance. ChatGPT (Codex) implemented and tested the policies and cost sensitivity.

## 2026-12-01 — Recommend immediate replacement under the stated costs

- Decision. Prefer immediate replacement over purchasing a Bayesian probe in this study setting. All ten held-out Bayesian decisions replaced after 20 seconds. This cost 1.05 points per visit, versus 1.00 for always replacing and 3.00 for always keeping.
- Why. The Bayesian probe cost 0.05 and changed no action. Six of ten checking segments showed a large shift. Always replacing would spend four unnecessary replacement points across ten visits. Free perfect information could avoid those four points, or 0.40 per visit.
- Alternative. The 40-second probe-only comparator scored 0.90. It warrants an independent follow-up. Choosing it as a winner after viewing these outcomes would make its observed advantage an optimistic basis for deployment.
- Revisit. Collect more participants and test the 40-second rule prospectively, estimate real costs, and test whether protective actions actually improve the operational outcome. Authentication would need its own labeled experiment.
- AI assistance. ChatGPT (Codex) ran the held-out comparison, checked the arithmetic, and drafted the recommendation and presentation.

## 2026-12-02 — Show prediction accuracy alongside decision cost

- Decision. Add a held-out prediction-interval chart and a chart that separates recording, replacement and missed-change costs. Each uses the same ten people.
- Why. At 20 seconds the Bayesian prediction reduced mean absolute error from 14.07 to 10.27 percentage points compared with assuming no change. Its terminal action matched immediate replacement on all ten returns, adding 0.05 penalty points per visit.
- Alternative. A single mean-error number hides the large miss and the cost of recording.
- Revisit. Repeat these charts on an independent cohort and with operator-estimated costs.
- AI assistance. ChatGPT (Codex) produced the figures and checked them against the executed notebook.

## 2026-12-02 — Explain the recommendation with a real return visit

- Decision. Follow participant G2008 from a 20-second sample to the model’s prediction, its replacement recommendation, and the measured change in a separate minute. Use the same five slides in the browser and PowerPoint.
- Why. The probe suggested a 48.5-percentage-point drop. The model predicted a 21.2-point drop, and the separate minute showed a 52.9-point drop. Comparing the three values explains both the correct action and the size of the model’s error.
- Alternative. A hypothetical percentage change would illustrate the arithmetic but give the audience no way to check the prediction.
- Revisit. With another cohort or different decision costs, recompute the held-out scores and revisit the recommendation.
