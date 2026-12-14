# Sepidar Read API — Developer Handoff

This guide covers the current read-only API for `Sepidar01`, the schema relationships verified from the supplied SQL Server metadata exports, and practical examples for a future web or mobile application.

## 1. Architecture and safety

```mermaid
flowchart LR
  App[Future app on Ubuntu] -->|HTTP :4000 + Bearer key| API[FastAPI on Windows]
  Browser[Dashboard in browser] -->|same-origin HTTP| API
  API -->|ODBC Driver 17 + Windows Integrated Auth| DB[(SQL Server .\\sepidar / Sepidar01)]
```

- The API process must run as a Windows user that can read Sepidar.
- SQL access uses Windows Integrated Authentication and sets `ApplicationIntent=ReadOnly`; the ODBC connection is opened with its read-only option.
- The API exposes `GET` routes only. It does not create, update, or delete database records or objects.
- Set a strong `SEPIDAR_API_KEY`; clients send it as `Authorization: Bearer <key>`. Do not place the key in public web or mobile source code. For a production app, store it server-side and call this API backend-to-backend.
- Restrict TCP 4000 in Windows Firewall to the Ubuntu server or trusted LAN/VPN. SQL Server remains local to Windows.
- `/health` and `/` do not require the key. Data endpoints do.

## 2. Database relationship map

The relationships below come from the supplied SQL Server foreign-key export. `A.column -> B.key` means A's foreign key points to B. The party detail code path matters: `ACC.DL.Code` is the code shown to users, while business documents commonly refer to `GNR.Party.PartyId`.

```mermaid
erDiagram
  DL ||--o{ PARTY : "DLId = DLRef"
  PARTY ||--o{ INVOICE : "PartyId = CustomerPartyRef"
  INVOICE ||--|{ INVOICE_ITEM : "InvoiceId = InvoiceRef"
  ITEM ||--o{ INVOICE_ITEM : "ItemID = ItemRef"
  RETURNED_INVOICE ||--o{ RETURNED_INVOICE_ITEM : "ReturnedInvoiceId = ReturnedInvoiceRef"
  ITEM ||--o{ RETURNED_INVOICE_ITEM : "ItemID = ItemRef"
  DL ||--o{ PURCHASE_INVOICE : "DLId = VendorDLRef / DLRef"
  PURCHASE_INVOICE ||--o{ PURCHASE_INVOICE_ITEM : "PurchaseInvoiceID = PurchaseInvoiceRef"
  ITEM ||--o{ PURCHASE_INVOICE_ITEM : "ItemID = ItemRef"
  DL ||--o{ INVENTORY_PURCHASE_INVOICE : "DLId = VendorDLRef"
  INVENTORY_PURCHASE_INVOICE ||--o{ INVENTORY_PURCHASE_INVOICE_ITEM : "ID = InventoryPurchaseInvoiceRef"
  ITEM ||--o{ INVENTORY_PURCHASE_INVOICE_ITEM : "ItemID = ItemRef"
  INVENTORY_RECEIPT ||--o{ INVENTORY_RECEIPT_ITEM : "ID = InventoryReceiptRef"
  ITEM ||--o{ INVENTORY_RECEIPT_ITEM : "ItemID = ItemRef"
  DL ||--o{ PAYMENT_HEADER : "DLId = DlRef"
  PAYMENT_HEADER ||--o{ PAYMENT_CHEQUE : "PaymentHeaderId = PaymentHeaderRef"
  PAYMENT_HEADER ||--o{ PAYMENT_DRAFT : "PaymentHeaderId = PaymentHeaderRef"
  DL ||--o{ RECEIPT_HEADER : "DLId = DlRef"
  RECEIPT_HEADER ||--o{ RECEIPT_CHEQUE : "ReceiptHeaderId = ReceiptHeaderRef"
  RECEIPT_HEADER ||--o{ RECEIPT_DRAFT : "ReceiptHeaderId = ReceiptHeaderRef"
  VOUCHER ||--o{ VOUCHER_ITEM : "VoucherId = VoucherRef"
  DL ||--o{ VOUCHER_ITEM : "DLId = DLRef"
  VOUCHER ||--o{ GL_VOUCHER_ITEM : "VoucherId = VoucherRef"
  VOUCHER ||--o{ DEBIT_CREDIT_NOTE : "VoucherId = VoucherRef"
  DEBIT_CREDIT_NOTE ||--o{ DEBIT_CREDIT_NOTE_ITEM : "ID = DebitCreditNoteRef"
  DL ||--o{ DEBIT_CREDIT_NOTE_ITEM : "DLId = DebitDLRef / CreditDLRef"
  PARTY ||--o{ PARTY_ACCOUNT_SETTLEMENT : "PartyId = PartyRef"
  PARTY_ACCOUNT_SETTLEMENT ||--o{ PARTY_ACCOUNT_SETTLEMENT_ITEM : "ID = PartyAccountSettlementRef"
  PARTY_SETTLEMENT ||--o{ PARTY_SETTLEMENT_ITEM : "ID = PartySettlementRef"
```

This is a map of important routes, not a complete ERD for all Sepidar modules. Optional references, non-FK business links, and other modules exist. Run [schema_review_clean.sql](schema_review_clean.sql) in SSMS with `Sepidar01` selected to refresh the full live column/PK and declared-FK lists. It reads SQL Server catalog metadata and makes no database changes.

### Key tables and joins

| Purpose | Header/table | Detail/table | Important links |
| --- | --- | --- | --- |
| Party identity and unique code | `ACC.DL` | `GNR.Party` | `Party.DLRef = DL.DLId`; use `DL.Code` as the external party code |
| Sales by item/model | `SLS.Invoice` | `SLS.InvoiceItem` | `InvoiceItem.InvoiceRef = Invoice.InvoiceId`; item via `InvoiceItem.ItemRef = INV.Item.ItemID`; customer via `Invoice.CustomerPartyRef = GNR.Party.PartyId` |
| Sales returns | `SLS.ReturnedInvoice` | `SLS.ReturnedInvoiceItem` | `ReturnedInvoiceItem.ReturnedInvoiceRef = ReturnedInvoice.ReturnedInvoiceId`; item via `ItemRef`; customer via `CustomerPartyRef` |
| Purchase invoices | `POM.PurchaseInvoice` | `POM.PurchaseInvoiceItem` | `PurchaseInvoiceItem.PurchaseInvoiceRef = PurchaseInvoice.PurchaseInvoiceID`; item via `ItemRef`; supplier uses `VendorDLRef` (`DLRef` is a distinct detail reference) |
| Inventory-linked purchase | `INV.InventoryPurchaseInvoice` | `INV.InventoryPurchaseInvoiceItem` | item row `InventoryPurchaseInvoiceRef` points to header; `ItemRef` points to `INV.Item`; supplier uses `VendorDLRef` |
| Goods receipts | `INV.InventoryReceipt` | `INV.InventoryReceiptItem` | line `InventoryReceiptRef` points to receipt; `ItemRef` points to `INV.Item`; `BasePurchaseInvoiceRef` can point to an inventory purchase invoice and import base ref to `POM.PurchaseInvoice` |
| Payments | `RPA.PaymentHeader` | `RPA.PaymentCheque`, `RPA.PaymentDraft` | children use `PaymentHeaderRef`; header `DlRef` points to `ACC.DL.DLId` |
| Receipts | `RPA.ReceiptHeader` | `RPA.ReceiptCheque`, `RPA.ReceiptDraft` | children use `ReceiptHeaderRef`; header `DlRef` points to `ACC.DL.DLId` |
| General ledger | `ACC.Voucher` | `ACC.VoucherItem`, `ACC.GLVoucherItem` | line `VoucherRef` points to `VoucherId`; voucher line `DLRef` can point to a detail code |
| Debit/credit notes | `GNR.DebitCreditNote` | `GNR.DebitCreditNoteItem` | item points to header; `DebitDLRef` and `CreditDLRef` each point to `ACC.DL.DLId` |
| Settlements | `RPA.PartyAccountSettlement`, `RPA.PartySettlement` | corresponding `...Item` tables | account settlement header points to `GNR.Party`; each item points to its header |

### Join examples

These are read-only SQL examples to explain the relationships. The HTTP API does **not** accept arbitrary SQL; use the exposed endpoints below. Check document status/date filters and validate accounting definitions before using these as report totals.

Find a party and its unique detail code:

```sql
SELECT d.Code, d.Title, p.PartyId, p.Name, p.LastName
FROM ACC.DL AS d
JOIN GNR.Party AS p ON p.DLRef = d.DLId
WHERE d.Code = '50253';
```

Sales invoice line example with customer and product identity:

```sql
SELECT i.Date, i.Number, d.Code AS customer_code,
       p.Name, p.LastName, item.Code AS item_code, item.Title AS item_title,
       ii.Quantity, ii.Price AS line_price
FROM SLS.Invoice AS i
JOIN GNR.Party AS p ON p.PartyId = i.CustomerPartyRef
JOIN ACC.DL AS d ON d.DLId = p.DLRef
JOIN SLS.InvoiceItem AS ii ON ii.InvoiceRef = i.InvoiceId
JOIN INV.Item AS item ON item.ItemID = ii.ItemRef
WHERE d.Code = '50253';
```

For net sales, apply returned invoices as negative sales and avoid counting both a document header total and its item totals. Sepidar's v2 party-balance endpoint calls Sepidar's own report routines and should be used for the party balance shown in the Sepidar report.

## 3. Party balance calculation verified against Sepidar

In the supplied screenshot, detail code `50253` mapped to `ACC.DL.DLId = 1389`, `GNR.Party.PartyId = 1630`, party «آقاي شيخ بهائي اصفهان». For Jalali `1405/01/01`–`1405/12/29` (Gregorian `2026-03-21`–`2027-03-20`) with received checks included:

| Component | Rials |
| --- | ---: |
| Customer | 6,497,320,000 |
| Supplier | 0 |
| Broker | 0 |
| Other | -323,490,000 |
| Petty cash | 0 |
| **Total (مانده کل)** | **6,173,830,000** |

`GET /api/v2/parties/{code}/balance` looks up the detail code and fiscal year, calls `GNR.fnGetPartyCustomerRemaining`, `GNR.fnGetPartyVendorRemaining`, `GNR.fnGetPartyBrokerRemaining`, and consumes `GNR.spReviewPartyRemainder` into a request-scoped table variable. `total_balance` is the sum of customer, supplier, broker, other, and petty-cash balances. No matching code returns 404; duplicate detail codes return 409. The selected date range must fit one fiscal year. `other_balance` is cumulative through `to_date` to match carried balances in Sepidar's summary. Keep this report calculation for account balances; do not reconstruct it by simply adding payments and invoices.

## 4. Run and connect

Start the API in PowerShell on the Windows SQL Server computer:

```powershell
cd D:\sepidar_read_api
$env:SEPIDAR_API_KEY = "put-a-long-random-secret-here"
$env:SEPIDAR_API_HOST = "0.0.0.0"
.\.python\python.exe .\app.py
```

Open the dashboard at `http://localhost:4000/`. Ubuntu uses `http://WINDOWS_HOST_OR_IP:4000/`. Allow inbound TCP 4000 only from the Ubuntu host in Windows Firewall. Store the same API key in Ubuntu's server-side secret store; do not expose port 4000 publicly.

| Environment setting | Default | Description |
| --- | --- | --- |
| `SEPIDAR_API_KEY` | unset (required) | Bearer key protecting data endpoints |
| `SEPIDAR_API_HOST` | `0.0.0.0` | Bind address; use `127.0.0.1` for local-only |
| `SEPIDAR_SQL_SERVER` | `lpc:.\sepidar` | Local SQL Server instance |
| `SEPIDAR_DATABASE` | `Sepidar01` | Database name |
| `SEPIDAR_ODBC_DRIVER` | `ODBC Driver 17 for SQL Server` | Installed SQL Server ODBC driver |
| `SEPIDAR_SYSTEM_CURRENCY_ID` | `1` | Base currency ID for Sepidar balance routine |

## 5. API reference and usage

Base URL: `http://WINDOWS_HOST_OR_IP:4000`. All responses are JSON except the dashboard HTML. Add this header to every `/api/...` request:

```http
Authorization: Bearer YOUR_API_KEY
```

| Method and path | Auth | Purpose |
| --- | --- | --- |
| `GET /health` | No | Process/database-name health; does not prove SQL connectivity |
| `GET /` | No | HTML dashboard |
| `GET /api/v1/datasets` | Yes | Dataset allowlist and SQL table mapping |
| `GET /api/v1/datasets/{dataset}/columns` | Yes | Column metadata for an allowed dataset |
| `GET /api/v1/datasets/{dataset}/rows?limit=100&offset=0` | Yes | Page raw rows; limit 1–1,000 |
| `GET /api/v1/datasets/{dataset}/aggregate?group_by=...&sum_column=...&limit=1000` | Yes | Sum one numeric field by one field in one table |
| `GET /api/v2/parties?role=customer&search=...&limit=100&offset=0` | Yes | Search by detail code, title, first or last name |
| `GET /api/v2/parties/{code}/balance?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD&include_received_checks=true` | Yes | Sepidar party balance components and total |

Dataset names: `sales-invoices`, `sales-invoice-items`, `sales-returns`, `sales-return-items`, `products`, `product-units`, `goods-receipts`, `goods-receipt-items`, `inventory-purchase-invoices`, `inventory-purchase-invoice-items`, `purchase-invoices`, `purchase-invoice-items`, `payment-headers`, `payment-cheques`, `payment-drafts`, `receipt-headers`, `receipt-cheques`, `receipt-drafts`, `party-settlements`, `party-settlement-items`, `party-account-settlements`, `party-account-settlement-items`, `debit-credit-notes`, `debit-credit-note-items`, `parties`, `detail-codes`, `vouchers`, `voucher-items`, `general-ledger-voucher-items`.

### cURL examples from Ubuntu

```bash
export SEPIDAR_API_KEY='your-secret'
BASE='http://WINDOWS_HOST_OR_IP:4000'

# Health and dataset list
curl -sS "$BASE/health"
curl -sS -H "Authorization: Bearer $SEPIDAR_API_KEY" "$BASE/api/v1/datasets"

# Search by Sepidar detail code
curl -sS -G -H "Authorization: Bearer $SEPIDAR_API_KEY" \
  --data-urlencode 'role=customer' --data-urlencode 'search=50253' \
  "$BASE/api/v2/parties"

# Balance (Gregorian ISO dates; the range must fit one fiscal year)
curl -sS -G -H "Authorization: Bearer $SEPIDAR_API_KEY" \
  --data-urlencode 'from_date=2026-03-21' \
  --data-urlencode 'to_date=2027-03-20' \
  --data-urlencode 'include_received_checks=true' \
  "$BASE/api/v2/parties/50253/balance"

# Inspect fields and fetch a page of sales invoice lines
curl -sS -H "Authorization: Bearer $SEPIDAR_API_KEY" \
  "$BASE/api/v1/datasets/sales-invoice-items/columns"
curl -sS -G -H "Authorization: Bearer $SEPIDAR_API_KEY" \
  --data-urlencode 'limit=100' --data-urlencode 'offset=0' \
  "$BASE/api/v1/datasets/sales-invoice-items/rows"
```

### Example response shapes

Party search (abbreviated):

```json
{
  "role": "customer", "limit": 100, "offset": 0, "count": 1,
  "parties": [{
    "detail_id": 1389, "code": "50253",
    "detail_title": "آقاي شيخ بهائي اصفهان", "party_id": 1630,
    "name": "آقاي شيخ بهائي", "last_name": "اصفهان",
    "is_customer": true, "is_supplier": false
  }]
}
```

Balance response (exact decimal strings):

```json
{
  "code": "50253", "detail_id": 1389,
  "title": "آقاي شيخ بهائي اصفهان", "fiscal_year": "1405",
  "from_date": "2026-03-21", "to_date": "2027-03-20",
  "include_received_checks": true,
  "balances": {
    "customer_balance": "6497320000.0000",
    "supplier_balance": "0.0000", "broker_balance": "0.0000",
    "other_balance": "-323490000.0000", "petty_cash_balance": "0.0000",
    "total_balance": "6173830000.0000"
  },
  "calculation": "customer + supplier + broker + other + petty_cash"
}
```

### Python client example

```python
import os
import requests

base_url = "http://WINDOWS_HOST_OR_IP:4000"
session = requests.Session()
session.headers["Authorization"] = f"Bearer {os.environ['SEPIDAR_API_KEY']}"
response = session.get(
    f"{base_url}/api/v2/parties/50253/balance",
    params={"from_date": "2026-03-21", "to_date": "2027-03-20",
            "include_received_checks": "true"},
    timeout=30,
)
response.raise_for_status()
data = response.json()
print(data["title"], data["balances"]["total_balance"], "rial")
```

## 6. Pagination, amounts, errors, and current limits

- Use `limit` and `offset` for table and party lists. Dataset rows are capped at 1,000 per request; party lists are capped at 1,000. Walk offsets until a page returns fewer rows than requested. Raw dataset ordering is not defined, so offsets may shift as production data changes.
- The raw rows endpoint returns all columns from the selected allowlisted table and has no date, customer, supplier, or status filter. The aggregate endpoint only aggregates one table at a time; it does not join headers and line tables.
- `Decimal` numbers are serialized as JSON strings to preserve precision. Parse them with decimal types (Python `Decimal`, Java `BigDecimal`, or a JavaScript decimal library), not binary floating point. The example is in rial; some table columns may be foreign currency.
- Balance dates are Gregorian ISO dates. Convert Jalali dates in the client before making the request. Both dates must fit one Sepidar fiscal year.
- Typical errors: 401 missing bearer key; 403 wrong key; 404 unknown dataset or party; 400 invalid date/fiscal-year range or aggregate columns; 409 duplicate detail code; 503 missing API key or SQL/report failure.
- `/health` only confirms that HTTP responds. It does not open a database connection. A protected dataset or party endpoint must succeed to verify SQL access.
- Sales, purchases, supplier receipt details, and payment/receipt rows are currently raw datasets. Purpose-built date-filtered sales-by-model or payment-history routes are not implemented. A future app needing these efficiently should add narrowly scoped, parameterized read-only endpoints in `app.py` rather than download entire tables. Keep party balances on the existing Sepidar routine-backed endpoint.

## 7. Project files

- `app.py` — FastAPI implementation and dataset allowlist.
- `index.html` — browser dashboard.
- `schema_review_clean.sql` — read-only SQL Server metadata query for columns, primary keys, and foreign keys.
- `README.md` — install/run overview.
- `DEVELOPER_GUIDE.md` — this handoff guide.
