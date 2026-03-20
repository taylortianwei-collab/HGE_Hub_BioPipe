"""
Celery task configuration for BioPipe.
Defines task routes, timeouts, and retry policies.
"""

CELERY_TASK_ROUTES = {
    'core.tasks.*': {'queue': 'default'},
    'executor.tasks.*': {'queue': 'executor'},
}

CELERY_TASK_DEFAULT_QUEUE = 'default'

CELERY_TASK_SOFT_TIME_LIMIT = 3600
CELERY_TASK_TIME_LIMIT = 7200

CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True

CELERY_TASK_DEFAULT_RETRY_DELAY = 60
CELERY_TASK_MAX_RETRIES = 3
