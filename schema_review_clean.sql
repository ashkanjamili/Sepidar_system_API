/*
  Sepidar01 schema review. Read-only catalog queries only.
  Select Sepidar01 in SSMS before running. No tables or other database objects
  are created or changed. Result set 1 lists columns and primary-key columns.
  Result set 2 lists declared foreign-key column pairs.
*/

SELECT s.name AS schema_name,
       t.name AS table_name,
       c.column_id,
       c.name AS column_name,
       ty.name AS data_type,
       c.max_length,
       c.precision,
       c.scale,
       c.is_nullable,
       c.is_identity,
       CASE WHEN pkic.column_id IS NULL THEN 0 ELSE 1 END AS is_primary_key_column,
       ISNULL(pkic.key_ordinal, 0) AS primary_key_ordinal
FROM sys.tables AS t
JOIN sys.schemas AS s ON s.schema_id = t.schema_id
JOIN sys.columns AS c ON c.object_id = t.object_id
JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
LEFT JOIN sys.indexes AS pki
       ON pki.object_id = t.object_id AND pki.is_primary_key = 1
LEFT JOIN sys.index_columns AS pkic
       ON pkic.object_id = pki.object_id
      AND pkic.index_id = pki.index_id
      AND pkic.column_id = c.column_id
WHERE
    (s.name = 'SLS' AND t.name IN ('Invoice','InvoiceItem','InvoiceReceiptInfo','InvoiceReceiptChequeInfo','InvoiceReceiptPosInfo','ReturnedInvoice','ReturnedInvoiceItem'))
 OR (s.name = 'POM' AND t.name IN ('PurchaseInvoice','PurchaseInvoiceItem','PurchaseOtherCostItem'))
 OR (s.name = 'INV' AND t.name IN ('InventoryPurchaseInvoice','InventoryPurchaseInvoiceItem','InventoryReceipt','InventoryReceiptItem','Item','Unit'))
 OR (s.name = 'RPA' AND t.name IN ('PaymentHeader','PaymentCheque','PaymentDraft','ReceiptHeader','ReceiptCheque','ReceiptDraft','PartySettlement','PartySettlementItem','PartyAccountSettlement','PartyAccountSettlementItem'))
 OR (s.name = 'GNR' AND t.name IN ('DebitCreditNote','DebitCreditNoteItem','Party'))
 OR (s.name = 'ACC' AND t.name IN ('DL','Voucher','VoucherItem','GLVoucherItem'))
ORDER BY s.name, t.name, c.column_id;

SELECT fk.name AS foreign_key_name,
       ps.name + '.' + pt.name AS from_table,
       pc.name AS from_column,
       rs.name + '.' + rt.name AS to_table,
       rc.name AS to_column,
       fkc.constraint_column_id AS key_column_ordinal
FROM sys.foreign_keys AS fk
JOIN sys.foreign_key_columns AS fkc
       ON fkc.constraint_object_id = fk.object_id
JOIN sys.tables AS pt ON pt.object_id = fk.parent_object_id
JOIN sys.schemas AS ps ON ps.schema_id = pt.schema_id
JOIN sys.columns AS pc
       ON pc.object_id = pt.object_id AND pc.column_id = fkc.parent_column_id
JOIN sys.tables AS rt ON rt.object_id = fk.referenced_object_id
JOIN sys.schemas AS rs ON rs.schema_id = rt.schema_id
JOIN sys.columns AS rc
       ON rc.object_id = rt.object_id AND rc.column_id = fkc.referenced_column_id
WHERE
    (ps.name = 'SLS' AND pt.name IN ('Invoice','InvoiceItem','InvoiceReceiptInfo','InvoiceReceiptChequeInfo','InvoiceReceiptPosInfo','ReturnedInvoice','ReturnedInvoiceItem'))
 OR (rs.name = 'SLS' AND rt.name IN ('Invoice','InvoiceItem','InvoiceReceiptInfo','InvoiceReceiptChequeInfo','InvoiceReceiptPosInfo','ReturnedInvoice','ReturnedInvoiceItem'))
 OR (ps.name = 'POM' AND pt.name IN ('PurchaseInvoice','PurchaseInvoiceItem','PurchaseOtherCostItem'))
 OR (rs.name = 'POM' AND rt.name IN ('PurchaseInvoice','PurchaseInvoiceItem','PurchaseOtherCostItem'))
 OR (ps.name = 'INV' AND pt.name IN ('InventoryPurchaseInvoice','InventoryPurchaseInvoiceItem','InventoryReceipt','InventoryReceiptItem','Item','Unit'))
 OR (rs.name = 'INV' AND rt.name IN ('InventoryPurchaseInvoice','InventoryPurchaseInvoiceItem','InventoryReceipt','InventoryReceiptItem','Item','Unit'))
 OR (ps.name = 'RPA' AND pt.name IN ('PaymentHeader','PaymentCheque','PaymentDraft','ReceiptHeader','ReceiptCheque','ReceiptDraft','PartySettlement','PartySettlementItem','PartyAccountSettlement','PartyAccountSettlementItem'))
 OR (rs.name = 'RPA' AND rt.name IN ('PaymentHeader','PaymentCheque','PaymentDraft','ReceiptHeader','ReceiptCheque','ReceiptDraft','PartySettlement','PartySettlementItem','PartyAccountSettlement','PartyAccountSettlementItem'))
 OR (ps.name = 'GNR' AND pt.name IN ('DebitCreditNote','DebitCreditNoteItem','Party'))
 OR (rs.name = 'GNR' AND rt.name IN ('DebitCreditNote','DebitCreditNoteItem','Party'))
 OR (ps.name = 'ACC' AND pt.name IN ('DL','Voucher','VoucherItem','GLVoucherItem'))
 OR (rs.name = 'ACC' AND rt.name IN ('DL','Voucher','VoucherItem','GLVoucherItem'))
ORDER BY ps.name, pt.name, fk.name, fkc.constraint_column_id;
