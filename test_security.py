from security import valid_api_key


def test_accepts_matching_api_key():
    assert valid_api_key("correct-key", "correct-key")


def test_rejects_missing_or_wrong_api_key():
    assert not valid_api_key("", "correct-key")
    assert not valid_api_key("wrong-key", "correct-key")
