Invoice Audit & Growth

A small Flask app that loads CSV invoices, flags billing errors, fixes them in one click, shows revenue trends and exports a cleaned Excel report.

Features
Upload several CSV bills at once (file picker or drag and drop), or load the sample set
Audit for line math errors, total mismatches, duplicate IDs, date errors, missing customer names and zero or negative values
One-click fix for the detected issues
Data health score, revenue KPIs, and monthly and weekly growth charts
Excel export with summaries, charts, audit log and cleaned data
Project structure
.
├── app.py              # Flask routes and dashboard UI
├── aggregator.py       # Loading, auditing, fixing and summaries
├── exporter.py         # Excel report
├── generate_bills.py   # Sample data generator
└── sample_bills/       # Created by the generator
Setup

Requires Python 3 and pandas 2.2 or newer.

bash
pip install flask "pandas>=2.2" xlsxwriter
python generate_bills.py
python app.py

Run these from the project folder, then open http://127.0.0.1:5000.

The dashboard loads Chart.js and Google Fonts from CDNs, so charts need an internet connection.
<img width="1891" height="901" alt="image" src="https://github.com/user-attachments/assets/baae489f-8295-4396-8eb6-435f6490cd7b" />

Usage
Upload CSV files or click Load sample bills.
Review the issues, filtering by category if needed.
Click Fix all issues.
Click Download Excel report to get MBR_Cleaned_Report.xlsx.

Start over clears the loaded data.

CSV format

One row per line item. File names must end in lowercase .csv.

Column	Description
invoice_id	Invoice identifier, e.g. INV-2026-001
customer_name	Customer billed
invoice_date	YYYY-MM-DD
due_date	YYYY-MM-DD
item	Line item description
qty	Quantity
unit_price	Price per unit (₹)
line_total	qty × unit_price
tax_rate	Decimal, e.g. 0.18
invoice_total	Total including tax, repeated on each row
Audit rules
Check	Fix applied
Missing customer name	Set to Unknown Customer
Zero or negative qty or price	Take the absolute value; a zero qty becomes 1
line_total differs from qty × unit_price	Recalculated
Due date before invoice date	Due date set to invoice date + 30 days
Same invoice ID in different files	Only the first file's rows are kept
Invoice total differs from line items plus tax	Recalculated
Sample data

The generator creates 25 bills with 7 deliberate issues:
<img width="1885" height="796" alt="image" src="https://github.com/user-attachments/assets/b8371888-4a37-41c4-b1c7-d13105cf644e" />

Bill	Issue
3, 18	Line math error
7	Due date before invoice date
10	Reuses the ID of bill 9
12	Invoice total mismatch
15	Missing customer name
22	Negative quantity

Amounts, dates and customers are random, so totals change each time you regenerate.
<img width="1896" height="882" alt="image" src="https://github.com/user-attachments/assets/bad72a90-fb1a-43f6-a924-5af5dd94caab" />

Excel report
Sheet	Contents
Monthly_Summary	Revenue, invoices, customers, MoM growth and a column chart
Weekly_Summary	Revenue, invoices, WoW growth and a line chart
Audit_Log	Issues found before fixing
Cleaned_Bills	Corrected line items
Known limitations
Duplicate IDs can remove real revenue. A later file with a reused ID is dropped even if its contents differ. Summaries also count each ID only once before fixing.
"Verified" is not re-checked. The app does not audit the data again after fixing.
Limited validation. Missing columns or badly formatted values can cause errors or go unnoticed. Customer name is the only field checked for being blank.
Zero unit prices are flagged but stay zero after fixing.
Single user only. Data is held in memory, shared by all visitors and lost on restart.
Development use only. app.py runs with debug=True. Turn it off before deploying.
