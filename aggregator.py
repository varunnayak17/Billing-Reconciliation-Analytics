import os
import pandas as pd

def load_bills_from_folder(folder_path="sample_bills"):
    frames = []
    for fname in sorted(os.listdir(folder_path)):
        if fname.endswith(".csv"):
            df = pd.read_csv(os.path.join(folder_path, fname))
            df["source_file"] = fname
            df["source_row"] = df.index + 2  # +2 accounts for 1-based index + header
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

def load_bills_from_uploads(file_storage_list):
    frames = []
    for f in file_storage_list:
        if f.filename.endswith(".csv"):
            df = pd.read_csv(f)
            df["source_file"] = f.filename
            df["source_row"] = df.index + 2
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

def audit_bills(df):
    issues = []
    if df.empty:
        return issues

    # 1. Missing customer name
    missing_cust = df[df["customer_name"].isna() | (df["customer_name"].astype(str).str.strip() == "")]
    for _, r in missing_cust.iterrows():
        issues.append({
            "file": r["source_file"], "row": int(r["source_row"]), "invoice_id": r["invoice_id"],
            "type": "Missing Field", "auto_fixable": True,
            "detail": "Missing customer_name (will set to 'Unknown Customer')"
        })

    # 2. Negative or zero qty / price
    bad_nums = df[(df["qty"] <= 0) | (df["unit_price"] <= 0)]
    for _, r in bad_nums.iterrows():
        issues.append({
            "file": r["source_file"], "row": int(r["source_row"]), "invoice_id": r["invoice_id"],
            "type": "Negative/Zero Value", "auto_fixable": True,
            "detail": f"Invalid qty ({r['qty']}) or unit_price ({r['unit_price']}) — will convert to positive"
        })

    # 3. Line math check
    expected_line = (df["qty"] * df["unit_price"]).round(2)
    math_err = df[df["line_total"].round(2) != expected_line]
    for idx, r in math_err.iterrows():
        issues.append({
            "file": r["source_file"], "row": int(r["source_row"]), "invoice_id": r["invoice_id"],
            "type": "Line Math Error", "auto_fixable": True,
            "detail": f"line_total is {r['line_total']}, expected {expected_line.loc[idx]}"
        })

    # 4. Due date before invoice date
    inv_dt = pd.to_datetime(df["invoice_date"], errors="coerce")
    due_dt = pd.to_datetime(df["due_date"], errors="coerce")
    bad_dates = df[due_dt < inv_dt]
    for _, r in bad_dates.drop_duplicates(subset=["source_file", "invoice_id"]).iterrows():
        issues.append({
            "file": r["source_file"], "row": int(r["source_row"]), "invoice_id": r["invoice_id"],
            "type": "Date Logic Error", "auto_fixable": True,
            "detail": f"due_date ({r['due_date']}) is before invoice_date ({r['invoice_date']}) — will set +30 days"
        })

    # 5. Duplicate invoice IDs across different files
    inv_files = df.groupby("invoice_id")["source_file"].nunique()
    dup_ids = inv_files[inv_files > 1].index.tolist()
    for dup_id in dup_ids:
        files = df[df["invoice_id"] == dup_id]["source_file"].unique().tolist()
        issues.append({
            "file": ", ".join(files), "row": "-", "invoice_id": dup_id,
            "type": "Duplicate Invoice ID", "auto_fixable": True,
            "detail": f"Invoice {dup_id} appears in multiple files — will keep first file only"
        })

    # 6. Invoice total mismatch
    for (fname, inv_id), grp in df.groupby(["source_file", "invoice_id"]):
        calc_total = round(grp["line_total"].sum() * (1 + grp["tax_rate"].iloc[0]), 2)
        stated_total = round(grp["invoice_total"].iloc[0], 2)
        if abs(calc_total - stated_total) > 0.01:
            issues.append({
                "file": fname, "row": int(grp["source_row"].iloc[0]), "invoice_id": inv_id,
                "type": "Invoice Total Mismatch", "auto_fixable": True,
                "detail": f"invoice_total is {stated_total}, expected {calc_total}"
            })

    return issues

def fix_bills(df):
    fixed = df.copy()

    # 1. Drop duplicate invoice_ids from later files
    first_file = fixed.groupby("invoice_id")["source_file"].transform("first")
    fixed = fixed[fixed["source_file"] == first_file].copy()

    # 2. Fill missing customer names
    fixed["customer_name"] = fixed["customer_name"].fillna("").astype(str).str.strip()
    fixed.loc[fixed["customer_name"] == "", "customer_name"] = "Unknown Customer"

    # 3. Fix negative qty/price
    fixed["qty"] = fixed["qty"].abs().replace(0, 1)
    fixed["unit_price"] = fixed["unit_price"].abs()

    # 4. Recalculate line_total
    fixed["line_total"] = (fixed["qty"] * fixed["unit_price"]).round(2)

    # 5. Fix due_date < invoice_date
    inv_dt = pd.to_datetime(fixed["invoice_date"], errors="coerce")
    due_dt = pd.to_datetime(fixed["due_date"], errors="coerce")
    mask_date = due_dt < inv_dt
    fixed.loc[mask_date, "due_date"] = (inv_dt[mask_date] + pd.Timedelta(days=30)).dt.strftime("%Y-%m-%d")

    # 6. Recalculate invoice_total per invoice
    inv_totals = fixed.groupby("invoice_id").apply(
        lambda g: round(g["line_total"].sum() * (1 + g["tax_rate"].iloc[0]), 2),
        include_groups=False
    )
    fixed["invoice_total"] = fixed["invoice_id"].map(inv_totals)

    return fixed

def build_summaries(df):
    inv_df = df.drop_duplicates(subset=["invoice_id"]).copy()
    inv_df["invoice_date"] = pd.to_datetime(inv_df["invoice_date"])

    # Weekly summary
    inv_df["week"] = inv_df["invoice_date"].dt.to_period("W").apply(lambda r: r.start_time.strftime("%Y-%m-%d"))
    weekly = inv_df.groupby("week").agg(
        invoices=("invoice_id", "count"),
        revenue=("invoice_total", "sum"),
        avg_bill=("invoice_total", "mean"),
    ).reset_index().sort_values("week")
    weekly["wow_growth_pct"] = (weekly["revenue"].pct_change() * 100).round(2).fillna(0)
    weekly["revenue"] = weekly["revenue"].round(2)
    weekly["avg_bill"] = weekly["avg_bill"].round(2)

    # Monthly summary
    inv_df["month"] = inv_df["invoice_date"].dt.strftime("%Y-%m")
    monthly = inv_df.groupby("month").agg(
        invoices=("invoice_id", "count"),
        customers=("customer_name", "nunique"),
        revenue=("invoice_total", "sum"),
        avg_bill=("invoice_total", "mean"),
    ).reset_index().sort_values("month")
    monthly["mom_growth_pct"] = (monthly["revenue"].pct_change() * 100).round(2).fillna(0)
    monthly["revenue"] = monthly["revenue"].round(2)
    monthly["avg_bill"] = monthly["avg_bill"].round(2)

    kpis = {
        "total_revenue": round(inv_df["invoice_total"].sum(), 2),
        "total_invoices": int(inv_df["invoice_id"].nunique()),
        "active_customers": int(inv_df["customer_name"].nunique()),
        "avg_invoice": round(inv_df["invoice_total"].mean(), 2) if not inv_df.empty else 0,
    }
    return weekly, monthly, kpis