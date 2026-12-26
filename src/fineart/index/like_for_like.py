"""The like-for-like index: how prices moved, comparing paintings that are alike.

Each year sells different paintings, so the yearly average mixes two things: what happened
to prices, and what people chose to sell. A regression separates them. It explains each price by

    the artist + the size + the material + the house + THE YEAR

all at once, on a log scale, so every effect is a multiple ("Christie's: x1.4"). What it gives
to the year, after everything else has had its share, is the market. Economists call this a
hedonic index; house prices and computers are measured the same way.

The house's estimate is left out on purpose. The specialists already know where the market
is, so adjusting for their estimate would remove the very movement we want to measure.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm

FIRST_YEAR = 1985  # earlier years have too few sales
LAST_YEAR = 2013  # 2014 and 2015 are the test years: closed until the end of modelling
BASE_YEAR = 2000  # the index is 100 here; growth rates don't depend on this choice
SMALL_HOUSE = 100  # houses with fewer sales than this are treated as one group
EVERYTHING = ("artist", "size", "material", "house")
Z95 = 1.96


def load_sales(con, first: int = FIRST_YEAR, last: int = LAST_YEAR) -> pd.DataFrame:
    """Sold paintings with a size, one row each: hammer prices in 2025 dollars."""
    if last > LAST_YEAR:
        raise ValueError(f"{last} is a test year; the index stops at {LAST_YEAR}")
    return con.execute(
        """
        SELECT event_id, event_year AS year, artist_id AS artist, medium_code AS material,
               house_group AS house, area_cm2 AS size, log_hammer AS log_price,
               house_tier, sale_type, hammer_method
        FROM model_a_fair_value
        WHERE event_year BETWEEN ? AND ? AND area_cm2 > 0
        ORDER BY event_id
        """,
        [first, last],
    ).df()


@dataclass
class Index:
    """One index: a row per year, plus what the regression learned along the way."""

    years: pd.DataFrame  # index, low, high (95% margins against the base year), sales, artists
    effects: pd.Series  # the other effects, on the log scale
    log_level: pd.Series  # log of the index, 0 in the base year
    covariance: pd.DataFrame  # how uncertain those levels are, together

    def growth(self, start: int, end: int) -> tuple[float, float, float]:
        """Growth per year between two years: best guess, low and high (95%)."""
        change = self.log_level[end] - self.log_level[start]
        variance = (
            self.covariance.loc[end, end]
            + self.covariance.loc[start, start]
            - 2 * self.covariance.loc[start, end]
        )
        margin = Z95 * np.sqrt(variance)
        return tuple(float(np.expm1((change + m) / (end - start))) for m in (0, -margin, margin))


def like_for_like(sales: pd.DataFrame, same: tuple = EVERYTHING, base: int = BASE_YEAR) -> Index:
    """Build the index, holding the characteristics in `same` constant.

    With `same=()` nothing is held constant, and the result is just each year's typical price.

    For an index as someone would have known it in 2006, pass only the sales up to 2006.
    """
    years = pd.get_dummies(sales["year"], dtype=float).drop(columns=base)
    parts = [years]
    if "size" in same:
        log_size = np.log(sales["size"]) - np.log(sales["size"]).mean()
        # The square lets the price of extra size fade as canvases get very large.
        parts.append(pd.DataFrame({"size": log_size, "size_squared": log_size**2}))
    for column in ("material", "house", "sale_type"):
        if column in same:
            group = sales[column].astype(str)
            if column == "house":
                small = group.map(group.value_counts()) < SMALL_HOUSE
                group = group.mask(small, "smaller houses")
            # The most common group is the yardstick the others are measured against.
            dummies = pd.get_dummies(group, dtype=float).drop(columns=group.mode()[0])
            parts.append(dummies.add_prefix(f"{column}: "))

    x, y = pd.concat(parts, axis=1), sales["log_price"]
    x.columns = x.columns.astype(str)
    if "artist" in same:
        # Measure everything as a distance from the artist's own average. It gives the same
        # answer as a separate price level for each of 470 artists, much faster.
        x = x - x.groupby(sales["artist"]).transform("mean")
        y = y - y.groupby(sales["artist"]).transform("mean")
        # Something that never varies within an artist (a material only one of them uses) can't be
        # told apart from the artist, and has nothing to say about the year.
        x = x.loc[:, x.abs().max() > 1e-9]
    else:
        x = sm.add_constant(x)

    # One artist's sales rise and fall together, so 1,000 Richters are not 1,000 independent
    # facts. Clustering by artist widens the margins to allow for that.
    groups = pd.factorize(sales["artist"])[0]
    fit = sm.OLS(y, x).fit(cov_type="cluster", cov_kwds={"groups": groups})

    all_years = sorted(sales["year"].unique())
    names = years.columns.astype(str)
    level = pd.Series(fit.params[names].to_numpy(), index=years.columns)
    level = level.reindex(all_years, fill_value=0.0)
    covariance = fit.cov_params().loc[names, names]
    covariance = pd.DataFrame(covariance.to_numpy(), index=years.columns, columns=years.columns)
    covariance = covariance.reindex(index=all_years, columns=all_years, fill_value=0.0)
    margin = Z95 * np.sqrt(np.diag(covariance))

    by_year = sales.groupby("year")
    table = pd.DataFrame(
        {
            "index": 100 * np.exp(level),
            "low": 100 * np.exp(level - margin),
            "high": 100 * np.exp(level + margin),
            "margin": np.expm1(margin),
            "sales": by_year.size(),
            "artists": by_year["artist"].nunique(),
        }
    )
    return Index(table, fit.params.drop(names), level, covariance)
