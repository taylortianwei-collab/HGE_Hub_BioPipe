from django.contrib import admin
from .models import Pipeline


@admin.register(Pipeline)
class PipelineAdmin(admin.ModelAdmin):
    """Admin configuration for Pipeline model."""
    list_display = ['pipeline_id', 'name', 'abbreviation', 'version', 'category', 'is_active', 'created_at']
    list_filter = ['is_active', 'category', 'engine_type', 'compute_runtime']
    search_fields = ['pipeline_id', 'name', 'abbreviation', 'description']
    readonly_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']
    
    fieldsets = (
        ('Identification', {
            'fields': ('pipeline_id', 'name', 'abbreviation', 'version', 'description')
        }),
        ('Metadata', {
            'fields': ('category', 'vendor', 'homepage', 'contact_name', 'contact_email')
        }),
        ('Engine', {
            'fields': ('engine_type', 'engine_entry')
        }),
        ('Compute', {
            'fields': ('compute_runtime', 'compute_image', 'compute_image_size_mb')
        }),
        ('Assets', {
            'fields': ('icon', 'readme_content', 'storage_path')
        }),
        ('Configuration', {
            'fields': ('tsv_columns', 'default_params', 'capabilities', 'compatibility_os', 'compatibility_arch')
        }),
        ('Status', {
            'fields': ('is_active', 'created_at', 'updated_at')
        }),
    )
