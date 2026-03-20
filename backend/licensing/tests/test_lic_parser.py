import base64
import json
from datetime import datetime, timedelta, timezone

import pytest

from ..crypto import generate_rsa_keypair, sign_license_data
from ..lic_parser import LicenseData, parse_lic_file, validate_lic


def _build_signed_license(machine_id: str, expires_at: str, amount: int = 50):
    private_key_pem, public_key_pem = generate_rsa_keypair()
    payload = {
        "lic_id": "c18eeb51-c224-4c09-bf57-f0bafeb6f93c",
        "pipeline_id": "mngs_m4_h3_dog",
        "amount": amount,
        "machine_id": machine_id,
        "expires_at": expires_at,
    }
    signature = sign_license_data(private_key_pem, payload)
    payload["signature"] = base64.b64encode(signature).decode("utf-8")
    return payload, public_key_pem


def _iso_utc(delta: timedelta) -> str:
    return (datetime.now(timezone.utc) + delta).isoformat().replace("+00:00", "Z")


def test_parse_lic_file_parses_valid_json():
    file_content = json.dumps(
        {
            "lic_id": "c18eeb51-c224-4c09-bf57-f0bafeb6f93c",
            "pipeline_id": "mngs_m4_h3_dog",
            "amount": 50,
            "machine_id": "machine-abc",
            "expires_at": "2099-01-01T00:00:00",
            "signature": "signature-b64",
        }
    )

    lic_data = parse_lic_file(file_content)

    assert isinstance(lic_data, LicenseData)
    assert lic_data.lic_id == "c18eeb51-c224-4c09-bf57-f0bafeb6f93c"
    assert lic_data.pipeline_id == "mngs_m4_h3_dog"
    assert lic_data.amount == 50
    assert lic_data.machine_id == "machine-abc"
    assert lic_data.expires_at == "2099-01-01T00:00:00"
    assert lic_data.signature == "signature-b64"


def test_parse_lic_file_raises_value_error_for_invalid_json_or_missing_key():
    with pytest.raises(ValueError):
        parse_lic_file("{not-json")

    missing_key_content = json.dumps(
        {
            "lic_id": "c18eeb51-c224-4c09-bf57-f0bafeb6f93c",
            "pipeline_id": "mngs_m4_h3_dog",
            "amount": 50,
            "machine_id": "machine-abc",
            "expires_at": "2099-01-01T00:00:00",
        }
    )
    with pytest.raises(ValueError):
        parse_lic_file(missing_key_content)


def test_validate_lic_returns_true_for_valid_signature_machine_and_expiry(monkeypatch):
    stable_machine_fingerprint = "stable-fingerprint"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: stable_machine_fingerprint)

    expires_at = _iso_utc(timedelta(days=1))
    payload, public_key_pem = _build_signed_license(
        machine_id=stable_machine_fingerprint,
        expires_at=expires_at,
    )

    lic_data = parse_lic_file(json.dumps(payload))
    is_valid, error = validate_lic(lic_data, public_key_pem)

    assert is_valid is True
    assert error is None


def test_validate_lic_returns_invalid_when_signed_fields_are_tampered(monkeypatch):
    stable_machine_fingerprint = "stable-fingerprint"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: stable_machine_fingerprint)

    expires_at = _iso_utc(timedelta(days=1))
    payload, public_key_pem = _build_signed_license(
        machine_id=stable_machine_fingerprint,
        expires_at=expires_at,
        amount=50,
    )
    payload["amount"] = 500

    lic_data = parse_lic_file(json.dumps(payload))
    is_valid, error = validate_lic(lic_data, public_key_pem)

    assert is_valid is False
    assert error == "Invalid license signature"


def test_validate_lic_returns_invalid_for_wrong_machine_id(monkeypatch):
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: "expected-machine")

    expires_at = _iso_utc(timedelta(days=1))
    payload, public_key_pem = _build_signed_license(
        machine_id="different-machine",
        expires_at=expires_at,
    )

    lic_data = parse_lic_file(json.dumps(payload))
    is_valid, error = validate_lic(lic_data, public_key_pem)

    assert is_valid is False
    assert error == "License is not valid for this machine"


def test_validate_lic_returns_invalid_for_expired_license(monkeypatch):
    stable_machine_fingerprint = "stable-fingerprint"
    monkeypatch.setattr("licensing.lic_parser.generate_machine_fingerprint", lambda: stable_machine_fingerprint)

    expires_at = _iso_utc(timedelta(days=-1))
    payload, public_key_pem = _build_signed_license(
        machine_id=stable_machine_fingerprint,
        expires_at=expires_at,
    )

    lic_data = parse_lic_file(json.dumps(payload))
    is_valid, error = validate_lic(lic_data, public_key_pem)

    assert is_valid is False
    assert error == "License has expired"
