# pyright: reportMissingImports=false, reportAttributeAccessIssue=false, reportArgumentType=false
import io

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def _auth_client(email: str = "tools.user@example.com", password: str = "StrongPass123!"):
    user_model = get_user_model()
    user, _ = user_model.objects.get_or_create(
        email=email,
        defaults={"password": "dummy"}
    )
    user.set_password(password)
    user.save()

    client = APIClient()
    login_response = client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": password},
        format="json",
    )
    token = login_response.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def _create_pipeline(pipeline_id: str, abbreviation: str = "TLS"):
    pipeline_model = apps.get_model("pipelines", "Pipeline")
    return pipeline_model.objects.create(
        pipeline_id=pipeline_id,
        name=f"Pipeline {pipeline_id}",
        abbreviation=abbreviation,
        version="1.0.0",
        storage_path="/tmp/pipeline",
        tsv_columns=["sample_id", "fastq_1", "fastq_2"],
        default_params={"profile": "docker"},
    )


class TestTsvTemplateAPI:
    def test_tsv_template_returns_downloadable_file(self):
        pipeline = _create_pipeline("tsv_template_pipe", abbreviation="TTP")

        client = _auth_client(email="tsv.auth@example.com")
        response = client.get(f"/api/v1/tools/tsv-template/{pipeline.pipeline_id}/")

        assert response.status_code == 200
        assert response["Content-Type"] == "text/tab-separated-values"
        assert "attachment" in response["Content-Disposition"]
        assert "sample_id\tfastq_1\tfastq_2" in response.content.decode("utf-8")

    def test_tsv_template_unknown_pipeline_returns_404(self):
        client = _auth_client(email="tsv.404@example.com")
        response = client.get("/api/v1/tools/tsv-template/unknown_pipeline/")
        assert response.status_code == 404


class TestBarcodeTsvGenerateAPI:
    def test_barcode_tsv_generates_file_from_csv_upload(self):
        csv_content = b"sample_id,barcode\nSample_A,BC001\nSample_B,BC002\n"
        mapping_file = SimpleUploadedFile(
            "mapping.csv",
            csv_content,
            content_type="text/csv",
        )

        client = _auth_client(email="barcode.auth@example.com")
        response = client.post(
            "/api/v1/tools/barcode-tsv-generate/",
            {
                "mapping_file": mapping_file,
                "sample_id_column": "sample_id",
                "barcode_column": "barcode",
                "fastq_pattern": "/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz",
                "flowcell_id": "FC001",
                "lane_ids": ["L001"],
            },
            format="multipart",
        )

        assert response.status_code == 200
        assert response["Content-Type"] == "text/tab-separated-values"
        content = response.content.decode("utf-8")
        assert "sample_id\tfastq_1\tfastq_2" in content
        assert "Sample_A\t" in content
        assert "Sample_B\t" in content

    def test_barcode_tsv_with_multiple_lanes(self):
        csv_content = b"sample_id,barcode\nSample_A,BC001\n"
        mapping_file = SimpleUploadedFile(
            "mapping.csv",
            csv_content,
            content_type="text/csv",
        )

        client = _auth_client(email="barcode.lanes@example.com")
        response = client.post(
            "/api/v1/tools/barcode-tsv-generate/",
            {
                "mapping_file": mapping_file,
                "sample_id_column": "sample_id",
                "barcode_column": "barcode",
                "fastq_pattern": "/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz",
                "flowcell_id": "FC001",
                "lane_ids": ["L001", "L002"],
            },
            format="multipart",
        )

        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "Sample_A\t" in content

    def test_barcode_tsv_with_xlsx_upload(self):
        from openpyxl import Workbook
        import io

        wb = Workbook()
        ws = wb.active
        ws['A1'] = 'sample_id'
        ws['B1'] = 'barcode'
        ws['A2'] = 'Sample_A'
        ws['B2'] = 'BC001'

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        xlsx_bytes = buffer.getvalue()
        
        mapping_file = SimpleUploadedFile(
            "mapping.xlsx",
            xlsx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        client = _auth_client(email="barcode.xlsx@example.com")
        response = client.post(
            "/api/v1/tools/barcode-tsv-generate/",
            {
                "mapping_file": mapping_file,
                "sample_id_column": "sample_id",
                "barcode_column": "barcode",
                "fastq_pattern": "/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz",
                "flowcell_id": "FC001",
                "lane_ids": ["L001"],
            },
            format="multipart",
        )

        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "Sample_A\t" in content

    def test_barcode_tsv_with_numeric_column_index(self):
        csv_content = b"col1,col2\nSample_A,BC001\nSample_B,BC002\n"
        mapping_file = SimpleUploadedFile(
            "mapping.csv",
            csv_content,
            content_type="text/csv",
        )

        client = _auth_client(email="barcode.numeric@example.com")
        response = client.post(
            "/api/v1/tools/barcode-tsv-generate/",
            {
                "mapping_file": mapping_file,
                "sample_id_column": "1",
                "barcode_column": "2",
                "fastq_pattern": "/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz",
                "flowcell_id": "FC001",
                "lane_ids": ["L001"],
            },
            format="multipart",
        )

        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "Sample_A\t" in content

    def test_barcode_tsv_missing_file_returns_400(self):
        client = _auth_client(email="barcode.missing@example.com")
        response = client.post(
            "/api/v1/tools/barcode-tsv-generate/",
            {
                "sample_id_column": "sample_id",
                "barcode_column": "barcode",
                "fastq_pattern": "/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz",
                "flowcell_id": "FC001",
                "lane_ids": ["L001"],
            },
            format="multipart",
        )

        assert response.status_code == 400
        assert "mapping_file" in response.data["detail"]

    def test_barcode_tsv_invalid_column_returns_400(self):
        csv_content = b"sample_id,barcode\nSample_A,BC001\n"
        mapping_file = SimpleUploadedFile(
            "mapping.csv",
            csv_content,
            content_type="text/csv",
        )

        client = _auth_client(email="barcode.invalid@example.com")
        response = client.post(
            "/api/v1/tools/barcode-tsv-generate/",
            {
                "mapping_file": mapping_file,
                "sample_id_column": "nonexistent_column",
                "barcode_column": "barcode",
                "fastq_pattern": "/data/{flowcell_id}_{lane_id}_{barcode_id}_R{read}.fastq.gz",
                "flowcell_id": "FC001",
                "lane_ids": ["L001"],
            },
            format="multipart",
        )

        assert response.status_code == 400


class TestMergeExpressionAPI:
    def test_merge_expression_returns_xlsx(self):
        file1 = SimpleUploadedFile(
            "expr1.tsv",
            b"gene\tvalue\nA\t1.0\nB\t2.0\n",
            content_type="text/tab-separated-values",
        )
        file2 = SimpleUploadedFile(
            "expr2.tsv",
            b"gene\tvalue\nA\t3.0\nB\t4.0\n",
            content_type="text/tab-separated-values",
        )

        client = _auth_client(email="expr.auth@example.com")
        response = client.post(
            "/api/v1/tools/merge-expression/",
            {
                "files": [file1, file2],
                "id_column": "gene",
                "value_column": "value",
            },
            format="multipart",
        )

        if response.status_code != 200:
            print(f"Response data: {response.data}")

        assert response.status_code == 200
        assert "application/vnd.openxmlformats" in response["Content-Type"]
        assert "merged_expression.xlsx" in response["Content-Disposition"]
        assert len(response.content) > 0

    def test_merge_expression_creates_union_of_ids(self):
        file1 = SimpleUploadedFile(
            "expr1.tsv",
            b"gene\tvalue\nA\t1.0\nB\t2.0\n",
            content_type="text/tab-separated-values",
        )
        file2 = SimpleUploadedFile(
            "expr2.tsv",
            b"gene\tvalue\nB\t3.0\nC\t4.0\n",
            content_type="text/tab-separated-values",
        )

        client = _auth_client(email="expr.union@example.com")
        response = client.post(
            "/api/v1/tools/merge-expression/",
            {
                "files": [file1, file2],
                "id_column": "gene",
                "value_column": "value",
            },
            format="multipart",
        )

        assert response.status_code == 200
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(response.content))
        ws = wb.active

        ids = [ws.cell(row=r, column=1).value for r in range(2, ws.max_row + 1)]
        assert "A" in ids
        assert "B" in ids
        assert "C" in ids

    def test_merge_expression_missing_files_returns_400(self):
        client = _auth_client(email="expr.missing@example.com")
        response = client.post(
            "/api/v1/tools/merge-expression/",
            {
                "id_column": "gene",
                "value_column": "value",
            },
            format="multipart",
        )

        assert response.status_code == 400
        assert "files" in response.data["detail"]


class TestMergeVcfAPI:
    def test_merge_vcf_returns_merged_vcf(self):
        vcf1 = SimpleUploadedFile(
            "sample1.vcf",
            b"##fileformat=VCFv4.2\n"
            b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSample1\n"
            b"chr1\t100\t.\tA\tT\t.\t.\t.\tGT\t0/1\n",
            content_type="text/plain",
        )
        vcf2 = SimpleUploadedFile(
            "sample2.vcf",
            b"##fileformat=VCFv4.2\n"
            b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSample2\n"
            b"chr1\t100\t.\tA\tT\t.\t.\t.\tGT\t1/1\n",
            content_type="text/plain",
        )

        client = _auth_client(email="vcf.auth@example.com")
        response = client.post(
            "/api/v1/tools/merge-vcf/",
            {
                "files": [vcf1, vcf2],
            },
            format="multipart",
        )

        assert response.status_code == 200
        assert response["Content-Type"] == "text/plain"
        assert "merged_variants.vcf" in response["Content-Disposition"]
        content = response.content.decode("utf-8")
        assert "Sample1" in content
        assert "Sample2" in content

    def test_merge_vcf_creates_union_of_variants(self):
        vcf1 = SimpleUploadedFile(
            "sample1.vcf",
            b"##fileformat=VCFv4.2\n"
            b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSample1\n"
            b"chr1\t100\t.\tA\tT\t.\t.\t.\tGT\t0/1\n"
            b"chr1\t200\t.\tG\tC\t.\t.\t.\tGT\t0/0\n",
            content_type="text/plain",
        )
        vcf2 = SimpleUploadedFile(
            "sample2.vcf",
            b"##fileformat=VCFv4.2\n"
            b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSample2\n"
            b"chr1\t100\t.\tA\tT\t.\t.\t.\tGT\t1/1\n"
            b"chr1\t300\t.\tC\tG\t.\t.\t.\tGT\t0/1\n",
            content_type="text/plain",
        )

        client = _auth_client(email="vcf.union@example.com")
        response = client.post(
            "/api/v1/tools/merge-vcf/",
            {
                "files": [vcf1, vcf2],
            },
            format="multipart",
        )

        assert response.status_code == 200
        content = response.content.decode("utf-8")
        lines = [l for l in content.split('\n') if not l.startswith('#')]
        variant_lines = [l for l in lines if l.strip()]
        assert len(variant_lines) == 3

    def test_merge_vcf_missing_files_returns_400(self):
        client = _auth_client(email="vcf.missing@example.com")
        response = client.post(
            "/api/v1/tools/merge-vcf/",
            {},
            format="multipart",
        )

        assert response.status_code == 400
        assert "files" in response.data["detail"]


class TestLimsApiConfigAPI:
    def test_list_lims_configs(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="lims.list@example.com", password="pass")

        lims_model = apps.get_model("utilities", "LimsApiConfig")
        lims_model.objects.create(
            name="Test LIMS 1",
            base_url="https://lims1.example.com",
            created_by=user,
        )
        lims_model.objects.create(
            name="Test LIMS 2",
            base_url="https://lims2.example.com",
            created_by=user,
        )

        client = _auth_client(email="lims.list.auth@example.com")
        response = client.get("/api/v1/lims-configs/")

        assert response.status_code == 200
        assert len(response.data) == 2

    def test_create_lims_config_superuser_only(self):
        user_model = get_user_model()
        user_model.objects.create_user(email="lims.normal@example.com", password="pass")

        client = _auth_client(email="lims.normal.auth@example.com")
        response = client.post(
            "/api/v1/lims-configs/",
            {
                "name": "New LIMS",
                "base_url": "https://new.lims.example.com",
            },
            format="json",
        )

        assert response.status_code == 403

    def test_create_lims_config_as_superuser(self):
        user_model = get_user_model()
        user_model.objects.create_user(
            email="lims.super@example.com",
            password="pass",
            is_superuser=True,
        )

        client = APIClient()
        login_response = client.post(
            "/api/v1/auth/login/",
            {"email": "lims.super@example.com", "password": "pass"},
            format="json",
        )
        token = login_response.data["access"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = client.post(
            "/api/v1/lims-configs/",
            {
                "name": "Super LIMS",
                "base_url": "https://super.lims.example.com",
            },
            format="json",
        )

        assert response.status_code == 201
        assert response.data["name"] == "Super LIMS"

    def test_lims_test_returns_501(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="lims.test@example.com", password="pass")

        lims_model = apps.get_model("utilities", "LimsApiConfig")
        config = lims_model.objects.create(
            name="Test LIMS",
            base_url="https://test.lims.example.com",
            created_by=user,
        )

        client = _auth_client(email="lims.test.auth@example.com")
        response = client.post(f"/api/v1/lims-configs/{config.id}/test/")

        assert response.status_code == 501
        assert "not implemented" in response.data["detail"].lower()

    def test_lims_sync_returns_501(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="lims.sync@example.com", password="pass")

        lims_model = apps.get_model("utilities", "LimsApiConfig")
        config = lims_model.objects.create(
            name="Sync LIMS",
            base_url="https://sync.lims.example.com",
            created_by=user,
        )

        client = _auth_client(email="lims.sync.auth@example.com")
        response = client.post(f"/api/v1/lims-configs/{config.id}/sync/")

        assert response.status_code == 501
        assert "not implemented" in response.data["detail"].lower()


class TestLimsPlanRoutesAPI:
    def test_lims_configs_list_plan_route(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="lims.plan.list@example.com", password="pass")

        lims_model = apps.get_model("utilities", "LimsApiConfig")
        lims_model.objects.create(
            name="Plan LIMS 1",
            base_url="https://plan1.lims.example.com",
            created_by=user,
        )
        lims_model.objects.create(
            name="Plan LIMS 2",
            base_url="https://plan2.lims.example.com",
            created_by=user,
        )

        client = _auth_client(email="lims.plan.list.auth@example.com")
        response = client.get("/api/v1/lims/configs/")

        assert response.status_code == 200
        assert len(response.data) == 2

    def test_lims_configs_create_plan_route(self):
        user_model = get_user_model()
        user_model.objects.create_user(
            email="lims.plan.super@example.com",
            password="pass",
            is_superuser=True,
        )

        client = APIClient()
        login_response = client.post(
            "/api/v1/auth/login/",
            {"email": "lims.plan.super@example.com", "password": "pass"},
            format="json",
        )
        token = login_response.data["access"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = client.post(
            "/api/v1/lims/configs/",
            {
                "name": "Plan Super LIMS",
                "base_url": "https://plan.super.lims.example.com",
            },
            format="json",
        )

        assert response.status_code == 201
        assert response.data["name"] == "Plan Super LIMS"

    def test_lims_configs_detail_plan_route(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="lims.plan.detail@example.com", password="pass")

        lims_model = apps.get_model("utilities", "LimsApiConfig")
        config = lims_model.objects.create(
            name="Plan Detail LIMS",
            base_url="https://plan.detail.lims.example.com",
            created_by=user,
        )

        client = _auth_client(email="lims.plan.detail.auth@example.com")
        response = client.get(f"/api/v1/lims/configs/{config.id}/")

        assert response.status_code == 200
        assert response.data["name"] == "Plan Detail LIMS"

    def test_lims_configs_test_plan_route_returns_501(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(email="lims.plan.test@example.com", password="pass")

        lims_model = apps.get_model("utilities", "LimsApiConfig")
        config = lims_model.objects.create(
            name="Plan Test LIMS",
            base_url="https://plan.test.lims.example.com",
            created_by=user,
        )

        client = _auth_client(email="lims.plan.test.auth@example.com")
        response = client.post(f"/api/v1/lims/configs/{config.id}/test/")

        assert response.status_code == 501
        assert "not implemented" in response.data["detail"].lower()

    def test_lims_sync_plan_route_returns_501(self):
        client = _auth_client(email="lims.plan.sync.auth@example.com")
        response = client.post("/api/v1/lims/sync/")

        assert response.status_code == 501
        assert "not implemented" in response.data["detail"].lower()
