"""Control tests applied to each AP transaction.

Each rule returns the set of txn_ids that fail it. Rules run over the full
population so results can be reported for a sample *and* for 100% testing.
"""
from __future__ import annotations

import pandas as pd

PO_TOLERANCE = 0.05          # invoice may exceed PO by at most 5%
SPLIT_WINDOW_DAYS = 3        # invoices this close together count as one purchase
SPLIT_FLOOR = 0.80           # each piece is at least 80% of the approver's limit

RULES = {
    "R1": ("Missing approval", "Every invoice must carry an approver before payment."),
    "R2": ("Approver over authority limit", "Approver's delegated limit must cover the invoice amount."),
    "R3": ("Self-approval", "The person entering an invoice cannot approve it (segregation of duties)."),
    "R4": ("Duplicate invoice", "Same vendor and invoice number paid more than once."),
    "R5": ("Inactive or unknown vendor", "Payee must be an active vendor in the vendor master."),
    "R6": ("Weekend posting", "Postings outside business days need documented justification."),
    "R7": ("Possible split purchase", "Same vendor, same approver, invoices within 3 days that each sit just under the approver's limit and together exceed it."),
    "R8": ("Invoice exceeds PO", "Invoice amount exceeds the purchase order by more than 5% (three-way match)."),
}


def load(data_dir) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    inv = pd.read_csv(f"{data_dir}/ap_invoices.csv", dtype={"approved_by": "string"}, keep_default_na=False)
    inv["invoice_date"] = pd.to_datetime(inv["invoice_date"])
    inv["posting_date"] = pd.to_datetime(inv["posting_date"])
    vendors = pd.read_csv(f"{data_dir}/vendor_master.csv")
    limits = pd.read_csv(f"{data_dir}/approval_limits.csv").set_index("approver")["limit"].to_dict()
    return inv, vendors, limits


def run_rules(inv: pd.DataFrame, vendors: pd.DataFrame, limits: dict) -> dict[str, set[str]]:
    hits: dict[str, set[str]] = {}
    approved = inv["approved_by"].fillna("").str.strip()

    hits["R1"] = set(inv.loc[approved == "", "txn_id"])

    lim = approved.map(limits)
    hits["R2"] = set(inv.loc[lim.notna() & (inv["amount"] > lim), "txn_id"])

    hits["R3"] = set(inv.loc[(approved != "") & (approved == inv["entered_by"]), "txn_id"])

    dup = inv.sort_values(["posting_date", "txn_id"]).duplicated(["vendor_id", "invoice_no"], keep="first")
    hits["R4"] = set(inv.sort_values(["posting_date", "txn_id"]).loc[dup, "txn_id"])

    active = set(vendors.loc[vendors["status"] == "Active", "vendor_id"])
    hits["R5"] = set(inv.loc[~inv["vendor_id"].isin(active), "txn_id"])

    hits["R6"] = set(inv.loc[inv["posting_date"].dt.weekday >= 5, "txn_id"])

    hits["R7"] = _split_purchases(inv.assign(_lim=lim))

    hits["R8"] = set(inv.loc[inv["amount"] > inv["po_amount"] * (1 + PO_TOLERANCE), "txn_id"])
    return hits


def _split_purchases(inv: pd.DataFrame) -> set[str]:
    cand = inv[inv["_lim"].notna() & (inv["amount"] <= inv["_lim"]) & (inv["amount"] >= SPLIT_FLOOR * inv["_lim"])]
    flagged: set[str] = set()
    for _, grp in cand.groupby(["vendor_id", "approved_by"]):
        if len(grp) < 2:
            continue
        g = grp.sort_values("invoice_date").reset_index(drop=True)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                gap = (g.at[j, "invoice_date"] - g.at[i, "invoice_date"]).days
                if gap > SPLIT_WINDOW_DAYS:
                    break
                if g.at[i, "amount"] + g.at[j, "amount"] > g.at[i, "_lim"]:
                    flagged.update({g.at[i, "txn_id"], g.at[j, "txn_id"]})
    return flagged


def exceptions_frame(inv: pd.DataFrame, hits: dict[str, set[str]], ids=None) -> pd.DataFrame:
    """One row per (transaction, failed rule), optionally limited to a set of txn_ids."""
    rows = []
    for rule, txns in hits.items():
        for t in txns if ids is None else txns & set(ids):
            rows.append({"txn_id": t, "rule": rule, "rule_name": RULES[rule][0]})
    ex = pd.DataFrame(rows, columns=["txn_id", "rule", "rule_name"])
    return ex.merge(inv, on="txn_id", how="left").sort_values(["rule", "txn_id"]).reset_index(drop=True)
