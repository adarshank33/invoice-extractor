import json
from extractor import process

TEXT = "Acme Invoice INV-7 2026-01-10 Paper 100 Tax 18 Total 118"


def fake(total):
    out = {"vendor": "Acme", "invoice_number": "INV-7", "invoice_date": "2026-01-10",
           "items": [{"description": "Paper", "amount": 100}], "tax": 18, "total": total}
    return lambda text, feedback: json.dumps(out)


def test_correct_invoice_is_approved():
    assert process(TEXT, fake(118))[0] == "APPROVED"


def test_wrong_total_goes_to_review():
    assert process(TEXT, fake(181))[0] == "NEEDS_REVIEW"


def test_bad_output_goes_to_review():
    assert process(TEXT, lambda t, f: "not json")[0] == "NEEDS_REVIEW"


def test_empty_document_goes_to_review():
    assert process("  ")[0] == "NEEDS_REVIEW"
