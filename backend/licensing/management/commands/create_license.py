import json
import base64
import uuid
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from licensing.crypto import sign_license_data

class Command(BaseCommand):
    help = 'Generates a signed .lic file for a specific machine and pipeline.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--private-key',
            type=str,
            required=True,
            help='Path to the private key file (private_key.pem)'
        )
        parser.add_argument(
            '--pipeline-id',
            type=str,
            required=True,
            help='ID of the pipeline to license'
        )
        parser.add_argument(
            '--machine-id',
            type=str,
            required=True,
            help='Machine fingerprint to bind the license to'
        )
        parser.add_argument(
            '--amount',
            type=int,
            default=1,
            help='Number of allowed executions (default: 1)'
        )
        parser.add_argument(
            '--days-valid',
            type=int,
            default=365,
            help='Number of days the license is valid for (default: 365)'
        )
        parser.add_argument(
            '--out-file',
            type=str,
            default='license.lic',
            help='Output file path (default: license.lic)'
        )

    def handle(self, *args, **options):
        private_key_path = options['private_key']
        pipeline_id = options['pipeline_id']
        machine_id = options['machine_id']
        amount = options['amount']
        days_valid = options['days_valid']
        out_file = options['out_file']
        
        try:
            with open(private_key_path, 'rb') as f:
                private_key_pem = f.read()
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'Private key file not found: {private_key_path}'))
            return
            
        lic_id = str(uuid.uuid4())
        expires_at = (datetime.utcnow() + timedelta(days=days_valid)).isoformat()
        
        data_dict = {
            'lic_id': lic_id,
            'pipeline_id': pipeline_id,
            'amount': amount,
            'machine_id': machine_id,
            'expires_at': expires_at
        }
        
        self.stdout.write('Signing license data...')
        try:
            signature_bytes = sign_license_data(private_key_pem, data_dict)
            signature_b64 = base64.b64encode(signature_bytes).decode('utf-8')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Failed to sign license data: {e}'))
            return
            
        license_data = {
            **data_dict,
            'signature': signature_b64
        }
        
        with open(out_file, 'w') as f:
            json.dump(license_data, f, indent=2)
            
        self.stdout.write(self.style.SUCCESS(f'Successfully generated license file: {out_file}'))
        self.stdout.write(f'License ID: {lic_id}')
        self.stdout.write(f'Pipeline ID: {pipeline_id}')
        self.stdout.write(f'Machine ID: {machine_id}')
        self.stdout.write(f'Amount: {amount}')
        self.stdout.write(f'Expires At: {expires_at}')
