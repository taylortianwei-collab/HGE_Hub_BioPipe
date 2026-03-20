import uuid
import factory
from factory.django import DjangoModelFactory
from licensing.models import LicenseBalance, LicenseImport, MachineFingerprint, RSAKeyPair
from accounts.factories import CustomUserFactory
from pipelines.factories import PipelineFactory


class LicenseBalanceFactory(DjangoModelFactory):
    class Meta:
        model = LicenseBalance
    
    pipeline = factory.SubFactory(PipelineFactory)
    balance = 100
    total_granted = 100
    total_consumed = 0


class LicenseImportFactory(DjangoModelFactory):
    class Meta:
        model = LicenseImport
    
    pipeline = factory.SubFactory(PipelineFactory)
    lic_id = factory.LazyFunction(uuid.uuid4)
    amount = 50
    machine_id = factory.Faker('uuid4')
    imported_by = factory.SubFactory(CustomUserFactory)
    is_initial = False


class MachineFingerprintFactory(DjangoModelFactory):
    class Meta:
        model = MachineFingerprint
    
    machine_id = factory.Faker('uuid4')
    hostname = factory.Faker('hostname')
    fingerprint_hash = factory.Faker('sha256')


class RSAKeyPairFactory(DjangoModelFactory):
    class Meta:
        model = RSAKeyPair
    
    name = factory.Sequence(lambda n: f"Test Key {n}")
    public_key = "-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...\n-----END PUBLIC KEY-----"
    is_active = True
