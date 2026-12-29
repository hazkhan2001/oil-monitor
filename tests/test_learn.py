import numpy as np
import pandas as pd

from monitor import learn, scoreboard


def test_model_waits_for_labels_then_learns():
    rng = np.random.default_rng(0)
    ship = rng.random(80) < 0.5
    tab = pd.DataFrame({"contrast_db": np.where(ship, 19, 10) + rng.normal(0, 1, 80),
                        "peak_db": rng.normal(0, 1, 80), "n_pixels": rng.integers(2, 20, 80),
                        "length_m": rng.integers(20, 200, 80), "label": np.where(ship, "ship", "noise")}).astype(str)
    assert learn.train(tab.head(20))[0] is None
    model, note = learn.train(tab)
    assert model is not None and "80 labels" in note
    x, y = learn.labelled(tab)
    assert ((learn.predict(model, x) > 0.5) == y).mean() > 0.95


def test_scoreboard_compares_direction_week_on_week():
    sar = pd.DataFrame({"aoi": "bab", "scene_time": ["2026-12-09", "2026-12-16"],
                        "n_vessels": ["10", "4"], "detector": "2"})
    pw = pd.DataFrame({"portname": "Bab el-Mandeb Strait", "date": pd.date_range("2026-12-07", periods=14),
                       "n_total": [40] * 7 + [30] * 7})
    ref = pd.DataFrame({"week_of": ["2026-12-15"], "location": ["bab"], "direction": ["up"],
                        "source": ["note"], "note": [""]})
    last = scoreboard.build(sar, pw, ref).iloc[-1]
    assert (last.radar_dir, last.agrees_portwatch, last.agrees_outside) == ("down", "yes", "no")
