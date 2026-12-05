"""User profile model for Warranty Reminder System."""

import os
import uuid

from django.contrib.auth.models import User
from django.db import models

from products.validators import validate_image_file


def validate_avatar_file(uploaded_file):
    validate_image_file(uploaded_file, max_mb=3)


def avatar_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'uploads/user_{instance.user_id}/avatars/{uuid.uuid4().hex}{ext}'


class UserProfile(models.Model):
    """Extended profile and notification preferences for each user."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    phone_number = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=120, blank=True)
    avatar = models.ImageField(
        upload_to=avatar_upload_path,
        blank=True,
        null=True,
        validators=[validate_avatar_file],
    )
    email_reminders_enabled = models.BooleanField(
        default=True,
        help_text='Receive automated email reminders before warranties expire.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self):
        return f'{self.user.username} Profile'
