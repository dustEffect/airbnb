"""Encrypt and decrypt the temporary Chrome profile archive."""

from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"AIRBNB_PROFILE_V1"
NONCE_SIZE = 12


def _key_from_env() -> bytes:
    raw = os.environ.get("PROFILE_ENCRYPTION_KEY", "")
    try:
        key = base64.b64decode(raw, validate=True)
    except ValueError as exc:
        raise ValueError("PROFILE_ENCRYPTION_KEY must be base64 for 32 random bytes.") from exc
    if len(key) != 32:
        raise ValueError("PROFILE_ENCRYPTION_KEY must be base64 for 32 random bytes.")
    return key


def encrypt_archive(source: Path, destination: Path) -> None:
    key = _key_from_env()
    nonce = os.urandom(NONCE_SIZE)
    ciphertext = AESGCM(key).encrypt(nonce, source.read_bytes(), MAGIC)
    destination.write_bytes(MAGIC + nonce + ciphertext)


def decrypt_archive(source: Path, destination: Path) -> None:
    key = _key_from_env()
    encrypted = source.read_bytes()
    if not encrypted.startswith(MAGIC):
        raise ValueError("Unknown encrypted profile archive format.")
    nonce_start = len(MAGIC)
    nonce_end = nonce_start + NONCE_SIZE
    plaintext = AESGCM(key).decrypt(
        encrypted[nonce_start:nonce_end],
        encrypted[nonce_end:],
        MAGIC,
    )
    destination.write_bytes(plaintext)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check-key", "encrypt", "decrypt"))
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("destination", type=Path, nargs="?")
    args = parser.parse_args()

    try:
        if args.action == "check-key":
            _key_from_env()
        elif args.source is None or args.destination is None:
            parser.error("encrypt and decrypt require source and destination paths.")
        elif args.action == "encrypt":
            encrypt_archive(args.source, args.destination)
        else:
            decrypt_archive(args.source, args.destination)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
