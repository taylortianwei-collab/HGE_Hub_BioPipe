"""
Celery configuration for BioPipe project.
Uses Redis as the message broker and result backend.
"""
import os
from celery import Celery

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'biopipe.settings')

# Create the Celery app
app = Celery('biopipe')

# Load config from Django settings with the CELERY_ namespace
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks from all installed apps
app.autodiscover_tasks()

app.conf.beat_schedule = {
    **getattr(app.conf, "beat_schedule", {}),
    "executor-monitor-batch-status": {
        "task": "executor.monitor_batch",
        "schedule": 10.0,
    },
}


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery configuration."""
    print(f'Request: {self.request!r}')
