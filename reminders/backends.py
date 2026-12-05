"""Custom SMTP email backend with AUTH LOGIN fallback for restrictive proxies/firewalls."""

import smtplib

from django.core.mail.backends.smtp import EmailBackend as DjangoSMTPEmailBackend


class LoginFallbackEmailBackend(DjangoSMTPEmailBackend):
    """Fall back to SMTP AUTH LOGIN when AUTH PLAIN triggers an unexpected disconnect."""

    def open(self):
        if self.connection:
            return False

        try:
            return super().open()
        except smtplib.SMTPServerDisconnected:
            if self._partial_connection is not None:
                self._close_connection(self._partial_connection)
                self._partial_connection = None

            if not (self.username and self.password):
                if not self.fail_silently:
                    raise
                return None

            return self._open_with_auth_login()

    def _open_with_auth_login(self):
        connection_params = {}
        if self.timeout is not None:
            connection_params['timeout'] = self.timeout
        if self.use_ssl:
            connection_params['context'] = self.ssl_context

        try:
            conn = self.connection_class(self.host, self.port, **connection_params)
            self._partial_connection = conn
            conn.ehlo()
            if not self.use_ssl and self.use_tls:
                conn.starttls(context=self.ssl_context)
                conn.ehlo()
            if 'LOGIN' not in (conn.esmtp_features.get('auth') or '').split():
                raise smtplib.SMTPException('SMTP server does not advertise AUTH LOGIN.')
            conn.user = self.username
            conn.password = self.password
            conn.auth('LOGIN', conn.auth_login)
            self.connection = conn
            self._partial_connection = None
            return True
        except OSError:
            if not self.fail_silently:
                raise
            return None
