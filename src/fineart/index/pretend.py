"""A pretend art market, where we know the true answer.

With real sales, nobody can check an index: the true market level is never published. So we
invent a market, choose its true index ourselves, and see whether the method finds it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# A boom, a crash and a recovery, on the log scale. 0.1 is roughly 10%.
TRUTH = pd.Series(
    [0.0, 0.10, 0.25, 0.45, 0.60, 0.05, 0.15, 0.30, 0.40, 0.50], index=range(2000, 2010)
)


def pretend_sales(seed: int, truth: pd.Series = TRUTH, artists: int = 150, per_year: int = 400):
    """Invent sales whose market follows `truth`.

    The catch is the one we found in the real data: when the market is down, the expensive
    artists stay at home, so the typical price falls further than the market did.
    """
    rng = np.random.default_rng(seed)
    talent = rng.normal(10.5, 1.2, artists)  # each artist's own price level, in logs
    drift = np.log(1.3) / 2  # how strongly expensive artists follow the mood
    frames = []
    for year, market in truth.items():
        mood = (market - truth.mean()) / truth.std()
        weight = np.exp(drift * mood * (talent - talent.mean()))
        artist = rng.choice(artists, per_year, p=weight / weight.sum())
        size = np.exp(rng.normal(9, 1, per_year))
        # Better-known artists are more likely to be sold at the big house.
        big_house = rng.random(per_year) < 1 / (1 + np.exp(-(talent[artist] - 10.5)))
        material = rng.integers(1, 4, per_year)
        log_price = (
            market
            + talent[artist]
            + 0.5 * (np.log(size) - 9)
            + 0.4 * big_house
            - 0.2 * (material == 3)
            + rng.normal(0, 0.8, per_year)  # everything we can't see: quality, luck, mood
        )
        frames.append(
            pd.DataFrame(
                {
                    "year": year,
                    "artist": artist,
                    "size": size,
                    "material": material,
                    "house": np.where(big_house, "big", "small"),
                    "log_price": log_price,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)
