"""Views for authentication, profile management, and password changes."""

import mimetypes
import os

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from .forms import (
    ProfileUpdateForm,
    StyledPasswordChangeForm,
    UserLoginForm,
    UserRegistrationForm,
    UserUpdateForm,
)
from .models import UserProfile


def register_view(request):
    """Register a new user account and log them in."""
    if request.user.is_authenticated:
        return redirect('products:dashboard')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f'Welcome, {user.first_name or user.username}! Your account has been created.',
            )
            return redirect('products:dashboard')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


class CustomLoginView(LoginView):
    """Login view using Bootstrap-styled authentication form."""

    template_name = 'accounts/login.html'
    authentication_form = UserLoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f'Welcome back, {form.get_user().username}!')
        return super().form_valid(form)


class CustomLogoutView(LogoutView):
    """POST-only logout view."""

    next_page = reverse_lazy('accounts:login')

    def dispatch(self, request, *args, **kwargs):
        if request.method == 'POST' and request.user.is_authenticated:
            messages.info(request, 'You have been logged out securely.')
        return super().dispatch(request, *args, **kwargs)


@login_required
def profile_view(request):
    """View and update user profile details and reminder preferences."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    old_avatar_name = profile.avatar.name if profile.avatar else ''

    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            updated_profile = profile_form.save()
            if old_avatar_name and (
                not updated_profile.avatar or updated_profile.avatar.name != old_avatar_name
            ):
                profile.avatar.storage.delete(old_avatar_name)
            notif_state = (
                'enabled'
                if updated_profile.email_reminders_enabled
                else 'disabled (in-app reminders remain active)'
            )
            messages.success(
                request,
                f'Your profile and notification settings have been updated. '
                f'Email notifications are {notif_state}.',
            )
            return redirect('accounts:profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        'accounts/profile.html',
        {
            'user_form': user_form,
            'profile_form': profile_form,
            'profile': profile,
        },
    )


@login_required
def serve_avatar_view(request):
    """Serve the authenticated user's avatar privately."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.avatar or not profile.avatar.name:
        raise Http404('Avatar not found.')

    file_path = profile.avatar.path
    if not os.path.isfile(file_path):
        raise Http404('Avatar file missing.')

    content_type, _ = mimetypes.guess_type(file_path)
    return FileResponse(
        open(file_path, 'rb'),
        content_type=content_type or 'application/octet-stream',
    )


class CustomPasswordChangeView(PasswordChangeView):
    """Change the logged-in user's password."""

    template_name = 'accounts/password_change.html'
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy('accounts:profile')

    def form_valid(self, form):
        messages.success(self.request, 'Your password has been changed successfully.')
        return super().form_valid(form)
