from django.utils.cache import add_never_cache_headers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView


class PrivateResponseMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        add_never_cache_headers(response)
        return response


class PrivateView(PrivateResponseMixin, APIView):
    permission_classes = [IsAuthenticated]
