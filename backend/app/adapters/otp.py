import asyncio
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger("otp_adapter")


@dataclass
class OTPDispatchResult:
    channel: str
    provider: str
    delivered: bool
    dev_preview_code: Optional[str] = None


class OTPDispatcher:
    async def send_otp(self, channel: str, destination: str, code: str) -> OTPDispatchResult:
        settings = get_settings()
        provider = settings.OTP_PROVIDER.lower().strip()

        if provider == "dev_console":
            if settings.APP_ENV == "production":
                raise RuntimeError("dev_console OTP provider is not allowed in production")
            logger.info("[DEV OTP] channel=%s destination=%s code=%s", channel, destination, code)
            return OTPDispatchResult(channel=channel, provider=provider, delivered=True, dev_preview_code=code)

        if provider == "email_smtp":
            await asyncio.to_thread(self._send_email_smtp, destination, code)
            return OTPDispatchResult(channel="EMAIL", provider=provider, delivered=True)

        if provider == "twilio":
            await self._send_twilio_sms(destination, code)
            return OTPDispatchResult(channel="SMS", provider=provider, delivered=True)

        if provider == "msg91":
            await self._send_msg91_sms(destination, code)
            return OTPDispatchResult(channel="SMS", provider=provider, delivered=True)

        if provider == "webhook":
            await self._send_webhook(channel, destination, code)
            return OTPDispatchResult(channel=channel, provider=provider, delivered=True)

        raise ValueError(f"Unsupported OTP_PROVIDER: {settings.OTP_PROVIDER}")

    def _send_email_smtp(self, to_email: str, code: str) -> None:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = f"{settings.APP_NAME} — Your Verification Code"
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(
            f"Your {settings.APP_NAME} verification code is: {code}\n"
            f"It expires in {settings.OTP_TTL_SECONDS // 60} minutes."
        )
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)

    async def send_account_credentials(
        self,
        *,
        to_email: str,
        full_name: str,
        temp_password: str,
        institution_name: str,
        cohort_label: str,
    ) -> bool:
        settings = get_settings()
        provider = settings.OTP_PROVIDER.lower().strip()
        if provider == "email_smtp":
            await asyncio.to_thread(
                self._send_credentials_smtp, to_email, full_name, temp_password, institution_name, cohort_label
            )
            return True
        logger.info(
            "[DEV ACCOUNT PROVISION] email=%s institution=%s cohort=%s temp_password=%s",
            to_email,
            institution_name,
            cohort_label,
            temp_password,
        )
        return True

    def _send_credentials_smtp(
        self, to_email: str, full_name: str, temp_password: str, institution_name: str, cohort_label: str
    ) -> None:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = f"{settings.APP_NAME} — Your {institution_name} Account Credentials"
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(
            f"Hello {full_name or to_email},\n\n"
            f"Your verified learning account has been provisioned by {institution_name} ({cohort_label}).\n"
            f"Sign in at: {settings.APP_BASE_URL}/auth\n"
            f"Email: {to_email}\n"
            f"Temporary Password: {temp_password}\n\n"
            f"You can also sign in via Email OTP using this address."
        )
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)

    async def _send_twilio_sms(self, to_phone: str, code: str) -> None:
        settings = get_settings()
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                url,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                data={
                    "From": settings.TWILIO_FROM_NUMBER,
                    "To": to_phone,
                    "Body": f"Your {settings.APP_NAME} OTP is {code}.",
                },
            )
            resp.raise_for_status()

    async def _send_msg91_sms(self, to_phone: str, code: str) -> None:
        settings = get_settings()
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                "https://control.msg91.com/api/v5/otp",
                headers={"authkey": settings.MSG91_AUTH_KEY},
                json={
                    "template_id": settings.MSG91_TEMPLATE_ID,
                    "mobile": to_phone.lstrip("+"),
                    "otp": code,
                },
            )
            resp.raise_for_status()

    async def _send_webhook(self, channel: str, destination: str, code: str) -> None:
        settings = get_settings()
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                settings.OTP_WEBHOOK_URL,
                json={"channel": channel, "destination": destination, "code": code},
            )
            resp.raise_for_status()
