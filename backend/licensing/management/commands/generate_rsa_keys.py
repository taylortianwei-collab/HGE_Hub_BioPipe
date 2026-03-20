import os
from django.core.management.base import BaseCommand
from licensing.crypto import generate_rsa_keypair

class Command(BaseCommand):
    help = 'Generates an RSA-2048 keypair for license signing and verification.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--out-dir',
            type=str,
            default='.',
            help='Directory to save the generated keys (default: current directory)'
        )

    def handle(self, *args, **options):
        out_dir = options['out_dir']
        
        if not os.path.exists(out_dir):
            os.makedirs(out_dir)
            
        private_key_path = os.path.join(out_dir, 'private_key.pem')
        public_key_path = os.path.join(out_dir, 'public_key.pem')
        
        if os.path.exists(private_key_path) or os.path.exists(public_key_path):
            self.stdout.write(self.style.ERROR(f'Keys already exist in {out_dir}. Aborting to prevent overwrite.'))
            return
            
        self.stdout.write('Generating RSA-2048 keypair...')
        private_key_pem, public_key_pem = generate_rsa_keypair()
        
        with open(private_key_path, 'wb') as f:
            f.write(private_key_pem)
            
        with open(public_key_path, 'wb') as f:
            f.write(public_key_pem)
            
        # Set restrictive permissions on private key
        os.chmod(private_key_path, 0o600)
        
        self.stdout.write(self.style.SUCCESS(f'Successfully generated keys in {out_dir}'))
        self.stdout.write(f'Private key: {private_key_path} (KEEP THIS SECRET!)')
        self.stdout.write(f'Public key: {public_key_path} (Distribute with application)')
