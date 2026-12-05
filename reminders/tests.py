"""Tests for reminder generation, duplicate email prevention, and management command."""

from datetime import timedelta
from io import StringIO
import smtplib
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from products.models import Product
from warranties.models import Warranty

from .models import ReminderNotification
from .services import process_upcoming_reminders


class ReminderSystemTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='reminder_user',
            email='user@example.com',
            password='Password#123',
        )
        self.today = timezone.localdate()

    def _make_product_with_days_left(self, name: str, days_left: int) -> Warranty:
        expiry = self.today + timedelta(days=days_left)
        product = Product.objects.create(
            user=self.user,
            name=name,
            brand='Samsung',
            category=Product.Category.ELECTRONICS,
            purchase_date=expiry - timedelta(days=365),
        )
        return Warranty.objects.create(
            product=product,
            duration_months=12,
            start_date=expiry - timedelta(days=365),
            expiry_date=expiry,
        )

    @override_settings(
        EMAIL_ENABLED=False,
        EMAIL_BACKEND='django.core.mail.backends.dummy.EmailBackend',
    )
    def test_does_not_pretend_emails_sent_when_smtp_unconfigured(self):
        self._make_product_with_days_left('TV 30d', 30)

        out = StringIO()
        call_command('process_reminders', stdout=out)
        output_text = out.getvalue()

        self.assertIn('SMTP is NOT configured', output_text)
        self.assertEqual(len(mail.outbox), 0)

        reminder = ReminderNotification.objects.get(product__name='TV 30d')
        self.assertEqual(reminder.interval_days, ReminderNotification.Interval.THIRTY_DAYS)
        self.assertEqual(
            reminder.email_status,
            ReminderNotification.EmailStatus.SKIPPED_NOT_CONFIGURED,
        )
        self.assertIsNone(reminder.email_sent_at)

    @override_settings(
        EMAIL_ENABLED=True,
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    )
    def test_sends_emails_at_30_7_1_days_and_prevents_duplicates(self):
        self._make_product_with_days_left('Item 30d', 30)
        self._make_product_with_days_left('Item 7d', 7)
        self._make_product_with_days_left('Item 1d', 1)
        self._make_product_with_days_left('Item Safe 90d', 90)
        self._make_product_with_days_left('Item Expired', -2)

        stats_first = process_upcoming_reminders(reference_date=self.today, send_emails=True)
        self.assertEqual(stats_first.emails_sent, 3)
        self.assertEqual(len(mail.outbox), 3)

        # Safe item (90d) should not create any reminder
        self.assertFalse(
            ReminderNotification.objects.filter(product__name='Item Safe 90d').exists()
        )
        # Expired item gets an in-app notification with NOT_APPLICABLE email status
        expired_rem = ReminderNotification.objects.get(product__name='Item Expired')
        self.assertEqual(expired_rem.interval_days, ReminderNotification.Interval.EXPIRED)
        self.assertEqual(expired_rem.email_status, ReminderNotification.EmailStatus.NOT_APPLICABLE)

        # Second run must NOT send duplicate emails
        stats_second = process_upcoming_reminders(reference_date=self.today, send_emails=True)
        self.assertEqual(stats_second.emails_sent, 0)
        self.assertEqual(stats_second.emails_already_sent, 3)
        self.assertEqual(len(mail.outbox), 3)

    def test_reminder_list_and_status_actions_require_ownership(self):
        self._make_product_with_days_left('Router', 5)
        self.client.force_login(self.user)

        resp = self.client.get(reverse('reminders:reminder_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Router')

        reminder = ReminderNotification.objects.get(product__name='Router')
        update_resp = self.client.post(
            reverse('reminders:update_status', args=[reminder.pk]),
            {'status': ReminderNotification.Status.READ},
        )
        self.assertRedirects(update_resp, reverse('reminders:reminder_list'))
        reminder.refresh_from_db()
        self.assertEqual(reminder.status, ReminderNotification.Status.READ)

        # Another user cannot mutate this reminder
        other_user = User.objects.create_user(
            username='intruder',
            email='intruder@example.com',
            password='Password#123',
        )
        self.client.force_login(other_user)
        self.assertEqual(
            self.client.post(
                reverse('reminders:update_status', args=[reminder.pk]),
                {'status': ReminderNotification.Status.DISMISSED},
            ).status_code,
            404,
        )

    @override_settings(
        EMAIL_ENABLED=True,
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    )
    def test_escalating_interval_supersedes_older_unread_reminder(self):
        warranty = self._make_product_with_days_left('Laptop Escalation', 30)

        process_upcoming_reminders(reference_date=self.today, send_emails=True)
        rem_30 = ReminderNotification.objects.get(
            warranty=warranty,
            interval_days=ReminderNotification.Interval.THIRTY_DAYS,
        )
        self.assertEqual(rem_30.status, ReminderNotification.Status.UNREAD)
        self.assertEqual(rem_30.email_status, ReminderNotification.EmailStatus.SENT)

        # Simulate 23 days later (7 days remaining)
        future_day = self.today + timedelta(days=23)
        process_upcoming_reminders(reference_date=future_day, send_emails=True)

        rem_30.refresh_from_db()
        rem_7 = ReminderNotification.objects.get(
            warranty=warranty,
            interval_days=ReminderNotification.Interval.SEVEN_DAYS,
        )
        self.assertEqual(rem_30.status, ReminderNotification.Status.DISMISSED)
        self.assertEqual(rem_30.email_status, ReminderNotification.EmailStatus.SENT)
        self.assertEqual(rem_7.status, ReminderNotification.Status.UNREAD)
        self.assertEqual(rem_7.email_status, ReminderNotification.EmailStatus.SENT)
        self.assertEqual(len(mail.outbox), 2)

    def test_skipped_reminder_sends_after_smtp_is_configured(self):
        self._make_product_with_days_left('Monitor 20d', 20)

        with override_settings(
            EMAIL_ENABLED=False,
            EMAIL_BACKEND='django.core.mail.backends.dummy.EmailBackend',
        ):
            stats_off = process_upcoming_reminders(reference_date=self.today, send_emails=True)
            self.assertEqual(stats_off.reminders_created, 1)
            self.assertEqual(stats_off.emails_sent, 0)
            self.assertEqual(len(mail.outbox), 0)

        # Once SMTP is enabled, the existing reminder is delivered without creating duplicates
        with override_settings(
            EMAIL_ENABLED=True,
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        ):
            stats_on = process_upcoming_reminders(reference_date=self.today, send_emails=True)
            self.assertEqual(stats_on.reminders_created, 0)
            self.assertEqual(stats_on.emails_sent, 1)
            self.assertEqual(len(mail.outbox), 1)

    @override_settings(
        EMAIL_ENABLED=True,
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        EMAIL_HOST_USER='smtp-sender@example.com',
        DEFAULT_FROM_EMAIL='smtp-sender@example.com',
    )
    def test_each_user_receives_only_their_own_product_reminders(self):
        user_a = User.objects.create_user(
            username='owner_a',
            email='owner_a@example.com',
            password='Password#123',
        )
        user_b = User.objects.create_user(
            username='owner_b',
            email='owner_b@example.com',
            password='Password#123',
        )

        prod_a = Product.objects.create(
            user=user_a,
            name='User A Laptop',
            brand='Dell',
            category=Product.Category.LAPTOP,
            purchase_date=self.today - timedelta(days=358),
        )
        Warranty.objects.create(
            product=prod_a,
            duration_months=12,
            start_date=prod_a.purchase_date,
            expiry_date=self.today + timedelta(days=7),
        )

        prod_b = Product.objects.create(
            user=user_b,
            name='User B Refrigerator',
            brand='LG',
            category=Product.Category.REFRIGERATOR,
            purchase_date=self.today - timedelta(days=364),
        )
        Warranty.objects.create(
            product=prod_b,
            duration_months=12,
            start_date=prod_b.purchase_date,
            expiry_date=self.today + timedelta(days=1),
        )

        stats = process_upcoming_reminders(reference_date=self.today, send_emails=True)
        self.assertEqual(stats.emails_sent, 2)
        self.assertEqual(len(mail.outbox), 2)

        by_recipient = {msg.to[0]: msg for msg in mail.outbox}
        self.assertSetEqual(set(by_recipient.keys()), {'owner_a@example.com', 'owner_b@example.com'})
        self.assertNotIn('smtp-sender@example.com', by_recipient)

        msg_a = by_recipient['owner_a@example.com']
        self.assertEqual(msg_a.from_email, 'smtp-sender@example.com')
        self.assertIn('User A Laptop', msg_a.subject)
        self.assertNotIn('User B Refrigerator', msg_a.body)

        msg_b = by_recipient['owner_b@example.com']
        self.assertEqual(msg_b.from_email, 'smtp-sender@example.com')
        self.assertIn('User B Refrigerator', msg_b.subject)
        self.assertNotIn('User A Laptop', msg_b.body)

    def test_login_fallback_backend_uses_auth_login_on_plain_disconnect(self):
        from reminders.backends import LoginFallbackEmailBackend

        mock_conn = MagicMock()
        mock_conn.esmtp_features = {'auth': 'LOGIN PLAIN'}

        backend = LoginFallbackEmailBackend(
            host='smtp.gmail.com',
            port=587,
            username='sender@example.com',
            password='app-password',
            use_tls=True,
        )

        with (
            patch.object(
                LoginFallbackEmailBackend.__mro__[1],
                'open',
                side_effect=smtplib.SMTPServerDisconnected('Connection unexpectedly closed'),
            ),
            patch('smtplib.SMTP', return_value=mock_conn),
        ):
            opened = backend.open()

        self.assertTrue(opened)
        mock_conn.starttls.assert_called_once()
        mock_conn.auth.assert_called_once_with('LOGIN', mock_conn.auth_login)

    def test_retry_failed_reminder_logs_error_and_recovers_without_duplicates(self):
        from reminders.services import retry_reminder_email

        warranty = self._make_product_with_days_left('Retry TV', 7)
        process_upcoming_reminders(reference_date=self.today, send_emails=False)
        reminder = ReminderNotification.objects.get(warranty=warranty)

        with (
            override_settings(
                EMAIL_ENABLED=True,
                EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
            ),
            patch(
                'reminders.services.send_mail',
                side_effect=smtplib.SMTPAuthenticationError(535, b'5.7.8 BadCredentials'),
            ),
        ):
            fail_stats = retry_reminder_email(reminder)
            reminder.refresh_from_db()
            self.assertEqual(fail_stats.emails_failed, 1)
            self.assertIn('SMTP authentication failed (535)', reminder.email_error)
            self.assertEqual(reminder.email_status, ReminderNotification.EmailStatus.FAILED)

        # Retry succeeds when SMTP works, with no duplicate reminder created
        self.client.force_login(self.user)
        with override_settings(
            EMAIL_ENABLED=True,
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        ):
            resp = self.client.post(reverse('reminders:retry_email', args=[reminder.pk]))
            self.assertRedirects(resp, reverse('reminders:reminder_list'))

        reminder.refresh_from_db()
        self.assertEqual(reminder.email_status, ReminderNotification.EmailStatus.SENT)
        self.assertEqual(reminder.email_error, '')
        self.assertEqual(ReminderNotification.objects.filter(warranty=warranty).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(
        EMAIL_ENABLED=True,
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        APP_BASE_URL='https://warranty.example.edu',
    )
    def test_html_and_plaintext_email_templates_for_all_three_intervals(self):
        self.user.first_name = 'Aarav'
        self.user.last_name = 'Patel'
        self.user.save()

        w30 = self._make_product_with_days_left('Laptop <script>alert(1)</script>', 30)
        w7 = self._make_product_with_days_left('Smart TV 55', 7)
        w1 = self._make_product_with_days_left('Washing Machine', 1)

        stats = process_upcoming_reminders(reference_date=self.today, send_emails=True)
        self.assertEqual(stats.emails_sent, 3)
        self.assertEqual(len(mail.outbox), 3)

        by_subject = {m.subject: m for m in mail.outbox}

        # 30-day check + HTML injection escaping
        m30 = next(m for subj, m in by_subject.items() if 'Laptop' in subj)
        html30, mime30 = m30.alternatives[0]
        self.assertEqual(mime30, 'text/html')
        self.assertIn('Aarav Patel', html30)
        self.assertIn('30-Day Advance', html30)
        self.assertIn('30 days remaining', html30)
        self.assertIn(w30.expiry_date.strftime('%d %b %Y'), html30)
        self.assertIn(f'https://warranty.example.edu{reverse("products:product_detail", args=[w30.product.pk])}', html30)
        self.assertIn(f'https://warranty.example.edu{reverse("reminders:reminder_list")}', html30)
        self.assertNotIn('<script>alert(1)</script>', html30)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html30)
        # Plain-text fallback
        self.assertIn('Aarav Patel', m30.body)
        self.assertIn('30 days', m30.body)
        self.assertIn(f'https://warranty.example.edu{reverse("products:product_detail", args=[w30.product.pk])}', m30.body)

        # 7-day check
        m7 = next(m for subj, m in by_subject.items() if 'Smart TV 55' in subj)
        html7, _ = m7.alternatives[0]
        self.assertIn('7-Day Urgent', html7)
        self.assertIn('7 days remaining', html7)
        self.assertIn(w7.expiry_date.strftime('%d %b %Y'), html7)
        self.assertIn(f'https://warranty.example.edu{reverse("products:product_detail", args=[w7.product.pk])}', html7)

        # 1-day check
        m1 = next(m for subj, m in by_subject.items() if 'Washing Machine' in subj)
        html1, _ = m1.alternatives[0]
        self.assertIn('Final 1-Day', html1)
        self.assertIn('1 day remaining', html1)
        self.assertIn(w1.expiry_date.strftime('%d %b %Y'), html1)
        self.assertIn(f'https://warranty.example.edu{reverse("products:product_detail", args=[w1.product.pk])}', html1)

    @override_settings(
        EMAIL_ENABLED=True,
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    )
    def test_disabled_email_preference_keeps_in_app_reminders_and_blocks_emails(self):
        # User with email reminders disabled
        self.user.profile.email_reminders_enabled = False
        self.user.profile.save()
        w_disabled = self._make_product_with_days_left('Disabled User AC', 7)

        # Another user with email reminders enabled
        enabled_user = User.objects.create_user(
            username='enabled_user',
            email='enabled@example.com',
            password='Password#123',
        )
        prod_enabled = Product.objects.create(
            user=enabled_user,
            name='Enabled User Fridge',
            brand='Whirlpool',
            category=Product.Category.REFRIGERATOR,
            purchase_date=self.today - timedelta(days=358),
        )
        Warranty.objects.create(
            product=prod_enabled,
            duration_months=12,
            start_date=prod_enabled.purchase_date,
            expiry_date=self.today + timedelta(days=7),
        )

        stats = process_upcoming_reminders(reference_date=self.today, send_emails=True)
        self.assertEqual(stats.reminders_created, 2)
        self.assertEqual(stats.emails_sent, 1)
        self.assertEqual(stats.emails_skipped_user_disabled, 1)

        # Only enabled_user receives an email
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['enabled@example.com'])

        # Disabled user still gets in-app reminder notification
        in_app = ReminderNotification.objects.get(warranty=w_disabled)
        self.assertEqual(in_app.status, ReminderNotification.Status.UNREAD)
        self.assertEqual(in_app.email_status, ReminderNotification.EmailStatus.SKIPPED_USER_DISABLED)

        self.client.force_login(self.user)
        rem_page = self.client.get(reverse('reminders:reminder_list'))
        self.assertEqual(rem_page.status_code, 200)
        self.assertContains(rem_page, 'Disabled User AC')
        self.assertContains(rem_page, 'Email Notifications Disabled')

        # Re-enabling emails delivers the pending reminder on next run
        self.user.profile.email_reminders_enabled = True
        self.user.profile.save()
        stats2 = process_upcoming_reminders(reference_date=self.today, send_emails=True)
        self.assertEqual(stats2.emails_sent, 1)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, ['user@example.com'])
