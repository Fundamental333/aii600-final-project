"""Empirical-Bayes EEG drift monitoring in percentage points. CPU only."""
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr

PILOTS = {"sub-G2001", "sub-G2003"}
SEED = 600
DURATIONS = (20, 40, 60)
GRID = np.arange(-120, 120.001, .05)
HALF = 512


def summarize_visits(epochs, history):
    """One last return per person. At least half of each required window must pass QC."""
    people = []
    for subject, rows in epochs.groupby("subject", sort=True):
        baseline = rows[rows.segment == "baseline"].alpha_percent.dropna()
        check = rows[rows.segment == "check"].alpha_percent.dropna()
        probe = rows[rows.segment == "probe"]
        parts = [probe[(probe.epoch_start_seconds // 20) == j].alpha_percent.dropna() for j in range(3)]
        if len(baseline) < 15 or len(check) < 15 or any(len(part) < 5 for part in parts):
            continue
        past = history[history.subject == subject]
        agg = past.groupby("session").alpha_percent.agg(["mean", "count"])
        agg = agg.loc[sorted(agg.index, key=lambda name: int(name.split("V")[-1]))]
        valid_means = agg["mean"].where(agg["count"] >= 15)
        # A missing visit also invalidates both differences involving it.
        historical_shifts = valid_means.diff().dropna().to_numpy()
        blocks = np.array([p.mean() for p in parts]) - baseline.mean()
        people.append(dict(subject=subject, prior_session=rows.baseline_session.iloc[0],
                           return_session=rows.later_session.iloc[0], baseline=baseline.mean(),
                           check=check.mean(), delta=check.mean() - baseline.mean(),
                           h=historical_shifts, blocks=blocks, n_history=len(historical_shifts)))
    return pd.DataFrame(people).set_index("subject")


def make_split(cases):
    """Order subjects before seeded shuffling. Both pilot IDs excluded from all three splits."""
    ids = sorted(set(cases.index) - PILOTS)
    order = np.random.default_rng(SEED).permutation(ids)
    n_train, n_val = int(.60 * len(order)), int(.15 * len(order))
    if min(n_train, n_val, len(order) - n_train - n_val) < 2:
        raise ValueError("Too few quality-eligible non-pilot participants.")
    return [list(x) for x in np.split(order, [n_train, n_train+n_val])]


def fit_population(groups):
    """Gaussian marginal likelihood of repeated shifts with a person-specific random intercept."""
    def nll(params):
        mean, between, within = params
        total = 0.0
        for shifts in groups:
            n = len(shifts)
            # Covariance = within * I + between * 11'; parameters here are variances.
            level_variance = within + n * between
            total += ((n-1)*np.log(within) + np.log(level_variance)
                      + np.sum((shifts - shifts.mean())**2) / within
                      + n * (shifts.mean() - mean)**2 / level_variance)
        return total / 2

    all_shifts = np.concatenate(groups)
    variance = max(1.0, all_shifts.var())
    fit = minimize(nll, [all_shifts.mean(), variance*.2, variance*.8],
                   method="L-BFGS-B", bounds=[(None,None), (0, None), (.01, None)])
    if not fit.success:
        raise RuntimeError(f"Population fit failed: {fit.message}")
    return tuple(fit.x)


@dataclass(frozen=True)
class Monitor:
    mean: float
    between: float
    within: float
    bias: float
    floor: float
    block: float
    scale: float = 1.0

    def prior(self, history):
        h = np.array(history, dtype=float)
        n = len(h)
        denominator = self.within + n*self.between
        individual = (self.within*self.mean + self.between*h.sum()) / denominator
        return individual, self.within + self.between*self.within / denominator

    def posterior(self, history, blocks):
        m0, v0 = self.prior(history)
        x = np.asarray(blocks, dtype=float)
        if x.ndim != 1 or not 1 <= len(x) <= 3 or not np.isfinite(x).all():
            raise ValueError("Supply one to three quality-accepted 20-second block changes.")
        observation_var = self.scale**2 * (self.floor + self.block / len(x))
        weight = v0 / (v0 + observation_var)
        return m0 + weight * (x.mean() - self.bias - m0), (1 - weight) * v0


def fit_monitor(cases):
    groups = [np.append(row.h, row.delta) for row in cases.itertuples()]
    mean, between, within = fit_population(groups)
    # Balanced three-block Gaussian error model, compound-symmetric covariance.
    errors = np.stack([r.blocks-r.delta for r in cases.itertuples()])
    bias = errors.mean()
    block = ((errors-errors.mean(axis=1,keepdims=True))**2).sum() / (2*len(errors))
    floor = errors.mean(axis=1).var() - block/3
    if floor < 0:
        floor, block = 0., errors.var()
    return Monitor(mean, between, within, bias, max(0., floor), max(.01, block))


def calibration_loss(model, cases):
    scores = []
    for r in cases.itertuples():
        for k in range(1,4):
            mu, var = model.posterior(r.h,r.blocks[:k])
            scores.append(.5*(np.log(2*np.pi*var)+(r.delta-mu)**2/var))
    return np.mean(scores)


def risk(mu, var, threshold=5):
    sd = np.sqrt(var)
    return ndtr((-threshold-mu)/sd) + ndtr((mu-threshold)/sd)


@dataclass(frozen=True)
class Costs:
    refresh: float = 1.0
    miss: float = 5.0
    sample: float = .05
    threshold: float = 5.0


@lru_cache(maxsize=200)
def future_loss_tables(model, n_history, costs):
    """Conditional simulation / backward induction. State is posterior mean and duration."""
    dummy_history = np.zeros(n_history)
    var = [model.posterior(dummy_history, np.zeros(k))[1] for k in range(1,4)]
    stops = [np.minimum(costs.refresh, costs.miss*risk(GRID,v,costs.threshold)) for v in var]
    next_value = stops[2]
    rng = np.random.default_rng(SEED)
    # Antithetic posterior draws: one true check-segment shift and one future noise draw per path.
    z_true, z_read = rng.standard_normal((2, HALF))
    z_true, z_read = np.r_[z_true, -z_true], np.r_[z_read, -z_read]
    buy = {}
    for phase in (1,0):
        old_var, new_var = var[phase], var[phase+1]
        d = max(old_var-new_var,0)
        # Given a sampled true shift, the next posterior mean moves toward it with gain d/old_var.
        # This is the Gaussian conditional distribution implied by the joint block-error model.
        true_offset = np.sqrt(old_var)*z_true
        next_offset = (d/old_var)*true_offset + np.sqrt(d*(1-d/old_var))*z_read
        expected = np.empty(len(GRID))
        for start in range(0,len(GRID),128):
            means = GRID[start:start+128, None] + next_offset
            expected[start:start+128] = np.interp(means,GRID,next_value).mean(axis=1)
        buy[phase+1] = costs.sample + expected
        next_value = np.minimum(stops[phase],buy[phase+1])
    return buy


def recommend(model, history, blocks, costs=Costs()):
    mu, var = model.posterior(history, blocks)
    k = len(blocks)
    p = float(risk(mu,var,costs.threshold))
    options = {"keep":costs.miss*p, "replace":costs.refresh}
    if k < 3:
        options["record"] = float(np.interp(mu,GRID,future_loss_tables(model,len(history),costs)[k]))
    action = min(options,key=options.get)
    return dict(action=action,k=k,mu=mu,sd=np.sqrt(var),risk=p,expected_costs=options)


def evaluate_policies(model, cases, costs=Costs()):
    out = []
    for r in cases.itertuples():
        shifted = abs(r.delta) > costs.threshold
        def add(name, action, k, mu, risk_est=np.nan, sd=np.nan):
            loss = costs.sample*k + (costs.refresh if action == 'replace' else costs.miss*int(shifted))
            out.append(dict(subject=r.Index,method=name,action=action,seconds=20*k,predicted=mu,
                            target=r.delta,shifted=shifted,risk=risk_est,sd=sd,loss=loss))
        add("Never replace", "keep", 0, 0.)
        add("Always replace", "replace", 0, np.nan)
        chosen = None
        for k in range(1,4):
            probe = r.blocks[:k].mean()
            add(f"Probe {k*20}s", "replace" if abs(probe)>costs.threshold else "keep",k,probe)
            pred = recommend(model,r.h,r.blocks[:k],costs)
            fixed = "replace" if costs.refresh < costs.miss*pred["risk"] else "keep"
            add(f"Bayes {k*20}s",fixed,k,pred["mu"],pred["risk"],pred["sd"])
            if chosen is None and pred["action"] != "record":
                chosen = pred
        add("Bayes adaptive", chosen["action"],chosen["k"],chosen["mu"],chosen["risk"],chosen["sd"])
        # Perfect information reveals the reference shift for free, with identical action costs.
        oracle_action = "replace" if shifted and costs.refresh<costs.miss else "keep"
        add("Perfect information",oracle_action,0,r.delta)
    return pd.DataFrame(out)

def calibrate(train, validation):
    initial = fit_monitor(train)
    # Prefer the original scaling on exact ties. Test people play no part.
    scales = [1., .75, 1.5, 2.]
    losses = {s:calibration_loss(replace(initial,scale=s), validation) for s in scales}
    return replace(initial,scale=min(losses,key=losses.get)), losses
