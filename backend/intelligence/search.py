from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Case, Exists, F, FloatField, OuterRef, Q, Value, When
from django.db.models.functions import Coalesce, Greatest
from pgvector.django import CosineDistance

from .models import DuplicateCandidate, JobIndex
from .provider import ProviderUnavailable, embed, model_key
from .text import local_embedding


def semantic_search(queryset, query, mode, allow_remote=True):
    local = local_embedding(query)
    indexes = JobIndex.objects.filter(
        source_updated_at=F("job__updated_at"), job_id__in=queryset.order_by().values("pk")
    )
    key = model_key("embedding")
    model_vector = None
    if allow_remote and key and indexes.filter(model_key=key, model_vector__isnull=False).exists():
        try:
            model_vector = embed(query, feature="search", cache_public=True, timeout=4)
        except ProviderUnavailable:
            pass

    scores = []
    lexical_query = SearchQuery(query, config="simple", search_type="plain")
    matches = Q(search=lexical_query)
    local_indexes = indexes
    model_condition = Q(intelligence__model_key=key, intelligence__model_vector__isnull=False)

    def add_candidates(candidates, field, vector, threshold, scope):
        nonlocal matches
        if not any(vector):
            return
        nearest_ids = list(
            candidates.annotate(distance=CosineDistance(field, vector))
            .order_by("distance")
            .values_list("job_id", flat=True)[:300]
        )
        valid = Q(pk__in=nearest_ids, intelligence__source_updated_at=F("updated_at")) & scope
        scores.append(
            When(
                valid,
                then=Coalesce(
                    Value(1.0) - CosineDistance(f"intelligence__{field}", vector), Value(0.0)
                ),
            )
        )
        matches |= valid & Q(semantic_score__gte=threshold)

    if model_vector is not None:
        add_candidates(
            indexes.filter(model_key=key, model_vector__isnull=False),
            "model_vector",
            model_vector,
            0.70,
            model_condition,
        )
        local_indexes = indexes.exclude(model_key=key, model_vector__isnull=False)
    # During incremental enrichment, retain concept retrieval for every unindexed job.
    add_candidates(
        local_indexes,
        "local_vector",
        local,
        0.08,
        ~model_condition if model_vector is not None else Q(),
    )
    queryset = queryset.annotate(
        semantic_score=Case(*scores, default=Value(0.0), output_field=FloatField())
    )
    search = SearchVector("search_text", config="simple")
    queryset = queryset.annotate(
        search=search, lexical_rank=SearchRank(search, lexical_query)
    ).filter(matches)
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
