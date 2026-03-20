from django.db import models
from django.conf import settings


class Project(models.Model):
    """
    Project model for organizing batches and samples.
    """
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('closed', 'Closed'),
        ('delivered', 'Delivered'),
    ]

    name = models.CharField(max_length=255, unique=True, db_index=True)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', db_index=True)
    
    # User and timestamps
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='projects'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'projects_project'
        verbose_name = 'Project'
        verbose_name_plural = 'Projects'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return self.name


class ProjectSample(models.Model):
    """
    Many-to-many relationship between Project and Sample.
    Tracks which samples are associated with which projects.
    """
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='project_samples'
    )
    sample = models.ForeignKey(
        'analysis.Sample',
        on_delete=models.CASCADE,
        related_name='project_samples'
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'projects_project_sample'
        verbose_name = 'Project Sample'
        verbose_name_plural = 'Project Samples'
        unique_together = ['project', 'sample']
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.project.name} / {self.sample.sample_id}"


class ProjectDelivery(models.Model):
    """
    Tracks project delivery operations.
    Supports multiple delivery types: cloud, server, external storage, email.
    """
    DELIVERY_TYPE_CHOICES = [
        ('cloud', 'Cloud Storage (S3/GCS/Azure)'),
        ('server', 'Remote Server (SCP/rsync)'),
        ('external_storage', 'External Storage (NFS/USB)'),
        ('email', 'Email Attachment'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='deliveries'
    )
    delivery_type = models.CharField(max_length=50, choices=DELIVERY_TYPE_CHOICES)
    
    # Destination and configuration
    destination = models.TextField()  # URL, server path, email, or mount path
    config = models.JSONField(default=dict)  # Auth credentials, bucket name, etc.
    
    # File patterns
    include_patterns = models.JSONField(default=list)  # ["*.html", "*.tsv", "results/"]
    exclude_patterns = models.JSONField(default=list)  # ["work/", "*.log"]
    
    # Status tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    error_message = models.TextField(blank=True, default='')
    
    # Progress tracking
    total_files = models.IntegerField(default=0)
    transferred_files = models.IntegerField(default=0)
    total_size_bytes = models.BigIntegerField(default=0)
    
    # User and timestamps
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='initiated_deliveries'
    )
    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'projects_delivery'
        verbose_name = 'Project Delivery'
        verbose_name_plural = 'Project Deliveries'
        ordering = ['-initiated_at']
        indexes = [
            models.Index(fields=['project']),
            models.Index(fields=['status']),
            models.Index(fields=['initiated_at']),
        ]

    def __str__(self):
        return f"{self.project.name} -> {self.get_delivery_type_display()}"

    @property
    def progress_percentage(self):
        """Calculate transfer progress percentage."""
        if self.total_files == 0:
            return 0
        return round(self.transferred_files / self.total_files * 100, 1)
