"""Views for displaying and managing warranty reminder notifications."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import ReminderNotification
from .services import (
    is_smtp_configured,
    process_upcoming_reminders,
    retry_reminder_email,
    sync_user_reminders,
)


@login_required
def reminder_list_view(request):
    """Display all warranty reminders with status, remaining days, and actions."""
    sync_user_reminders(request.user)

    base_qs = ReminderNotification.objects.select_related('product', 'warranty').filter(
        user=request.user
    )

    status_filter = request.GET.get('status', '').strip()
    interval_filter = request.GET.get('interval', '').strip()
    search_query = request.GET.get('q', '').strip()

    reminders = base_qs
    if status_filter:
        reminders = reminders.filter(status=status_filter)
    else:
        reminders = reminders.exclude(status=ReminderNotification.Status.DISMISSED)

    if interval_filter in {'30', '7', '1', '0'}:
        reminders = reminders.filter(interval_days=int(interval_filter))

    if search_query:
        reminders = reminders.filter(
            Q(product__name__icontains=search_query)
            | Q(product__brand__icontains=search_query)
            | Q(title__icontains=search_query)
        )

    smtp_configured, smtp_reason = is_smtp_configured()

    counts = {
        'unread': base_qs.filter(status=ReminderNotification.Status.UNREAD).count(),
        'read': base_qs.filter(status=ReminderNotification.Status.READ).count(),
        'dismissed': base_qs.filter(status=ReminderNotification.Status.DISMISSED).count(),
        'active_total': base_qs.exclude(status=ReminderNotification.Status.DISMISSED).count(),
    }

    return render(
        request,
        'reminders/reminder_list.html',
        {
            'reminders': reminders.order_by('target_expiry_date', '-created_at'),
            'status_filter': status_filter,
            'interval_filter': interval_filter,
            'search_query': search_query,
            'counts': counts,
            'smtp_configured': smtp_configured,
            'smtp_reason': smtp_reason,
            'status_choices': ReminderNotification.Status.choices,
            'interval_choices': ReminderNotification.Interval.choices,
        },
    )


@login_required
@require_POST
def reminder_update_status_view(request, pk):
    """Update the status (read/unread/dismissed) of a user's reminder."""
    reminder = get_object_or_404(ReminderNotification, pk=pk, user=request.user)
    new_status = request.POST.get('status', '').strip()
    valid_statuses = {choice[0] for choice in ReminderNotification.Status.choices}
    if new_status in valid_statuses:
        reminder.status = new_status
        reminder.save(update_fields=['status', 'updated_at'])
        messages.success(
            request,
            f'Reminder for "{reminder.product.name}" marked as {reminder.get_status_display()}.',
        )
    else:
        messages.error(request, 'Invalid reminder status requested.')

    next_url = request.POST.get('next') or 'reminders:reminder_list'
    if next_url.startswith('/'):
        return redirect(next_url)
    return redirect('reminders:reminder_list')


@login_required
@require_POST
def reminder_mark_all_read_view(request):
    """Mark all unread reminders for the current user as read."""
    updated = ReminderNotification.objects.filter(
        user=request.user,
        status=ReminderNotification.Status.UNREAD,
    ).update(status=ReminderNotification.Status.READ)
    messages.info(request, f'{updated} reminder(s) marked as read.')
    return redirect('reminders:reminder_list')


@login_required
@require_POST
def reminder_process_now_view(request):
    """Manually trigger reminder sync and optional SMTP email processing for current user."""
    stats = process_upcoming_reminders(send_emails=True, user=request.user)
    active_count = (
        ReminderNotification.objects.filter(user=request.user)
        .exclude(status=ReminderNotification.Status.DISMISSED)
        .count()
    )
    if not stats.smtp_configured:
        messages.warning(
            request,
            f'Scanned {stats.warranties_scanned} warranties: '
            f'{stats.reminders_created} new in-app reminder(s) created '
            f'({active_count} active in-app reminder(s) on file). '
            f'No emails sent because SMTP is not configured ({stats.smtp_reason})',
        )
    elif stats.emails_failed > 0:
        messages.error(
            request,
            f'Processed {stats.warranties_scanned} warranties: '
            f'{stats.emails_sent} email(s) sent, {stats.emails_failed} failed. '
            f'Reason: {stats.last_email_error}',
        )
    else:
        messages.success(
            request,
            f'Processed {stats.warranties_scanned} warranties: '
            f'{stats.reminders_created} new in-app reminder(s), '
            f'{stats.emails_sent} email(s) sent, '
            f'{stats.emails_already_sent} already sent.',
        )
    return redirect('reminders:reminder_list')


@login_required
@require_POST
def reminder_retry_email_view(request, pk):
    """Retry email delivery for a single reminder owned by the current user."""
    reminder = get_object_or_404(
        ReminderNotification.objects.select_related('product', 'product__user', 'warranty'),
        pk=pk,
        user=request.user,
    )
    stats = retry_reminder_email(reminder)
    if stats.emails_sent > 0:
        messages.success(
            request,
            f'Reminder email for "{reminder.product.name}" sent to {reminder.product.user.email}.',
        )
    elif stats.emails_already_sent > 0:
        messages.info(request, f'Email for "{reminder.product.name}" was already sent earlier.')
    elif not stats.smtp_configured:
        messages.warning(request, f'Cannot retry email: {stats.smtp_reason}')
    else:
        messages.error(
            request,
            f'Retry failed for "{reminder.product.name}": {stats.last_email_error}',
        )
    return redirect('reminders:reminder_list')
