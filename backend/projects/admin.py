from django.contrib import admin
from .models import Project, ProjectSample, ProjectDelivery


class ProjectSampleInline(admin.TabularInline):
    """Inline admin for ProjectSample model."""
    model = ProjectSample
    extra = 0
    readonly_fields = ['sample', 'added_at']
    fields = ['sample', 'added_at']


class ProjectDeliveryInline(admin.TabularInline):
    """Inline admin for ProjectDelivery model."""
    model = ProjectDelivery
    extra = 0
    readonly_fields = ['status', 'initiated_at', 'completed_at', 'total_files', 'transferred_files']
    fields = ['delivery_type', 'destination', 'status', 'initiated_at']


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    """Admin configuration for Project model."""
    list_display = ['name', 'status', 'created_by', 'created_at', 'closed_at', 'delivered_at']
    list_filter = ['status', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'closed_at', 'delivered_at']
    ordering = ['-created_at']
    inlines = [ProjectSampleInline, ProjectDeliveryInline]


@admin.register(ProjectSample)
class ProjectSampleAdmin(admin.ModelAdmin):
    """Admin configuration for ProjectSample model."""
    list_display = ['project', 'sample', 'added_at']
    list_filter = ['project', 'added_at']
    search_fields = ['project__name', 'sample__sample_id']
    readonly_fields = ['added_at']
    ordering = ['-added_at']


@admin.register(ProjectDelivery)
class ProjectDeliveryAdmin(admin.ModelAdmin):
    """Admin configuration for ProjectDelivery model."""
    list_display = ['project', 'delivery_type', 'status', 'initiated_by', 'initiated_at', 'progress_percentage']
    list_filter = ['delivery_type', 'status', 'initiated_at']
    search_fields = ['project__name', 'destination']
    readonly_fields = ['initiated_at', 'completed_at', 'total_files', 'transferred_files', 'total_size_bytes', 'progress_percentage']
    ordering = ['-initiated_at']
