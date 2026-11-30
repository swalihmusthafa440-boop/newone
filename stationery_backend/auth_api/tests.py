from datetime import timedelta
from django.core.cache import cache
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.test import APIClient

from .models import (
    PasswordResetSession,
    UserSecurityProfile,
    UserSecurityQuestion,
)


class AuthAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='johndoe',
            email='john@example.com',
            password='secretpassword123',
            first_name='John',
            last_name='Doe'
        )

    def test_login_with_username_case_insensitive(self):
        res = self.client.post('/api/auth/login/', {'username': 'JohnDoe', 'password': 'secretpassword123'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertIn('access', res.data)
        self.assertIn('refresh', res.data)
        self.assertEqual(res.data['user']['username'], 'johndoe')

    def test_login_with_email(self):
        res = self.client.post('/api/auth/login/', {'username': 'john@example.com', 'password': 'secretpassword123'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertIn('access', res.data)

    def test_login_invalid_password(self):
        res = self.client.post('/api/auth/login/', {'username': 'johndoe', 'password': 'wrongpassword'}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_register_new_user(self):
        payload = {
            'username': 'newuser',
            'email': 'new@example.com',
            'password': 'strongpassword123',
            'first_name': 'New',
            'last_name': 'User'
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_register_duplicate_username_fails(self):
        payload = {
            'username': 'johndoe',
            'email': 'different@example.com',
            'password': 'strongpassword123'
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, 400)


class SecurityQuestionsAndForgotPasswordTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password='OldStrongPassword!1',
            first_name='Alice',
            last_name='Smith',
        )
        UserSecurityProfile.objects.create(
            user=self.user,
            mobile_number='9876543210',
        )
        self.sample_questions = [
            {'question_key': 'first_school', 'answer': 'St. Xavier High'},
            {'question_key': 'childhood_nickname', 'answer': 'Ally'},
            {'question_key': 'favourite_food', 'answer': 'Masala Dosa'},
        ]

    def _setup_questions_for_alice(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            '/api/auth/security-questions/setup/',
            {
                'current_password': 'OldStrongPassword!1',
                'questions': self.sample_questions,
            },
            format='json',
        )
        self.client.force_authenticate(user=None)
        return res

    def test_get_security_questions_list(self):
        res = self.client.get('/api/auth/security-questions/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data['available_questions']), 5)

    def test_security_questions_setup_hashes_answers_and_hides_them(self):
        res = self._setup_questions_for_alice()
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['configured'])
        self.assertEqual(len(res.data['selected_questions']), 3)

        # Ensure plain-text answer is never stored or returned
        stored = UserSecurityQuestion.objects.filter(user=self.user)
        self.assertEqual(stored.count(), 3)
        for item in stored:
            self.assertNotIn('st. xavier', item.answer_hash.lower())
            self.assertNotIn('ally', item.answer_hash.lower())
            self.assertNotIn('masala dosa', item.answer_hash.lower())

        # GET as authenticated user must not expose answers
        self.client.force_authenticate(user=self.user)
        get_res = self.client.get('/api/auth/security-questions/')
        self.assertEqual(get_res.status_code, 200)
        self.assertTrue(get_res.data['configured'])
        for q in get_res.data['selected_questions']:
            self.assertNotIn('answer', q)
            self.assertNotIn('answer_hash', q)

    def test_duplicate_question_prevention(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            '/api/auth/security-questions/setup/',
            {
                'current_password': 'OldStrongPassword!1',
                'questions': [
                    {'question_key': 'first_school', 'answer': 'School A'},
                    {'question_key': 'first_school', 'answer': 'School B'},
                    {'question_key': 'first_pet', 'answer': 'Bruno'},
                ],
            },
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(UserSecurityQuestion.objects.filter(user=self.user).count(), 0)

    def test_setup_requires_valid_current_password(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            '/api/auth/security-questions/setup/',
            {
                'current_password': 'WrongPassword123',
                'questions': self.sample_questions,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(UserSecurityQuestion.objects.filter(user=self.user).count(), 0)

    def test_forgot_password_not_configured_message(self):
        res = self.client.post(
            '/api/auth/forgot-password/',
            {'identifier': 'alice'},
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data.get('configured'))
        self.assertIn('not configured', res.data['detail'].lower())

    def test_unknown_account_generic_response(self):
        res = self.client.post(
            '/api/auth/forgot-password/',
            {'identifier': 'nonexistent_user_xyz'},
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertNotIn('questions', res.data)

    def test_forgot_password_lookup_by_mobile_and_normalization(self):
        self._setup_questions_for_alice()
        res = self.client.post(
            '/api/auth/forgot-password/',
            {'identifier': '+91 98765-43210'},
            format='json',
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['configured'])
        self.assertEqual(len(res.data['questions']), 3)

        # Verify answers with different casing and extra spaces
        verify_res = self.client.post(
            '/api/auth/verify-security-answers/',
            {
                'identifier': '9876543210',
                'answers': [
                    {'question_key': 'first_school', 'answer': '  st.   XAVIER high '},
                    {'question_key': 'childhood_nickname', 'answer': 'ALLY'},
                    {'question_key': 'favourite_food', 'answer': 'masala   dosa'},
                ],
            },
            format='json',
        )
        self.assertEqual(verify_res.status_code, 200)
        self.assertIn('reset_token', verify_res.data)
        self.assertNotIn('access', verify_res.data)
        self.assertNotIn('refresh', verify_res.data)

    def test_incorrect_answers_and_lockout(self):
        self._setup_questions_for_alice()
        for attempt in range(4):
            res = self.client.post(
                '/api/auth/verify-security-answers/',
                {
                    'identifier': 'alice',
                    'answers': [
                        {'question_key': 'first_school', 'answer': 'Wrong'},
                        {'question_key': 'childhood_nickname', 'answer': 'Ally'},
                        {'question_key': 'favourite_food', 'answer': 'Masala Dosa'},
                    ],
                },
                format='json',
            )
            self.assertEqual(res.status_code, 400)

        # 5th failed attempt triggers lockout (429)
        res_5 = self.client.post(
            '/api/auth/verify-security-answers/',
            {
                'identifier': 'alice',
                'answers': [
                    {'question_key': 'first_school', 'answer': 'Wrong'},
                    {'question_key': 'childhood_nickname', 'answer': 'Ally'},
                    {'question_key': 'favourite_food', 'answer': 'Masala Dosa'},
                ],
            },
            format='json',
        )
        self.assertEqual(res_5.status_code, 429)

    def test_rate_limiting_on_forgot_password(self):
        for _ in range(10):
            res = self.client.post(
                '/api/auth/forgot-password/',
                {'identifier': 'unknown_user'},
                format='json',
            )
            self.assertEqual(res.status_code, 400)

        # 11th request within 1 minute is throttled
        throttled = self.client.post(
            '/api/auth/forgot-password/',
            {'identifier': 'unknown_user'},
            format='json',
        )
        self.assertEqual(throttled.status_code, 429)

    def test_expired_and_reused_reset_tokens_and_password_mismatch(self):
        self._setup_questions_for_alice()
        verify_res = self.client.post(
            '/api/auth/verify-security-answers/',
            {'identifier': 'alice', 'answers': self.sample_questions},
            format='json',
        )
        token = verify_res.data['reset_token']

        # Password mismatch
        mismatch_res = self.client.post(
            '/api/auth/reset-password/',
            {
                'reset_token': token,
                'new_password': 'NewStrongPassword!2',
                'confirm_password': 'DifferentPassword!2',
            },
            format='json',
        )
        self.assertEqual(mismatch_res.status_code, 400)

        # Successful reset
        ok_res = self.client.post(
            '/api/auth/reset-password/',
            {
                'reset_token': token,
                'new_password': 'NewStrongPassword!2',
                'confirm_password': 'NewStrongPassword!2',
            },
            format='json',
        )
        self.assertEqual(ok_res.status_code, 200)
        self.assertNotIn('access', ok_res.data)
        self.assertNotIn('refresh', ok_res.data)

        # Reused token fails
        reuse_res = self.client.post(
            '/api/auth/reset-password/',
            {
                'reset_token': token,
                'new_password': 'AnotherPassword!3',
                'confirm_password': 'AnotherPassword!3',
            },
            format='json',
        )
        self.assertEqual(reuse_res.status_code, 400)

        # Expired token fails
        _, expired_raw = PasswordResetSession.create_for_user(self.user, ttl_minutes=10)
        PasswordResetSession.objects.filter(
            token_hash=PasswordResetSession.hash_token(expired_raw)
        ).update(expires_at=timezone.now() - timedelta(minutes=1))

        exp_res = self.client.post(
            '/api/auth/reset-password/',
            {
                'reset_token': expired_raw,
                'new_password': 'AnotherPassword!4',
                'confirm_password': 'AnotherPassword!4',
            },
            format='json',
        )
        self.assertEqual(exp_res.status_code, 400)

    def test_full_reset_invalidates_existing_jwt_and_allows_new_login(self):
        self._setup_questions_for_alice()

        # Log in before reset to obtain existing access & refresh tokens
        login_res = self.client.post(
            '/api/auth/login/',
            {'username': 'alice', 'password': 'OldStrongPassword!1'},
            format='json',
        )
        self.assertEqual(login_res.status_code, 200)
        old_access = login_res.data['access']
        old_refresh = login_res.data['refresh']

        # Verify old access token works before reset
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {old_access}')
        prof_before = self.client.get('/api/auth/profile/')
        self.assertEqual(prof_before.status_code, 200)
        self.client.credentials()

        # Verify answers and reset password
        verify_res = self.client.post(
            '/api/auth/verify-security-answers/',
            {'identifier': 'alice', 'answers': self.sample_questions},
            format='json',
        )
        reset_res = self.client.post(
            '/api/auth/reset-password/',
            {
                'reset_token': verify_res.data['reset_token'],
                'new_password': 'BrandNewPassword!99',
                'confirm_password': 'BrandNewPassword!99',
            },
            format='json',
        )
        self.assertEqual(reset_res.status_code, 200)

        # Old access token is now rejected
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {old_access}')
        prof_after = self.client.get('/api/auth/profile/')
        self.assertEqual(prof_after.status_code, 401)
        self.client.credentials()

        # Old refresh token is now rejected
        refresh_after = self.client.post(
            '/api/auth/token/refresh/',
            {'refresh': old_refresh},
            format='json',
        )
        self.assertEqual(refresh_after.status_code, 401)

        # Old password fails
        old_login = self.client.post(
            '/api/auth/login/',
            {'username': 'alice', 'password': 'OldStrongPassword!1'},
            format='json',
        )
        self.assertEqual(old_login.status_code, 401)

        # New password succeeds and new access token works
        new_login = self.client.post(
            '/api/auth/login/',
            {'username': 'alice', 'password': 'BrandNewPassword!99'},
            format='json',
        )
        self.assertEqual(new_login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_login.data['access']}")
        prof_new = self.client.get('/api/auth/profile/')
        self.assertEqual(prof_new.status_code, 200)
        self.assertEqual(prof_new.data['username'], 'alice')
