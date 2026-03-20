from django.contrib import admin
from .models import Batch, Sample


class SampleInline(admin.TabularInline):
    """Inline admin for Sample model."""
    model = Sample
    extra = 0
    readonly_fields = ['sample_id', 'fastq_1', 'fastq_2', 'status', 'started_at', 'completed_at', 'license_deducted']
    fields = ['sample_id', 'status', 'license_deducted']


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    """Admin configuration for Batch model."""
    list_display = ['batch_id', 'pipeline', 'status', 'total_samples', 'completed_samples', 'failed_samples', 'created_by', 'created_at']
    list_filter = ['status', 'pipeline', 'created_at']
    search_fields = ['batch_id', 'pipeline__pipeline_id', 'pipeline__abbreviation']
    readonly_fields = ['created_at', 'started_at', 'completed_at', 'last_heartbeat', 'progress_percentage']
    ordering = ['-created_at']
    inlines = [SampleInline]
    
    fieldsets = (
        ('Identification', {
            'fields': ('batch_id', 'pipeline', 'project', 'status')
        }),
        ('Paths', {
            'fields': ('output_dir', 'sif_path', 'work_sh_path', 'log_path')
        }),
        ('Parameters', {
            'fields': ('parameters',)
        }),
        ('Process Tracking', {
            'fields': ('pid', 'celery_task_id', 'last_heartbeat')
        }),
        ('Progress', {
            'fields': ('total_samples', 'completed_samples', 'failed_samples', 'progress_percentage')
        }),
        ('Timestamps', {
            'fields': ('created_by', 'created_at', 'started_at', 'completed_at')
        }),
    )


@admin.register(Sample)
class SampleAdmin(admin.ModelAdmin):
    """Admin configuration for Sample model."""
    list_display = ['sample_id', 'batch', 'status', 'license_deducted', 'started_at', 'completed_at']
    list_filter = ['status', 'license_deducted', 'batch__pipeline']
    search_fields = ['sample_id', 'batch__batch_id']
    readonly_fields = ['started_at', 'completed_at']
    ordering = ['batch', 'sample_id']
