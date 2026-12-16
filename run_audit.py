"""Pull an audit sample, test it, and write up the exceptions.

    python run_audit.py                 # offline, deterministic
    python run_audit.py --ai            # Claude writes the results narrative
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from audit_sampler.report import write_outputs
from audit_sampler.rules import exceptions_frame, load, run_rules
from audit_sampler.sampling import sample_size, select_sample, upper_deviation_limit

HERE = Path(__file__).parent


def main(argv=None) -> dict:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default=HERE / "data")
    p.add_argument("--out", default=HERE / "output")
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--tolerable", type=float, default=0.05)
    p.add_argument("--expected", type=float, default=0.01)
    p.add_argument("--key-threshold", type=float, default=25_000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--ai", action="store_true", help="have Claude write the narrative")
    a = p.parse_args(argv)

    t0 = time.perf_counter()
    inv, vendors, limits = load(a.data)
    hits = run_rules(inv, vendors, limits)

    n = sample_size(a.confidence, a.tolerable, a.expected)
    sample = select_sample(inv, n, a.seed, a.key_threshold)
    random_ids = set(sample.loc[sample["selection"] == "Random", "txn_id"])
    failing = set().union(*hits.values())
    deviations = len(random_ids & failing)

    ctx = {
        "population_size": len(inv),
        "population_amount": round(float(inv["amount"].sum()), 2),
        "confidence": a.confidence, "tolerable": a.tolerable, "expected": a.expected,
        "n_random": n, "n_key": int((sample["selection"] != "Random").sum()), "key_threshold": a.key_threshold,
        "random_deviations": deviations,
        "udl": upper_deviation_limit(deviations, n, a.confidence),
        "sample": sample,
        "sample_exceptions": exceptions_frame(inv, hits, sample["txn_id"]),
        "population_exceptions": exceptions_frame(inv, hits),
        "seed": a.seed,
    }
    s = write_outputs(ctx, Path(a.out), a.ai)
    elapsed = time.perf_counter() - t0
    print(f"Sample size {n} (+{ctx['n_key']} key items); {deviations} random items with deviations; "
          f"UDL {s['upper_deviation_limit']:.2%} -> {s['conclusion']}")
    print(f"Full population: {s['population_items_with_any_exception']} transactions with exceptions")
    print(f"Wrote {a.out}/workpaper.md and audit_results.xlsx in {elapsed:.1f}s")
    s["elapsed_seconds"] = elapsed
    return s


if __name__ == "__main__":
    main()
