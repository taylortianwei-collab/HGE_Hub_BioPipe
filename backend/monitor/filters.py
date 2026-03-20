# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from django_filters import rest_framework as filters

from analysis.models import Batch


class BatchFilter(filters.FilterSet):
    status = filters.CharFilter(field_name="status", lookup_expr="iexact")
    pipeline = filters.CharFilter(field_name="pipeline__pipeline_id", lookup_expr="iexact")
    search = filters.CharFilter(method="filter_search", label="Search term")
    ordering = filters.OrderingFilter(
        fields=(
            ("created_at", "created_at"),
            ("started_at", "started_at"),
            ("completed_at", "completed_at"),
            ("status", "status"),
            ("batch_id", "batch_id"),
        ),
        field_labels={
            "created_at": "Created At",
            "started_at": "Started At",
            "completed_at": "Completed At",
            "status": "Status",
            "batch_id": "Batch ID",
        }
    )

    class Meta:
        model = Batch
        fields = ["status", "pipeline"]

    def filter_search(self, queryset, name, value):
        if not value:
            return queryset
        return (
            queryset.filter(batch_id__icontains=value)
            | queryset.filter(pipeline__abbreviation__icontains=value)
            | queryset.filter(status__icontains=value)
        ).distinct()
