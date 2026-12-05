"""Template context processor for unread reminder badge count and safe profile lookup."""

from accounts.models import UserProfile

from .models import ReminderNotification


def reminder_summary(request):
    if request.user.is_authenticated:
        UserProfile.objects.get_or_create(user=request.user)
        unread_count = ReminderNotification.objects.filter(
            user=request.user,
            status=ReminderNotification.Status.UNREAD,
        ).count()
        return {'unread_reminder_count': unread_count}
    return {'unread_reminder_count': 0}
