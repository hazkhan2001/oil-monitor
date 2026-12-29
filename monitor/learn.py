"""
learn.py: a small ship-or-noise model trained on hand labels.

Every run adds a few candidate targets, with a picture of each, to the Labels
tab. Type "ship" or "noise" in the label column. Once there are enough, a
logistic regression is refitted daily and scored on rows it did not train on.
It runs in the shadows: it reports beside the fixed threshold and changes no
count until someone decides it is better.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import config

FEATURES = ["contrast_db", "peak_db", "n_pixels", "length_m"]
MIN_LABELS = 50
MIN_PER_CLASS = 10
PER_SCENE = 3              # candidates sampled from each scene
MAX_UNLABELLED = 300       # stop sampling until some are labelled
CHIP_URL = "https://github.com/hazkhan2001/oil-monitor/blob/main/state/chips/"


def sample(cands: pd.DataFrame, seed: str) -> pd.DataFrame:
    """A few candidates, half of them near the threshold where labels teach most."""
    if len(cands) <= PER_SCENE:
        return cands
    near = (cands["contrast_db"] - config.MIN_CONTRAST_DB).abs().sort_values().index[:PER_SCENE - 1]
    rest = cands.drop(near).sample(1, random_state=sum(map(ord, seed)))
    return pd.concat([cands.loc[near], rest])


def labelled(tab: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    if tab.empty or "label" not in tab:
        return np.empty((0, len(FEATURES))), np.empty(0)
    label = tab["label"].astype(str).str.strip().str.lower()
    keep = label.isin(["ship", "noise"])
    x = tab.loc[keep, FEATURES].apply(pd.to_numeric, errors="coerce")
    ok = x.notna().all(axis=1)
    return x[ok].to_numpy(float), (label[keep][ok] == "ship").to_numpy(float)


def fit(x: np.ndarray, y: np.ndarray, steps: int = 3000, rate: float = 0.1, l2: float = 0.01):
    mean, std = x.mean(0), x.std(0) + 1e-9
    a = np.c_[np.ones(len(x)), (x - mean) / std]
    w = np.zeros(a.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-a @ w))
        w -= rate * (a.T @ (p - y) / len(y) + l2 * np.r_[0, w[1:]])
    return mean, std, w


def predict(model, x: np.ndarray) -> np.ndarray:
    mean, std, w = model
    return 1 / (1 + np.exp(-np.c_[np.ones(len(x)), (x - mean) / std] @ w))


def train(tab: pd.DataFrame):
    """(model or None, one-line report). Accuracy is 5-fold: scored on unseen rows."""
    x, y = labelled(tab)
    ships, noise = int(y.sum()), int(len(y) - y.sum())
    if len(y) < MIN_LABELS or min(ships, noise) < MIN_PER_CLASS:
        return None, f"{ships} ship and {noise} noise labels; need {MIN_LABELS} with {MIN_PER_CLASS} of each"
    folds = np.random.default_rng(0).permutation(len(y)) % 5
    hits = sum(int(((predict(fit(x[folds != k], y[folds != k]), x[folds == k]) > 0.5) == y[folds == k]).sum())
               for k in range(5))
    threshold = float(((x[:, 0] >= config.MIN_CONTRAST_DB) == y).mean())
    return fit(x, y), (f"{len(y)} labels: model {hits / len(y):.0%} on unseen rows, "
                       f"fixed threshold {threshold:.0%}")
