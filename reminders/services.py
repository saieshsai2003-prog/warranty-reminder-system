"""Services for generating in-app warranty reminders and sending SMTP emails."""

from dataclasses import dataclass
from datetime import date
import logging
import smtplib

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from warranties.models import Warranty

from .models import ReminderNotification

EMAIL_ELIGIBLE_INTERVALS = (
    ReminderNotification.Interval.THIRTY_DAYS,
    ReminderNotification.Interval.SEVEN_DAYS,
    ReminderNotification.Interval.ONE_DAY,
)

logger = logging.getLogger(__name__)


@dataclass
class ReminderRunStats:
    warranties_scanned: int = 0
    reminders_created: int = 0
    emails_sent: int = 0
    emails_skipped_not_configured: int = 0
    emails_skipped_user_disabled: int = 0
    emails_skipped_no_address: int = 0
    emails_already_sent: int = 0
    emails_failed: int = 0
    smtp_configured: bool = False
    smtp_reason: str = ''
    last_email_error: str = ''


def _format_smtp_error(exc: Exception) -> str:
    """Return a clear, user-safe diagnostic message for email delivery failures."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        detail = exc.smtp_error.decode('utf-8', errors='replace') if isinstance(exc.smtp_error, bytes) else str(exc.smtp_error)
        return (
            f'SMTP authentication failed ({exc.smtp_code}): {detail.strip()} '
            f'Verify EMAIL_HOST_USER and the 16-character Gmail App Password in .env.'
        )
    if isinstance(exc, smtplib.SMTPException):
        return f'SMTP error ({type(exc).__name__}): {exc}'
    return f'Email delivery error ({type(exc).__name__}): {exc}'


def is_smtp_configured() -> tuple[bool, str]:
    """Check whether email delivery is genuinely configured and enabled."""
    if not getattr(settings, 'EMAIL_ENABLED', False):
        return False, 'EMAIL_ENABLED is False.'

    backend = getattr(settings, 'EMAIL_BACKEND', '')
    if backend == 'django.core.mail.backends.dummy.EmailBackend':
        return False, 'Dummy email backend is active.'

    # Allow Django's test/console/filebased backends when explicitly enabled in tests
    if backend in (
        'django.core.mail.backends.locmem.EmailBackend',
        'django.core.mail.backends.console.EmailBackend',
        'django.core.mail.backends.filebased.EmailBackend',
    ):
        return True, f'Active backend: {backend}'

    host = getattr(settings, 'EMAIL_HOST', '').strip()
    user = getattr(settings, 'EMAIL_HOST_USER', '').strip()
    password = getattr(settings, 'EMAIL_HOST_PASSWORD', '').strip()
    if not host or not user or not password:
        return (
            False,
            'SMTP settings incomplete (EMAIL_HOST, EMAIL_HOST_USER, and EMAIL_HOST_PASSWORD are required).',
        )
    return True, f'SMTP configured ({host}:{getattr(settings, "EMAIL_PORT", 587)}).'


def determine_due_interval(days_remaining: int) -> int | None:
    """Map remaining warranty days to the matching reminder milestone."""
    if days_remaining < 0:
        return ReminderNotification.Interval.EXPIRED
    if days_remaining <= 1:
        return ReminderNotification.Interval.ONE_DAY
    if days_remaining <= 7:
        return ReminderNotification.Interval.SEVEN_DAYS
    if days_remaining <= 30:
        return ReminderNotification.Interval.THIRTY_DAYS
    return None


def _build_reminder_copy(warranty: Warranty, days_remaining: int) -> tuple[str, str]:
    product = warranty.product
    expiry_str = warranty.expiry_date.strftime('%d %b %Y')
    if days_remaining < 0:
        overdue = abs(days_remaining)
        day_word = 'day' if overdue == 1 else 'days'
        title = f'Warranty Expired: {product.name}'
        message = (
            f'The warranty for {product.name} ({product.brand}) expired {overdue} '
            f'{day_word} ago on {expiry_str}.'
        )
    elif days_remaining == 0:
        title = f'Warranty Expires Today: {product.name}'
        message = (
            f'Urgent: The warranty for {product.name} ({product.brand}) expires today ({expiry_str}).'
        )
    elif days_remaining == 1:
        title = f'1 Day Left: {product.name}'
        message = (
            f'The warranty for {product.name} ({product.brand}) expires tomorrow on {expiry_str}.'
        )
    else:
        title = f'{days_remaining} Days Left: {product.name}'
        message = (
            f'The warranty for {product.name} ({product.brand}) will expire in '
            f'{days_remaining} days on {expiry_str}.'
        )
    return title, message


EMAIL_TEMPLATE_BY_INTERVAL = {
    ReminderNotification.Interval.THIRTY_DAYS: (
        'emails/warranty_reminder_30d.html',
        '30-day advance warranty expiry reminder.',
    ),
    ReminderNotification.Interval.SEVEN_DAYS: (
        'emails/warranty_reminder_7d.html',
        '7-day urgent warranty expiry reminder.',
    ),
    ReminderNotification.Interval.ONE_DAY: (
        'emails/warranty_reminder_1d.html',
        'Final 1-day warranty expiry alert.',
    ),
}


def build_reminder_email_content(
    reminder: ReminderNotification,
    owner,
    reference_date: date | None = None,
) -> tuple[str, str, str]:
    """Render subject, plain-text body, and HTML body for a reminder notification."""
    product = reminder.product
    warranty = reminder.warranty
    days_left = warranty.get_days_remaining(reference_date)
    base_url = getattr(settings, 'APP_BASE_URL', 'http://127.0.0.1:8000').rstrip('/')

    product_url = f"{base_url}{reverse('products:product_detail', args=[product.pk])}"
    reminders_url = f"{base_url}{reverse('reminders:reminder_list')}"
    profile_url = f"{base_url}{reverse('accounts:profile')}"

    html_template, stage_summary = EMAIL_TEMPLATE_BY_INTERVAL.get(
        reminder.interval_days,
        ('emails/warranty_reminder_30d.html', 'Warranty expiry reminder.'),
    )

    subject = f'[Warranty Reminder] {reminder.title}'
    context = {
        'subject': subject,
        'reminder': reminder,
        'product': product,
        'warranty': warranty,
        'recipient_name': owner.get_full_name() or owner.username,
        'recipient_email': (owner.email or '').strip(),
        'category_display': product.get_category_display(),
        'purchase_date_str': product.purchase_date.strftime('%d %b %Y'),
        'expiry_date_str': warranty.expiry_date.strftime('%d %b %Y'),
        'days_left': days_left,
        'interval_label': reminder.get_interval_days_display(),
        'stage_summary': stage_summary,
        'product_url': product_url,
        'reminders_url': reminders_url,
        'profile_url': profile_url,
    }

    text_body = render_to_string('emails/warranty_reminder.txt', context)
    html_body = render_to_string(html_template, context)
    return subject, text_body, html_body


def _send_reminder_email(
    reminder: ReminderNotification,
    stats: ReminderRunStats,
    reference_date: date | None = None,
) -> None:
    """Attempt to deliver an email for a reminder without duplicating prior sends."""
    if reminder.interval_days not in EMAIL_ELIGIBLE_INTERVALS:
        if reminder.email_status != ReminderNotification.EmailStatus.NOT_APPLICABLE:
            reminder.email_status = ReminderNotification.EmailStatus.NOT_APPLICABLE
            reminder.save(update_fields=['email_status', 'updated_at'])
        return

    if reminder.email_status == ReminderNotification.EmailStatus.SENT:
        stats.emails_already_sent += 1
        return

    owner = reminder.product.user
    if reminder.user_id != owner.id:
        reminder.user = owner
        reminder.save(update_fields=['user', 'updated_at'])

    profile, _ = UserProfile.objects.get_or_create(user=owner)
    if not profile.email_reminders_enabled:
        reminder.email_status = ReminderNotification.EmailStatus.SKIPPED_USER_DISABLED
        reminder.save(update_fields=['email_status', 'updated_at'])
        logger.info(
            'Reminder #%s email skipped: user "%s" has disabled email notifications.',
            reminder.pk,
            owner.username,
        )
        stats.emails_skipped_user_disabled += 1
        return

    recipient_email = (owner.email or '').strip()
    if not recipient_email:
        err_msg = 'Product owner account does not have a registered email address.'
        reminder.email_status = ReminderNotification.EmailStatus.FAILED
        reminder.email_error = err_msg
        reminder.save(update_fields=['email_status', 'email_error', 'updated_at'])
        logger.warning('Reminder #%s skipped: %s (owner=%s)', reminder.pk, err_msg, owner.username)
        stats.emails_skipped_no_address += 1
        stats.last_email_error = err_msg
        return

    if not stats.smtp_configured:
        reminder.email_status = ReminderNotification.EmailStatus.SKIPPED_NOT_CONFIGURED
        reminder.email_error = stats.smtp_reason
        reminder.save(update_fields=['email_status', 'email_error', 'updated_at'])
        logger.info('Reminder #%s skipped SMTP: %s', reminder.pk, stats.smtp_reason)
        stats.emails_skipped_not_configured += 1
        return

    product = reminder.product
    subject, text_body, html_body = build_reminder_email_content(
        reminder,
        owner,
        reference_date=reference_date,
    )

    try:
        sent_count = send_mail(
            subject=subject,
            message=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False,
            html_message=html_body,
        )
        if sent_count > 0:
            reminder.email_status = ReminderNotification.EmailStatus.SENT
            reminder.email_sent_at = timezone.now()
            reminder.email_error = ''
            reminder.save(
                update_fields=['email_status', 'email_sent_at', 'email_error', 'updated_at']
            )
            logger.info(
                'Reminder #%s email sent to %s for product "%s" (interval=%sd).',
                reminder.pk,
                recipient_email,
                product.name,
                reminder.interval_days,
            )
            stats.emails_sent += 1
        else:
            err_msg = 'SMTP backend returned 0 sent messages.'
            reminder.email_status = ReminderNotification.EmailStatus.FAILED
            reminder.email_error = err_msg
            reminder.save(update_fields=['email_status', 'email_error', 'updated_at'])
            logger.error('Reminder #%s failed: %s', reminder.pk, err_msg)
            stats.emails_failed += 1
            stats.last_email_error = err_msg
    except Exception as exc:
        err_msg = _format_smtp_error(exc)
        reminder.email_status = ReminderNotification.EmailStatus.FAILED
        reminder.email_error = err_msg
        reminder.save(update_fields=['email_status', 'email_error', 'updated_at'])
        logger.error(
            'Reminder #%s failed sending to %s for product "%s": %s',
            reminder.pk,
            recipient_email,
            product.name,
            err_msg,
        )
        stats.emails_failed += 1
        stats.last_email_error = err_msg


def retry_reminder_email(reminder: ReminderNotification) -> ReminderRunStats:
    """Retry email delivery for a single existing reminder without duplicating records."""
    smtp_ok, smtp_reason = is_smtp_configured()
    stats = ReminderRunStats(smtp_configured=smtp_ok, smtp_reason=smtp_reason)
    _send_reminder_email(reminder, stats)
    return stats


@transaction.atomic
def sync_warranty_reminder(
    warranty: Warranty,
    reference_date: date | None = None,
    send_emails: bool = False,
    stats: ReminderRunStats | None = None,
) -> ReminderNotification | None:
    """Create or update the active reminder for a warranty based on remaining days."""
    ref = reference_date or timezone.localdate()

    # Dismiss outdated reminders if the warranty expiry date was changed/extended
    ReminderNotification.objects.filter(
        warranty=warranty,
        status=ReminderNotification.Status.UNREAD,
    ).exclude(target_expiry_date=warranty.expiry_date).update(
        status=ReminderNotification.Status.DISMISSED
    )

    days_remaining = warranty.get_days_remaining(ref)
    interval = determine_due_interval(days_remaining)
    if interval is None:
        return None

    # Supersede older-tier unread reminders for the same warranty expiry date
    # while keeping their email_status history intact to prevent duplicate emails.
    ReminderNotification.objects.filter(
        warranty=warranty,
        target_expiry_date=warranty.expiry_date,
        interval_days__gt=interval,
        status=ReminderNotification.Status.UNREAD,
    ).update(status=ReminderNotification.Status.DISMISSED)

    title, message = _build_reminder_copy(warranty, days_remaining)
    default_email_status = (
        ReminderNotification.EmailStatus.NOT_APPLICABLE
        if interval not in EMAIL_ELIGIBLE_INTERVALS
        else ReminderNotification.EmailStatus.PENDING
    )

    reminder, created = ReminderNotification.objects.get_or_create(
        warranty=warranty,
        interval_days=interval,
        target_expiry_date=warranty.expiry_date,
        defaults={
            'user': warranty.product.user,
            'product': warranty.product,
            'title': title,
            'message': message,
            'email_status': default_email_status,
        },
    )

    if created:
        if stats is not None:
            stats.reminders_created += 1
    else:
        if reminder.title != title or reminder.message != message:
            reminder.title = title
            reminder.message = message
            reminder.save(update_fields=['title', 'message', 'updated_at'])

    if send_emails and stats is not None:
        _send_reminder_email(reminder, stats, reference_date=ref)

    return reminder


def sync_user_reminders(user, reference_date: date | None = None) -> int:
    """Ensure in-app reminders are up to date for a given user."""
    ref = reference_date or timezone.localdate()
    warranties = Warranty.objects.select_related('product', 'product__user').filter(
        product__user=user
    )
    created_count = 0
    for warranty in warranties:
        stats = ReminderRunStats()
        sync_warranty_reminder(warranty, reference_date=ref, send_emails=False, stats=stats)
        created_count += stats.reminders_created
    return created_count


def process_upcoming_reminders(
    reference_date: date | None = None,
    send_emails: bool = True,
    user=None,
) -> ReminderRunStats:
    """Scan warranties, generate due reminders, and send SMTP emails when configured."""
    ref = reference_date or timezone.localdate()
    smtp_ok, smtp_reason = is_smtp_configured()
    stats = ReminderRunStats(smtp_configured=smtp_ok, smtp_reason=smtp_reason)

    queryset = Warranty.objects.select_related('product', 'product__user')
    if user is not None:
        queryset = queryset.filter(product__user=user)

    for warranty in queryset:
        stats.warranties_scanned += 1
        sync_warranty_reminder(
            warranty,
            reference_date=ref,
            send_emails=send_emails,
            stats=stats,
        )

    return stats
