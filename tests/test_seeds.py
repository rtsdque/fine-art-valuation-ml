"""The reference mappings in src/fineart/db/seeds/ are data. These tests keep them consistent."""

import csv
import re
import unicodedata
from datetime import date
from pathlib import Path

import pytest

SEEDS = Path(__file__).resolve().parents[1] / "src" / "fineart" / "db" / "seeds"
OUTCOMES = {
    "sold", "bought_in", "unsold_in_stock", "returned", "exchanged",
    "cancelled", "given", "written_off", "lost",
}  # fmt: skip
CATEGORIES = {
    "painting", "work_on_paper", "drawing", "print", "photograph",
    "sculpture", "decorative_art", "other", "unknown",
}  # fmt: skip


def rows(name: str) -> list[dict[str, str]]:
    with open(SEEDS / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("object_category_map.csv", ("source_id", "raw_key")),
        ("outcome_map.csv", ("source_id", "raw_key")),
        ("currency_map.csv", ("raw_key",)),
        ("category_scope.csv", ("object_category",)),
        ("house_group_map.csv", ("house_name",)),
        ("house_tier.csv", ("house_group",)),
        ("premium_schedule.csv", ("house_group", "currency", "valid_from")),
        ("dimension_format.csv", ("source_id",)),
        ("attribution_map.csv", ("pattern",)),
        ("known_work.csv", ("event_id",)),
    ],
)
def test_keys_are_unique(name, key):
    keys = [tuple(row[k] for k in key) for row in rows(name)]
    assert len(keys) == len(set(keys)), f"duplicate keys in {name}"


def test_raw_keys_are_folded():
    """Keys must be lower-case and accent-free, because the build compares folded text."""
    for name in ("object_category_map.csv", "outcome_map.csv", "currency_map.csv"):
        for row in rows(name):
            key = row["raw_key"]
            assert key == key.lower().strip(), f"{name}: {key!r} is not folded"
            assert key.isascii(), f"{name}: {key!r} has accents"


def test_targets_use_the_controlled_vocabulary():
    assert {r["object_category"] for r in rows("object_category_map.csv")} <= CATEGORIES
    assert {r["outcome"] for r in rows("outcome_map.csv")} <= OUTCOMES
    assert {r["inferred"] for r in rows("outcome_map.csv")} <= {"true", "false"}
    assert {r["object_category"] for r in rows("category_scope.csv")} == CATEGORIES


def test_the_painting_line():
    """The scope agreed in Phase 1: paintings are core, works on paper flagged, rest excluded."""
    scope = {r["object_category"]: r["scope"] for r in rows("category_scope.csv")}
    assert scope.pop("painting") == "core"
    assert scope.pop("work_on_paper") == "flagged"
    assert set(scope.values()) == {"excluded"}


def test_house_groups_are_one_step():
    """A group name must not itself be mapped to another group (no chains to follow)."""
    mapping = {r["house_name"]: r["house_group"] for r in rows("house_group_map.csv")}
    for name, group in mapping.items():
        assert mapping.get(group, group) == group, f"{name} -> {group} -> {mapping[group]}"


def test_house_vocabularies():
    relations = {r["relation"] for r in rows("house_group_map.csv")}
    assert relations <= {"display", "rename", "subsidiary", "joint_venture"}
    assert {r["tier"] for r in rows("house_tier.csv")} == {"major"}


def test_the_big_three():
    majors = {r["house_group"] for r in rows("house_tier.csv") if r["tier"] == "major"}
    assert majors == {"Christie's", "Sotheby's", "Phillips"}


# ---------------------------------------------------------------- buyer's premium schedules


def schedules() -> list[dict]:
    """premium_schedule.csv with dates as dates and blanks as None."""
    out = []
    for row in rows("premium_schedule.csv"):
        row = {k: (v or None) for k, v in row.items()}
        row["valid_from"] = date.fromisoformat(row["valid_from"])
        row["valid_to"] = date.fromisoformat(row["valid_to"])
        out.append(row)
    return out


def test_one_default_premium_row():
    defaults = [r for r in schedules() if r["house_group"] == "*"]
    assert len(defaults) == 1
    assert defaults[0]["currency"] == "*" and defaults[0]["evidence"] == "default"
    assert defaults[0]["up_to_1"] is None  # a flat rate


def test_premium_schedules_do_not_overlap():
    """A lot must match at most one schedule: a house's periods in a currency never overlap."""
    by_key: dict[tuple, list] = {}
    for r in schedules():
        assert r["valid_from"] <= r["valid_to"], r
        by_key.setdefault((r["house_group"], r["currency"]), []).append(r)
    for key, periods in by_key.items():
        periods.sort(key=lambda r: r["valid_from"])
        for earlier, later in zip(periods, periods[1:], strict=False):
            assert earlier["valid_to"] < later["valid_from"], f"{key}: periods overlap"


def test_premium_tiers_are_well_formed():
    """Tiers fill from the first, rates fall as the hammer rises, and limits rise."""
    for r in schedules():
        tiers = [(r["rate_1"], r["up_to_1"]), (r["rate_2"], r["up_to_2"]), (r["rate_3"], None)]
        used = [(rate, limit) for rate, limit in tiers if rate is not None]
        assert tiers[: len(used)] == used, f"tiers must fill from the first: {r}"
        rates = [float(rate) for rate, _ in used]
        limits = [float(limit) for _, limit in used[:-1] if limit is not None]
        assert len(limits) == len(rates) - 1, f"every tier but the last needs a limit: {r}"
        assert used[-1][1] is None, f"the last tier has no limit: {r}"
        assert all(0 < rate < 0.5 for rate in rates), r
        assert rates == sorted(rates, reverse=True), r
        assert limits == sorted(limits), r


def test_premium_evidence():
    known_groups = {r["house_group"] for r in rows("house_tier.csv")} | {"*"}
    for r in schedules():
        assert r["evidence"] in {"press", "data", "default"}, r
        assert (r["evidence"] == "press") == (r["source_url"] is not None), r
        assert r["house_group"] in known_groups, r


# ---------------------------------------------------------------- sizes and attributions


def test_dimension_formats():
    formats = {r["source_id"]: r for r in rows("dimension_format.csv")}
    assert set(formats) == {"lee2024_figshare", "getty_goupil", "getty_knoedler"}
    for r in formats.values():
        assert float(r["cm_per_unit"]) == {"cm": 1.0, "in": 2.54}[r["unit"]], r
        assert r["first_number"] in {"height", "width"}, r
        assert r["evidence"], r
    # Pinned by the evidence in the seed: Knoedler writes the width first.
    assert formats["getty_knoedler"]["first_number"] == "width"


ATTRIBUTIONS = {
    "full", "attributed", "uncertain", "school", "follower", "copy", "collaboration",
    "reattributed",
}  # fmt: skip


@pytest.mark.parametrize(
    ("qualifier", "attribution"),
    [
        ("copie d'après", "copy"),
        ("Copy after", "copy"),
        ("attribué à", "attributed"),
        ("school; attributed", "school"),
        ("école de", "school"),
        ("changé de", "reattributed"),
        ("?", "uncertain"),
        ("or batoni", "uncertain"),
        ("et Verboeckhoven, Eug.", "collaboration"),
        ("manner of; style of", "follower"),
        ("re-attributed to diepenbeeck", "reattributed"),
        ("peint par", "full"),
    ],
)
def test_each_qualifier_matches_exactly_one_rule(qualifier, attribution):
    """The build matches these patterns against folded text: lower case, accents stripped."""
    rules = rows("attribution_map.csv")
    assert {r["attribution"] for r in rules} <= ATTRIBUTIONS
    decomposed = unicodedata.normalize("NFKD", qualifier.strip().lower())
    folded = "".join(c for c in decomposed if not unicodedata.combining(c))
    matches = [r["attribution"] for r in rules if re.search(r["pattern"], folded)]
    assert matches == [attribution]


# ---------------------------------------------------------------- Lee's category codes


def test_lee_genre_codes():
    """The authors' table has no codebook, and its column names are shifted by its codes.

    These come from the works themselves (known_work.csv), sale names and depths.
    """
    codes = {
        r["raw_key"]: r["object_category"]
        for r in rows("object_category_map.csv")
        if r["source_id"] == "lee2024_figshare" and r["raw_key"].isdigit()
    }
    assert codes == {
        "1": "painting",
        "2": "photograph",
        "3": "work_on_paper",
        "4": "print",
        "5": "decorative_art",  # ceramics
        "6": "decorative_art",  # rugs
    }


def test_known_works_cover_every_common_code():
    categories = {r["object_category"] for r in rows("known_work.csv")}
    assert categories >= {"painting", "photograph", "print", "work_on_paper", "sculpture"}
