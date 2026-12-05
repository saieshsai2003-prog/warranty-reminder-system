"""Custom widgets for private file uploads."""

from django.forms import ClearableFileInput


class PrivateClearableFileInput(ClearableFileInput):
    """ClearableFileInput without public /media/ hyperlinks."""

    template_name = 'widgets/private_clearable_file_input.html'
