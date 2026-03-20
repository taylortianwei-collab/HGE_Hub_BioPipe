import factory
from factory.django import DjangoModelFactory
from projects.models import Project, ProjectSample, ProjectDelivery
from accounts.factories import CustomUserFactory


class ProjectFactory(DjangoModelFactory):
    class Meta:
        model = Project
    
    name = factory.Sequence(lambda n: f"Test Project {n}")
    description = "A test project for unit testing"
    status = 'active'
    created_by = factory.SubFactory(CustomUserFactory)


class ProjectSampleFactory(DjangoModelFactory):
    class Meta:
        model = ProjectSample
    
    project = factory.SubFactory(ProjectFactory)
    sample = factory.SubFactory('analysis.factories.SampleFactory')


class ProjectDeliveryFactory(DjangoModelFactory):
    class Meta:
        model = ProjectDelivery
    
    project = factory.SubFactory(ProjectFactory)
    delivery_type = 'external_storage'
    destination = '/tmp/delivery'
    config = {}
    include_patterns = ['*.html', '*.tsv']
    exclude_patterns = ['work/']
    status = 'pending'
    initiated_by = factory.SubFactory(CustomUserFactory)
