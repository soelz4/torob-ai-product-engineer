from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Case, Exists, F, FloatField, OuterRef, Q, Value, When
from django.db.models.functions import Coalesce, Greatest
from pgvector.django import CosineDistance

from .models import DuplicateCandidate, JobIndex
from .provider import ProviderUnavailable, embed, model_key
from .text import local_embedding


def semantic_search(queryset, query, mode, allow_remote=True):
    local = local_embedding(query)
    vector = local
    field = "local_vector"
    indexes = JobIndex.objects.filter(
        source_updated_at=F("job__updated_at"), job_id__in=queryset.order_by().values("pk")
    )
    key = model_key("embedding")
    if allow_remote and key and indexes.filter(model_key=key).exists():
        try:
            vector = embed(query, feature="search", cache_public=True, timeout=4)
            field = "model_vector"
            indexes = indexes.filter(model_key=key)
        except ProviderUnavailable:
            pass
    if any(vector):
        threshold = 0.70 if field == "model_vector" else 0.08
        nearest_ids = list(
            indexes.annotate(distance=CosineDistance(field, vector))
            .order_by("distance")
            .values_list("job_id", flat=True)[:300]
        )
        # The nearest-neighbor query runs once, before the lexical/vector fusion.
        valid = Q(pk__in=nearest_ids, intelligence__source_updated_at=F("updated_at"))
        if field == "model_vector":
            valid &= Q(intelligence__model_key=key)
        queryset = queryset.annotate(
            semantic_score=Case(
                When(
                    valid,
                    then=Coalesce(
                        Value(1.0) - CosineDistance(f"intelligence__{field}", vector), Value(0.0)
                    ),
                ),
                default=Value(0.0),
                output_field=FloatField(),
            )
        )
    else:
        threshold = 0.08
        queryset = queryset.annotate(semantic_score=Value(0.0))
    lexical_query = SearchQuery(query, config="simple", search_type="plain")
    search = SearchVector("search_text", config="simple")
    queryset = queryset.annotate(search=search, lexical_rank=SearchRank(search, lexical_query))
    # Lexical results cover unindexed documents and provider outages; hybrid combines both signals.
    queryset = queryset.filter(Q(semantic_score__gte=threshold) | Q(search=lexical_query))
    rank = (
        Greatest(F("semantic_score"), F("lexical_rank"))
        if mode == "semantic"
        else Greatest(F("semantic_score") * 0.7, F("lexical_rank")) + F("lexical_rank") * 0.3
    )
    return queryset.annotate(rank=rank).order_by("-rank", "-published_at", "-pk")


def group_confirmed_duplicates(queryset):
    confirmed = DuplicateCandidate.objects.filter(
        status=DuplicateCandidate.Status.CONFIRMED,
        secondary_id=OuterRef("pk"),
        primary_id__in=queryset.order_by().values("pk"),
    )
    return queryset.exclude(Exists(confirmed))
