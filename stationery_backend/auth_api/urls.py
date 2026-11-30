from django.urls import path
from . import views


urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('profile/', views.profile_view, name='profile'),
    path('token/refresh/', views.CustomTokenRefreshView.as_view(), name='token_refresh'),
    path('google/', views.google_login_view, name='google_login'),
    path('security-questions/', views.security_questions_view, name='security_questions'),
    path('security-questions/setup/', views.setup_security_questions_view, name='security_questions_setup'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('verify-security-answers/', views.verify_security_answers_view, name='verify_security_answers'),
    path('reset-password/', views.reset_password_view, name='reset_password'),
    path('users/', views.manage_user_roles, name='manage_users'),
    path('users/<int:user_id>/role/', views.manage_user_roles, name='manage_user_role'),
    path('store/location/', views.store_location_view, name='store_location'),
]
