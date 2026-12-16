"""Build a synthetic accounts-payable population with known, seeded control exceptions.

The answer key (data/seeded_exceptions.csv) lets the test suite prove that every
planted exception is caught, so the tool's accuracy is measured, not claimed.
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 2026
N_INVOICES = 5000
DATA = Path(__file__).parent / "data"

APPROVERS = {  # name -> approval limit in dollars
    "A. Rivera": 5_000,
    "B. Chen": 5_000,
    "C. Okafor": 25_000,
    "D. Patel": 25_000,
    "E. Novak": 100_000,
    "F. Grant": 1_000_000,
}
CLERKS = ["J. Moss", "K. Lind", "L. Duarte", "M. Shah"]


def _approver_for(amount: float, rng: random.Random) -> str:
    eligible = [n for n, lim in APPROVERS.items() if lim >= amount]
    return rng.choice(eligible[:2] if len(eligible) > 2 else eligible)


def _weekday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def build(seed: int = SEED):
    rng = random.Random(seed)
    vendors = [
        {"vendor_id": f"V{i:04d}", "vendor_name": f"Vendor {i:04d} LLC", "status": "Active"}
        for i in range(1, 181)
    ]
    for v in rng.sample(vendors, 6):
        v["status"] = "Inactive"
    active = [v for v in vendors if v["status"] == "Active"]
    inactive = [v for v in vendors if v["status"] == "Inactive"]

    start = date(2026, 1, 1)
    rows = []
    for i in range(1, N_INVOICES + 1):
        v = rng.choice(active)
        amount = round(min(rng.lognormvariate(7.2, 1.1), 400_000), 2)
        inv_date = _weekday(start + timedelta(days=rng.randrange(0, 330)))
        rows.append(
            {
                "txn_id": f"T{i:05d}",
                "vendor_id": v["vendor_id"],
                "invoice_no": f"INV-{rng.randrange(10**5, 10**6)}",
                "invoice_date": inv_date.isoformat(),
                "posting_date": _weekday(inv_date + timedelta(days=rng.randrange(1, 6))).isoformat(),
                "amount": amount,
                "po_amount": amount,
                "entered_by": rng.choice(CLERKS),
                "approved_by": _approver_for(amount, rng),
            }
        )

    key: list[dict] = []

    def plant(rule: str, row: dict, note: str):
        key.append({"txn_id": row["txn_id"], "rule": rule, "note": note})

    pool = rows[:]
    rng.shuffle(pool)
    take = iter(pool)

    for _ in range(12):  # R1 missing approval
        r = next(take); r["approved_by"] = ""; plant("R1", r, "approval field blank")
    for _ in range(9):  # R2 approver over limit
        r = next(take)
        r["amount"] = r["po_amount"] = round(rng.uniform(6_000, 24_000), 2)
        r["approved_by"] = rng.choice(["A. Rivera", "B. Chen"])
        plant("R2", r, "approved above $5,000 limit")
    for _ in range(6):  # R3 self-approval
        r = next(take); r["approved_by"] = r["entered_by"]; plant("R3", r, "entered and approved by same person")
    for _ in range(8):  # R4 duplicate invoice: clone an existing invoice
        src = next(take)
        dup = dict(src, txn_id=f"T{len(rows) + 1:05d}")
        dup["posting_date"] = _weekday(date.fromisoformat(src["posting_date"]) + timedelta(days=rng.randrange(7, 40))).isoformat()
        rows.append(dup); plant("R4", dup, f"duplicate of {src['txn_id']}")
    for _ in range(5):  # R5 inactive or unknown vendor
        r = next(take)
        r["vendor_id"] = rng.choice(inactive)["vendor_id"] if rng.random() < 0.6 else "V9999"
        plant("R5", r, "vendor inactive or not in master")
    for _ in range(7):  # R6 weekend posting
        r = next(take)
        d = date.fromisoformat(r["posting_date"])
        r["posting_date"] = (d + timedelta(days=5 - d.weekday())).isoformat()
        plant("R6", r, "posted on a Saturday")
    for _ in range(4):  # R7 split purchase: two invoices just under $5,000, same vendor, same week
        r = next(take)
        r["amount"] = r["po_amount"] = round(rng.uniform(4_200, 4_950), 2)
        r["approved_by"] = "A. Rivera"
        twin = dict(r, txn_id=f"T{len(rows) + 1:05d}", invoice_no=f"INV-{rng.randrange(10**5, 10**6)}")
        twin["amount"] = twin["po_amount"] = round(rng.uniform(4_200, 4_950), 2)
        twin["invoice_date"] = _weekday(date.fromisoformat(r["invoice_date"]) + timedelta(days=1)).isoformat()
        rows.append(twin)
        plant("R7", r, "split purchase pair"); plant("R7", twin, "split purchase pair")
    for _ in range(10):  # R8 invoice exceeds PO by more than 5%
        r = next(take)
        r["po_amount"] = round(r["amount"] / rng.uniform(1.08, 1.30), 2)
        plant("R8", r, "invoice above PO tolerance")

    return vendors, rows, key


def write(seed: int = SEED) -> None:
    vendors, rows, key = build(seed)
    DATA.mkdir(exist_ok=True)
    for name, data in [("vendor_master.csv", vendors), ("ap_invoices.csv", rows), ("seeded_exceptions.csv", key)]:
        with open(DATA / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader(); w.writerows(data)
    with open(DATA / "approval_limits.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["approver", "limit"]); w.writerows(APPROVERS.items())
    print(f"Wrote {len(rows):,} invoices, {len(vendors)} vendors, {len(key)} seeded exceptions to {DATA}/")


if __name__ == "__main__":
    write()
