# Sepidar read API

For application development, see the [developer handoff guide](DEVELOPER_GUIDE.md) for the verified relationship map, endpoint examples, balance calculation, and integration notes.

This service runs on the Windows computer that can already connect to SQL Server as the Windows user running the process. It listens on TCP port `4000` and uses Windows Integrated Authentication for SQL Server. It does not create or alter any database objects.

## Exposed datasets

Only the following tables are accessible:

| Dataset | SQL table | Purpose |
| --- | --- | --- |
| `sales-invoices` | `SLS.Invoice` | Sales invoice headers |
| `sales-invoice-items` | `SLS.InvoiceItem` | Sales quantities and line values |
| `sales-returns` | `SLS.ReturnedInvoice` | Sales return headers |
| `sales-return-items` | `SLS.ReturnedInvoiceItem` | Sales return quantities and line values |
| `products` | `INV.Item` | Product and model catalog |
| `product-units` | `INV.Unit` | Units |
| `goods-receipts` | `INV.InventoryReceipt` | Goods receipt headers |
| `goods-receipt-items` | `INV.InventoryReceiptItem` | Goods receipt lines |
| `inventory-purchase-invoices` | `INV.InventoryPurchaseInvoice` | Inventory-linked purchase invoices |
| `inventory-purchase-invoice-items` | `INV.InventoryPurchaseInvoiceItem` | Inventory-linked purchase invoice lines |
| `purchase-invoices` | `POM.PurchaseInvoice` | Purchase invoice headers |
| `purchase-invoice-items` | `POM.PurchaseInvoiceItem` | Purchase quantities and line values |
| `payment-headers` | `RPA.PaymentHeader` | Payment records |
| `payment-cheques` | `RPA.PaymentCheque` | Payment cheques |
| `payment-drafts` | `RPA.PaymentDraft` | Payment drafts |
| `receipt-headers` | `RPA.ReceiptHeader` | Receipt records |
| `receipt-cheques` | `RPA.ReceiptCheque` | Receipt cheques |
| `receipt-drafts` | `RPA.ReceiptDraft` | Receipt drafts |
| `party-settlements` | `RPA.PartySettlement` | Party settlements |
| `party-settlement-items` | `RPA.PartySettlementItem` | Settlement lines |
| `party-account-settlements` | `RPA.PartyAccountSettlement` | Party account settlements |
| `party-account-settlement-items` | `RPA.PartyAccountSettlementItem` | Party account settlement lines |
| `debit-credit-notes` | `GNR.DebitCreditNote` | Debit/credit note headers |
| `debit-credit-note-items` | `GNR.DebitCreditNoteItem` | Debit/credit note lines |
| `parties` | `GNR.Party` | Person/customer/supplier records |
| `detail-codes` | `ACC.DL` | Subsidiary (detail) account codes |
| `vouchers` | `ACC.Voucher` | Accounting voucher headers |
| `voucher-items` | `ACC.VoucherItem` | Accounting voucher lines |
| `general-ledger-voucher-items` | `ACC.GLVoucherItem` | General-ledger voucher lines |

The API exposes selected tables and, in v2, Sepidar's own party balance calculation. Sales by model, purchase records, supplier goods receipts, and payment/receipt headers are available as datasets while the report endpoints are expanded.

## Party codes and balance report

`ACC.DL.Code` is the party's unique detail code shown in Sepidar's «کد» column. For the supplied screenshot, code `50253` maps to detail ID `1389` and party ID `1630` («آقاي شيخ بهائي اصفهان»).

The v2 balance route calls Sepidar's read-only functions `GNR.fnGetPartyCustomerRemaining`, `GNR.fnGetPartyVendorRemaining`, and `GNR.fnGetPartyBrokerRemaining`, then uses `GNR.spReviewPartyRemainder` for the other and petty-cash factors. The `include_received_checks` option is passed into those routines. The report's total is the sum of customer, supplier, broker, other, and petty-cash balances. The other-account component is cumulative through the selected end date, including carried entries; customer/supplier/broker values use the selected date range and Sepidar's fiscal-year opening treatment.

This was reconciled against the screenshot for Jalali `1405/01/01` through `1405/12/29` (Gregorian `2026-03-21` through `2027-03-20`) with received checks included:

| Component | Amount (rial) |
| --- | ---: |
| Customer balance | 6,497,320,000 |
| Other balance | -323,490,000 |
| Supplier, broker, petty cash | 0 |
| **Total balance** | **6,173,830,000** |

The API takes ISO Gregorian date parameters and requires both dates to fit within one Sepidar fiscal year.

Run the included [schema_review.sql](schema_review.sql) in SSMS with `Sepidar01` selected to inspect the relevant columns, primary keys, and declared foreign keys. It returns column-level rows first and individual foreign-key column pairs second. It reads SQL Server catalog views only and does not change the database.

## Install and run on Windows

Python 3.14.11 and the API libraries are installed locally in `.python` for this project. The project uses the Microsoft ODBC Driver 17 for SQL Server already installed on this computer. Open PowerShell in this folder:

```powershell
$env:SEPIDAR_API_KEY = "replace-with-a-long-random-secret"
$env:SEPIDAR_API_HOST = "0.0.0.0"
.\.python\python.exe .\app.py
```

If dependencies need to be restored later, run `.\.python\python.exe -m pip install -r .\requirements.txt` from this folder.

The process must run as a Windows user that has read permission in `Sepidar01`. SSMS reports this instance is using local Shared Memory, so the API defaults to `SERVER=lpc:.\sepidar` and `DATABASE=Sepidar01`. This keeps SQL Server local to this computer; Ubuntu connects to the API on port 4000, not to SQL Server. Override these with `SEPIDAR_SQL_SERVER` and `SEPIDAR_DATABASE` if needed. The API refuses to serve data if `SEPIDAR_API_KEY` is not set. `SEPIDAR_SYSTEM_CURRENCY_ID` defaults to `1` for the report's base currency.

Allow inbound TCP port 4000 only from the Ubuntu server's IP in Windows Firewall. Keep the port private to the LAN/VPN; do not forward it directly to the public internet. Set the same API key in Ubuntu's secret store, not in source code or shell history.

## Endpoints

Open `http://WINDOWS_HOST_OR_IP:4000/` in a browser to use the HTML dashboard. It supports party search and balance lookup, dataset columns and row browsing, and grouped numeric totals. Enter the API key in the page; the key is kept in that browser tab's session storage and is not included in the HTML file.

All `/api/v1` routes require `Authorization: Bearer <API key>`.

- `GET /health` — process health check (no database data)
- `GET /api/v1/datasets` — exposed datasets
- `GET /api/v1/datasets/{dataset}/columns` — column names and SQL types
- `GET /api/v1/datasets/{dataset}/rows?limit=100&offset=0` — read rows; `limit` is capped at 1,000
- `GET /api/v1/datasets/{dataset}/aggregate?group_by=<column>&sum_column=<numeric-column>` — grouped sum, with both column names checked against SQL metadata
- `GET /api/v2/parties?role=customer&search=<text>&limit=100&offset=0` — customers keyed by their detail code; `role` can be `customer`, `supplier`, or `all`
- `GET /api/v2/parties/{code}/balance?from_date=2026-03-21&to_date=2027-03-20&include_received_checks=true` — Sepidar party balance components and total

Example from Ubuntu:

```bash
curl -H "Authorization: Bearer $SEPIDAR_API_KEY" \
  "http://WINDOWS_HOST_OR_IP:4000/api/v1/datasets/sales-invoice-items/columns"

curl -H "Authorization: Bearer $SEPIDAR_API_KEY" \
  "http://WINDOWS_HOST_OR_IP:4000/api/v2/parties/50253/balance?from_date=2026-03-21&to_date=2027-03-20&include_received_checks=true"
```

Financial `Decimal` values are returned as JSON strings to preserve precision. Convert them to a decimal type in the Ubuntu client rather than a binary float.
