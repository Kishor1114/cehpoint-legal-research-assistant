
import base64
import hashlib
import hmac
import json
import re
import secrets
import time

from app.config import AUTH_SECRET_KEY, AUTH_TOKEN_EXPIRE_MINUTES


PBKDF2_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )

    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}$"
        f"{base64.urlsafe_b64encode(salt).decode()}$"
        f"{base64.urlsafe_b64encode(digest).decode()}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt_value, digest_value = (
            stored_hash.split("$", 3)
        )

        if algorithm != "pbkdf2_sha256":
            return False

        salt = base64.urlsafe_b64decode(salt_value)
        expected = base64.urlsafe_b64decode(digest_value)

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            int(iterations),
        )

        return hmac.compare_digest(actual, expected)

    except (ValueError, TypeError):
        return False


def _encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(
        value + "=" * (-len(value) % 4)
    )


def create_access_token(user_id: int) -> str:
    now = int(time.time())

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + AUTH_TOKEN_EXPIRE_MINUTES * 60,
    }

    encoded_header = _encode(
        json.dumps(header, separators=(",", ":")).encode()
    )
    encoded_payload = _encode(
        json.dumps(payload, separators=(",", ":")).encode()
    )

    message = f"{encoded_header}.{encoded_payload}".encode()

    signature = hmac.new(
        AUTH_SECRET_KEY.encode(),
        message,
        hashlib.sha256,
    ).digest()

    return f"{encoded_header}.{encoded_payload}.{_encode(signature)}"


def decode_access_token(token: str) -> int | None:
    try:
        header_part, payload_part, signature_part = token.split(".")

        message = f"{header_part}.{payload_part}".encode()

        expected_signature = hmac.new(
            AUTH_SECRET_KEY.encode(),
            message,
            hashlib.sha256,
        ).digest()

        supplied_signature = _decode(signature_part)

        if not hmac.compare_digest(
            expected_signature, supplied_signature
        ):
            return None

        header = json.loads(_decode(header_part))
        payload = json.loads(_decode(payload_part))

        if header.get("alg") != "HS256":
            return None

        if int(payload.get("exp", 0)) <= int(time.time()):
            return None

        return int(payload["sub"])

    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def valid_email(email: str) -> bool:
    return bool(
        re.fullmatch(
            r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
            r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
            email,
        )
    )
