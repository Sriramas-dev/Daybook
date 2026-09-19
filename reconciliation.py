"""As-of reconciliation. All money is integer paise."""
from datetime import date

# Payments are aggregated per invoice BEFORE the join, so invoice totals cannot multiply.
SQL = """
WITH paid AS (
  SELECT p.invoice_id, SUM(p.amount_paise) AS paid
  FROM payments p JOIN invoices i ON i.invoice_id=p.invoice_id AND i.supplier_id=p.supplier_id
  WHERE p.payment_date <= :as_of AND i.invoice_date <= :as_of GROUP BY p.invoice_id)
SELECT i.invoice_id, s.supplier_name, i.invoice_date, i.due_date, i.department,
  i.amount_paise AS amount, COALESCE(paid.paid,0) AS paid,
  MAX(i.amount_paise-COALESCE(paid.paid,0),0) AS outstanding,
  MAX(COALESCE(paid.paid,0)-i.amount_paise,0) AS overpayment
FROM invoices i JOIN suppliers s USING(supplier_id) LEFT JOIN paid USING(invoice_id)
WHERE i.invoice_date <= :as_of ORDER BY i.invoice_id
"""
PAYMENTS = """
SELECT p.payment_id, p.invoice_id, p.supplier_id, p.payment_date, p.method, p.amount_paise AS amount,
  CASE WHEN i.invoice_id IS NULL THEN 'Unmatched' WHEN i.supplier_id<>p.supplier_id THEN 'Supplier mismatch'
       WHEN i.invoice_date > :as_of THEN 'Invoice dated later' ELSE 'Matched' END AS status
FROM payments p LEFT JOIN invoices i USING(invoice_id) WHERE p.payment_date <= :as_of ORDER BY p.payment_id
"""

def query(conn, sql, as_of):
    cursor = conn.execute(sql, {"as_of": as_of.isoformat()})
    names = [c[0] for c in cursor.description]
    return [dict(zip(names,row)) for row in cursor]

def ageing(days):
    if days <= 0: return "Current"
    if days <= 30: return "1–30"
    if days <= 60: return "31–60"
    return "61–90" if days <= 90 else "90+"

def reconcile(conn, as_of: date):
    rows = query(conn, SQL, as_of)
    for r in rows:
        r["status"] = ("Unpaid" if r["paid"]==0 else "Partially paid" if r["paid"]<r["amount"]
                       else "Fully paid" if r["paid"]==r["amount"] else "Overpaid")
        late = (as_of-date.fromisoformat(r["due_date"])).days
        r["days_overdue"] = late if r["outstanding"] and late > 0 else 0
        r["ageing"] = ageing(r["days_overdue"])
    return rows

def summarise(conn, as_of):
    rows = reconcile(conn, as_of)
    total = {k: sum(r[k] for r in rows) for k in ("amount","outstanding","overpayment")}
    # Taken from the payment register, independently of the invoice rows, so the check can fail.
    matched = sum(p["amount"] for p in query(conn, PAYMENTS, as_of) if p["status"]=="Matched")
    return {"invoice_count": len(rows), "invoiced": total["amount"], "matched": matched,
            "outstanding": total["outstanding"], "overpaid": total["overpayment"],
            "overdue": sum(r["outstanding"] for r in rows if r["days_overdue"]),
            "agrees": total["amount"]+total["overpayment"] == matched+total["outstanding"]}

def inr(paise):
    sign, paise = "-" if paise < 0 else "", abs(paise)
    rupees = str(paise//100); head, tail = rupees[:-3], rupees[-3:]
    groups = []
    while head: groups.insert(0, head[-2:]); head = head[:-2]
    return f"{sign}₹{','.join(groups+[tail])}.{paise%100:02d}"
