from django.contrib import admin
from .models import AuditLog, TaskMonitorSetting, Notification, LimsApiConfig


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Admin configuration for AuditLog model."""
    list_display = ['action', 'target_type', 'target_id', 'user', 'ip_address', 'created_at']
    list_filter = ['action', 'target_type', 'created_at']
    search_fields = ['target_id', 'user__email', 'action']
    readonly_fields = ['created_at']
    ordering = ['-created_at']
    
    def has_add_permission(self, request):
        """Prevent manual creation of audit logs."""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Prevent modification of audit logs."""
        return False


@admin.register(TaskMonitorSetting)
class TaskMonitorSettingAdmin(admin.ModelAdmin):
    """Admin configuration for TaskMonitorSetting model."""
    list_display = ['user', 'default_page_size', 'visible_columns']
    search_fields = ['user__email']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin configuration for Notification model."""
    list_display = ['title', 'level', 'user', 'source', 'is_read', 'created_at']
    list_filter = ['level', 'is_read', 'source', 'created_at']
    search_fields = ['title', 'message', 'user__email']
    readonly_fields = ['created_at']
    ordering = ['-created_at']


@admin.register(LimsApiConfig)
class LimsApiConfigAdmin(admin.ModelAdmin):
    """Admin configuration for LimsApiConfig model."""
    list_display = ['name', 'base_url', 'auth_type', 'is_active', 'created_by', 'created_at']
    list_filter = ['auth_type', 'is_active', 'created_at']
    search_fields = ['name', 'base_url']
    readonly_fields = ['created_at']
    ordering = ['-created_at']
