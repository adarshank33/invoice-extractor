from invoice_upload import queue_pending_invoice


class FakeDatabase:
    def __init__(self, status):
        self.status = status
        self.statements = []

    def query(self, statement, params):
        self.statements.append(statement)
        if statement.startswith("UPDATE") and self.status == "FAILED":
            self.status = "PENDING"
        if statement.startswith("SELECT"):
            return [{"id": 42, "status": self.status}]
        return []


class FakeProducer:
    def __init__(self):
        self.sent = []

    def send(self, topic, invoice_id):
        self.sent.append((topic, invoice_id))
        return self

    def get(self, timeout):
        return None


def test_failed_duplicate_is_reset_and_requeued():
    database = FakeDatabase("FAILED")
    producer = FakeProducer()

    row = queue_pending_invoice("digest", database.query, producer)

    assert row == {"id": 42, "status": "PENDING"}
    assert producer.sent == [("invoices", 42)]


def test_completed_duplicate_is_not_requeued():
    database = FakeDatabase("APPROVED")
    producer = FakeProducer()

    queue_pending_invoice("digest", database.query, producer)

    assert producer.sent == []
