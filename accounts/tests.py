"""Tests for user registration, login, profile management, and access control."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile


class AccountsAuthTests(TestCase):
    def setUp(self):
        self.register_url = reverse('accounts:register')
        self.login_url = reverse('accounts:login')
        self.profile_url = reverse('accounts:profile')
        self.dashboard_url = reverse('products:dashboard')

    def test_user_registration_creates_profile_and_logs_in(self):
        response = self.client.post(
            self.register_url,
            {
                'username': 'ananya',
                'first_name': 'Ananya',
                'last_name': 'Sharma',
                'email': 'Ananya@Example.com',
                'password1': 'StrongPass#2026',
                'password2': 'StrongPass#2026',
            },
        )
        self.assertRedirects(response, self.dashboard_url)
        user = User.objects.get(username='ananya')
        self.assertEqual(user.email, 'ananya@example.com')
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_duplicate_email_registration_rejected(self):
        User.objects.create_user(
            username='existing',
            email='same@example.com',
            password='Password#123',
        )
        response = self.client.post(
            self.register_url,
            {
                'username': 'newuser',
                'first_name': 'New',
                'last_name': 'User',
                'email': 'SAME@example.com',
                'password1': 'StrongPass#2026',
                'password2': 'StrongPass#2026',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_login_and_logout_flow(self):
        User.objects.create_user(
            username='rahul',
            email='rahul@example.com',
            password='Password#123',
        )
        response = self.client.post(
            self.login_url,
            {'username': 'rahul', 'password': 'Password#123'},
        )
        self.assertRedirects(response, self.dashboard_url)

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(logout_resp, self.login_url)

    def test_private_pages_require_authentication(self):
        for url_name in ('products:dashboard', 'products:product_list', 'accounts:profile', 'reminders:reminder_list'):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 302)
            self.assertIn(self.login_url, resp.url)

    def test_profile_update(self):
        user = User.objects.create_user(
            username='meera',
            email='meera@example.com',
            password='Password#123',
        )
        self.client.force_login(user)
        response = self.client.post(
            self.profile_url,
            {
                'first_name': 'Meera',
                'last_name': 'Nair',
                'email': 'meera.nair@example.com',
                'phone_number': '+91 9876543210',
                'location': 'Bengaluru',
                'email_reminders_enabled': False,
            },
        )
        self.assertRedirects(response, self.profile_url)
        user.refresh_from_db()
        user.profile.refresh_from_db()
        self.assertEqual(user.first_name, 'Meera')
        self.assertEqual(user.profile.location, 'Bengaluru')
        self.assertFalse(user.profile.email_reminders_enabled)

    def test_password_change_and_auth_pages_render(self):
        self.assertEqual(self.client.get(self.login_url).status_code, 200)
        self.assertEqual(self.client.get(self.register_url).status_code, 200)

        user = User.objects.create_user(
            username='kiran',
            email='kiran@example.com',
            password='OldPassword#123',
        )
        self.client.force_login(user)

        pw_url = reverse('accounts:password_change')
        self.assertEqual(self.client.get(pw_url).status_code, 200)
        resp = self.client.post(
            pw_url,
            {
                'old_password': 'OldPassword#123',
                'new_password1': 'NewPassword#456',
                'new_password2': 'NewPassword#456',
            },
        )
        self.assertRedirects(resp, self.profile_url)
        user.refresh_from_db()
        self.assertTrue(user.check_password('NewPassword#456'))

    def test_profile_rejects_invalid_or_duplicate_email_and_isolated_to_owner(self):
        other = User.objects.create_user(
            username='other_user',
            email='taken@example.com',
            password='Password#123',
        )
        user = User.objects.create_user(
            username='arjun',
            first_name='Arjun',
            last_name='Rao',
            email='arjun@example.com',
            password='Password#123',
        )
        self.client.force_login(user)

        get_resp = self.client.get(self.profile_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'arjun')
        self.assertContains(get_resp, 'Arjun Rao')
        self.assertContains(get_resp, 'arjun@example.com')

        # Invalid email format rejected
        bad_resp = self.client.post(
            self.profile_url,
            {
                'first_name': 'Arjun',
                'last_name': 'Rao',
                'email': 'not-an-email',
                'email_reminders_enabled': True,
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.email, 'arjun@example.com')

        # Duplicate email owned by another user rejected
        dup_resp = self.client.post(
            self.profile_url,
            {
                'first_name': 'Arjun',
                'last_name': 'Rao',
                'email': 'TAKEN@example.com',
                'email_reminders_enabled': True,
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.email, 'arjun@example.com')

        # Toggling notification preference saves cleanly without affecting other user
        toggle_resp = self.client.post(
            self.profile_url,
            {
                'first_name': 'Arjun',
                'last_name': 'Kumar',
                'email': 'arjun.kumar@example.com',
                'email_reminders_enabled': False,
            },
            follow=True,
        )
        self.assertContains(toggle_resp, 'Email notifications are disabled')
        user.refresh_from_db()
        user.profile.refresh_from_db()
        other.profile.refresh_from_db()
        self.assertEqual(user.get_full_name(), 'Arjun Kumar')
        self.assertEqual(user.email, 'arjun.kumar@example.com')
        self.assertFalse(user.profile.email_reminders_enabled)
        self.assertTrue(other.profile.email_reminders_enabled)
