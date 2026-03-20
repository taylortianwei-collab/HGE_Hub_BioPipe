import hashlib
import os
import subprocess
import uuid

def get_machine_id() -> str:
    """
    Retrieves the machine ID.
    Tries to read from BIOPIPE_MACHINE_ID env var, then /host/etc/machine-id (if mounted in Docker),
    then /etc/machine-id, and falls back to a persistent file or MAC address.
    """
    env_machine_id = os.environ.get('BIOPIPE_MACHINE_ID')
    if env_machine_id:
        return env_machine_id
        
    paths_to_try = [
        '/host/etc/machine-id',
        '/etc/machine-id',
        '/var/lib/dbus/machine-id'
    ]
    
    for path in paths_to_try:
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    machine_id = f.read().strip()
                    if machine_id:
                        return machine_id
            except Exception:
                pass
                
    # Fallback to MAC address if no machine-id file is found
    mac_num = uuid.getnode()
    return hashlib.sha256(str(mac_num).encode('utf-8')).hexdigest()

def _get_cpu_info() -> str:
    """
    Retrieves CPU model name.
    """
    try:
        if os.path.exists('/proc/cpuinfo'):
            with open('/proc/cpuinfo', 'r') as f:
                for line in f:
                    if line.startswith('model name'):
                        return line.split(':', 1)[1].strip()
    except Exception:
        pass
    return "Unknown CPU"

def _get_disk_serial() -> str:
    """
    Retrieves the serial number of the first disk.
    """
    try:
        result = subprocess.run(
            ['lsblk', '-no', 'SERIAL'],
            capture_output=True,
            text=True,
            timeout=2
        )
        if result.returncode == 0:
            serials = [line.strip() for line in result.stdout.split('\n') if line.strip()]
            if serials:
                return serials[0]
    except Exception:
        pass
    return "Unknown Disk"

def generate_machine_fingerprint() -> str:
    """
    Generates a stable machine fingerprint based on machine_id, CPU info, and disk serial.
    Returns a SHA-256 hash string.
    """
    machine_id = get_machine_id()
    cpu_info = _get_cpu_info()
    disk_serial = _get_disk_serial()
    
    raw_fingerprint = f"{machine_id}|{cpu_info}|{disk_serial}"
    
    return hashlib.sha256(raw_fingerprint.encode('utf-8')).hexdigest()
