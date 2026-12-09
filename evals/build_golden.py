"""Writes evals/golden_notices.jsonl: 30 hand-written notices with the answers a reviewer expects.

Mix: plain notices, different phrasings and date formats, a US-dollar dividend, consolidations,
name changes, and cases that must go to manual review (unknown ticker, no record date, payment
before record date, not a corporate action).
"""

import json
from pathlib import Path

CASES = [
    # --- cash dividends -------------------------------------------------------------------------
    (
        "Maple Leaf Rail Corp. (TSX: MAPL) declared a quarterly dividend of $0.425 per common share, payable on February 1, 2027 to shareholders of record at the close of business on January 15, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "MAPL",
            "record_date": "2027-01-15",
            "payment_date": "2027-02-01",
            "amount_per_share": "0.425",
        },
        "awaiting_approval",
    ),
    (
        "Glacier Bank of Canada (TSX: GLCR) announced a dividend of $1.10 per share payable February 26, 2027 to holders of record on January 29, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "GLCR",
            "record_date": "2027-01-29",
            "payment_date": "2027-02-26",
            "amount_per_share": "1.10",
        },
        "awaiting_approval",
    ),
    (
        "Prairie Harvest Foods Ltd. (TSX: PRRI) declared an eligible dividend of $0.05 per common share. The dividend is payable on 2027-03-15 to shareholders of record on 2027-02-28.",
        {
            "action_type": "cash_dividend",
            "ticker": "PRRI",
            "record_date": "2027-02-28",
            "payment_date": "2027-03-15",
            "amount_per_share": "0.05",
        },
        "awaiting_approval",
    ),
    (
        "Northern Lights Energy Inc. (TSX: NRTH) declared a dividend of US$0.10 per share, payable on March 31, 2027 to shareholders of record on March 15, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "NRTH",
            "record_date": "2027-03-15",
            "payment_date": "2027-03-31",
            "amount_per_share": "0.10",
            "currency": "USD",
        },
        "awaiting_approval",
    ),
    (
        "Atlantic Tide Shipping Inc. (TSXV: TIDE) announced a special dividend of $2.00 per share, paid on April 30, 2027 to holders of record at the close of business on April 15, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "TIDE",
            "record_date": "2027-04-15",
            "payment_date": "2027-04-30",
            "amount_per_share": "2.00",
        },
        "awaiting_approval",
    ),
    (
        "TORONTO - Maple Leaf Rail Corp. (TSX: MAPL) today announced that its board approved a cash dividend of $0.45 per share. Record date: June 15, 2027. Payment date: July 2, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "MAPL",
            "record_date": "2027-06-15",
            "payment_date": "2027-07-02",
            "amount_per_share": "0.45",
        },
        "awaiting_approval",
    ),
    (
        "Glacier Bank of Canada (TSX: GLCR) will pay a quarterly dividend of thirty cents ($0.30) per common share on May 28, 2027 to shareholders of record on April 30, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "GLCR",
            "record_date": "2027-04-30",
            "payment_date": "2027-05-28",
            "amount_per_share": "0.30",
        },
        "awaiting_approval",
    ),
    (
        "Prairie Harvest Foods Ltd. (TSX: PRRI): The Board has declared a dividend in the amount of $0.12 per share for shareholders of record as of January 15, 2027, payable on January 31, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "PRRI",
            "record_date": "2027-01-15",
            "payment_date": "2027-01-31",
            "amount_per_share": "0.12",
        },
        "awaiting_approval",
    ),
    (
        "Northern Lights Energy Inc. (TSX: NRTH) increased its quarterly dividend by 5% to $0.21 per share, payable on February 15, 2027 to shareholders of record on January 31, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "NRTH",
            "record_date": "2027-01-31",
            "payment_date": "2027-02-15",
            "amount_per_share": "0.21",
        },
        "awaiting_approval",
    ),
    (
        "Atlantic Tide Shipping Inc. (TSXV: TIDE) announces a dividend of $0.075 per common share payable on Feb 20, 2027 to shareholders of record on Feb 5, 2027.",
        {
            "action_type": "cash_dividend",
            "ticker": "TIDE",
            "record_date": "2027-02-05",
            "payment_date": "2027-02-20",
            "amount_per_share": "0.075",
        },
        "awaiting_approval",
    ),
    # --- splits and consolidations -----------------------------------------------------------------
    (
        "Northern Lights Energy Inc. (TSX: NRTH) announced a 3-for-2 share split, effective February 10, 2027, for shareholders of record on January 20, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "NRTH",
            "record_date": "2027-01-20",
            "payment_date": "2027-02-10",
            "ratio_new": 3,
            "ratio_old": 2,
        },
        "awaiting_approval",
    ),
    (
        "Maple Leaf Rail Corp. (TSX: MAPL) announced a 2-for-1 stock split. Shareholders of record on March 1, 2027 will receive one additional share for each share held, effective March 15, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "MAPL",
            "record_date": "2027-03-01",
            "payment_date": "2027-03-15",
            "ratio_new": 2,
            "ratio_old": 1,
        },
        "awaiting_approval",
    ),
    (
        "Atlantic Tide Shipping Inc. (TSXV: TIDE) will complete a 1-for-10 share consolidation effective March 1, 2027 for holders of record on February 15, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "TIDE",
            "record_date": "2027-02-15",
            "payment_date": "2027-03-01",
            "ratio_new": 1,
            "ratio_old": 10,
        },
        "awaiting_approval",
    ),
    (
        "Prairie Harvest Foods Ltd. (TSX: PRRI) shareholders approved a 1-for-4 reverse split, effective May 3, 2027, for shareholders of record on April 20, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "PRRI",
            "record_date": "2027-04-20",
            "payment_date": "2027-05-03",
            "ratio_new": 1,
            "ratio_old": 4,
        },
        "awaiting_approval",
    ),
    (
        "Glacier Bank of Canada (TSX: GLCR) announced a three-for-one stock split of its common shares, effective June 1, 2027, for shareholders of record on May 20, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "GLCR",
            "record_date": "2027-05-20",
            "payment_date": "2027-06-01",
            "ratio_new": 3,
            "ratio_old": 1,
        },
        "awaiting_approval",
    ),
    (
        "Northern Lights Energy Inc. (TSX: NRTH) will consolidate its common shares on the basis of one (1) new share for every five (5) existing shares, effective July 2, 2027, for holders of record on June 25, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "NRTH",
            "record_date": "2027-06-25",
            "payment_date": "2027-07-02",
            "ratio_new": 1,
            "ratio_old": 5,
        },
        "awaiting_approval",
    ),
    (
        "Maple Leaf Rail Corp. (TSX: MAPL) declared a 5-for-4 stock split payable as a stock dividend on August 16, 2027 to shareholders of record on August 2, 2027.",
        {
            "action_type": "stock_split",
            "ticker": "MAPL",
            "record_date": "2027-08-02",
            "payment_date": "2027-08-16",
            "ratio_new": 5,
            "ratio_old": 4,
        },
        "awaiting_approval",
    ),
    (
        "Atlantic Tide Shipping Inc. (TSXV: TIDE) - Share consolidation: 1-for-20, effective 2027-09-01, record date 2027-08-25.",
        {
            "action_type": "stock_split",
            "ticker": "TIDE",
            "record_date": "2027-08-25",
            "payment_date": "2027-09-01",
            "ratio_new": 1,
            "ratio_old": 20,
        },
        "awaiting_approval",
    ),
    # --- name changes ------------------------------------------------------------------------------
    (
        "Prairie Harvest Foods Ltd. (TSX: PRRI) announced that it will change its name to Prairie Harvest Group Ltd. effective April 1, 2027. Holders of record on March 15, 2027 need take no action.",
        {
            "action_type": "name_change",
            "ticker": "PRRI",
            "record_date": "2027-03-15",
            "new_name": "Prairie Harvest Group Ltd.",
        },
        "awaiting_approval",
    ),
    (
        "Northern Lights Energy Inc. (TSX: NRTH) will change its name to Aurora Power Inc., effective May 1, 2027, for shareholders of record on April 15, 2027. The ticker will remain NRTH.",
        {"action_type": "name_change", "ticker": "NRTH", "record_date": "2027-04-15", "new_name": "Aurora Power Inc."},
        "awaiting_approval",
    ),
    (
        "Atlantic Tide Shipping Inc. (TSXV: TIDE) shareholders approved a resolution to rename the company Tidewater Logistics Inc. The change is effective June 1, 2027 for holders of record on May 15, 2027.",
        {
            "action_type": "name_change",
            "ticker": "TIDE",
            "record_date": "2027-05-15",
            "new_name": "Tidewater Logistics Inc.",
        },
        "awaiting_approval",
    ),
    (
        "Glacier Bank of Canada (TSX: GLCR) intends to change the company's name to Glacier Financial Group, effective July 1, 2027. Record date of June 20, 2027.",
        {
            "action_type": "name_change",
            "ticker": "GLCR",
            "record_date": "2027-06-20",
            "new_name": "Glacier Financial Group",
        },
        "awaiting_approval",
    ),
    # --- must go to manual review ----------------------------------------------------------------
    (
        "Borealis Mining Corp. (TSX: BORE) declared a dividend of $0.10 per common share, payable on February 1, 2027 to shareholders of record on January 15, 2027.",
        {"action_type": "cash_dividend", "ticker": "BORE"},
        "needs_review",
    ),
    (
        "Maple Leaf Rail Corp. (TSX: MAPL) declared a dividend of $0.40 per common share, payable on February 1, 2027. The record date will be announced later.",
        {},
        "needs_review",
    ),
    (
        "Glacier Bank of Canada (TSX: GLCR) declared a dividend of $1.00 per share payable on January 5, 2027 to shareholders of record on January 20, 2027.",
        {},
        "needs_review",
    ),
    (
        "Maple Leaf Rail Corp. (TSX: MAPL) announced the appointment of a new Chief Financial Officer, effective March 1, 2027.",
        {},
        "needs_review",
    ),
    (
        "Northern Lights Energy Inc. reported record fourth-quarter revenue of $1.2 billion and reaffirmed its 2027 guidance.",
        {},
        "needs_review",
    ),
    (
        "Cedar Ridge Timber Ltd. (TSXV: CDRT) announced a 1-for-3 share consolidation effective March 10, 2027 for holders of record on March 1, 2027.",
        {"action_type": "stock_split", "ticker": "CDRT"},
        "needs_review",
    ),
    (
        "Prairie Harvest Foods Ltd. (TSX: PRRI) will hold its annual general meeting on May 12, 2027 for shareholders of record on March 31, 2027.",
        {},
        "needs_review",
    ),
    (
        "Atlantic Tide Shipping Inc. (TSXV: TIDE) announced a normal course issuer bid to buy back up to 5% of its shares between February 1, 2027 and January 31, 2028.",
        {},
        "needs_review",
    ),
]

out = Path(__file__).with_name("golden_notices.jsonl")
with out.open("w") as f:
    for i, (text, expected, status) in enumerate(CASES, 1):
        f.write(json.dumps({"id": f"n{i:02d}", "text": text, "expected": expected, "expected_status": status}) + "\n")
print(f"wrote {len(CASES)} cases to {out}")
