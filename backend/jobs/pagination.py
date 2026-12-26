from urllib.parse import urlsplit, urlunsplit

from rest_framework.pagination import PageNumberPagination


class JobPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 50

    @staticmethod
    def relative_link(url):
        if url is None:
            return None
        parts = urlsplit(url)
        return urlunsplit(("", "", parts.path, parts.query, ""))

    def get_next_link(self):
        return self.relative_link(super().get_next_link())

    def get_previous_link(self):
        return self.relative_link(super().get_previous_link())

    def get_paginated_response_schema(self, schema):
        response = super().get_paginated_response_schema(schema)
        for field in ("next", "previous"):
            response["properties"][field]["format"] = "uri-reference"
        return response
