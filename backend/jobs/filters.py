from datetime import timedelta

import django_filters
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Exists, F, OuterRef, Q
from django.utils import timezone

from .models import Job
from .normalization import normalize
from .querysets import active_listing_queryset


class JobFilter(django_filters.FilterSet):
    mode = django_filters.ChoiceFilter(
        choices=[("keyword", "Keyword"), ("semantic", "Semantic"), ("hybrid", "Hybrid")],
        method="search_mode",
    )
    q = django_filters.CharFilter(method="search")
    location = django_filters.CharFilter(field_name="location", lookup_expr="iexact")
    category = django_filters.CharFilter(field_name="category", lookup_expr="iexact")
    company = django_filters.NumberFilter(field_name="company_id")
    salary_min = django_filters.NumberFilter(method="minimum_salary", min_value=0)
    salary_max = django_filters.NumberFilter(method="maximum_salary", min_value=0)
    days = django_filters.ChoiceFilter(
        choices=[
            ("1", "1 day"),
            ("3", "3 days"),
            ("7", "7 days"),
            ("14", "14 days"),
            ("30", "30 days"),
        ],
        method="published_since",
    )
    source = django_filters.CharFilter(method="source_filter")
    ids = django_filters.CharFilter(method="filter_ids", max_length=1000)
    ordering = django_filters.ChoiceFilter(
        choices=[("newest", "Newest"), ("salary", "Salary"), ("relevance", "Relevance")],
        method="order",
    )

    class Meta:
        model = Job
        fields = ("employment_type", "experience", "workplace")

    def search_mode(self, queryset, name, value):
        return queryset

    def filter_queryset(self, queryset):
        # Apply facets before selecting nearest vector candidates; sort after search.
        data = self.form.cleaned_data
        for name, value in data.items():
            if name not in ("q", "ordering"):
                queryset = self.filters[name].filter(queryset, value)
        queryset = self.filters["q"].filter(queryset, data.get("q"))
        return self.filters["ordering"].filter(queryset, data.get("ordering"))

    def search(self, queryset, name, value):
        value = normalize(value)[:255]
        if not value:
            return queryset
        mode = self.form.cleaned_data.get("mode")
        if mode in ("semantic", "hybrid"):
            from intelligence.search import semantic_search

            return semantic_search(queryset, value, mode, allow_remote=self.request is not None)
        vector = SearchVector("search_text", config="simple")
        query = SearchQuery(value, config="simple", search_type="plain")
        return (
            queryset.annotate(search=vector, rank=SearchRank(vector, query))
            .filter(search=query)
            .order_by("-rank", F("published_at").desc(nulls_last=True), "-id")
        )

    def minimum_salary(self, queryset, name, value):
        return queryset.filter(
            Q(salary_max__gte=value) | Q(salary_max__isnull=True, salary_min__gte=value)
        )

    def maximum_salary(self, queryset, name, value):
        return queryset.filter(
            Q(salary_min__lte=value) | Q(salary_min__isnull=True, salary_max__lte=value)
        )

    def published_since(self, queryset, name, value):
        return queryset.filter(published_at__gte=timezone.now() - timedelta(days=int(value)))

    def source_filter(self, queryset, name, value):
        return queryset.filter(
            Exists(active_listing_queryset().filter(job_id=OuterRef("pk"), source__slug=value))
        )

    def filter_ids(self, queryset, name, value):
        ids = value.split(",")
        if len(ids) > 50 or any(
            not item.isascii() or not item.isdigit() or len(item) > 18 for item in ids
        ):
            return queryset.none()
        return queryset.filter(pk__in=[int(item) for item in ids])

    def order(self, queryset, name, value):
        if value == "salary":
            return queryset.order_by(
                F("salary_max").desc(nulls_last=True), F("salary_min").desc(nulls_last=True), "-id"
            )
        if value == "relevance" and "rank" in queryset.query.annotations:
            return queryset.order_by("-rank", F("published_at").desc(nulls_last=True), "-id")
        return queryset.order_by(F("published_at").desc(nulls_last=True), "-id")
