CREATE TABLE IF NOT EXISTS suppliers(supplier_id TEXT PRIMARY KEY, supplier_name TEXT NOT NULL, city TEXT, payment_terms_days INTEGER);
CREATE TABLE IF NOT EXISTS invoices(invoice_id TEXT PRIMARY KEY, supplier_id TEXT NOT NULL REFERENCES suppliers, invoice_date TEXT NOT NULL,
 due_date TEXT NOT NULL, amount_paise INTEGER NOT NULL CHECK(amount_paise>0), department TEXT);
-- invoice_id has no foreign key: unmatched payments must be kept and investigated.
CREATE TABLE IF NOT EXISTS payments(payment_id TEXT PRIMARY KEY, invoice_id TEXT, supplier_id TEXT, payment_date TEXT NOT NULL,
 amount_paise INTEGER NOT NULL, method TEXT);
CREATE TABLE IF NOT EXISTS issues(source TEXT, row_no INTEGER, record_id TEXT, category TEXT, explanation TEXT, raw TEXT);
CREATE INDEX IF NOT EXISTS ix_pay_invoice ON payments(invoice_id, payment_date);
CREATE INDEX IF NOT EXISTS ix_inv_date ON invoices(invoice_date);
