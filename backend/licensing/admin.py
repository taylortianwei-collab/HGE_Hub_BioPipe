from django.contrib import admin
from .models import LicenseBalance, LicenseImport, MachineFingerprint, RSAKeyPair


@admin.register(LicenseBalance)
class LicenseBalanceAdmin(admin.ModelAdmin):
    """Admin configuration for LicenseBalance model."""
    list_display = ['pipeline', 'balance', 'total_granted', 'total_consumed']
    search_fields = ['pipeline__pipeline_id', 'pipeline__abbreviation']
    ordering = ['-pipeline__created_at']


@admin.register(LicenseImport)
class LicenseImportAdmin(admin.ModelAdmin):
    """Admin configuration for LicenseImport model."""
    list_display = ['lic_id', 'pipeline', 'amount', 'machine_id', 'imported_by', 'imported_at', 'is_initial']
    list_filter = ['is_initial', 'imported_at']
    search_fields = ['lic_id', 'pipeline__pipeline_id', 'machine_id']
    readonly_fields = ['imported_at']
    ordering = ['-imported_at']


@admin.register(MachineFingerprint)
class MachineFingerprintAdmin(admin.ModelAdmin):
    """Admin configuration for MachineFingerprint model."""
    list_display = ['machine_id', 'hostname', 'created_at']
    search_fields = ['machine_id', 'hostname']
    readonly_fields = ['created_at']
    ordering = ['-created_at']


@admin.register(RSAKeyPair)
class RSAKeyPairAdmin(admin.ModelAdmin):
    """Admin configuration for RSAKeyPair model."""
    list_display = ['name', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name']
    readonly_fields = ['created_at']
    ordering = ['-created_at']
