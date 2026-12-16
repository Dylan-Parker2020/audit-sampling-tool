import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit_sampler.rules import load, run_rules  # noqa: E402
from audit_sampler.sampling import sample_size, select_sample, upper_deviation_limit  # noqa: E402
import run_audit  # noqa: E402


@pytest.mark.parametrize("conf,tol,exp,expected_n", [
    (0.95, 0.05, 0.0, 59),   # AICPA table values
    (0.95, 0.05, 0.01, 93),
    (0.90, 0.05, 0.0, 45),
    (0.95, 0.10, 0.0, 29),
])
def test_sample_size_matches_aicpa_table(conf, tol, exp, expected_n):
    assert sample_size(conf, tol, exp) == expected_n


def test_upper_limit_zero_deviations():
    assert upper_deviation_limit(0, 59) == pytest.approx(0.0495, abs=0.001)


def test_every_seeded_exception_is_caught():
    inv, vendors, limits = load(ROOT / "data")
    hits = run_rules(inv, vendors, limits)
    key = pd.read_csv(ROOT / "data" / "seeded_exceptions.csv")
    missed = [(r.txn_id, r.rule) for r in key.itertuples() if r.txn_id not in hits[r.rule]]
    assert missed == []


def test_false_positive_rate_is_low():
    inv, vendors, limits = load(ROOT / "data")
    hits = run_rules(inv, vendors, limits)
    key = pd.read_csv(ROOT / "data" / "seeded_exceptions.csv")
    planted = set(zip(key.txn_id, key.rule))
    flagged = {(t, r) for r, ts in hits.items() for t in ts}
    assert len(flagged - planted) / len(flagged) < 0.10


def test_selection_is_reproducible():
    inv, *_ = load(ROOT / "data")
    a = select_sample(inv, 93, seed=7, key_item_threshold=25_000)
    b = select_sample(inv, 93, seed=7, key_item_threshold=25_000)
    assert list(a.txn_id) == list(b.txn_id)
    assert (a.loc[a.selection != "Random", "amount"] >= 25_000).all()


def test_end_to_end(tmp_path):
    s = run_audit.main(["--out", str(tmp_path)])
    assert (tmp_path / "workpaper.md").exists() and (tmp_path / "audit_results.xlsx").exists()
    assert s["population_items_with_any_exception"] >= 65
