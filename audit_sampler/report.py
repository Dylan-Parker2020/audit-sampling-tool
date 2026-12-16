"""Write the exceptions workpaper (Markdown) and the supporting Excel file."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .rules import RULES


def _money(x: float) -> str:
    return f"${x:,.2f}"


def build_summary(ctx: dict) -> dict:
    s_ex, p_ex = ctx["sample_exceptions"], ctx["population_exceptions"]
    per_rule = []
    for rule, (name, _) in RULES.items():
        per_rule.append({
            "rule": rule,
            "name": name,
            "sample_exceptions": int((s_ex["rule"] == rule).sum()),
            "population_exceptions": int((p_ex["rule"] == rule).sum()),
            "population_amount": round(float(p_ex.loc[p_ex["rule"] == rule, "amount"].sum()), 2),
        })
    return {
        "population_size": ctx["population_size"],
        "population_amount": ctx["population_amount"],
        "confidence": ctx["confidence"],
        "tolerable_rate": ctx["tolerable"],
        "expected_rate": ctx["expected"],
        "sample_size_random": ctx["n_random"],
        "key_items": ctx["n_key"],
        "key_item_threshold": ctx["key_threshold"],
        "random_items_with_deviation": ctx["random_deviations"],
        "sample_deviation_rate": ctx["random_deviations"] / ctx["n_random"],
        "upper_deviation_limit": ctx["udl"],
        "conclusion": "Control NOT operating effectively" if ctx["udl"] > ctx["tolerable"] else "Control operating effectively",
        "population_items_with_any_exception": int(p_ex["txn_id"].nunique()),
        "per_rule": per_rule,
        "seed": ctx["seed"],
    }


def offline_narrative(s: dict) -> str:
    worst = sorted(s["per_rule"], key=lambda r: -r["population_amount"])[:3]
    lines = [
        f"We selected {s['sample_size_random']} invoices at random from a population of "
        f"{s['population_size']:,} ({_money(s['population_amount'])}), plus all {s['key_items']} key items of "
        f"{_money(s['key_item_threshold'])} or more. {s['random_items_with_deviation']} of the random items failed at least one control test, "
        f"a sample deviation rate of {s['sample_deviation_rate']:.1%} with an upper deviation limit of "
        f"{s['upper_deviation_limit']:.2%} at {s['confidence']:.0%} confidence against a tolerable rate of {s['tolerable_rate']:.0%}.",
        "",
        f"Conclusion: **{s['conclusion']}.**",
        "",
        f"Testing the full population with the same rules found {s['population_items_with_any_exception']} transactions with at least one exception. "
        "The largest dollar exposures were: "
        + "; ".join(f"{r['name']} ({r['population_exceptions']} items, {_money(r['population_amount'])})" for r in worst)
        + ".",
        "",
        "Recommended next steps: confirm each exception with the AP owner, recover any duplicate payments, "
        "and have management remediate the approval-limit and segregation-of-duties gaps before the next test cycle.",
    ]
    return "\n".join(lines)


def ai_narrative(s: dict) -> str:
    from .claude_client import ask_text

    system = (
        "You are a senior internal auditor writing the results section of a controls-testing workpaper. "
        "Write in plain, factual audit language. Use only the figures given; never invent numbers. "
        "Cover: what was tested, sample results with the upper deviation limit versus tolerable rate, the conclusion, "
        "what 100% testing adds, the top risks by dollar exposure, and 3 specific recommendations. Under 300 words. Markdown, no headings."
    )
    return ask_text(system, "Testing results as JSON:\n" + json.dumps(s, indent=2))


def write_outputs(ctx: dict, out_dir: Path, use_ai: bool) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    s = build_summary(ctx)
    narrative = ai_narrative(s) if use_ai else offline_narrative(s)

    rule_rows = "\n".join(
        f"| {r['rule']} | {r['name']} | {r['sample_exceptions']} | {r['population_exceptions']} | {_money(r['population_amount'])} |"
        for r in s["per_rule"]
    )
    ex = ctx["sample_exceptions"]
    ex_rows = "\n".join(
        f"| {e.txn_id} | {e.rule} {e.rule_name} | {e.vendor_id} | {_money(e.amount)} | {e.approved_by or '(blank)'} | {e.posting_date:%Y-%m-%d} |"
        for e in ex.itertuples()
    ) or "| none | | | | | |"

    md = f"""# AP Controls Testing: Exceptions Workpaper

**Population:** {s['population_size']:,} invoices, {_money(s['population_amount'])}
**Method:** attribute sampling at {s['confidence']:.0%} confidence, {s['tolerable_rate']:.0%} tolerable rate, {s['expected_rate']:.1%} expected rate.
**Sample:** {s['sample_size_random']} random items (seed {s['seed']}, re-performable) + {s['key_items']} key items >= {_money(s['key_item_threshold'])}
**Narrative written by:** {"Claude (AI-assisted, reviewed by preparer)" if use_ai else "rules engine (offline mode)"}

## Results

{narrative}

## Exceptions by rule

| Rule | Test | In sample | Full population | Population $ |
|---|---|---|---|---|
{rule_rows}

## Sample exceptions (detail)

| Txn | Rule | Vendor | Amount | Approver | Posted |
|---|---|---|---|---|---|
{ex_rows}

## Rule definitions

""" + "\n".join(f"- **{k} {v[0]}:** {v[1]}" for k, v in RULES.items()) + "\n"
    (out_dir / "workpaper.md").write_text(md)
    (out_dir / "summary.json").write_text(json.dumps(s, indent=2))

    with pd.ExcelWriter(out_dir / "audit_results.xlsx") as xw:
        pd.DataFrame(s["per_rule"]).to_excel(xw, sheet_name="Summary by rule", index=False)
        ctx["sample"].to_excel(xw, sheet_name="Sample selected", index=False)
        ctx["sample_exceptions"].to_excel(xw, sheet_name="Sample exceptions", index=False)
        ctx["population_exceptions"].to_excel(xw, sheet_name="Full-population exceptions", index=False)
    return s
