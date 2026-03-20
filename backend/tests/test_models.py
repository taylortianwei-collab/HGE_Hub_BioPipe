import pytest
from django.db import IntegrityError
from django.utils import timezone

from accounts.models import CustomUser
from accounts.factories import CustomUserFactory, SuperUserFactory
from pipelines.models import Pipeline
from pipelines.factories import PipelineFactory
from licensing.models import LicenseBalance, LicenseImport, MachineFingerprint, RSAKeyPair
from licensing.factories import (
    LicenseBalanceFactory, LicenseImportFactory, 
    MachineFingerprintFactory, RSAKeyPairFactory
)
from analysis.models import Batch, Sample
from analysis.factories import BatchFactory, SampleFactory
from projects.models import Project, ProjectSample, ProjectDelivery
from projects.factories import ProjectFactory, ProjectSampleFactory, ProjectDeliveryFactory
from utilities.models import AuditLog, TaskMonitorSetting, Notification, LimsApiConfig
from utilities.factories import (
    AuditLogFactory, TaskMonitorSettingFactory, 
    NotificationFactory, LimsApiConfigFactory
)


pytestmark = pytest.mark.django_db


class TestCustomUser:
    def test_create_user(self):
        user = CustomUserFactory(email='test@example.com')
        assert user.email == 'test@example.com'
        assert user.is_active is True
        assert user.is_staff is False
        assert user.is_superuser is False
        assert str(user) == 'test@example.com'

    def test_create_superuser(self):
        admin = SuperUserFactory(email='admin@example.com')
        assert admin.email == 'admin@example.com'
        assert admin.is_staff is True
        assert admin.is_superuser is True

    def test_email_unique(self):
        CustomUserFactory(email='unique@example.com')
        with pytest.raises(IntegrityError):
            CustomUserFactory(email='unique@example.com')

    def test_username_field_is_email(self):
        assert CustomUser.USERNAME_FIELD == 'email'


class TestPipeline:
    def test_create_pipeline(self):
        pipeline = PipelineFactory(pipeline_id='test_pipeline_001')
        assert pipeline.pipeline_id == 'test_pipeline_001'
        assert pipeline.abbreviation == 'TP0'
        assert pipeline.version == '1.0.0'
        assert pipeline.is_active is True
        assert str(pipeline) == 'TP0 (1.0.0)'

    def test_pipeline_id_unique(self):
        PipelineFactory(pipeline_id='unique_pipeline')
        with pytest.raises(IntegrityError):
            PipelineFactory(pipeline_id='unique_pipeline')

    def test_full_id_property(self):
        pipeline = PipelineFactory(pipeline_id='mngs_m4_h3_dog', version='1.0.0')
        assert pipeline.full_id == 'mngs_m4_h3_dog_v1.0.0'

    def test_tsv_columns_json_field(self):
        pipeline = PipelineFactory(tsv_columns=['sample_id', 'fastq_1', 'fastq_2'])
        assert pipeline.tsv_columns == ['sample_id', 'fastq_1', 'fastq_2']

    def test_default_params_json_field(self):
        params = {'profile': 'local', 'params': {'key': 'value'}}
        pipeline = PipelineFactory(default_params=params)
        assert pipeline.default_params == params


class TestLicenseBalance:
    def test_create_license_balance(self):
        pipeline = PipelineFactory()
        balance = LicenseBalanceFactory(pipeline=pipeline, balance=100)
        assert balance.pipeline == pipeline
        assert balance.balance == 100
        assert str(balance) == f'{pipeline.abbreviation}: 100 remaining'

    def test_available_property(self):
        balance = LicenseBalanceFactory(balance=50)
        assert balance.available == 50

    def test_one_to_one_with_pipeline(self):
        pipeline = PipelineFactory()
        LicenseBalanceFactory(pipeline=pipeline)
        with pytest.raises(IntegrityError):
            LicenseBalanceFactory(pipeline=pipeline)

    def test_cascade_delete_with_pipeline(self):
        pipeline = PipelineFactory()
        balance = LicenseBalanceFactory(pipeline=pipeline)
        pipeline.delete()
        with pytest.raises(LicenseBalance.DoesNotExist):
            LicenseBalance.objects.get(pk=balance.pk)


class TestLicenseImport:
    def test_create_license_import(self):
        lic_import = LicenseImportFactory(amount=50)
        assert lic_import.amount == 50
        assert lic_import.is_initial is False

    def test_lic_id_unique(self):
        import uuid
        lic_id = uuid.uuid4()
        LicenseImportFactory(lic_id=lic_id)
        with pytest.raises(IntegrityError):
            LicenseImportFactory(lic_id=lic_id)


class TestMachineFingerprint:
    def test_create_machine_fingerprint(self):
        fp = MachineFingerprintFactory(machine_id='abc123')
        assert fp.machine_id == 'abc123'
        assert fp.hostname is not None

    def test_machine_id_unique(self):
        MachineFingerprintFactory(machine_id='unique_machine')
        with pytest.raises(IntegrityError):
            MachineFingerprintFactory(machine_id='unique_machine')


class TestRSAKeyPair:
    def test_create_rsa_keypair(self):
        keypair = RSAKeyPairFactory(name='Test Key')
        assert keypair.name == 'Test Key'
        assert keypair.is_active is True
        assert 'BEGIN PUBLIC KEY' in keypair.public_key


class TestBatch:
    def test_create_batch(self):
        batch = BatchFactory(batch_id='GTD20260319143052')
        assert batch.batch_id == 'GTD20260319143052'
        assert batch.status == 'pending'
        assert str(batch) == 'GTD20260319143052'

    def test_batch_id_unique(self):
        BatchFactory(batch_id='UNIQUE_BATCH_001')
        with pytest.raises(IntegrityError):
            BatchFactory(batch_id='UNIQUE_BATCH_001')

    def test_progress_percentage(self):
        batch = BatchFactory(total_samples=10, completed_samples=5, failed_samples=2)
        assert batch.progress_percentage == 70.0

    def test_progress_percentage_zero_samples(self):
        batch = BatchFactory(total_samples=0)
        assert batch.progress_percentage == 0

    def test_run_time_seconds_completed(self):
        batch = BatchFactory(
            started_at=timezone.now(),
            completed_at=timezone.now()
        )
        assert batch.run_time_seconds >= 0

    def test_run_time_seconds_running(self):
        batch = BatchFactory(started_at=timezone.now())
        assert batch.run_time_seconds >= 0

    def test_run_time_seconds_not_started(self):
        batch = BatchFactory()
        assert batch.run_time_seconds == 0

    def test_cascade_delete_samples(self):
        batch = BatchFactory()
        sample = SampleFactory(batch=batch)
        batch.delete()
        with pytest.raises(Sample.DoesNotExist):
            Sample.objects.get(pk=sample.pk)


class TestSample:
    def test_create_sample(self):
        sample = SampleFactory(sample_id='S001')
        assert sample.sample_id == 'S001'
        assert sample.status == 'pending'
        assert sample.license_deducted is False

    def test_get_fastq_1_list(self):
        sample = SampleFactory(fastq_1='f1.gz,f2.gz,f3.gz')
        assert sample.get_fastq_1_list() == ['f1.gz', 'f2.gz', 'f3.gz']

    def test_get_fastq_1_list_empty(self):
        sample = SampleFactory(fastq_1='')
        assert sample.get_fastq_1_list() == []

    def test_get_fastq_2_list(self):
        sample = SampleFactory(fastq_2='r1.gz,r2.gz')
        assert sample.get_fastq_2_list() == ['r1.gz', 'r2.gz']

    def test_str_representation(self):
        batch = BatchFactory(batch_id='GTD001')
        sample = SampleFactory(batch=batch, sample_id='S001')
        assert str(sample) == 'GTD001/S001'


class TestProject:
    def test_create_project(self):
        project = ProjectFactory(name='Test Project')
        assert project.name == 'Test Project'
        assert project.status == 'active'
        assert str(project) == 'Test Project'

    def test_project_name_unique(self):
        ProjectFactory(name='Unique Project')
        with pytest.raises(IntegrityError):
            ProjectFactory(name='Unique Project')


class TestProjectSample:
    def test_create_project_sample(self):
        project_sample = ProjectSampleFactory()
        assert project_sample.project is not None
        assert project_sample.sample is not None

    def test_unique_together_constraint(self):
        ps = ProjectSampleFactory()
        with pytest.raises(IntegrityError):
            ProjectSampleFactory(project=ps.project, sample=ps.sample)


class TestProjectDelivery:
    def test_create_project_delivery(self):
        delivery = ProjectDeliveryFactory(delivery_type='external_storage')
        assert delivery.delivery_type == 'external_storage'
        assert delivery.status == 'pending'

    def test_progress_percentage(self):
        delivery = ProjectDeliveryFactory(total_files=10, transferred_files=5)
        assert delivery.progress_percentage == 50.0


class TestAuditLog:
    def test_create_audit_log(self):
        log = AuditLogFactory(action='test_action')
        assert log.action == 'test_action'
        assert log.target_type == 'TestModel'
        assert str(log) == 'test_action on TestModel:0'

    def test_user_can_be_null(self):
        log = AuditLogFactory(user=None)
        assert log.user is None

    def test_not_affected_by_user_delete(self):
        user = CustomUserFactory()
        log = AuditLogFactory(user=user)
        user.delete()
        log.refresh_from_db()
        assert log.user is None


class TestTaskMonitorSetting:
    def test_create_task_monitor_setting(self):
        setting = TaskMonitorSettingFactory()
        assert setting.visible_columns == ['batch_id', 'abbreviation', 'status']
        assert setting.default_page_size == 20

    def test_one_to_one_with_user(self):
        user = CustomUserFactory()
        TaskMonitorSettingFactory(user=user)
        with pytest.raises(IntegrityError):
            TaskMonitorSettingFactory(user=user)

    def test_column_labels_english(self):
        setting = TaskMonitorSettingFactory()
        assert setting.column_labels['batch_id'] == 'Batch Code'
        assert setting.column_labels['status'] == 'Status'


class TestNotification:
    def test_create_notification(self):
        notification = NotificationFactory(level='success', title='Test')
        assert notification.level == 'success'
        assert notification.title == 'Test'
        assert notification.is_read is False

    def test_broadcast_notification(self):
        notification = NotificationFactory(user=None)
        assert notification.user is None

    def test_ordering_by_created_at(self):
        n1 = NotificationFactory()
        n2 = NotificationFactory()
        notifications = list(Notification.objects.all())
        assert notifications[0].pk == n2.pk
        assert notifications[1].pk == n1.pk


class TestLimsApiConfig:
    def test_create_lims_api_config(self):
        config = LimsApiConfigFactory(name='Test LIMS')
        assert config.name == 'Test LIMS'
        assert config.auth_type == 'basic'
        assert config.is_active is True

    def test_name_unique(self):
        LimsApiConfigFactory(name='Unique LIMS')
        with pytest.raises(IntegrityError):
            LimsApiConfigFactory(name='Unique LIMS')


class TestCascadeDeletion:
    def test_pipeline_delete_cascades_to_license_balance(self):
        pipeline = PipelineFactory()
        balance = LicenseBalanceFactory(pipeline=pipeline)
        pipeline.delete()
        with pytest.raises(LicenseBalance.DoesNotExist):
            LicenseBalance.objects.get(pk=balance.pk)

    def test_batch_delete_cascades_to_samples(self):
        batch = BatchFactory()
        sample1 = SampleFactory(batch=batch)
        sample2 = SampleFactory(batch=batch)
        batch.delete()
        assert Sample.objects.filter(pk__in=[sample1.pk, sample2.pk]).count() == 0

    def test_user_delete_sets_null_in_audit_log(self):
        user = CustomUserFactory()
        log = AuditLogFactory(user=user)
        user.delete()
        log.refresh_from_db()
        assert log.user is None

    def test_pipeline_delete_cascades_to_license_imports(self):
        pipeline = PipelineFactory()
        lic_import = LicenseImportFactory(pipeline=pipeline)
        pipeline.delete()
        with pytest.raises(LicenseImport.DoesNotExist):
            LicenseImport.objects.get(pk=lic_import.pk)


class TestRelationships:
    def test_pipeline_has_license_balance(self):
        pipeline = PipelineFactory()
        balance = LicenseBalanceFactory(pipeline=pipeline)
        assert pipeline.license_balance == balance

    def test_batch_has_pipeline(self):
        pipeline = PipelineFactory(abbreviation='GTD')
        batch = BatchFactory(pipeline=pipeline)
        assert batch.pipeline == pipeline

    def test_batch_has_project_nullable(self):
        project = ProjectFactory()
        batch = BatchFactory(project=project)
        assert batch.project == project

        batch_no_project = BatchFactory(project=None)
        assert batch_no_project.project is None

    def test_sample_has_batch(self):
        batch = BatchFactory()
        sample = SampleFactory(batch=batch)
        assert sample.batch == batch

    def test_project_has_batches(self):
        project = ProjectFactory()
        batch1 = BatchFactory(project=project)
        batch2 = BatchFactory(project=project)
        batches = list(project.batches.all())
        assert batches == [batch2, batch1]
