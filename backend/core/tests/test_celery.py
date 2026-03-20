import pytest
from django.test import override_settings


@pytest.mark.django_db
class TestCeleryTasks:
    
    def test_healthcheck_task_returns_healthy_status(self):
        from core.tasks import healthcheck_task
        result = healthcheck_task()
        assert result['status'] == 'healthy'
        assert 'timestamp' in result
        assert result['message'] == 'Celery is operational'
    
    def test_ping_task_returns_pong(self):
        from core.tasks import ping_task
        result = ping_task()
        assert result == 'pong'
    
    def test_healthcheck_task_apply_with_eager_mode(self):
        from core.tasks import healthcheck_task
        result = healthcheck_task.apply()
        assert result.get()['status'] == 'healthy'
    
    def test_ping_task_apply_with_eager_mode(self):
        from core.tasks import ping_task
        result = ping_task.apply()
        assert result.get() == 'pong'


@pytest.mark.django_db
class TestCeleryAppConfiguration:
    
    def test_celery_app_has_correct_name(self):
        from celery_app import app
        assert app.main == 'biopipe'
    
    def test_celery_tasks_registered(self):
        from celery_app import app
        task_names = list(app.tasks.keys())
        assert 'core.healthcheck' in task_names
        assert 'core.ping' in task_names
