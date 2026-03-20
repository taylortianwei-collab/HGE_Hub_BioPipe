import factory
from factory.django import DjangoModelFactory
from analysis.models import Batch, Sample
from accounts.factories import CustomUserFactory
from pipelines.factories import PipelineFactory
from projects.factories import ProjectFactory


class BatchFactory(DjangoModelFactory):
    class Meta:
        model = Batch
    
    batch_id = factory.Sequence(lambda n: f"GTD{20260319000000 + n}")
    pipeline = factory.SubFactory(PipelineFactory)
    project = factory.SubFactory(ProjectFactory)
    status = 'pending'
    output_dir = factory.Sequence(lambda n: f"/tmp/output/batch_{n}")
    sif_path = "/tmp/test.sif"
    work_sh_path = factory.Sequence(lambda n: f"/tmp/work_{n}.sh")
    log_path = factory.Sequence(lambda n: f"/tmp/log_{n}.txt")
    parameters = {"profile": "local"}
    total_samples = 0
    completed_samples = 0
    failed_samples = 0
    created_by = factory.SubFactory(CustomUserFactory)


class SampleFactory(DjangoModelFactory):
    class Meta:
        model = Sample
    
    batch = factory.SubFactory(BatchFactory)
    sample_id = factory.Sequence(lambda n: f"S{n:04d}")
    fastq_1 = factory.Sequence(lambda n: f"/data/sample_{n}_R1.fastq.gz")
    fastq_2 = factory.Sequence(lambda n: f"/data/sample_{n}_R2.fastq.gz")
    status = 'pending'
