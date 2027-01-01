"""Contest channel adapters. External send stays blocked until providers are authorized."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DeliveryResult:
    status: str
    provider_ref: str = ""
    error: str = ""


class ContestProvider:
    channel = ""
    live = False

    def send(self, *, recipient: str, title: str, body: str) -> DeliveryResult:
        return DeliveryResult(
            status="disabled",
            error="External communication is disabled until an authorized provider is configured.",
        )


class InAppProvider(ContestProvider):
    channel = "in_app"
    live = False

    def send(self, *, recipient: str, title: str, body: str) -> DeliveryResult:
        return DeliveryResult(status="delivered", provider_ref="in_app")


class EmailProvider(ContestProvider):
    channel = "email"


class SmsProvider(ContestProvider):
    channel = "sms"


class WhatsAppProvider(ContestProvider):
    channel = "whatsapp"


class PushProvider(ContestProvider):
    channel = "push"


ADAPTERS = {
    "in_app": InAppProvider(),
    "email": EmailProvider(),
    "sms": SmsProvider(),
    "whatsapp": WhatsAppProvider(),
    "push": PushProvider(),
}


def adapter_for(channel: str) -> ContestProvider:
    return ADAPTERS.get(channel) or ContestProvider()
