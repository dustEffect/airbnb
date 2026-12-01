from __future__ import annotations

import base64
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag

from scripts.profile_archive import _key_from_env, decrypt_archive, encrypt_archive


def _set_key(monkeypatch: pytest.MonkeyPatch, value: bytes = b"k" * 32) -> None:
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", base64.b64encode(value).decode())


def test_rejects_invalid_encryption_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", "not-base64")

    with pytest.raises(ValueError, match="32 random bytes"):
        _key_from_env()


def test_encrypt_and_decrypt_archive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "source.tar.gz"
    encrypted = tmp_path / "source.tar.gz.enc"
    decrypted = tmp_path / "decrypted.tar.gz"
    source.write_bytes(b"profile archive")
    _set_key(monkeypatch)

    encrypt_archive(source, encrypted)
    assert encrypted.read_bytes() != source.read_bytes()
    decrypt_archive(encrypted, decrypted)

    assert decrypted.read_bytes() == source.read_bytes()


def test_wrong_key_does_not_write_decrypted_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source.tar.gz"
    encrypted = tmp_path / "source.tar.gz.enc"
    decrypted = tmp_path / "decrypted.tar.gz"
    source.write_bytes(b"profile archive")
    _set_key(monkeypatch)
    encrypt_archive(source, encrypted)
    _set_key(monkeypatch, b"w" * 32)

    with pytest.raises(InvalidTag):
        decrypt_archive(encrypted, decrypted)

    assert not decrypted.exists()
