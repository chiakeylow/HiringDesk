import hashlib
import secrets


def new_invite_token() -> tuple[str, str]:
    """Returns (token for the private link, hash to store). Only the hash is saved."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    # The token is long and random, so a plain SHA-256 is enough; no salt or slow hash needed.
    return hashlib.sha256(token.encode()).hexdigest()
