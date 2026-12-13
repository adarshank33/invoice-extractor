def queue_pending_invoice(content_hash, query, producer):
    query(
        "UPDATE invoices SET status='PENDING', data=NULL, issues=NULL "
        "WHERE content_hash=%s AND status='FAILED'",
        (content_hash,),
    )
    row = query("SELECT id, status FROM invoices WHERE content_hash=%s", (content_hash,))[0]
    if row["status"] == "PENDING":
        producer.send("invoices", row["id"]).get(timeout=10)
    return row
