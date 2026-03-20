from celery import shared_task
import time


@shared_task(name='core.healthcheck')
def healthcheck_task():
    """
    Simple healthcheck task to verify Celery is working.
    Returns a timestamp to confirm task execution.
    """
    return {
        'status': 'healthy',
        'timestamp': time.time(),
        'message': 'Celery is operational'
    }


@shared_task(name='core.ping')
def ping_task():
    """Simple ping task for testing."""
    return 'pong'
