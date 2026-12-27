import hashlib
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token, rotate_token
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView

from .models import Profile, SavedJob
from .serializers import (
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordConfirmationSerializer,
    PasswordResetRequestSerializer,
    PasswordResetSerializer,
    SignupSerializer,
    password_errors,
)
from .views_base import PrivateResponseMixin

User = get_user_model()


class AccountUserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()
    full_name = serializers.CharField(allow_blank=True)


class SessionSerializer(serializers.Serializer):
    user = AccountUserSerializer(allow_null=True)
    csrf_token = serializers.CharField()
    saved_ids = serializers.ListField(child=serializers.IntegerField())
    password_reset_enabled = serializers.BooleanField()


def session_data(request, user=None):
    account = None
    saved = []
    if user is not None and user.is_authenticated:
        name = Profile.objects.filter(user=user).values_list("full_name", flat=True).first() or ""
        account = {"id": user.pk, "email": user.email or user.username, "full_name": name}
        saved = list(SavedJob.objects.filter(user=user).values_list("job_id", flat=True))
    return {
        "user": account,
        "csrf_token": get_token(request._request),
        "saved_ids": saved,
        "password_reset_enabled": settings.PASSWORD_RESET_ENABLED,
    }


class IdentityThrottle(SimpleRateThrottle):
    scope = "account_identity"

    def get_cache_key(self, request, view):
        email = request.data.get("email", "")
        if not isinstance(email, str) or not email:
            return None
        ident = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


# SessionAuthentication protects authenticated mutations. Login and registration
# additionally require CSRF validation for anonymous requests.
@method_decorator(csrf_protect, name="dispatch")
class AccountView(PrivateResponseMixin, APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle, IdentityThrottle]
    throttle_scope = "account"


class SessionView(AccountView):
    throttle_classes = []

    @extend_schema(responses=SessionSerializer)
    def get(self, request):
        return Response(session_data(request, request.user))


class SignupView(AccountView):
    @extend_schema(request=SignupSerializer, responses={201: SessionSerializer})
    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=values["email"], email=values["email"], password=values["password"]
                )
                Profile.objects.create(user=user, full_name=values.get("full_name", ""))
        except IntegrityError:
            raise ValidationError({"email": "An account with this email already exists."}) from None
        login(request._request, user)
        return Response(session_data(request, user), status=status.HTTP_201_CREATED)


class LoginView(AccountView):
    @extend_schema(request=LoginSerializer, responses=SessionSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request._request,
            username=serializer.validated_data["email"].lower(),
            password=serializer.validated_data["password"],
        )
        if user is None:
            raise ValidationError({"detail": "Invalid email or password."})
        login(request._request, user)
        return Response(session_data(request, user))


class LogoutView(AccountView):
    permission_classes = [IsAuthenticated]
    throttle_classes = []

    @extend_schema(request=None, responses=SessionSerializer)
    def post(self, request):
        logout(request._request)
        rotate_token(request._request)
        return Response(session_data(request))


class PasswordChangeView(AccountView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=PasswordChangeSerializer, responses=SessionSerializer)
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["current_password"]):
            raise ValidationError({"current_password": "Incorrect current password."})
        password = serializer.validated_data["password"]
        password_errors(password, user)
        user.set_password(password)
        user.save(update_fields=["password"])
        update_session_auth_hash(request._request, user)
        return Response(session_data(request, user))


class PasswordResetRequestView(AccountView):
    @extend_schema(request=PasswordResetRequestSerializer, responses={204: None})
    def post(self, request):
        if not settings.PASSWORD_RESET_ENABLED:
            return Response(
                {"detail": "Password recovery is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            username=serializer.validated_data["email"].lower(), is_active=True
        ).first()
        if user and user.has_usable_password():
            params = urlencode(
                {
                    "reset_uid": urlsafe_base64_encode(force_bytes(user.pk)),
                    "reset_token": default_token_generator.make_token(user),
                }
            )
            link = f"{settings.PUBLIC_APP_URL.rstrip('/')}/?{params}"
            send_mail(
                "TorobJob password reset",
                f"Open this link to reset your TorobJob password:\n{link}\nThis link expires in one hour. If you did not request it, you can ignore this message.",
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(AccountView):
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=PasswordResetSerializer, responses={204: None})
    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        try:
            user_id = int(urlsafe_base64_decode(values["uid"]))
            if not 0 < user_id < 2**63:
                raise ValueError
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=user_id, is_active=True)
                if not default_token_generator.check_token(user, values["token"]):
                    raise ValueError
                password_errors(values["password"], user)
                user.set_password(values["password"])
                user.save(update_fields=["password"])
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            raise ValidationError({"detail": "This reset link is invalid or expired."}) from None
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeleteAccountView(AccountView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=PasswordConfirmationSerializer, responses=SessionSerializer)
    def delete(self, request):
        serializer = PasswordConfirmationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["password"]):
            raise ValidationError({"password": "Incorrect password."})
        with transaction.atomic():
            request.user.delete()
        logout(request._request)
        rotate_token(request._request)
        return Response(session_data(request))
