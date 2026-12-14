/*
   Read-only schema inspection for Sepidar01.
   These SELECT statements read SQL Server catalog metadata only. They create
   no database objects and do not read accounting transaction rows.
   Select Sepidar01 in SSMS before running this script.

   The queries avoid STRING_AGG and ordered aggregate syntax so they also work
   when the database compatibility level is older than the SQL Server engine.
*/

;WITH targets AS (
    SELECT 'SLS' AS schema_name, 'Invoice' AS table_name UNION ALL
    SELECT 'SLS', 'InvoiceItem' UNION ALL
    SELECT 'SLS', 'InvoiceReceiptInfo' UNION ALL
    SELECT 'SLS', 'InvoiceReceiptChequeInfo' UNION ALL
    SELECT 'SLS', 'InvoiceReceiptPosInfo' UNION ALL
    SELECT 'SLS', 'ReturnedInvoice' UNION ALL
    SELECT 'SLS', 'ReturnedInvoiceItem' UNION ALL
    SELECT 'POM', 'PurchaseInvoice' UNION ALL
    SELECT 'POM', 'PurchaseInvoiceItem' UNION ALL
    SELECT 'POM', 'PurchaseOtherCostItem' UNION ALL
    SELECT 'INV', 'InventoryPurchaseInvoice' UNION ALL
    SELECT 'INV', 'InventoryPurchaseInvoiceItem' UNION ALL
    SELECT 'INV', 'InventoryReceipt' UNION ALL
    SELECT 'INV', 'InventoryReceiptItem' UNION ALL
    SELECT 'INV', 'Item' UNION ALL
    SELECT 'INV', 'Unit' UNION ALL
    SELECT 'RPA', 'PaymentHeader' UNION ALL
    SELECT 'RPA', 'PaymentCheque' UNION ALL
    SELECT 'RPA', 'PaymentDraft' UNION ALL
    SELECT 'RPA', 'ReceiptHeader' UNION ALL
    SELECT 'RPA', 'ReceiptCheque' UNION ALL
    SELECT 'RPA', 'ReceiptDraft' UNION ALL
    SELECT 'RPA', 'PartySettlement' UNION ALL
    SELECT 'RPA', 'PartySettlementItem' UNION ALL
    SELECT 'RPA', 'PartyAccountSettlement' UNION ALL
    SELECT 'RPA', 'PartyAccountSettlementItem' UNION ALL
    SELECT 'GNR', 'DebitCreditNote' UNION ALL
    SELECT 'GNR', 'DebitCreditNoteItem' UNION ALL
    SELECT 'GNR', 'Party' UNION ALL
    SELECT 'ACC', 'DL' UNION ALL
    SELECT 'ACC', 'Voucher' UNION ALL
    SELECT 'ACC', 'VoucherItem' UNION ALL
    SELECT 'ACC', 'GLVoucherItem'
)
SELECT x.schema_name,
       x.table_name,
       CASE WHEN t.object_id IS NULL THEN 0 ELSE 1 END AS table_exists,
       c.column_id,
       c.name AS column_name,
       ty.name AS data_type,
       c.max_length,
       c.precision,
       c.scale,
       c.is_nullable,
       c.is_identity,
       CASE WHEN EXISTS (
           SELECT 1
           FROM sys.indexes AS i
           JOIN sys.index_columns AS ic
             ON ic.object_id = i.object_id AND ic.index_id = i.index_id
           WHERE i.object_id = t.object_id
             AND i.is_primary_key = 1
             AND ic.column_id = c.column_id
       ) THEN 1 ELSE 0 END AS is_primary_key_column,
       ISNULL((
           SELECT TOP 1 ic.key_ordinal
           FROM sys.indexes AS i
           JOIN sys.index_columns AS ic
             ON ic.object_id = i.object_id AND ic.index_id = i.index_id
           WHERE i.object_id = t.object_id
             AND i.is_primary_key = 1
             AND ic.column_id = c.column_id
           ORDER BY ic.key_ordinal
       ), 0) AS primary_key_ordinal
FROM targets AS x
LEFT JOIN sys.schemas AS s ON s.name = x.schema_name
LEFT JOIN sys.tables AS t ON t.schema_id = s.schema_id AND t.name = x.table_name
LEFT JOIN sys.columns AS c ON c.object_id = t.object_id
LEFT JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
ORDER BY x.schema_name, x.table_name, c.column_id;

;WITH targets AS (
    SELECT 'SLS' AS schema_name, 'Invoice' AS table_name UNION ALL
    SELECT 'SLS', 'InvoiceItem' UNION ALL
    SELECT 'SLS', 'InvoiceReceiptInfo' UNION ALL
    SELECT 'SLS', 'InvoiceReceiptChequeInfo' UNION ALL
    SELECT 'SLS', 'InvoiceReceiptPosInfo' UNION ALL
    SELECT 'SLS', 'ReturnedInvoice' UNION ALL
    SELECT 'SLS', 'ReturnedInvoiceItem' UNION ALL
    SELECT 'POM', 'PurchaseInvoice' UNION ALL
    SELECT 'POM', 'PurchaseInvoiceItem' UNION ALL
    SELECT 'POM', 'PurchaseOtherCostItem' UNION ALL
    SELECT 'INV', 'InventoryPurchaseInvoice' UNION ALL
    SELECT 'INV', 'InventoryPurchaseInvoiceItem' UNION ALL
    SELECT 'INV', 'InventoryReceipt' UNION ALL
    SELECT 'INV', 'InventoryReceiptItem' UNION ALL
    SELECT 'INV', 'Item' UNION ALL
    SELECT 'INV', 'Unit' UNION ALL
    SELECT 'RPA', 'PaymentHeader' UNION ALL
    SELECT 'RPA', 'PaymentCheque' UNION ALL
    SELECT 'RPA', 'PaymentDraft' UNION ALL
    SELECT 'RPA', 'ReceiptHeader' UNION ALL
    SELECT 'RPA', 'ReceiptCheque' UNION ALL
    SELECT 'RPA', 'ReceiptDraft' UNION ALL
    SELECT 'RPA', 'PartySettlement' UNION ALL
    SELECT 'RPA', 'PartySettlementItem' UNION ALL
    SELECT 'RPA', 'PartyAccountSettlement' UNION ALL
    SELECT 'RPA', 'PartyAccountSettlementItem' UNION ALL
    SELECT 'GNR', 'DebitCreditNote' UNION ALL
    SELECT 'GNR', 'DebitCreditNoteItem' UNION ALL
    SELECT 'GNR', 'Party' UNION ALL
    SELECT 'ACC', 'DL' UNION ALL
    SELECT 'ACC', 'Voucher' UNION ALL
    SELECT 'ACC', 'VoucherItem' UNION ALL
    SELECT 'ACC', 'GLVoucherItem'
)
SELECT fk.name AS foreign_key_name,
       ps.name + '.' + pt.name AS from_table,
       pc.name AS from_column,
       rs.name + '.' + rt.name AS to_table,
       rc.name AS to_column,
       fkc.constraint_column_id AS key_column_ordinal
FROM sys.foreign_keys AS fk
JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
JOIN sys.tables AS pt ON pt.object_id = fk.parent_object_id
JOIN sys.schemas AS ps ON ps.schema_id = pt.schema_id
JOIN sys.columns AS pc ON pc.object_id = pt.object_id AND pc.column_id = fkc.parent_column_id
JOIN sys.tables AS rt ON rt.object_id = fk.referenced_object_id
JOIN sys.schemas AS rs ON rs.schema_id = rt.schema_id
JOIN sys.columns AS rc ON rc.object_id = rt.object_id AND rc.column_id = fkc.referenced_column_id
WHERE EXISTS (
    SELECT 1 FROM targets AS x
    WHERE x.schema_name = ps.name AND x.table_name = pt.name
)
OR EXISTS (
    SELECT 1 FROM targets AS x
    WHERE x.schema_name = rs.name AND x.table_name = rt.name
)
ORDER BY ps.name, pt.name, fk.name, fkc.constraint_column_id;
