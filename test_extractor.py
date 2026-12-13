import json
from pydantic import ValidationError
import pytest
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


@pytest.mark.parametrize("field,value", [
    ("vendor", "   "),
    ("invoice_number", ""),
    ("items", []),
])
def test_required_invoice_fields_are_validated(field, value):
    data = json.loads(fake(118)(TEXT, ""))
    data[field] = value
    with pytest.raises(ValidationError):
        from extractor import Invoice
        Invoice.model_validate(data)


def test_vendor_not_found_in_document_goes_to_review():
    assert process("Different Vendor INV-7 Paper 100 Tax 18 Total 118", fake(118))[0] == "NEEDS_REVIEW"


def test_vendor_match_is_case_insensitive():
    assert process("ACME Invoice INV-7 2026-01-10 Paper 100 Tax 18 Total 118", fake(118))[0] == "APPROVED"


def test_document_over_limit_goes_to_review_without_llm_call():
    called = False

    def call(text, feedback):
        nonlocal called
        called = True
        return fake(118)(text, feedback)

    status, _, issues = process(TEXT + (" " * 12_000), call)
    assert status == "NEEDS_REVIEW"
    assert issues == ["document exceeds 12000 characters"]
    assert not called


def test_document_at_limit_is_processed_without_truncation():
    text = TEXT + (" " * (12_000 - len(TEXT)))
    received = []

    def call(document, feedback):
        received.append(document)
        return fake(118)(document, feedback)

    assert process(text, call)[0] == "APPROVED"
    assert received == [text]
