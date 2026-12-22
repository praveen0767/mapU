from typing import Protocol


class PasswordResetDeliveryPort(Protocol):
    """Port for delivering out-of-band password reset instructions.

    Email delivery infrastructure is not configured in local development.
    Implementations must never fabricate email delivery or log reset tokens.
    """

    def send_reset_notice(self, recipient_email: str, reset_reference: str) -> None: ...


class UnconfiguredPasswordResetDelivery:
    """Fail-closed placeholder when external email delivery is unavailable."""

    def send_reset_notice(self, recipient_email: str, reset_reference: str) -> None:
        raise NotImplementedError(
            "External password-reset email delivery is not configured in local development."
        )
