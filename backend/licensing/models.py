import uuid
from django.db import models
from django.conf import settings


class LicenseBalance(models.Model):
    """
    Tracks the license balance for each pipeline.
    One-to-one relationship with Pipeline.
    """
    pipeline = models.OneToOneField(
        'pipelines.Pipeline',
        on_delete=models.CASCADE,
        related_name='license_balance'
    )
    balance = models.IntegerField(default=0)
    total_granted = models.IntegerField(default=0)
    total_consumed = models.IntegerField(default=0)

    class Meta:
        db_table = 'licensing_balance'
        verbose_name = 'License Balance'
        verbose_name_plural = 'License Balances'

    def __str__(self):
        return f"{self.pipeline.abbreviation}: {self.balance} remaining"

    @property
    def available(self):
        """Return current available balance."""
        return self.balance


class LicenseImport(models.Model):
    """
    Records each license import/topup operation.
    Tracks one-time-use license IDs to prevent reuse.
    """
    pipeline = models.ForeignKey(
        'pipelines.Pipeline',
        on_delete=models.CASCADE,
        related_name='license_imports'
    )
    lic_id = models.UUIDField(unique=True, db_index=True)
    amount = models.IntegerField()
    machine_id = models.CharField(max_length=255)
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='license_imports'
    )
    imported_at = models.DateTimeField(auto_now_add=True)
    is_initial = models.BooleanField(default=False)  # True = initial grant during pipeline import

    class Meta:
        db_table = 'licensing_import'
        verbose_name = 'License Import'
        verbose_name_plural = 'License Imports'
        ordering = ['-imported_at']
        indexes = [
            models.Index(fields=['lic_id']),
            models.Index(fields=['pipeline']),
            models.Index(fields=['imported_at']),
        ]

    def __str__(self):
        return f"{self.pipeline.abbreviation}: +{self.amount} ({self.lic_id})"


class MachineFingerprint(models.Model):
    """
    Stores machine fingerprint for license binding.
    Used to verify that licenses are used on authorized machines.
    """
    machine_id = models.CharField(max_length=255, unique=True, db_index=True)
    hostname = models.CharField(max_length=255, blank=True, default='')
    fingerprint_hash = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'licensing_fingerprint'
        verbose_name = 'Machine Fingerprint'
        verbose_name_plural = 'Machine Fingerprints'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.hostname or self.machine_id[:16]}"


class RSAKeyPair(models.Model):
    """
    Stores RSA public key for license verification.
    Private keys are NOT stored in the system - they are held by the license issuer.
    """
    name = models.CharField(max_length=255)
    public_key = models.TextField()  # PEM format public key
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'licensing_rsakeypair'
        verbose_name = 'RSA Key Pair'
        verbose_name_plural = 'RSA Key Pairs'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({'active' if self.is_active else 'inactive'})"
