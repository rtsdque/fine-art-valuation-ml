"""The market index, tested on pretend markets where the true answer is known."""

import duckdb
import numpy as np
import pandas as pd
import pytest

from fineart.index.like_for_like import EVERYTHING, like_for_like, load_sales
from fineart.index.pretend import TRUTH, pretend_sales


def crash(index):
    """The fall from the 2004 peak to 2005, on the log scale. The truth is -0.55."""
    return index.log_level[2005] - index.log_level[2004]


def test_it_finds_the_true_index_when_the_mix_of_paintings_changes():
    index = like_for_like(pretend_sales(seed=1))
    assert np.abs(index.log_level - TRUTH).max() < 0.15


def test_the_typical_price_exaggerates_the_crash_and_the_index_does_not():
    runs = [pretend_sales(seed) for seed in range(10)]
    typical = np.mean([crash(like_for_like(sales, same=())) for sales in runs])
    index = np.mean([crash(like_for_like(sales)) for sales in runs])
    assert typical < -0.80
    assert index == pytest.approx(-0.55, abs=0.05)


def test_the_margins_are_honest():
    """A 95% margin should contain the truth about 95% of the time, not 60% and not always."""
    hits = []
    for seed in range(40):
        years = like_for_like(pretend_sales(seed)).years.drop(index=2000)
        true = 100 * np.exp(TRUTH.drop(index=2000))
        hits.append((years["low"] <= true) & (true <= years["high"]))
    assert 0.90 <= np.mean(hits) <= 0.99


def test_growth_per_year():
    index = like_for_like(pretend_sales(seed=2))
    guess, low, high = index.growth(2000, 2009)
    assert low < guess < high
    assert guess == pytest.approx(np.expm1(index.log_level[2009] / 9))
    assert low < np.expm1(0.50 / 9) < high


def test_the_shortcut_for_artists_matches_the_long_way():
    """Distances from the artist's average give the same index as one dummy per artist."""
    sales = pretend_sales(seed=3, artists=30, per_year=150)
    columns = [pd.get_dummies(sales["year"], dtype=float).drop(columns=2000)]
    columns += [pd.get_dummies(sales["artist"], prefix="a", dtype=float)]
    x = pd.concat(columns, axis=1).to_numpy()
    long_way, *_ = np.linalg.lstsq(x, sales["log_price"].to_numpy(), rcond=None)
    short = like_for_like(sales, same=("artist",)).log_level.drop(index=2000)
    np.testing.assert_allclose(short, long_way[:9], atol=1e-8)


def test_the_base_year_changes_the_level_and_not_the_growth():
    sales = pretend_sales(seed=4)
    a, b = like_for_like(sales, base=2000), like_for_like(sales, base=2005)
    assert a.years.loc[2000, "index"] == b.years.loc[2005, "index"] == 100
    np.testing.assert_allclose(a.growth(2002, 2008), b.growth(2002, 2008))


def test_loading_keeps_the_test_years_closed():
    con = duckdb.connect()
    con.execute("""
        CREATE TABLE model_a_fair_value AS
        SELECT 'e' || y AS event_id, y AS event_year, 1 AS artist_id, 4 AS medium_code,
               'Christie''s' AS house_group,
               CASE WHEN y = 1990 THEN NULL ELSE 100.0 END AS area_cm2,
               9.0 AS log_hammer, 'major' AS house_tier, 'day' AS sale_type,
               'recorded' AS hammer_method
        FROM range(1980, 2016) t(y)
    """)
    years = load_sales(con)["year"]
    assert (years.min(), years.max()) == (1985, 2013)
    assert 1990 not in set(years)  # no size recorded
    with pytest.raises(ValueError, match="test year"):
        load_sales(con, last=2014)
    assert "estimate" not in " ".join(EVERYTHING)
