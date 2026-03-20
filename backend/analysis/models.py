from django.db import models
from django.conf import settings


class Batch(models.Model):
    """
    Batch model representing a single analysis run.
    Batch ID format: {abbreviation}{YYYYMMDDHHMMSS} (e.g., GTD20260319143052)
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('canceled', 'Canceled'),
    ]

    batch_id = models.CharField(max_length=50, unique=True, db_index=True)
    pipeline = models.ForeignKey(
        'pipelines.Pipeline',
        on_delete=models.CASCADE,
        related_name='batches'
    )
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='batches'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    
    # Paths
    output_dir = models.CharField(max_length=1000)
    sif_path = models.CharField(max_length=1000, blank=True, default='')
    work_sh_path = models.CharField(max_length=1000, blank=True, default='')
    log_path = models.CharField(max_length=1000, blank=True, default='')
    
    # Parameters
    parameters = models.JSONField(default=dict)
    
    # Process tracking
    pid = models.IntegerField(null=True, blank=True)  # Nextflow process PID
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)
    
    # Sample counts
    total_samples = models.IntegerField(default=0)
    completed_samples = models.IntegerField(default=0)
    failed_samples = models.IntegerField(default=0)
    
    # User and timestamps
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='batches'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    last_heartbeat = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'analysis_batch'
        verbose_name = 'Batch'
        verbose_name_plural = 'Batches'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['batch_id']),
            models.Index(fields=['status']),
            models.Index(fields=['pipeline']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return self.batch_id

    @property
    def progress_percentage(self):
        """Calculate progress percentage."""
        if self.total_samples == 0:
            return 0
        return round((self.completed_samples + self.failed_samples) / self.total_samples * 100, 1)

    @property
    def run_time_seconds(self):
        """Calculate run time in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        elif self.started_at:
            from django.utils import timezone
            return (timezone.now() - self.started_at).total_seconds()
        return 0


class Sample(models.Model):
    """
    Sample model representing a single sample within a batch.
    Multiple fastq files are stored as comma-separated strings.
    When generating TSV, multi-fastq samples are expanded to multiple rows.
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        related_name='samples'
    )
    sample_id = models.CharField(max_length=255, db_index=True)
    
    # Fastq paths (comma-separated for multiple files)
    # DB stores: "f1.gz,f2.gz" -> TSV output: 2 rows with same sample_id
    fastq_1 = models.TextField()  # Comma-separated paths for R1
    fastq_2 = models.TextField(blank=True, default='')  # Comma-separated paths for R2
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    
    # Output paths
    log_path = models.CharField(max_length=1000, blank=True, default='')
    result_dir = models.CharField(max_length=1000, blank=True, default='')
    report_path = models.CharField(max_length=1000, blank=True, default='')
    
    # Timestamps
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # License tracking
    license_deducted = models.BooleanField(default=False)  # Prevents double deduction

    class Meta:
        db_table = 'analysis_sample'
        verbose_name = 'Sample'
        verbose_name_plural = 'Samples'
        ordering = ['sample_id']
        indexes = [
            models.Index(fields=['sample_id']),
            models.Index(fields=['batch']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"{self.batch.batch_id}/{self.sample_id}"

    def get_fastq_1_list(self):
        """Return fastq_1 as a list of paths."""
        if not self.fastq_1:
            return []
        return [p.strip() for p in self.fastq_1.split(',') if p.strip()]

    def get_fastq_2_list(self):
        """Return fastq_2 as a list of paths."""
        if not self.fastq_2:
            return []
        return [p.strip() for p in self.fastq_2.split(',') if p.strip()]
