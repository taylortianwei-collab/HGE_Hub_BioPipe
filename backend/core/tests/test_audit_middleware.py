import pytest
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from rest_framework.test import APIRequestFactory
from utilities.models import AuditLog
from core.middleware import AuditLogMiddleware
from core.mixins import AuditMixin

User = get_user_model()


@pytest.mark.django_db
class TestAuditLogMiddleware:
    
    def test_middleware_logs_post_request(self):
        factory = RequestFactory()
        request = factory.post('/api/v1/pipelines/', {'name': 'test'})
        request.user = None
        
        def get_response(req):
            class MockResponse:
                status_code = 201
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        assert AuditLog.objects.count() == 1
        log = AuditLog.objects.first()
        assert 'post_' in log.action
        assert log.target_type == 'Pipelines'
        assert log.details['status_code'] == 201
    
    def test_middleware_logs_put_request(self):
        factory = RequestFactory()
        request = factory.put('/api/v1/pipelines/test-pipeline/', {'name': 'updated'})
        request.user = None
        
        def get_response(req):
            class MockResponse:
                status_code = 200
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        assert AuditLog.objects.count() == 1
        log = AuditLog.objects.first()
        assert 'put_' in log.action
    
    def test_middleware_logs_delete_request(self):
        factory = RequestFactory()
        request = factory.delete('/api/v1/pipelines/test-pipeline/')
        request.user = None
        
        def get_response(req):
            class MockResponse:
                status_code = 204
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        assert AuditLog.objects.count() == 1
        log = AuditLog.objects.first()
        assert 'delete_' in log.action
    
    def test_middleware_does_not_log_get_request(self):
        factory = RequestFactory()
        request = factory.get('/api/v1/pipelines/')
        request.user = None
        
        def get_response(req):
            class MockResponse:
                status_code = 200
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        assert AuditLog.objects.count() == 0
    
    def test_middleware_logs_authenticated_user(self):
        user = User.objects.create_user(email='test@example.com', password='testpass123')
        factory = RequestFactory()
        request = factory.post('/api/v1/pipelines/', {'name': 'test'})
        request.user = user
        
        def get_response(req):
            class MockResponse:
                status_code = 201
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        log = AuditLog.objects.first()
        assert log.user == user
    
    def test_middleware_captures_ip_address(self):
        factory = RequestFactory()
        request = factory.post('/api/v1/pipelines/', {'name': 'test'})
        request.user = None
        request.META['REMOTE_ADDR'] = '192.168.1.1'
        
        def get_response(req):
            class MockResponse:
                status_code = 201
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        log = AuditLog.objects.first()
        assert log.ip_address == '192.168.1.1'
    
    def test_middleware_captures_x_forwarded_for(self):
        factory = RequestFactory()
        request = factory.post('/api/v1/pipelines/', {'name': 'test'})
        request.user = None
        request.META['HTTP_X_FORWARDED_FOR'] = '10.0.0.1, 192.168.1.1'
        
        def get_response(req):
            class MockResponse:
                status_code = 201
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        log = AuditLog.objects.first()
        assert log.ip_address == '10.0.0.1'
    
    def test_middleware_logs_details_with_status_code(self):
        factory = RequestFactory()
        request = factory.post('/api/v1/pipelines/', {'name': 'test'})
        request.user = None
        
        def get_response(req):
            class MockResponse:
                status_code = 201
            return MockResponse()
        
        middleware = AuditLogMiddleware(get_response)
        response = middleware(request)
        
        log = AuditLog.objects.first()
        assert log.details['status_code'] == 201
        assert log.details['method'] == 'POST'
        assert log.details['path'] == '/api/v1/pipelines/'


@pytest.mark.django_db
class TestAuditMixin:
    
    def test_mixin_logs_create_action(self):
        from rest_framework import serializers
        from pipelines.models import Pipeline
        
        user = User.objects.create_user(email='test@example.com', password='testpass123')
        factory = APIRequestFactory()
        request = factory.post('/api/v1/pipelines/', {})
        request.user = user
        request.META['REMOTE_ADDR'] = '127.0.0.1'
        
        viewset = AuditMixin()
        viewset.request = request
        
        class MockSerializer:
            def save(self):
                return Pipeline(pipeline_id='test-pipeline', name='Test')
        
        viewset.perform_create(MockSerializer())
        
        assert AuditLog.objects.count() == 1
        log = AuditLog.objects.first()
        assert log.user == user
        assert 'create_' in log.action
        assert log.target_type == 'Pipeline'
    
    def test_mixin_logs_update_action(self):
        from pipelines.models import Pipeline
        
        user = User.objects.create_user(email='test@example.com', password='testpass123')
        factory = APIRequestFactory()
        request = factory.put('/api/v1/pipelines/test/', {})
        request.user = user
        request.META['REMOTE_ADDR'] = '127.0.0.1'
        
        viewset = AuditMixin()
        viewset.request = request
        
        class MockSerializer:
            def save(self):
                return Pipeline(pipeline_id='test-pipeline', name='Updated')
        
        viewset.perform_update(MockSerializer())
        
        log = AuditLog.objects.first()
        assert 'update_' in log.action
    
    def test_mixin_logs_delete_action(self):
        from pipelines.models import Pipeline
        
        user = User.objects.create_user(email='test@example.com', password='testpass123')
        factory = APIRequestFactory()
        request = factory.delete('/api/v1/pipelines/test/')
        request.user = user
        request.META['REMOTE_ADDR'] = '127.0.0.1'
        
        viewset = AuditMixin()
        viewset.request = request
        
        instance = Pipeline(pipeline_id='test-pipeline', name='Test')
        
        viewset._log_action('delete', instance)
        
        log = AuditLog.objects.first()
        assert 'delete_' in log.action
