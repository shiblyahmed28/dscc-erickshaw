"""Identity & access: users, offices, roles, permissions, scopes, Keycloak sync."""

import uuid
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from .enums import Language, LoginResult, LoginSource, Theme, UserType


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def _create(self, email: str, password: str | None, **extra: Any) -> User:
        if not email:
            raise ValueError("An email address is required")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> User:
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("user_type", UserType.STAFF)
        if not extra["is_staff"] or not extra["is_superuser"]:
            raise ValueError("Superuser must have is_staff=True and is_superuser=True")
        return self._create(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Application user (AUTH_USER_MODEL), table ``iam_user`` (DATABASE.md §4).

    Keycloak authenticates; Django authorises (ADR-003). Django's built-in ``Permission`` and
    ``Group`` tables are NOT used for application RBAC; ``is_staff``/``is_superuser`` only gate
    the Django admin. ``posting_office`` (P1.2) and ``person`` / ``person_link_verified`` (P2.1)
    are added later as nullable columns.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    keycloak_sub = models.CharField(max_length=64, unique=True, null=True, blank=True)
    user_type = models.CharField(max_length=10, choices=UserType.choices, default=UserType.STAFF)
    email = models.EmailField(max_length=254, unique=True)
    phone = models.CharField(max_length=20, blank=True)
    full_name_bn = models.CharField(max_length=150, blank=True)
    full_name_en = models.CharField(max_length=150, blank=True)
    job_role = models.CharField(max_length=100, blank=True)
    designation_bn = models.CharField(max_length=150, blank=True)
    designation_en = models.CharField(max_length=150, blank=True)
    preferred_language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.BN
    )
    preferred_theme = models.CharField(max_length=5, choices=Theme.choices, default=Theme.DSCC)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email


class LoginEvent(models.Model):
    """Append-only login history synced from Keycloak events (DATABASE.md §4 `iam_login_event`).

    Keycloak events carry no id, so `kc_event_id` is a SHA-256 over the event's identifying
    fields; it makes the periodic sync idempotent.
    """

    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    at = models.DateTimeField()
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    result = models.CharField(max_length=12, choices=LoginResult.choices)
    source = models.CharField(
        max_length=16, choices=LoginSource.choices, default=LoginSource.KEYCLOAK_EVENT
    )
    kc_event_id = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "at"]), models.Index(fields=["at"])]
        ordering = ["-at"]

    def __str__(self) -> str:
        return f"{self.at:%Y-%m-%d %H:%M} {self.result} {self.user_id or '-'}"
