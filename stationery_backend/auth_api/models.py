
import hashlib
import secrets
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


SECURITY_QUESTION_CHOICES = [
    ('first_school', 'What was the name of your first school?'),
    ('childhood_nickname', 'What was your childhood nickname?'),
    ('favourite_food', 'What was your favourite childhood food?'),
    ('first_pet', 'What was the name of your first pet?'),
    ('favourite_teacher', 'Who was your favourite teacher?'),
]

SECURITY_QUESTION_MAP = dict(SECURITY_QUESTION_CHOICES)


def normalize_security_answer(answer: str) -> str:
    """Normalize security answer consistently before hashing or verification."""
    if not isinstance(answer, str):
        return ''
    return ' '.join(answer.strip().lower().split())


def normalize_phone_number(phone: str) -> str:
    """Extract digits from a phone/mobile number for consistent lookup."""
    if not isinstance(phone, str):
        return ''
    digits = ''.join(ch for ch in phone if ch.isdigit())
    # If 12 digits starting with 91 (India country code), keep last 10 digits as well
    if len(digits) == 12 and digits.startswith('91'):
        return digits[2:]
    if len(digits) == 11 and digits.startswith('0'):
        return digits[1:]
    return digits


class UserSecurityProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='security_profile'
    )
    mobile_number = models.CharField(max_length=20, blank=True, default='', db_index=True)
    token_version = models.PositiveIntegerField(default=1)
    token_valid_after = models.DateTimeField(null=True, blank=True)
    failed_security_attempts = models.PositiveIntegerField(default=0)
    security_locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'SecurityProfile({self.user.username})'


class UserSecurityQuestion(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='security_questions'
    )
    question_key = models.CharField(max_length=50, choices=SECURITY_QUESTION_CHOICES)
    answer_hash = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'question_key')
        ordering = ['id']

    def __str__(self):
        return f'{self.user.username} - {self.question_key}'


class PasswordResetSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='password_reset_sessions'
    )
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @staticmethod
    def hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()

    @classmethod
    def create_for_user(cls, user, ttl_minutes: int = 10, ip_address: str = None):
        raw_token = secrets.token_urlsafe(32)
        session = cls.objects.create(
            user=user,
            token_hash=cls.hash_token(raw_token),
            expires_at=timezone.now() + timezone.timedelta(minutes=ttl_minutes),
            ip_address=ip_address,
        )
        return session, raw_token

    def is_valid(self) -> bool:
        return self.used_at is None and self.expires_at > timezone.now()

    def __str__(self):
        return f'PasswordResetSession({self.user.username}, used={self.used_at is not None})'


class UserRole(models.Model):
    ROLE_CHOICES = [
        ('customer', 'Customer'),
        ('shop_owner', 'Shop Owner'),
        ('admin', 'Admin'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='role_info'
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='customer'
    )

    def __str__(self):
        return f'{self.user.username} - {self.role}'


class Store(models.Model):
    name = models.CharField(max_length=150)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_stores",
    )

    admin_whatsapp_number = models.CharField(max_length=20)

    # Store location
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )
    notification_email = models.EmailField(blank=True,null=True)

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    

    def __str__(self):
        return self.name