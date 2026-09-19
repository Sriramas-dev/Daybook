import sqlite3, sys
from datetime import date
from pathlib import Path
import pytest
ROOT = Path(__file__).parents[1]; sys.path.insert(0, str(ROOT))
from generate_data import generate
from pipeline import run, to_paise
from reconciliation import ageing, inr, reconcile, summarise

def fixture_db():
    conn = sqlite3.connect(":memory:"); conn.executescript((ROOT/"schema.sql").read_text())
    conn.execute("INSERT INTO suppliers VALUES('S','Test','Pune',30)")
    for name, amount in [("A",1000000),("B",2000000),("C",1500000),("D",800000)]:
        conn.execute("INSERT INTO invoices VALUES(?,'S','2026-01-01','2026-01-31',?,'x')", (name,amount))
    for n,(inv,amount) in enumerate([("A",400000),("A",600000),("B",600000),("B",400000),("C",1700000)]):
        conn.execute("INSERT INTO payments VALUES(?,?,'S','2026-02-01',?,'NEFT')", (str(n),inv,amount))
    return conn

def test_mandatory_examples():
    conn = fixture_db(); rows = reconcile(conn, date(2026,3,31))
    assert [r["status"] for r in rows] == ["Fully paid","Partially paid","Overpaid","Unpaid"]
    assert rows[3]["days_overdue"] == 59
    t = summarise(conn, date(2026,3,31))
    assert (t["invoiced"],t["matched"],t["outstanding"],t["overpaid"],t["agrees"]) == (5300000,3700000,1800000,200000,True)

def test_due_today_and_future_payments():
    rows = reconcile(fixture_db(), date(2026,1,31))
    assert all(r["paid"]==0 and r["days_overdue"]==0 for r in rows)

def test_ageing_money_and_format():
    assert [ageing(d) for d in (0,1,30,31,60,61,90,91)] == ["Current","1–30","1–30","31–60","31–60","61–90","61–90","90+"]
    assert to_paise("124800.00") == 12480000 and inr(124590050) == "₹12,45,900.50"
    for bad in ["-1","abc","NaN","1.005"]:
        with pytest.raises(ValueError): to_paise(bad)

def test_pipeline_repeat_and_rollback(tmp_path):
    generate(tmp_path); db = tmp_path/"t.db"
    assert run(tmp_path, db) == run(tmp_path, db)
    count = lambda: sqlite3.connect(db).execute("SELECT COUNT(*), SUM(amount_paise) FROM invoices").fetchone()
    before = count()
    file = tmp_path/"suppliers.csv"; file.write_text(file.read_text()+file.read_text().splitlines()[1]+"\n")
    with pytest.raises(sqlite3.IntegrityError): run(tmp_path, db)
    assert count() == before

def test_every_page_renders():
    from streamlit.testing.v1 import AppTest
    run_app = AppTest.from_file(str(ROOT/"app.py"), default_timeout=60)
    run_app.run()
    for page in ["Overview","Invoices","Payments","Reconciliation","Exceptions"]:
        run_app.sidebar.radio[0].set_value(page).run()
        assert not run_app.exception
