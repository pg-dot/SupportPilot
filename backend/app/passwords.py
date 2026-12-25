"""Password hashing with Argon2 (via pwdlib)."""

from pwdlib import PasswordHash

# recommended() = Argon2id with safe default settings.
_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    # Each call uses a new random salt, so the same password gives a different hash.
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


# Checked when the email does not exist, so that login takes about the same time
# either way and does not reveal which emails are registered.
DUMMY_HASH = hash_password("no-real-user-has-this-hash")
