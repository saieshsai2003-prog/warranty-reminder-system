"""Management command to process upcoming warranty reminders and send emails."""

from django.core.management.base import BaseCommand

from reminders.services import process_upcoming_reminders


class Command(BaseCommand):
    help = (
        'Scan warranties for upcoming expirations (30, 7, 1 days before expiry and expired), '
        'create in-app reminder notifications, and send SMTP emails if configured.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--no-email',
            action='store_true',
            help='Only generate in-app reminders without attempting SMTP email delivery.',
        )

    def handle(self, *args, **options):
        send_emails = not options['no_email']
        stats = process_upcoming_reminders(send_emails=send_emails)

        self.stdout.write(
            self.style.SUCCESS(
                f'Scanned {stats.warranties_scanned} warranties; '
                f'created {stats.reminders_created} new reminders.'
            )
        )

        if not send_emails:
            self.stdout.write('Email delivery skipped (--no-email flag supplied).')
            return

        if not stats.smtp_configured:
            self.stdout.write(
                self.style.WARNING(
                    f'SMTP is NOT configured: {stats.smtp_reason} '
                    f'No emails were sent (skipped {stats.emails_skipped_not_configured} reminders).'
                )
            )
        else:
            summary_style = self.style.ERROR if stats.emails_failed > 0 else self.style.SUCCESS
            self.stdout.write(
                summary_style(
                    f'Email summary -> Sent: {stats.emails_sent}, '
                    f'Already sent: {stats.emails_already_sent}, '
                    f'User disabled: {stats.emails_skipped_user_disabled}, '
                    f'Missing email: {stats.emails_skipped_no_address}, '
                    f'Failed: {stats.emails_failed}'
                )
            )
            if stats.emails_failed > 0 and stats.last_email_error:
                self.stdout.write(
                    self.style.ERROR(f'Last email error: {stats.last_email_error}')
                )
