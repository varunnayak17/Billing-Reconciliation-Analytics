import io
import pandas as pd

def export_excel_report(cleaned_df, issues, weekly_df, monthly_df):
    output = io.BytesIO()
    issues_df = pd.DataFrame(issues) if issues else pd.DataFrame(columns=["file", "row", "invoice_id", "type", "detail"])

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        monthly_df.to_excel(writer, sheet_name="Monthly_Summary", index=False)
        weekly_df.to_excel(writer, sheet_name="Weekly_Summary", index=False)
        issues_df.to_excel(writer, sheet_name="Audit_Log", index=False)
        cleaned_df.to_excel(writer, sheet_name="Cleaned_Bills", index=False)

        wb = writer.book

        # Add Monthly Revenue Chart
        ws_m = writer.sheets["Monthly_Summary"]
        if len(monthly_df) > 0:
            chart_m = wb.add_chart({"type": "column"})
            chart_m.add_series({
                "name": "Monthly Revenue",
                "categories": ["Monthly_Summary", 1, 0, len(monthly_df), 0],
                "values": ["Monthly_Summary", 1, 3, len(monthly_df), 3],
            })
            chart_m.set_title({"name": "Monthly Revenue Growth"})
            ws_m.insert_chart("G2", chart_m)

        # Add Weekly Revenue Chart
        ws_w = writer.sheets["Weekly_Summary"]
        if len(weekly_df) > 0:
            chart_w = wb.add_chart({"type": "line"})
            chart_w.add_series({
                "name": "Weekly Revenue",
                "categories": ["Weekly_Summary", 1, 0, len(weekly_df), 0],
                "values": ["Weekly_Summary", 1, 2, len(weekly_df), 2],
            })
            chart_w.set_title({"name": "Weekly Revenue Trend"})
            ws_w.insert_chart("F2", chart_w)

    output.seek(0)
    return output