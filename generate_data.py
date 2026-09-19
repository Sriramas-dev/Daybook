"""Deterministic sample data with controlled errors."""
import csv, random
from datetime import date, timedelta
from pathlib import Path

def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)

def generate(folder: Path):
    rng = random.Random(42); folder.mkdir(parents=True, exist_ok=True)
    named = [("Malabar Industrial Components","Kochi"),("Deccan Precision Works","Bengaluru"),("Western Packaging Co.","Pune")]
    suppliers = []
    for i in range(1, 101):
        name, city = named[i-1] if i <= 3 else (f"Sample Supplier {i:03d}", rng.choice(["Chennai","Mysuru","Pune"]))
        suppliers.append(dict(supplier_id=f"SUP-{i:03d}", supplier_name=name, city=city,
                              payment_terms_days=30 if i <= 3 else rng.choice([15,30,45,60])))
    examples = {1842:(0,date(2026,2,2),"124800.00"), 1843:(1,date(2026,2,10),"86450.00"), 1844:(2,date(2026,2,20),"42600.00")}
    bad = dict(zip(rng.sample(range(1,1800), 160), ["supplier_id","amount","date","negative"]*40))
    unknown = set(rng.sample(range(2000,5000), 40))
    invoices, payments = [], []
    def pay(inv, when, paise, supplier=None):
        payments.append(dict(payment_id=f"PAY-{len(payments)+1:05d}", invoice_id=inv, supplier_id=supplier,
            payment_date=when.isoformat(), payment_amount=f"{paise//100}.{paise%100:02d}", payment_method=rng.choice(["NEFT","RTGS","IMPS"])))
    for n in range(1, 5001):
        s = rng.choice(suppliers); day = date(2025,4,1)+timedelta(rng.randrange(365)); paise = rng.randrange(500000, 25000000)
        if n in examples:
            index, day, text = examples[n]; s = suppliers[index]; paise = int(text.replace(".",""))
        inv = dict(invoice_id=f"INV-{day.year}-{n:05d}", supplier_id=s["supplier_id"], invoice_date=day.isoformat(),
            due_date=(day+timedelta(s["payment_terms_days"])).isoformat(), invoice_amount=f"{paise//100}.{paise%100:02d}",
            department=rng.choice(["Manufacturing","Procurement","Logistics","Engineering"]))
        invoices.append(inv)
        fault = bad.get(n)
        if fault == "supplier_id": inv["supplier_id"] = ""
        if fault == "amount": inv["invoice_amount"] = ""
        if fault == "date": inv["invoice_date"] = "2025-13-40"
        if fault == "negative": inv["invoice_amount"] = "-500.00"
        if n in unknown: inv["supplier_id"] = "SUP-999"
        if fault or n in unknown or n in examples: continue
        r, when = rng.random(), day+timedelta(rng.randrange(5,60))
        if r < .60:
            first = paise//2 if r < .15 else paise
            pay(inv["invoice_id"], when, first, s["supplier_id"])
            if first < paise: pay(inv["invoice_id"], when+timedelta(7), paise-first, s["supplier_id"])
        elif r < .75: pay(inv["invoice_id"], when, paise//3, s["supplier_id"])
        elif r < .77: pay(inv["invoice_id"], when, paise+245000, s["supplier_id"])
    for p in rng.sample(payments, 40): p["supplier_id"] = "SUP-001" if p["supplier_id"] != "SUP-001" else "SUP-002"
    for i in range(40): pay(f"INV-MISSING-{i}", date(2026,1,15), 100000+i, "SUP-004")
    invoices += [dict(x) for x in rng.sample(invoices[2000:], 60)]
    payments += [dict(x) for x in rng.sample(payments, 60)]
    for name, rows in [("suppliers",suppliers),("invoices",invoices),("payments",payments)]:
        write(folder/f"{name}.csv", rows)
