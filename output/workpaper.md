# AP Controls Testing: Exceptions Workpaper

**Population:** 5,012 invoices, $12,251,944.90
**Method:** attribute sampling at 95% confidence, 5% tolerable rate, 1.0% expected rate.
**Sample:** 93 random items (seed 42, re-performable) + 23 key items >= $25,000.00
**Narrative written by:** rules engine (offline mode)

## Results

We selected 93 invoices at random from a population of 5,012 ($12,251,944.90), plus all 23 key items of $25,000.00 or more. 1 of the random items failed at least one control test, a sample deviation rate of 1.1% with an upper deviation limit of 5.00% at 95% confidence against a tolerable rate of 5%.

Conclusion: **Control operating effectively.**

Testing the full population with the same rules found 66 transactions with at least one exception. The largest dollar exposures were: Approver over authority limit (9 items, $148,208.47); Possible split purchase (10 items, $44,517.00); Duplicate invoice (8 items, $28,892.05).

Recommended next steps: confirm each exception with the AP owner, recover any duplicate payments, and have management remediate the approval-limit and segregation-of-duties gaps before the next test cycle.

## Exceptions by rule

| Rule | Test | In sample | Full population | Population $ |
|---|---|---|---|---|
| R1 | Missing approval | 1 | 12 | $19,974.50 |
| R2 | Approver over authority limit | 0 | 9 | $148,208.47 |
| R3 | Self-approval | 0 | 6 | $10,917.65 |
| R4 | Duplicate invoice | 0 | 8 | $28,892.05 |
| R5 | Inactive or unknown vendor | 0 | 5 | $9,770.25 |
| R6 | Weekend posting | 0 | 7 | $19,807.77 |
| R7 | Possible split purchase | 0 | 10 | $44,517.00 |
| R8 | Invoice exceeds PO | 0 | 10 | $9,344.01 |

## Sample exceptions (detail)

| Txn | Rule | Vendor | Amount | Approver | Posted |
|---|---|---|---|---|---|
| T01838 | R1 Missing approval | V0070 | $768.63 | (blank) | 2026-02-24 |

## Rule definitions

- **R1 Missing approval:** Every invoice must carry an approver before payment.
- **R2 Approver over authority limit:** Approver's delegated limit must cover the invoice amount.
- **R3 Self-approval:** The person entering an invoice cannot approve it (segregation of duties).
- **R4 Duplicate invoice:** Same vendor and invoice number paid more than once.
- **R5 Inactive or unknown vendor:** Payee must be an active vendor in the vendor master.
- **R6 Weekend posting:** Postings outside business days need documented justification.
- **R7 Possible split purchase:** Same vendor, same approver, invoices within 3 days that each sit just under the approver's limit and together exceed it.
- **R8 Invoice exceeds PO:** Invoice amount exceeds the purchase order by more than 5% (three-way match).
