import os
import random
from datetime import datetime, timedelta
import pandas as pd

os.makedirs("sample_bills", exist_ok=True)

customers = ["Acme Corp", "BluePeak Logistics", "Crestline Retail", "Delta Motors", "Evergreen Tech"]
items = [
    ("Cloud Hosting", 1500),
    ("Data Pipeline Setup", 4000),
    ("Analytics Retainer", 2500),
    ("API Integration", 3200),
    ("Support Hours", 800),
]

start_date = datetime(2026, 9, 1)

for i in range(1, 26):
    inv_id = f"INV-2026-{i:03d}"
    # Intentional duplicate on bill #10
    if i == 10:
        inv_id = "INV-2026-009"

    inv_date = start_date + timedelta(days=random.randint(0, 85))
    due_date = inv_date + timedelta(days=30)

    # Intentional due date before invoice date on bill #7
    if i == 7:
        due_date = inv_date - timedelta(days=5)

    customer = random.choice(customers)
    # Intentional missing customer on bill #15
    if i == 15:
        customer = ""

    rows = []
    num_lines = random.randint(2, 4)
    line_sum = 0

    for _ in range(num_lines):
        desc, price = random.choice(items)
        qty = random.randint(1, 5)
        line_total = qty * price

        # Intentional line math error on bill #3 and #18
        if i in (3, 18) and len(rows) == 0:
            line_total += 450

        # Intentional negative quantity on bill #22
        if i == 22 and len(rows) == 0:
            qty = -2
            line_total = qty * price

        line_sum += line_total
        rows.append({
            "invoice_id": inv_id,
            "customer_name": customer,
            "invoice_date": inv_date.strftime("%Y-%m-%d"),
            "due_date": due_date.strftime("%Y-%m-%d"),
            "item": desc,
            "qty": qty,
            "unit_price": price,
            "line_total": line_total,
            "tax_rate": 0.18,
            "invoice_total": round(line_sum * 1.18, 2),
        })

    # Set consistent invoice_total across all rows of the invoice
    final_total = round(line_sum * 1.18, 2)
    # Intentional invoice total mismatch on bill #12
    if i == 12:
        final_total += 1200

    for r in rows:
        r["invoice_total"] = final_total

    pd.DataFrame(rows).to_csv(f"sample_bills/bill_{i:02d}.csv", index=False)

print("Generated 25 sample bills in ./sample_bills/")