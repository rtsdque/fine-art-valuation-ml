"""The reference mappings in src/fineart/db/seeds/ are data. These tests keep them consistent."""

import csv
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
