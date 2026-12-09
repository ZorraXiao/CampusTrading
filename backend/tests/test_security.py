from app.core.security import (
    hash_password,
    password_needs_rehash,
    verify_password,
)


def test_hash_password():
    password = "CampusTest123!"
    hashed = hash_password(password)

    assert hashed != password
    assert hashed.startswith("$argon2id$")


def test_verify_correct_password():
    password = "CampusTest123!"
    hashed = hash_password(password)

    assert verify_password(password, hashed) is True


def test_verify_wrong_password():
    hashed = hash_password("CampusTest123!")

    assert verify_password("WrongPassword", hashed) is False


def test_invalid_password_hash():
    assert verify_password("CampusTest123!", "invalid_hash") is False


def test_password_hash_uses_random_salt():
    password = "CampusTest123!"

    first_hash = hash_password(password)
    second_hash = hash_password(password)

    assert first_hash != second_hash
    assert verify_password(password, first_hash)
    assert verify_password(password, second_hash)


def test_password_needs_rehash():
    hashed = hash_password("CampusTest123!")

    assert password_needs_rehash(hashed) is False
