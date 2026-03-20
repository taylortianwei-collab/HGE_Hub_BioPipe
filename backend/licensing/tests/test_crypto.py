import base64

from licensing.crypto import (
    generate_rsa_keypair,
    sign_license_data,
    verify_license_signature,
)


def test_generate_rsa_keypair_returns_pem_strings():
    private_key_pem, public_key_pem = generate_rsa_keypair()

    assert private_key_pem.startswith("-----BEGIN PRIVATE KEY-----")
    assert private_key_pem.strip().endswith("-----END PRIVATE KEY-----")
    assert public_key_pem.startswith("-----BEGIN PUBLIC KEY-----")
    assert public_key_pem.strip().endswith("-----END PUBLIC KEY-----")


def test_sign_and_verify_license_data_roundtrip():
    private_key_pem, public_key_pem = generate_rsa_keypair()
    payload = {
        "lic_id": "c18eeb51-c224-4c09-bf57-f0bafeb6f93c",
        "pipeline_id": "mngs_m4_h3_dog",
        "amount": 50,
        "machine_id": "machine-123",
        "expires_at": "2099-01-01T00:00:00Z",
    }

    signature = sign_license_data(private_key_pem, payload)

    assert isinstance(signature, bytes)
    assert verify_license_signature(public_key_pem, payload, signature) is True


def test_verify_fails_when_payload_tampered():
    private_key_pem, public_key_pem = generate_rsa_keypair()
    payload = {
        "lic_id": "c18eeb51-c224-4c09-bf57-f0bafeb6f93c",
        "pipeline_id": "mngs_m4_h3_dog",
        "amount": 50,
        "machine_id": "machine-123",
        "expires_at": "2099-01-01T00:00:00Z",
    }

    signature = sign_license_data(private_key_pem, payload)
    tampered_payload = {**payload, "amount": 500}

    assert verify_license_signature(public_key_pem, tampered_payload, signature) is False


def test_verify_supports_base64_signature_input():
    private_key_pem, public_key_pem = generate_rsa_keypair()
    payload = {
        "lic_id": "c18eeb51-c224-4c09-bf57-f0bafeb6f93c",
        "pipeline_id": "mngs_m4_h3_dog",
        "amount": 50,
        "machine_id": "machine-123",
        "expires_at": "2099-01-01T00:00:00Z",
    }

    signature = sign_license_data(private_key_pem, payload)
    signature_b64 = base64.b64encode(signature).decode("utf-8")

    assert verify_license_signature(public_key_pem, payload, signature_b64) is True
