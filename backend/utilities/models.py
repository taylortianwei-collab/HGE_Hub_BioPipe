from django.db import models
from django.conf import settings


class AuditLog(models.Model):
    """
    Audit log for tracking all user operations.
    Records POST/PUT/PATCH/DELETE operations with details.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )
    action = models.CharField(max_length=100, db_index=True)  # "pipeline_import", "license_import", "batch_create", etc.
    target_type = models.CharField(max_length=100)  # "Pipeline", "Batch", "License", etc.
    target_id = models.CharField(max_length=255)  # ID of the affected object
    details = models.JSONField(default=dict)  # Additional details about the action
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'utilities_audit_log'
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['action']),
            models.Index(fields=['target_type']),
            models.Index(fields=['created_at']),
            models.Index(fields=['user']),
        ]

    def __str__(self):
        return f"{self.action} on {self.target_type}:{self.target_id}"


class TaskMonitorSetting(models.Model):
    """
    User-specific settings for the Task Monitor page.
    Allows customization of visible columns, labels, and ordering.
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='monitor_settings'
    )
    visible_columns = models.JSONField(default=list)  # ["batch_id", "abbreviation", "status", ...]
    column_labels = models.JSONField(default=dict)  # {"batch_id": "Batch Code", "status": "Status", ...}
    column_order = models.JSONField(default=list)  # ["batch_id", "abbreviation", "status", ...]
    default_page_size = models.IntegerField(default=20)

    class Meta:
        db_table = 'utilities_monitor_setting'
        verbose_name = 'Task Monitor Setting'
        verbose_name_plural = 'Task Monitor Settings'

    def __str__(self):
        return f"Monitor settings for {self.user.email}"


class Notification(models.Model):
    """
    System notifications for users.
    Supports both user-specific and broadcast notifications.
    """
    LEVEL_CHOICES = [
        ('info', 'Info'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('error', 'Error'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications'
    )  # null = broadcast to all users
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='info', db_index=True)
    title = models.CharField(max_length=255)  # e.g., "Batch GTD20260319 Completed"
    message = models.TextField()  # Detailed message
    source = models.CharField(max_length=100, db_index=True)  # "batch_monitor", "license", "pipeline_import", "system"
    related_type = models.CharField(max_length=100, blank=True, default='')  # "Batch", "Pipeline", "Project"
    related_id = models.CharField(max_length=255, blank=True, default='')  # batch_id, pipeline_id, etc.
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'utilities_notification'
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['level']),
            models.Index(fields=['source']),
            models.Index(fields=['is_read']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"[{self.level}] {self.title}"


class LimsApiConfig(models.Model):
    """
    Configuration for LIMS API integration.
    Stores connection details for external LIMS systems.
    """
    AUTH_TYPE_CHOICES = [
        ('basic', 'Basic Auth'),
        ('token', 'Token Auth'),
        ('oauth', 'OAuth 2.0'),
    ]

    name = models.CharField(max_length=255, unique=True)
    base_url = models.URLField()
    auth_type = models.CharField(max_length=20, choices=AUTH_TYPE_CHOICES, default='basic')
    credentials = models.JSONField(default=dict)  # Encrypted storage for auth credentials
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='lims_configs'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'utilities_lims_config'
        verbose_name = 'LIMS API Config'
        verbose_name_plural = 'LIMS API Configs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return self.name
