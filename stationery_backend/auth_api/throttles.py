from rest_framework.throttling import SimpleRateThrottle


class IPScopedRateThrottle(SimpleRateThrottle):
    """Base IP-based rate throttle for unauthenticated recovery endpoints."""

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident,
        }


class ForgotPasswordThrottle(IPScopedRateThrottle):
    scope = 'forgot_password'


class VerifySecurityAnswersThrottle(IPScopedRateThrottle):
    scope = 'verify_security_answers'


class ResetPasswordThrottle(IPScopedRateThrottle):
    scope = 'reset_password'
