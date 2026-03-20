import json
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.exceptions import InvalidSignature

def generate_rsa_keypair() -> tuple[str, str]:
    """
    Generates an RSA-2048 keypair.
    Returns (private_key_pem, public_key_pem) as strings.
    """
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    
    private_key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    
    public_key = private_key.public_key()
    public_key_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    
    return private_key_pem.decode('utf-8'), public_key_pem.decode('utf-8')

def _serialize_data(data_dict: dict) -> bytes:
    """
    Serializes a dictionary to a deterministic JSON string.
    """
    return json.dumps(data_dict, sort_keys=True, separators=(',', ':')).encode('utf-8')

def sign_license_data(private_key_pem: str | bytes, data_dict: dict) -> bytes:
    """
    Signs the given data dictionary using the private key.
    Returns the signature bytes.
    """
    if isinstance(private_key_pem, str):
        private_key_pem = private_key_pem.encode('utf-8')
        
    private_key = serialization.load_pem_private_key(
        private_key_pem,
        password=None,
    )
    
    data_bytes = _serialize_data(data_dict)
    
    signature = private_key.sign(
        data_bytes,
        padding.PKCS1v15(),
        hashes.SHA256()
    )
    
    return signature

def verify_license_signature(public_key_pem: str | bytes, data_dict: dict, signature: bytes | str) -> bool:
    """
    Verifies the signature of the given data dictionary using the public key.
    Returns True if valid, False otherwise.
    """
    if isinstance(public_key_pem, str):
        public_key_pem = public_key_pem.encode('utf-8')
        
    if isinstance(signature, str):
        import base64
        try:
            signature = base64.b64decode(signature)
        except Exception:
            return False
            
    try:
        public_key = serialization.load_pem_public_key(public_key_pem)
        data_bytes = _serialize_data(data_dict)
        
        public_key.verify(
            signature,
            data_bytes,
            padding.PKCS1v15(),
            hashes.SHA256()
        )
        return True
    except InvalidSignature:
        return False
    except Exception:
        return False
