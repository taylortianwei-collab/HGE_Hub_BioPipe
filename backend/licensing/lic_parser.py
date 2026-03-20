import json
import base64
from dataclasses import dataclass
from typing import Optional, Tuple
from datetime import datetime, timezone

from .crypto import verify_license_signature
from .fingerprint import generate_machine_fingerprint

@dataclass
class LicenseData:
    lic_id: str
    pipeline_id: str
    amount: int
    machine_id: str
    expires_at: str
    signature: str

def parse_lic_file(file_content: str) -> LicenseData:
    """
    Parses a .lic file content (JSON) into a LicenseData object.
    Raises ValueError if the format is invalid.
    """
    try:
        data = json.loads(file_content)
        return LicenseData(
            lic_id=data['lic_id'],
            pipeline_id=data['pipeline_id'],
            amount=data['amount'],
            machine_id=data['machine_id'],
            expires_at=data['expires_at'],
            signature=data['signature']
        )
    except (json.JSONDecodeError, KeyError) as e:
        raise ValueError(f"Invalid license file format: {e}")

def validate_lic(lic_data: LicenseData, public_key_pem: bytes | str) -> Tuple[bool, Optional[str]]:
    """
    Validates the license data against the public key and current machine.
    Returns (is_valid, error_message).
    """
    # 1. Verify signature
    data_dict = {
        'lic_id': lic_data.lic_id,
        'pipeline_id': lic_data.pipeline_id,
        'amount': lic_data.amount,
        'machine_id': lic_data.machine_id,
        'expires_at': lic_data.expires_at
    }
    
    try:
        signature_bytes = base64.b64decode(lic_data.signature)
    except Exception:
        return False, "Invalid signature encoding"
        
    is_signature_valid = verify_license_signature(public_key_pem, data_dict, signature_bytes)
    if not is_signature_valid:
        return False, "Invalid license signature"
        
    # 2. Verify expiration date
    try:
        expires_raw = lic_data.expires_at
        if expires_raw.endswith('Z'):
            expires_raw = expires_raw[:-1] + '+00:00'

        expires_at = datetime.fromisoformat(expires_raw)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) > expires_at.astimezone(timezone.utc):
            return False, "License has expired"
    except ValueError:
        return False, "Invalid expiration date format"
        
    # 3. Verify machine fingerprint
    current_fingerprint = generate_machine_fingerprint()
    if lic_data.machine_id != current_fingerprint:
        return False, "License is not valid for this machine"
        
    return True, None
