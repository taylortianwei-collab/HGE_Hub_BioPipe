import factory
from factory.django import DjangoModelFactory
from utilities.models import AuditLog, TaskMonitorSetting, Notification, LimsApiConfig
from accounts.factories import CustomUserFactory


class AuditLogFactory(DjangoModelFactory):
    class Meta:
        model = AuditLog
    
    user = factory.SubFactory(CustomUserFactory)
    action = 'test_action'
    target_type = 'TestModel'
    target_id = factory.Sequence(lambda n: str(n))
    details = {'test': 'data'}
    ip_address = '127.0.0.1'


class TaskMonitorSettingFactory(DjangoModelFactory):
    class Meta:
        model = TaskMonitorSetting
    
    user = factory.SubFactory(CustomUserFactory)
    visible_columns = ['batch_id', 'abbreviation', 'status']
    column_labels = {
        'batch_id': 'Batch Code',
        'abbreviation': 'Pipeline',
        'status': 'Status'
    }
    column_order = ['batch_id', 'abbreviation', 'status']
    default_page_size = 20


class NotificationFactory(DjangoModelFactory):
    class Meta:
        model = Notification
    
    user = factory.SubFactory(CustomUserFactory)
    level = 'info'
    title = factory.Sequence(lambda n: f"Test Notification {n}")
    message = "This is a test notification message"
    source = 'system'
    related_type = ''
    related_id = ''


class LimsApiConfigFactory(DjangoModelFactory):
    class Meta:
        model = LimsApiConfig
    
    name = factory.Sequence(lambda n: f"Test LIMS {n}")
    base_url = 'https://lims.example.com/api'
    auth_type = 'basic'
    credentials = {'username': 'test', 'password': 'test'}
    is_active = True
    created_by = factory.SubFactory(CustomUserFactory)
