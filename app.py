import sqlite3
from contextlib import closing
from datetime import date
import pandas as pd
import plotly.express as px
import streamlit as st
from generate_data import generate
from pipeline import DB, ROOT, run
from reconciliation import PAYMENTS, inr, query, reconcile, summarise

st.set_page_config(page_title="Daybook", layout="wide")

def refresh():
    try:
        if not (ROOT/"data"/"raw"/"invoices.csv").exists(): generate(ROOT/"data"/"raw")
        run()
    except (OSError, ValueError, sqlite3.Error) as error:
        st.error(f"The refresh could not be completed. Your previous data is still available. {error}")

def table(rows, name):
    if not rows: return st.info("No records match these filters.")
    frame = pd.DataFrame(rows)
    money = [c for c in ("amount","paid","outstanding","overpayment") if c in frame]
    view = frame.copy()
    for c in money: view[c] = view[c]/100  # display and export only
    st.dataframe(view, hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(f"{c.title()} (₹)", format="%.2f") for c in money})
    # Neutralise spreadsheet formulas in imported text.
    safe = view.map(lambda v: "'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v)
    st.download_button("Download CSV", safe.to_csv(index=False), f"{name}.csv", "text/csv")

st.sidebar.title("Daybook")
st.sidebar.caption("Accounts payable · Sample data")
page = st.sidebar.radio("Page", ["Overview","Invoices","Payments","Reconciliation","Exceptions"], label_visibility="collapsed")
as_of = st.sidebar.date_input("Reporting date", date(2026,3,31))
if st.sidebar.button("Refresh data"): refresh()
st.title(page)
st.caption(f"Accounts payable as of {as_of:%d %b %Y}")
if not DB.exists():
    st.info("Load sample data to get started.")
    if st.button("Load sample data"): refresh(); st.rerun()
    st.stop()

with closing(sqlite3.connect(DB)) as conn:
    rows, totals = reconcile(conn, as_of), summarise(conn, as_of)
    payments = query(conn, PAYMENTS, as_of)
    issues = pd.read_sql("SELECT source,row_no,record_id,category,explanation,raw FROM issues", conn)

if page in ("Overview","Reconciliation"):
    for column, (label, key) in zip(st.columns(4), [("Total invoiced","invoiced"),("Matched payments","matched"),("Outstanding","outstanding"),("Overdue","overdue")]):
        column.metric(label, inr(totals[key]))

if page == "Overview" and rows:
    order = ["Current","1–30","31–60","61–90","90+"]
    ages = [{"Days overdue":a, "Outstanding (₹)":sum(r["outstanding"] for r in rows if r["ageing"]==a)/100,
             "Invoices":sum(1 for r in rows if r["ageing"]==a and r["outstanding"])} for a in order]
    st.subheader("Outstanding by age")
    st.plotly_chart(px.bar(ages, x="Outstanding (₹)", y="Days overdue", orientation="h", hover_data=["Invoices"],
                           color_discrete_sequence=["#24543F"], category_orders={"Days overdue":order}))
    st.subheader("Needs review: largest overdue balances")
    table(sorted([r for r in rows if r["days_overdue"]], key=lambda r:-r["outstanding"])[:15], "needs_review")
elif page == "Invoices":
    text = st.text_input("Search invoice ID or supplier").lower()
    statuses = st.multiselect("Payment status", ["Unpaid","Partially paid","Fully paid","Overpaid"])
    overdue = st.checkbox("Overdue only")
    shown = [r for r in rows if text in (r["invoice_id"]+r["supplier_name"]).lower()
             and (not statuses or r["status"] in statuses) and (not overdue or r["days_overdue"])]
    table(shown, "invoices")
    if shown:
        chosen = st.selectbox("Invoice details", [r["invoice_id"] for r in shown])
        st.write("Payments recorded against this invoice")
        table([p for p in payments if p["invoice_id"]==chosen], chosen)
elif page == "Payments":
    status = st.multiselect("Matching status", sorted({p["status"] for p in payments}))
    table([p for p in payments if not status or p["status"] in status], "payments")
elif page == "Reconciliation":
    if totals["agrees"]: st.success("Balances agree")
    else: st.error(f"Difference: {inr(totals['invoiced']+totals['overpaid']-totals['matched']-totals['outstanding'])}")
    st.write(f"Overpayments: {inr(totals['overpaid'])}")
    table(rows, "reconciliation")
elif page == "Exceptions":
    st.subheader("Financial")
    st.write("Overpaid invoices: confirm against the purchase order.")
    table([r for r in rows if r["overpayment"]], "overpayments")
    st.write("Unmatched or mismatched payments: confirm the supplier and invoice reference.")
    table([p for p in payments if p["status"] in ("Unmatched","Supplier mismatch")], "payment_exceptions")
    st.subheader("Data quality (all loaded records)")
    table(issues.to_dict("records"), "data_quality")
