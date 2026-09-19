"""Validate CSVs and load them in one transaction."""
import argparse, csv, json, sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from generate_data import generate
from reconciliation import reconcile, summarise, inr

ROOT = Path(__file__).parent
DB = ROOT/"data"/"daybook.db"

def to_paise(text):
    try: value = Decimal(text.strip())*100
    except InvalidOperation: raise ValueError("Amount is not a number")
    if not value.is_finite() or value <= 0 or value != value.to_integral_value():
        raise ValueError("Amount must be positive with at most two decimals")
    return int(value)

def read(folder, name, required):
    with (folder/f"{name}.csv").open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = [h.strip().lower() for h in reader.fieldnames or []]
        missing = set(required.split()) - set(headers)
        if missing: raise ValueError(f"{name}.csv is missing columns: {', '.join(sorted(missing))}")
        reader.fieldnames = headers
        return [(number, {k:(v or "").strip() for k,v in row.items() if k}) for number,row in enumerate(reader, 2)]

def run(folder=ROOT/"data"/"raw", db=DB):
    folder, db = Path(folder), Path(db); db.parent.mkdir(parents=True, exist_ok=True)
    suppliers = read(folder,"suppliers","supplier_id supplier_name city payment_terms_days")
    invoices = read(folder,"invoices","invoice_id supplier_id invoice_date due_date invoice_amount department")
    payments = read(folder,"payments","payment_id invoice_id supplier_id payment_date payment_amount payment_method")
    known = {r["supplier_id"] for _,r in suppliers}
    good = {"invoices": [], "payments": []}; issues = []
    for source, rows in [("invoices",invoices),("payments",payments)]:
        key, seen = source[:-1]+"_id", set()
        for number, r in rows:
            category = "Invalid value"
            try:
                needed = [key,"supplier_id"] + (["invoice_date","due_date","invoice_amount"] if source=="invoices" else ["payment_date","payment_amount","invoice_id"])
                if not all(r[n] for n in needed):
                    category = "Missing required field"; raise ValueError("A required field is empty")
                record_id = r[key].upper()
                if record_id in seen:
                    category = "Duplicate record"; raise ValueError("This ID already appeared in an earlier row")
                seen.add(record_id)
                supplier = r["supplier_id"].upper()
                if supplier not in known:
                    category = "Unknown supplier"; raise ValueError("Supplier is not in the supplier file")
                if source == "invoices":
                    good[source].append((record_id, supplier, date.fromisoformat(r["invoice_date"]).isoformat(),
                        date.fromisoformat(r["due_date"]).isoformat(), to_paise(r["invoice_amount"]), r["department"]))
                else:
                    good[source].append((record_id, r["invoice_id"].upper(), supplier,
                        date.fromisoformat(r["payment_date"]).isoformat(), to_paise(r["payment_amount"]), r["payment_method"]))
            except ValueError as error:
                issues.append((source, number, r[key], category, str(error), json.dumps(r)))
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript((ROOT/"schema.sql").read_text())
        with conn:  # any failure rolls back to the previous dataset
            for table in ["payments","invoices","suppliers","issues"]: conn.execute(f"DELETE FROM {table}")
            conn.executemany("INSERT INTO suppliers VALUES(?,?,?,?)",
                [(r["supplier_id"],r["supplier_name"],r["city"],int(r["payment_terms_days"])) for _,r in suppliers])
            conn.executemany("INSERT INTO invoices VALUES(?,?,?,?,?,?)", good["invoices"])
            conn.executemany("INSERT INTO payments VALUES(?,?,?,?,?,?)", good["payments"])
            conn.executemany("INSERT INTO issues VALUES(?,?,?,?,?,?)", issues)
    return {"invoices":len(good["invoices"]), "payments":len(good["payments"]), "rejected":len(issues)}

if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--demo", action="store_true"); args.add_argument("--input-dir", default=ROOT/"data"/"raw")
    args.add_argument("--as-of", default="2026-03-31", type=date.fromisoformat)
    a = args.parse_args()
    if a.demo: a.input_dir = ROOT/"data"/"raw"; generate(a.input_dir)
    print(run(a.input_dir))
    with closing(sqlite3.connect(DB)) as conn:
        for name, value in summarise(conn, a.as_of).items():
            print(name, value if name in ("invoice_count","agrees") else inr(value))
