"""Read-only HTTP API for selected Sepidar tables.

Run this service on the Windows computer hosting SQL Server. It uses Windows
Integrated Authentication and exposes only the explicitly listed tables.
"""

from __future__ import annotations

import hmac
import os
from contextlib import closing
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import pyodbc
from fastapi import Depends, FastAPI, HTTPException, Query, Security
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


DRIVER = os.getenv("SEPIDAR_ODBC_DRIVER", "ODBC Driver 17 for SQL Server")
SERVER = os.getenv("SEPIDAR_SQL_SERVER", r"lpc:.\sepidar")
DATABASE = os.getenv("SEPIDAR_DATABASE", "Sepidar01")
API_KEY = os.getenv("SEPIDAR_API_KEY", "")
SYSTEM_CURRENCY_ID = int(os.getenv("SEPIDAR_SYSTEM_CURRENCY_ID", "1"))

# Only these explicitly approved Sepidar business tables are exposed.
DATASETS: dict[str, dict[str, str]] = {
    "sales-invoices": {"category": "sales", "schema": "SLS", "table": "Invoice"},
    "sales-invoice-items": {"category": "sales", "schema": "SLS", "table": "InvoiceItem"},
    "sales-returns": {"category": "sales", "schema": "SLS", "table": "ReturnedInvoice"},
    "sales-return-items": {"category": "sales", "schema": "SLS", "table": "ReturnedInvoiceItem"},
    "products": {"category": "catalog", "schema": "INV", "table": "Item"},
    "product-units": {"category": "catalog", "schema": "INV", "table": "Unit"},
    "goods-receipts": {"category": "supplier-receipts", "schema": "INV", "table": "InventoryReceipt"},
    "goods-receipt-items": {"category": "supplier-receipts", "schema": "INV", "table": "InventoryReceiptItem"},
    "inventory-purchase-invoices": {"category": "supplier-receipts", "schema": "INV", "table": "InventoryPurchaseInvoice"},
    "inventory-purchase-invoice-items": {"category": "supplier-receipts", "schema": "INV", "table": "InventoryPurchaseInvoiceItem"},
    "purchase-invoices": {"category": "purchases", "schema": "POM", "table": "PurchaseInvoice"},
    "purchase-invoice-items": {"category": "purchases", "schema": "POM", "table": "PurchaseInvoiceItem"},
    "payment-headers": {"category": "payments", "schema": "RPA", "table": "PaymentHeader"},
    "payment-cheques": {"category": "payments", "schema": "RPA", "table": "PaymentCheque"},
    "payment-drafts": {"category": "payments", "schema": "RPA", "table": "PaymentDraft"},
    "receipt-headers": {"category": "payments", "schema": "RPA", "table": "ReceiptHeader"},
    "receipt-cheques": {"category": "payments", "schema": "RPA", "table": "ReceiptCheque"},
    "receipt-drafts": {"category": "payments", "schema": "RPA", "table": "ReceiptDraft"},
    "party-settlements": {"category": "payments", "schema": "RPA", "table": "PartySettlement"},
    "party-settlement-items": {"category": "payments", "schema": "RPA", "table": "PartySettlementItem"},
    "party-account-settlements": {"category": "payments", "schema": "RPA", "table": "PartyAccountSettlement"},
    "party-account-settlement-items": {"category": "payments", "schema": "RPA", "table": "PartyAccountSettlementItem"},
    "debit-credit-notes": {"category": "debit-credit-notes", "schema": "GNR", "table": "DebitCreditNote"},
    "debit-credit-note-items": {"category": "debit-credit-notes", "schema": "GNR", "table": "DebitCreditNoteItem"},
    "parties": {"category": "parties", "schema": "GNR", "table": "Party"},
    "detail-codes": {"category": "ledger", "schema": "ACC", "table": "DL"},
    "vouchers": {"category": "ledger", "schema": "ACC", "table": "Voucher"},
    "voucher-items": {"category": "ledger", "schema": "ACC", "table": "VoucherItem"},
    "general-ledger-voucher-items": {"category": "ledger", "schema": "ACC", "table": "GLVoucherItem"},
}

app = FastAPI(
    title="Sepidar Read API",
    version="2.0.0",
    description="Read-only access to selected Sepidar sales, purchase, item and payment tables.",
)
bearer = HTTPBearer(auto_error=False)
WEB_PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")


def require_api_key(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer),
) -> None:
    if not API_KEY:
        raise HTTPException(status_code=503, detail="API key is not configured on the server")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer API key required")
    if not hmac.compare_digest(credentials.credentials, API_KEY):
        raise HTTPException(status_code=403, detail="Invalid API key")


def connect() -> pyodbc.Connection:
    connection_string = (
        f"DRIVER={{{DRIVER}}};SERVER={SERVER};DATABASE={DATABASE};"
        "Trusted_Connection=yes;ApplicationIntent=ReadOnly;"
        "APP=SepidarReadOnlyAPI;"
    )
    try:
        return pyodbc.connect(connection_string, timeout=8, autocommit=True, readonly=True)
    except pyodbc.Error as exc:
        # Keep ODBC internals and connection details out of HTTP responses.
        raise HTTPException(status_code=503, detail="Could not connect to the configured SQL Server") from exc


def dataset_info(dataset: str) -> dict[str, str]:
    info = DATASETS.get(dataset)
    if info is None:
        raise HTTPException(status_code=404, detail="Dataset is not exposed by this API")
    return info


def quoted_table(info: dict[str, str]) -> str:
    return f"[{info['schema']}].[{info['table']}]"


def normalize(value: Any) -> Any:
    # Preserve monetary values exactly: Decimal values become JSON strings.
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, dict):
        return {key: normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(item) for item in value]
    return value


def records(cursor: pyodbc.Cursor) -> list[dict[str, Any]]:
    # Multi-statement SQL batches can expose intermediate non-row result sets.
    # Advance to the final SELECT before calling fetchall().
    while cursor.description is None:
        if not cursor.nextset():
            return []
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, (normalize(value) for value in row))) for row in cursor.fetchall()]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "database": DATABASE}


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(WEB_PAGE, media_type="text/html; charset=utf-8")


@app.get("/api/v1/datasets", dependencies=[Depends(require_api_key)])
def list_datasets() -> dict[str, Any]:
    return {"database": DATABASE, "datasets": DATASETS}


@app.get("/api/v1/datasets/{dataset}/columns", dependencies=[Depends(require_api_key)])
def list_columns(dataset: str) -> dict[str, Any]:
    info = dataset_info(dataset)
    sql = """
        SELECT c.column_id, c.name AS column_name, ty.name AS data_type,
               c.max_length, c.precision, c.scale, c.is_nullable, c.is_identity
        FROM sys.columns AS c
        JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
        JOIN sys.tables AS t ON t.object_id = c.object_id
        JOIN sys.schemas AS s ON s.schema_id = t.schema_id
        WHERE s.name = ? AND t.name = ?
        ORDER BY c.column_id;
    """
    with closing(connect()) as connection:
        cursor = connection.cursor()
        cursor.execute(sql, info["schema"], info["table"])
        columns = records(cursor)
    if not columns:
        raise HTTPException(status_code=404, detail="Configured table was not found")
    return {"dataset": dataset, "columns": columns}


@app.get("/api/v1/datasets/{dataset}/rows", dependencies=[Depends(require_api_key)])
def get_rows(
    dataset: str,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0, le=10_000_000),
) -> dict[str, Any]:
    info = dataset_info(dataset)
    sql = f"SELECT * FROM {quoted_table(info)} ORDER BY (SELECT NULL) OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;"
    with closing(connect()) as connection:
        cursor = connection.cursor()
        cursor.execute(sql, offset, limit)
        rows = records(cursor)
    return {"dataset": dataset, "limit": limit, "offset": offset, "count": len(rows), "rows": rows}


@app.get("/api/v1/datasets/{dataset}/aggregate", dependencies=[Depends(require_api_key)])
def aggregate_rows(
    dataset: str,
    group_by: str = Query(min_length=1, max_length=128),
    sum_column: str = Query(min_length=1, max_length=128),
    limit: int = Query(default=1000, ge=1, le=10000),
) -> dict[str, Any]:
    """Sum a numeric column by one field, after validating both against table metadata."""
    info = dataset_info(dataset)
    column_sql = """
        SELECT c.name, ty.name AS data_type
        FROM sys.columns AS c
        JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
        JOIN sys.tables AS t ON t.object_id = c.object_id
        JOIN sys.schemas AS s ON s.schema_id = t.schema_id
        WHERE s.name = ? AND t.name = ? AND c.name IN (?, ?);
    """
    with closing(connect()) as connection:
        cursor = connection.cursor()
        cursor.execute(column_sql, info["schema"], info["table"], group_by, sum_column)
        found = {row[0]: row[1] for row in cursor.fetchall()}
        if group_by not in found or sum_column not in found:
            raise HTTPException(status_code=400, detail="Unknown group_by or sum_column for this dataset")
        if found[sum_column].lower() not in {
            "tinyint", "smallint", "int", "bigint", "decimal", "numeric", "money", "smallmoney", "float", "real"
        }:
            raise HTTPException(status_code=400, detail="sum_column must be numeric")
        sql = (
            f"SELECT TOP (?) [{group_by}] AS [group], SUM([{sum_column}]) AS [total] "
            f"FROM {quoted_table(info)} GROUP BY [{group_by}] ORDER BY [group];"
        )
        cursor.execute(sql, limit)
        rows = records(cursor)
    return {"dataset": dataset, "group_by": group_by, "sum_column": sum_column, "groups": rows}


@app.get("/api/v2/parties", dependencies=[Depends(require_api_key)])
def list_parties(
    role: str = Query(default="customer", pattern="^(customer|supplier|all)$"),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0, le=10_000_000),
) -> dict[str, Any]:
    """List people by their ACC.DL.Code, the unique code shown by Sepidar."""
    role_filter = {
        "customer": "p.IsCustomer = 1",
        "supplier": "p.IsVendor = 1",
        "all": "1 = 1",
    }[role]
    sql = f"""
        SELECT d.DLId AS detail_id, d.Code AS code, d.Title AS detail_title,
               p.PartyId AS party_id, p.Name AS name, p.LastName AS last_name,
               p.IsCustomer AS is_customer, p.IsVendor AS is_supplier
        FROM [ACC].[DL] AS d
        CROSS APPLY (
            SELECT TOP (1) p.PartyId, p.Name, p.LastName, p.IsCustomer, p.IsVendor
            FROM [GNR].[Party] AS p
            WHERE p.DLRef = d.DLId AND {role_filter}
            ORDER BY p.PartyId
        ) AS p
        WHERE (? = '' OR d.Code LIKE ? OR d.Title LIKE ? OR p.Name LIKE ? OR p.LastName LIKE ?)
        ORDER BY d.Code, d.DLId, p.PartyId
        OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
    """
    pattern = f"%{search}%" if search else "%"
    with closing(connect()) as connection:
        cursor = connection.cursor()
        cursor.execute(sql, search or "", pattern, pattern, pattern, pattern, offset, limit)
        rows = records(cursor)
    return {"role": role, "limit": limit, "offset": offset, "count": len(rows), "parties": rows}


@app.get("/api/v2/parties/{party_code}/balance", dependencies=[Depends(require_api_key)])
def party_balance(
    party_code: str,
    from_date: date = Query(description="Gregorian date, inclusive (YYYY-MM-DD)"),
    to_date: date = Query(description="Gregorian date, inclusive (YYYY-MM-DD)"),
    include_received_checks: bool = True,
) -> dict[str, Any]:
    """Return Sepidar's customer/supplier/broker/other balances for a detail code.

    Role transactions and check treatment come from Sepidar's own read-only
    report routines. The other-account balance is cumulative through to_date,
    matching the party summary report's carried balance behavior.
    """
    if not party_code or len(party_code) > 40:
        raise HTTPException(status_code=400, detail="party_code must be 1 to 40 characters")
    if from_date > to_date:
        raise HTTPException(status_code=400, detail="from_date must not be later than to_date")

    with closing(connect()) as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT TOP (1) FiscalYearId, Title, StartDate, EndDate
            FROM FMK.FiscalYear
            WHERE StartDate <= ? AND EndDate >= ?
            ORDER BY StartDate DESC;
            """,
            from_date,
            to_date,
        )
        fiscal_year = cursor.fetchone()
        if fiscal_year is None:
            raise HTTPException(status_code=400, detail="The requested date range must fit within one Sepidar fiscal year")

        cursor.execute("SELECT DLId, Code, Title FROM ACC.DL WHERE Code = ?;", party_code)
        details = cursor.fetchall()
        if not details:
            raise HTTPException(status_code=404, detail="No detail code matched party_code")
        if len(details) > 1:
            raise HTTPException(status_code=409, detail="party_code is not unique in ACC.DL")
        detail_id, code, detail_title = details[0]

        # Sepidar's report stored procedure is read-only. The table variable is
        # scoped to this statement and receives only its returned rows.
        sql = """
            DECLARE @FromDate date = ?;
            DECLARE @ToDate date = ?;
            DECLARE @FiscalYearId int = ?;
            DECLARE @ContainsCheque bit = ?;
            DECLARE @PartyDLId int = ?;
            DECLARE @CustomerBalance decimal(38,4) = 0;
            DECLARE @SupplierBalance decimal(38,4) = 0;
            DECLARE @BrokerBalance decimal(38,4) = 0;

            SELECT @CustomerBalance = COALESCE(Remaining, 0)
            FROM GNR.fnGetPartyCustomerRemaining(@PartyDLId, @ContainsCheque, @FiscalYearId, @FromDate, @ToDate);
            SELECT @SupplierBalance = COALESCE(Remaining, 0)
            FROM GNR.fnGetPartyVendorRemaining(@PartyDLId, @ContainsCheque, @FiscalYearId, @FromDate, @ToDate);
            SELECT @BrokerBalance = COALESCE(Remaining, 0)
            FROM GNR.fnGetPartyBrokerRemaining(@PartyDLId, @ContainsCheque, @FiscalYearId, @FromDate, @ToDate);

            DECLARE @Rows TABLE (
                RecordType int, EntityID int, EntityItemID int,
                FiscalYearRef int NULL, Number int NULL, PartyRef int NULL,
                VoucherRef int NULL, Description nvarchar(4000) NULL,
                Amount decimal(38,4) NULL, CurrencyRef int NULL,
                AmountInBaseCurrency decimal(38,4) NULL, Date datetime NULL,
                PartyRoleType int NULL, CustomerRemainFactor int,
                VendorRemainFactor int, BrokerFactor int, OtherFactor int,
                PettyCashFactor int
            );

            INSERT INTO @Rows
            EXEC GNR.spReviewPartyRemainder
                @SystemCurrency = ?,
                @ContainsCheque = @ContainsCheque,
                @FiscalYearRef = @FiscalYearId,
                @FilterFiscalYear = @FiscalYearId,
                @PartyRef = @PartyDLId,
                @PettyCashInstallFiscalYear = @FiscalYearId;

            SELECT
                @CustomerBalance AS customer_balance,
                @SupplierBalance AS supplier_balance,
                @BrokerBalance AS broker_balance,
                COALESCE(SUM(CASE
                    WHEN Date < DATEADD(day, 1, @ToDate) OR (Date IS NULL AND FiscalYearRef = @FiscalYearId)
                    THEN ISNULL(AmountInBaseCurrency, 0) * OtherFactor ELSE 0 END), 0) AS other_balance,
                COALESCE(SUM(CASE
                    WHEN ((Date >= @FromDate AND Date < DATEADD(day, 1, @ToDate))
                          OR (Date IS NULL AND FiscalYearRef = @FiscalYearId))
                    THEN ISNULL(AmountInBaseCurrency, 0) * PettyCashFactor ELSE 0 END), 0) AS petty_cash_balance
            FROM @Rows;
        """
        cursor.execute(
            sql,
            from_date,
            to_date,
            fiscal_year.FiscalYearId,
            int(include_received_checks),
            detail_id,
            SYSTEM_CURRENCY_ID,
        )
        balances = records(cursor)

    if not balances:
        raise HTTPException(status_code=503, detail="Sepidar did not return a balance summary")
    balance = balances[0]
    total = sum(
        (Decimal(balance[key]) for key in (
            "customer_balance", "supplier_balance", "broker_balance", "other_balance", "petty_cash_balance"
        )),
        Decimal("0"),
    )
    return {
        "code": code,
        "detail_id": detail_id,
        "title": detail_title,
        "fiscal_year": str(fiscal_year.Title),
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "include_received_checks": include_received_checks,
        "balances": {**balance, "total_balance": format(total, "f")},
        "calculation": "customer + supplier + broker + other + petty_cash",
    }


if __name__ == "__main__":
    import uvicorn

    if not API_KEY:
        raise SystemExit("Set SEPIDAR_API_KEY before starting the API.")
    uvicorn.run(app, host=os.getenv("SEPIDAR_API_HOST", "0.0.0.0"), port=4000, reload=False)
