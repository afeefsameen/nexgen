"""Email and SMS adapters (local log-only implementations for development)."""

import logging
from typing import Protocol

logger = logging.getLogger("nexgile.notifications")


class EmailAdapter(Protocol):
    """Protocol for sending transactional emails."""

    def send_email(self, *, to_address: str, subject: str, body: str) -> None:
        """Send an email."""
        ...


class SMSAdapter(Protocol):
    """Protocol for sending SMS alerts."""

    def send_sms(self, *, to_number: str, message: str) -> None:
        """Send an SMS."""
        ...


class LogEmailAdapter:
    """Writes email payloads to local structured logs using test data."""

    def send_email(self, *, to_address: str, subject: str, body: str) -> None:
        logger.info(
            "MOCK_EMAIL_SENT to=%s subject=%s body_len=%d",
            to_address,
            subject,
            len(body),
        )


class LogSMSAdapter:
    """Writes SMS payloads to local structured logs using test data."""

    def send_sms(self, *, to_number: str, message: str) -> None:
        logger.info(
            "MOCK_SMS_SENT to=%s message_len=%d",
            to_number,
            len(message),
        )
