import factory
from factory.django import DjangoModelFactory
from pipelines.models import Pipeline


class PipelineFactory(DjangoModelFactory):
    class Meta:
        model = Pipeline
    
    pipeline_id = factory.Sequence(lambda n: f"test_pipeline_{n}")
    name = factory.Sequence(lambda n: f"Test Pipeline {n}")
    abbreviation = factory.Sequence(lambda n: f"TP{n}")
    version = "1.0.0"
    description = "A test pipeline for unit testing"
    category = "mNGS"
    vendor = "Test Vendor"
    homepage = "https://example.com"
    contact_name = "Test Contact"
    contact_email = "test@example.com"
    engine_type = "nextflow"
    engine_entry = "pipeline/main.nf"
    compute_runtime = "apptainer"
    compute_image = "test.sif"
    compute_image_size_mb = 500
    storage_path = factory.Sequence(lambda n: f"/tmp/pipelines/test_pipeline_{n}")
    tsv_columns = ["sample_id", "fastq_1", "fastq_2"]
    default_params = {"profile": "local", "params": {}}
    capabilities = ["taxonomic_profiling"]
    compatibility_os = ["linux"]
    compatibility_arch = ["x86_64"]
    is_active = True
