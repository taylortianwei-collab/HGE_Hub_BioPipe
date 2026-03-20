from django.db import models


class Pipeline(models.Model):
    """
    Pipeline model representing a bioinformatics workflow.
    Data is populated from manifest.yaml during pipeline import.
    """
    # Core identification
    pipeline_id = models.CharField(max_length=255, unique=True, db_index=True)
    name = models.CharField(max_length=500)
    abbreviation = models.CharField(max_length=50, db_index=True)
    version = models.CharField(max_length=50)
    description = models.TextField(blank=True, default='')
    
    # Metadata
    category = models.CharField(max_length=100, blank=True, default='')
    vendor = models.CharField(max_length=255, blank=True, default='')
    homepage = models.URLField(blank=True, default='')
    contact_name = models.CharField(max_length=255, blank=True, default='')
    contact_email = models.EmailField(blank=True, default='')
    
    # Engine configuration
    engine_type = models.CharField(max_length=50, default='nextflow')
    engine_entry = models.CharField(max_length=500, default='pipeline/main.nf')
    
    # Compute configuration
    compute_runtime = models.CharField(max_length=50, default='apptainer')
    compute_image = models.CharField(max_length=500, blank=True, default='')
    compute_image_size_mb = models.IntegerField(default=0)
    
    # Visual assets
    icon = models.ImageField(upload_to='pipeline_icons/', blank=True, null=True)
    readme_content = models.TextField(blank=True, default='')
    
    # Storage
    storage_path = models.CharField(max_length=1000)  # Path to extracted pipeline files
    
    # Dynamic configuration (JSON fields)
    tsv_columns = models.JSONField(default=list)  # ["sample_id", "fastq_1", "fastq_2"]
    default_params = models.JSONField(default=dict)  # {"profile": "local", "params": {...}}
    capabilities = models.JSONField(default=list)  # ["taxonomic_profiling", ...]
    compatibility_os = models.JSONField(default=list)  # ["linux", "macos"]
    compatibility_arch = models.JSONField(default=list)  # ["x86_64", "arm64"]
    
    # Status
    is_active = models.BooleanField(default=True, db_index=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'pipelines_pipeline'
        verbose_name = 'Pipeline'
        verbose_name_plural = 'Pipelines'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['pipeline_id']),
            models.Index(fields=['abbreviation']),
            models.Index(fields=['is_active']),
            models.Index(fields=['category']),
        ]

    def __str__(self):
        return f"{self.abbreviation} ({self.version})"

    @property
    def full_id(self):
        """Return the full pipeline identifier with version."""
        return f"{self.pipeline_id}_v{self.version}"
