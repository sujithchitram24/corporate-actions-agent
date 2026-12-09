"""Create the schema and load deterministic sample data.

Usage: python db/seed.py [DATABASE_URL]
"""

from __future__ import annotations

import os
import random
import sys
from datetime import date
from pathlib import Path

import psycopg

SECURITIES = [
    ("MAPL", "Maple Leaf Rail Corp."),
    ("NRTH", "Northern Lights Energy Inc."),
    ("GLCR", "Glacier Bank of Canada"),
    ("PRRI", "Prairie Harvest Foods Ltd."),
    ("TIDE", "Atlantic Tide Shipping Inc."),
]
PROVINCES = ["ON", "QC", "BC", "AB", "NS", "MB"]
FIRST = ["Avery", "Jordan", "Priya", "Liam", "Mei", "Noah", "Fatima", "Lucas", "Aisha", "Ethan"]
LAST = ["Singh", "Tremblay", "Chen", "MacDonald", "Patel", "Roy", "Nguyen", "Smith", "Khan", "Martin"]
RECORD_DATE = date(2027, 1, 15)
HOLDER_COUNT = 200


def seed(url: str) -> None:
    rng = random.Random(42)  # fixed seed so tests and evals are repeatable
    schema = (Path(__file__).parent / "schema.sql").read_text()
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(schema)
        for ticker, name in SECURITIES:
            cur.execute("INSERT INTO securities (ticker, issuer_name) VALUES (%s, %s)", (ticker, name))
        for i in range(HOLDER_COUNT):
            holder_name = f"{FIRST[i % 10]} {LAST[(i * 7) % 10]} #{i + 1:03d}"
            cur.execute(
                "INSERT INTO holders (name, province) VALUES (%s, %s)",
                (holder_name, PROVINCES[i % len(PROVINCES)]),
            )
        for holder_id in range(1, HOLDER_COUNT + 1):
            for security_id in range(1, len(SECURITIES) + 1):
                if rng.random() < 0.35:
                    shares = rng.choice([10, 25, 50, 75, 100, 150, 333, 500, 1000, 2500])
                    cur.execute(
                        "INSERT INTO positions (holder_id, security_id, as_of, shares) VALUES (%s, %s, %s, %s)",
                        (holder_id, security_id, RECORD_DATE, shares),
                    )
    print(f"Seeded {len(SECURITIES)} securities and {HOLDER_COUNT} holders into {url}")


if __name__ == "__main__":
    seed(
        sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DATABASE_URL", "postgresql://localhost/corporate_actions")
    )
