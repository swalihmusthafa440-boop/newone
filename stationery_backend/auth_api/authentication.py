from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from .models import UserSecurityProfile


def get_token_version(user) -> int:
    profile = UserSecurityProfile.objects.filter(user=user).only('token_version').first()
    return profile.token_version if profile else 1


def validate_token_version(user, token) -> None:
    current_version = get_token_version(user)
    token_version = token.get('token_version')
    if token_version is None:
        # Backward compatibility for tokens issued prior to token_version:
        # valid only while user's token_version has not been bumped (== 1).
        if current_version != 1:
            raise AuthenticationFailed(
                'Session expired due to password reset. Please sign in again.',
                code='token_invalidated',
            )
    elif int(token_version) != int(current_version):
        raise AuthenticationFailed(
            'Session expired due to password reset. Please sign in again.',
            code='token_invalidated',
        )


class InvalidatableJWTAuthentication(JWTAuthentication):
    """JWT authentication that rejects tokens issued before a password reset."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        validate_token_version(user, validated_token)
        return user
