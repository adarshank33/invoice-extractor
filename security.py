import secrets


def valid_api_key(supplied: str, expected: str) -> bool:
    return bool(supplied and expected and secrets.compare_digest(supplied.encode(), expected.encode()))
