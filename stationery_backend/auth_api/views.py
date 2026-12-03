from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from django.conf import settings
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from django.db import transaction
from .models import (
    PasswordResetSession,
    SECURITY_QUESTION_CHOICES,
    SECURITY_QUESTION_MAP,
    Store,
    UserRole,
    UserSecurityProfile,
    UserSecurityQuestion,
    normalize_phone_number,
    normalize_security_answer,
)
from .throttles import (
    ForgotPasswordThrottle,
    ResetPasswordThrottle,
    VerifySecurityAnswersThrottle,
)
from decimal import Decimal, InvalidOperation
from .store_permissions import get_owned_store

MAX_SECURITY_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
RESET_TOKEN_TTL_MINUTES = 10


def get_tokens_for_user(user):
    profile, _ = UserSecurityProfile.objects.get_or_create(user=user)
    refresh = RefreshToken.for_user(user)
    refresh['token_version'] = profile.token_version
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    }


def user_data(user):
    profile = UserSecurityProfile.objects.filter(user=user).first()
    role_obj = UserRole.objects.filter(user=user).first()
    has_security_questions = UserSecurityQuestion.objects.filter(user=user).count() == 3
    role_name = role_obj.role if role_obj else ('admin' if user.is_superuser else 'customer')
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
        'role': role_name,
        'mobile_number': profile.mobile_number if profile else '',
        'has_security_questions': has_security_questions,
    }




@api_view(['POST'])
@permission_classes([AllowAny])
def google_login_view(request):
    credential = request.data.get('credential')

    if not credential:
        return Response(
            {'detail': 'Google credential is required.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        google_user = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID
        )

        if google_user.get('iss') not in (
            'accounts.google.com',
            'https://accounts.google.com'
        ):
            return Response(
                {'detail': 'Invalid Google token issuer.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not google_user.get('email_verified'):
            return Response(
                {'detail': 'Please use a verified Google email.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        google_id = google_user.get('sub')
        email = google_user.get('email', '').lower().strip()

        if not google_id or not email:
            return Response(
                {'detail': 'Google account details are incomplete.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        username = f'google_{google_id}'

        with transaction.atomic():

            # Check whether this Google account has logged in before
            user = User.objects.filter(username=username).first()

            if user is None:

                # Find an existing account using the verified email
                existing_users = list(
                    User.objects.filter(email__iexact=email)[:2]
                )

                if len(existing_users) > 1:
                    return Response(
                        {'detail': 'Multiple accounts use this email. Please contact support.'},
                        status=status.HTTP_409_CONFLICT
                    )

                if len(existing_users) == 1:
                    # Use the existing account
                    user = existing_users[0]

                else:
                    # Create a new account only if email does not exist
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        first_name=google_user.get('given_name', ''),
                        last_name=google_user.get('family_name', '')
                    )

        tokens = get_tokens_for_user(user)

        return Response({
            **tokens,
            'user': user_data(user)
        })

    except ValueError:
        return Response(
            {'detail': 'Google sign-in verification failed.'},
            status=status.HTTP_401_UNAUTHORIZED
        )






@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    username_or_email = request.data.get('username', '').strip()
    password = request.data.get('password', '')

    if not username_or_email or not password:
        return Response({'detail': 'Username/email and password are required.'}, status=400)

    # First attempt direct authentication
    user = authenticate(username=username_or_email, password=password)

    # If direct authentication failed, lookup case-insensitively by username or email
    if not user:
        user_match = (
            User.objects.filter(username__iexact=username_or_email).first() or
            User.objects.filter(email__iexact=username_or_email).first()
        )
        if user_match:
            user = authenticate(username=user_match.username, password=password)

    if not user:
        return Response({'detail': 'Invalid username or password.'}, status=status.HTTP_401_UNAUTHORIZED)

    tokens = get_tokens_for_user(user)
    return Response({**tokens, 'user': user_data(user)})


@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    username = request.data.get('username', '').strip()
    email = request.data.get('email', '').strip()
    password = request.data.get('password', '')
    first_name = request.data.get('first_name', '').strip()
    last_name = request.data.get('last_name', '').strip()

    if not username or not password:
        return Response({'detail': 'Username and password are required.'}, status=400)
    if len(password) < 6:
        return Response({'detail': 'Password must be at least 6 characters.'}, status=400)

    if email:
        try:
            validate_email(email)
        except ValidationError:
            return Response({'email': ['Enter a valid email address.']}, status=400)

    if User.objects.filter(username__iexact=username).exists():
        return Response({'username': ['A user with this username already exists.']}, status=400)
    if email and User.objects.filter(email__iexact=email).exists():
        return Response({'email': ['A user with this email already exists.']}, status=400)

    user = User.objects.create_user(
        username=username, email=email, password=password,
        first_name=first_name, last_name=last_name,
    )
    tokens = get_tokens_for_user(user)
    return Response({**tokens, 'user': user_data(user)}, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def profile_view(request):
    user = request.user
    if request.method == 'GET':
        return Response(user_data(user))
    # PATCH - update profile
    user.first_name = request.data.get('first_name', user.first_name)
    user.last_name = request.data.get('last_name', user.last_name)
    new_email = request.data.get('email', user.email)
    if new_email and new_email != user.email:
        if User.objects.filter(email__iexact=new_email).exclude(id=user.id).exists():
            return Response({'email': ['A user with this email already exists.']}, status=400)
        user.email = new_email
    user.save()
    if 'mobile_number' in request.data:
        raw_mobile = str(request.data.get('mobile_number') or '').strip()
        norm_mobile = normalize_phone_number(raw_mobile) if raw_mobile else ''
        if raw_mobile and len(norm_mobile) < 7:
            return Response({'mobile_number': ['Enter a valid mobile number.']}, status=400)
        if norm_mobile:
            conflict = (
                UserSecurityProfile.objects
                .filter(mobile_number=norm_mobile)
                .exclude(user=user)
                .exists()
            )
            if conflict:
                return Response({'mobile_number': ['This mobile number is already linked to another account.']}, status=400)
        profile, _ = UserSecurityProfile.objects.get_or_create(user=user)
        profile.mobile_number = norm_mobile
        profile.save(update_fields=['mobile_number'])
    return Response(user_data(user))


@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def manage_user_roles(request, user_id=None):
    if not request.user.is_superuser:
        return Response(
            {'detail': 'Only the superuser can manage user roles.'},
            status=status.HTTP_403_FORBIDDEN
        )

    if request.method == 'GET':
        users = User.objects.all().order_by('id')
        data = []

        for user in users:
            role_info, _ = UserRole.objects.get_or_create(user=user)
            data.append({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': role_info.role,
                'is_superuser': user.is_superuser,
            })

        return Response(data)

    if user_id is None:
        return Response(
            {'detail': 'User ID is required.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        target_user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response(
            {'detail': 'User not found.'},
            status=status.HTTP_404_NOT_FOUND
        )

    if target_user.is_superuser:
        return Response(
            {'detail': 'Superuser role cannot be changed here.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    role = request.data.get('role')
    allowed_roles = ['customer', 'shop_owner', 'admin']

    if role not in allowed_roles:
        return Response(
            {'detail': 'Invalid role.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    role_info, _ = UserRole.objects.get_or_create(user=target_user)
    role_info.role = role
    role_info.save()

    return Response({
        'detail': 'User role updated successfully.',
        'user_id': target_user.id,
        'role': role_info.role,
    })


@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def store_location_view(request):

    try:
        store = get_owned_store(request.user)

        if store is None:
            return Response(
                {'detail': 'No store selected for this account.'},
                status=status.HTTP_403_FORBIDDEN
            )

    except Exception as e:
        return Response(
            {'detail': str(e)},
            status=status.HTTP_403_FORBIDDEN
        )

    if request.method == 'GET':
        return Response({
            'name': store.name,
            'admin_whatsapp_number': store.admin_whatsapp_number,
            'latitude': store.latitude,
            'longitude': store.longitude,
        })

    latitude = request.data.get('latitude', store.latitude)
    longitude = request.data.get('longitude', store.longitude)

    try:
        latitude = Decimal(str(latitude))
        longitude = Decimal(str(longitude))
    except (InvalidOperation, TypeError, ValueError):
        return Response(
            {'detail': 'Enter valid latitude and longitude.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not (-90 <= latitude <= 90):
        return Response(
            {'latitude': 'Latitude must be between -90 and 90.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not (-180 <= longitude <= 180):
        return Response(
            {'longitude': 'Longitude must be between -180 and 180.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    store.latitude = latitude
    store.longitude = longitude
    store.save(update_fields=['latitude', 'longitude'])

    return Response({
        'detail': 'Store location updated successfully.',
        'latitude': store.latitude,
        'longitude': store.longitude,
    })


def _get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _find_user_by_identifier(identifier: str):
    cleaned = (identifier or '').strip()
    if not cleaned:
        return None

    user = User.objects.filter(username__iexact=cleaned, is_active=True).first()
    if user:
        return user

    norm_phone = normalize_phone_number(cleaned)
    if len(norm_phone) >= 7:
        profile = (
            UserSecurityProfile.objects
            .select_related('user')
            .filter(mobile_number=norm_phone, user__is_active=True)
            .first()
        )
        if profile:
            return profile.user

        # Fallback to saved delivery address phone if it uniquely identifies one active user
        try:
            from orders.models import Address
            tail = norm_phone[-10:]
            matched_user_ids = list(
                Address.objects
                .filter(phone__endswith=tail, user__is_active=True)
                .values_list('user_id', flat=True)
                .distinct()[:2]
            )
            if len(matched_user_ids) == 1:
                return User.objects.filter(id=matched_user_ids[0], is_active=True).first()
        except Exception:
            pass

    return None


def _invalidate_user_sessions(user_id: int) -> None:
    """Delete active Django sessions belonging to the user."""
    target_id = str(user_id)
    for session in Session.objects.filter(expire_date__gt=timezone.now()):
        try:
            data = session.get_decoded()
            if str(data.get('_auth_user_id')) == target_id:
                session.delete()
        except Exception:
            continue


@api_view(['GET'])
@permission_classes([AllowAny])
def security_questions_view(request):
    available = [
        {'key': key, 'question': label}
        for key, label in SECURITY_QUESTION_CHOICES
    ]
    payload = {'available_questions': available}

    if request.user and request.user.is_authenticated:
        selected = list(
            UserSecurityQuestion.objects.filter(user=request.user).order_by('id')
        )
        payload['configured'] = len(selected) == 3
        payload['selected_questions'] = [
            {
                'key': item.question_key,
                'question': SECURITY_QUESTION_MAP.get(item.question_key, item.question_key),
            }
            for item in selected
        ]
        payload['updated_at'] = selected[0].updated_at.isoformat() if selected else None

    return Response(payload)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def setup_security_questions_view(request):
    user = request.user
    current_password = request.data.get('current_password', '')
    questions = request.data.get('questions')

    if user.has_usable_password():
        if not current_password or not user.check_password(current_password):
            return Response(
                {'detail': 'Current password is incorrect.'},
                status=status.HTTP_400_BAD_REQUEST
            )

    if not isinstance(questions, list) or len(questions) != 3:
        return Response(
            {'detail': 'Please select exactly 3 different security questions and provide answers for all 3.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    seen_keys = set()
    prepared = []

    for item in questions:
        if not isinstance(item, dict):
            return Response(
                {'detail': 'Invalid security question format.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        key = (item.get('question_key') or '').strip()
        answer = item.get('answer', '')

        if key not in SECURITY_QUESTION_MAP:
            return Response(
                {'detail': 'Invalid security question selected.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if key in seen_keys:
            return Response(
                {'detail': 'Please select 3 different security questions.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        seen_keys.add(key)

        normalized_answer = normalize_security_answer(answer)
        if not normalized_answer:
            return Response(
                {'detail': 'All 3 security question answers are required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        prepared.append((key, make_password(normalized_answer)))

    with transaction.atomic():
        UserSecurityProfile.objects.get_or_create(user=user)
        UserSecurityQuestion.objects.filter(user=user).delete()
        UserSecurityQuestion.objects.bulk_create([
            UserSecurityQuestion(user=user, question_key=key, answer_hash=ans_hash)
            for key, ans_hash in prepared
        ])

    return Response({
        'detail': 'Security questions saved successfully.',
        'configured': True,
        'selected_questions': [
            {'key': key, 'question': SECURITY_QUESTION_MAP[key]}
            for key, _ in prepared
        ],
    })


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ForgotPasswordThrottle])
def forgot_password_view(request):
    identifier = (request.data.get('identifier') or request.data.get('username') or '').strip()
    if not identifier:
        return Response(
            {'detail': 'Username or mobile number is required.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    user = _find_user_by_identifier(identifier)
    if user is None:
        return Response(
            {'detail': 'Unable to process password recovery for the provided details.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    profile, _ = UserSecurityProfile.objects.get_or_create(user=user)
    if profile.security_locked_until and profile.security_locked_until > timezone.now():
        return Response(
            {'detail': 'Too many failed recovery attempts. Please try again later.'},
            status=status.HTTP_429_TOO_MANY_REQUESTS
        )

    configured_questions = list(
        UserSecurityQuestion.objects.filter(user=user).order_by('id')
    )
    if len(configured_questions) != 3:
        return Response(
            {
                'configured': False,
                'detail': 'Password recovery via security questions is not configured for this account. Please sign in and set up security questions in Account Settings.',
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    return Response({
        'configured': True,
        'questions': [
            {
                'key': q.question_key,
                'question': SECURITY_QUESTION_MAP.get(q.question_key, q.question_key),
            }
            for q in configured_questions
        ],
        'detail': 'Please answer your security questions to continue.',
    })


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([VerifySecurityAnswersThrottle])
def verify_security_answers_view(request):
    identifier = (request.data.get('identifier') or request.data.get('username') or '').strip()
    answers = request.data.get('answers')
    generic_error = 'Verification failed. Please check your details and try again.'

    if not identifier or not isinstance(answers, list) or len(answers) != 3:
        return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)

    user = _find_user_by_identifier(identifier)
    if user is None:
        return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        profile, _ = UserSecurityProfile.objects.select_for_update().get_or_create(user=user)
        now = timezone.now()

        if profile.security_locked_until and profile.security_locked_until > now:
            return Response(
                {'detail': 'Too many failed verification attempts. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        stored_questions = {
            q.question_key: q
            for q in UserSecurityQuestion.objects.filter(user=user)
        }
        if len(stored_questions) != 3:
            return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)

        submitted_map = {}
        for item in answers:
            if not isinstance(item, dict):
                return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)
            key = (item.get('question_key') or '').strip()
            ans = normalize_security_answer(item.get('answer', ''))
            if not key or not ans or key in submitted_map:
                return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)
            submitted_map[key] = ans

        if set(submitted_map.keys()) != set(stored_questions.keys()):
            return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)

        # Evaluate all 3 answers without short-circuiting
        results = [
            check_password(submitted_map[key], q.answer_hash)
            for key, q in stored_questions.items()
        ]
        all_matched = all(results)

        if not all_matched:
            profile.failed_security_attempts += 1
            if profile.failed_security_attempts >= MAX_SECURITY_ATTEMPTS:
                profile.security_locked_until = now + timezone.timedelta(minutes=LOCKOUT_MINUTES)
                profile.save(update_fields=['failed_security_attempts', 'security_locked_until'])
                return Response(
                    {'detail': 'Too many failed verification attempts. Please try again later.'},
                    status=status.HTTP_429_TOO_MANY_REQUESTS
                )
            profile.save(update_fields=['failed_security_attempts'])
            return Response({'detail': generic_error}, status=status.HTTP_400_BAD_REQUEST)

        profile.failed_security_attempts = 0
        profile.security_locked_until = None
        profile.save(update_fields=['failed_security_attempts', 'security_locked_until'])

        # Invalidate any prior unused reset sessions for this user
        PasswordResetSession.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
        _, raw_token = PasswordResetSession.create_for_user(
            user=user,
            ttl_minutes=RESET_TOKEN_TTL_MINUTES,
            ip_address=_get_client_ip(request),
        )

    return Response({
        'reset_token': raw_token,
        'expires_in_seconds': RESET_TOKEN_TTL_MINUTES * 60,
        'detail': 'Security answers verified. You may now set a new password.',
    })


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ResetPasswordThrottle])
def reset_password_view(request):
    raw_token = (request.data.get('reset_token') or '').strip()
    new_password = request.data.get('new_password', '')
    confirm_password = request.data.get('confirm_password', '')

    if not raw_token or not new_password or not confirm_password:
        return Response(
            {'detail': 'Reset token, new password, and confirm password are required.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if new_password != confirm_password:
        return Response(
            {'detail': 'Passwords do not match.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    token_hash = PasswordResetSession.hash_token(raw_token)
    now = timezone.now()

    with transaction.atomic():
        session = (
            PasswordResetSession.objects
            .select_for_update()
            .select_related('user')
            .filter(token_hash=token_hash)
            .first()
        )
        if session is None or session.used_at is not None or session.expires_at <= now:
            return Response(
                {'detail': 'Invalid or expired password reset token.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = session.user
        try:
            validate_password(new_password, user=user)
        except ValidationError as exc:
            return Response(
                {'detail': exc.messages[0], 'errors': list(exc.messages)},
                status=status.HTTP_400_BAD_REQUEST
            )

        user.set_password(new_password)
        user.save(update_fields=['password'])

        session.used_at = now
        session.save(update_fields=['used_at'])
        PasswordResetSession.objects.filter(user=user, used_at__isnull=True).update(used_at=now)

        profile, _ = UserSecurityProfile.objects.select_for_update().get_or_create(user=user)
        profile.token_version += 1
        profile.token_valid_after = now
        profile.failed_security_attempts = 0
        profile.security_locked_until = None
        profile.save(update_fields=[
            'token_version',
            'token_valid_after',
            'failed_security_attempts',
            'security_locked_until',
        ])

        _invalidate_user_sessions(user.id)

    return Response({
        'detail': 'Password reset successful. Please sign in with your new password.',
    })


from django.contrib.auth import get_user_model
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenRefreshView
from .authentication import validate_token_version


class InvalidatableTokenRefreshSerializer(TokenRefreshSerializer):
    """Rejects refresh tokens whose token_version was invalidated by password reset."""

    def validate(self, attrs):
        refresh = RefreshToken(attrs['refresh'])
        user_id = refresh.get('user_id')
        if user_id is None:
            raise InvalidToken('Token contained no recognizable user identification.')

        UserModel = get_user_model()
        user = UserModel.objects.filter(pk=user_id, is_active=True).first()
        if user is None:
            raise AuthenticationFailed('User not found or inactive.', code='user_not_found')

        validate_token_version(user, refresh)
        return super().validate(attrs)


class CustomTokenRefreshView(TokenRefreshView):
    serializer_class = InvalidatableTokenRefreshSerializer