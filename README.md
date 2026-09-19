# Daybook
Accounts payable reconciliation on sample data (Python, SQLite, Streamlit).

    py -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python pipeline.py --demo
    streamlit run app.py
    pytest -q

Flow: CSV → validation → SQLite (integer paise) → SQL reconciliation → Streamlit.
`python pipeline.py --input-dir data/raw --as-of 2026-03-31` processes existing files.
