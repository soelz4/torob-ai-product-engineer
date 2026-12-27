from django.http import JsonResponse

from .uploads import MAX_RESUME_SIZE


class ResumeUploadLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST" and request.path == "/api/career/resumes/":
            try:
                length = int(request.META.get("CONTENT_LENGTH") or 0)
            except ValueError:
                length = 0
            if length > MAX_RESUME_SIZE + 256 * 1024:
                return JsonResponse({"file": ["Upload a PDF or DOCX file up to 5 MB."]}, status=413)
        return self.get_response(request)
