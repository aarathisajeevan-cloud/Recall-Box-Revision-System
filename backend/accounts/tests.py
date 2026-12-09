from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import UserProfile

User = get_user_model()


class AuthenticationAndProfileTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_login_profile_change_password_and_logout(self):
        # 1. Unauthenticated access must be rejected
        self.assertEqual(self.client.get('/api/auth/profile/').status_code, 401)
        self.assertEqual(self.client.post('/api/auth/logout/').status_code, 401)

        # 2. Register new user
        reg = self.client.post(
            '/api/auth/register/',
            {
                'username': 'Student_One',
                'email': 'Student1@Example.COM',
                'password': 'StrongPassword123',
                'full_name': 'Student One',
            },
            format='json',
        )
        self.assertEqual(reg.status_code, 201)
        self.assertIn('token', reg.data)
        self.assertEqual(reg.data['user']['username'], 'Student_One')
        self.assertEqual(reg.data['user']['email'], 'student1@example.com')
        self.assertEqual(reg.data['user']['full_name'], 'Student One')
        self.assertTrue(UserProfile.objects.filter(user__username='Student_One').exists())

        # Duplicate username / email (case-insensitive) rejected
        dup_u = self.client.post(
            '/api/auth/register/',
            {
                'username': 'student_one',
                'email': 'other@example.com',
                'password': 'StrongPassword123',
            },
            format='json',
        )
        self.assertEqual(dup_u.status_code, 400)

        dup_e = self.client.post(
            '/api/auth/register/',
            {
                'username': 'student_two',
                'email': 'student1@example.com',
                'password': 'StrongPassword123',
            },
            format='json',
        )
        self.assertEqual(dup_e.status_code, 400)

        # 3. Login by email (case-insensitive) and by username
        login_email = self.client.post(
            '/api/auth/login/',
            {'identifier': 'STUDENT1@EXAMPLE.COM', 'password': 'StrongPassword123'},
            format='json',
        )
        self.assertEqual(login_email.status_code, 200)
        token = login_email.data['token']

        bad_login = self.client.post(
            '/api/auth/login/',
            {'identifier': 'Student_One', 'password': 'WrongPassword'},
            format='json',
        )
        self.assertEqual(bad_login.status_code, 401)

        # 4. Authenticated profile GET & PATCH
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        prof_get = self.client.get('/api/auth/profile/')
        self.assertEqual(prof_get.status_code, 200)
        self.assertEqual(prof_get.data['user']['username'], 'Student_One')

        prof_patch = self.client.patch(
            '/api/auth/profile/',
            {'full_name': 'Updated Student', 'theme': 'dark', 'reminders_enabled': False},
            format='json',
        )
        self.assertEqual(prof_patch.status_code, 200)
        self.assertEqual(prof_patch.data['user']['full_name'], 'Updated Student')
        self.assertEqual(prof_patch.data['user']['theme'], 'dark')
        self.assertFalse(prof_patch.data['user']['reminders_enabled'])

        # 5. Change password rotates token
        bad_pwd = self.client.post(
            '/api/auth/change-password/',
            {
                'current_password': 'WrongPassword',
                'new_password': 'NewStrongPassword456',
                'confirm_password': 'NewStrongPassword456',
            },
            format='json',
        )
        self.assertEqual(bad_pwd.status_code, 400)

        ok_pwd = self.client.post(
            '/api/auth/change-password/',
            {
                'current_password': 'StrongPassword123',
                'new_password': 'NewStrongPassword456',
                'confirm_password': 'NewStrongPassword456',
            },
            format='json',
        )
        self.assertEqual(ok_pwd.status_code, 200)
        new_token = ok_pwd.data['token']
        self.assertNotEqual(new_token, token)

        # Old token no longer works
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.assertEqual(self.client.get('/api/auth/profile/').status_code, 401)

        # New token works
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {new_token}')
        self.assertEqual(self.client.get('/api/auth/profile/').status_code, 200)

        # 6. Logout invalidates token
        logout_res = self.client.post('/api/auth/logout/')
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(self.client.get('/api/auth/profile/').status_code, 401)
