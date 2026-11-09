import logging

import httpx

from app.core.config import settings, whatsapp_real_send_problems
from app.core.logging import mask_phone

logger = logging.getLogger(__name__)

# Nos logs, o destinatário sai mascarado (só os 4 últimos dígitos) e o texto da mensagem nunca aparece.


class WhatsAppService:
    def send_text_message(self, to: str, body: str) -> dict:
        if settings.whatsapp_mock_mode:
            logger.info("WhatsApp transport send mode=mock to=%s chars=%s", mask_phone(to), len(body))
            return {"mock": True, "to": to, "message_type": "text", "body": body}

        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        }
        logger.info("WhatsApp transport send mode=cloud_api to=%s", mask_phone(to))
        return self._post_message(to=to, payload=payload)

    def send_template_message(
        self,
        to: str,
        template_name: str,
        language_code: str,
        components: list[dict] | None = None,
    ) -> dict:
        if not template_name:
            raise RuntimeError("WhatsApp template send requires WHATSAPP_TEMPLATE_REMINDER_NAME or an explicit template name.")
        if not language_code:
            raise RuntimeError("WhatsApp template send requires a language code.")

        if settings.whatsapp_mock_mode:
            logger.info(
                "WhatsApp transport send mode=mock transport=template to=%s template=%s", mask_phone(to), template_name
            )
            return {
                "mock": True,
                "to": to,
                "message_type": "template",
                "template_name": template_name,
                "language_code": language_code,
                "components": components or [],
            }

        template_payload = {
            "name": template_name,
            "language": {"code": language_code},
        }
        if components:
            template_payload["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": template_payload,
        }
        logger.info(
            "WhatsApp transport send mode=cloud_api transport=template to=%s template=%s", mask_phone(to), template_name
        )
        return self._post_message(to=to, payload=payload)

    def _post_message(self, *, to: str, payload: dict) -> dict:
        self._ensure_real_send_configured()
        url = f"{self._base_url}/{settings.whatsapp_phone_number_id}/messages"
        headers = self._headers
        masked = mask_phone(to)
        try:
            response = httpx.post(url, headers=headers, json=payload, timeout=20.0)
            response.raise_for_status()
            payload = response.json()
            logger.info("WhatsApp transport send success mode=cloud_api to=%s", masked)
            return payload
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code if exc.response is not None else "unknown"
            logger.exception(
                "WhatsApp transport send failed mode=cloud_api to=%s status_code=%s",
                masked,
                status_code,
            )
            raise RuntimeError(f"WhatsApp Cloud API request failed with status {status_code}.") from exc
        except httpx.TimeoutException as exc:
            logger.exception("WhatsApp transport send timeout mode=cloud_api to=%s", masked)
            raise RuntimeError("WhatsApp Cloud API request timed out.") from exc
        except httpx.RequestError as exc:
            logger.exception("WhatsApp transport send transport_error mode=cloud_api to=%s", masked)
            raise RuntimeError("WhatsApp Cloud API transport error.") from exc

    def _ensure_real_send_configured(self) -> None:
        missing_fields = []
        if not settings.whatsapp_access_token:
            missing_fields.append("WHATSAPP_ACCESS_TOKEN")
        if not settings.whatsapp_phone_number_id:
            missing_fields.append("WHATSAPP_PHONE_NUMBER_ID")
        if not settings.whatsapp_api_version:
            missing_fields.append("WHATSAPP_API_VERSION")

        if missing_fields:
            logger.error(
                "WhatsApp transport misconfigured mode=cloud_api has_access_token=%s has_phone_number_id=%s has_api_version=%s",
                bool(settings.whatsapp_access_token),
                bool(settings.whatsapp_phone_number_id),
                bool(settings.whatsapp_api_version),
            )
            raise RuntimeError(
                "WhatsApp Cloud API is disabled because required configuration is missing: "
                f"{', '.join(missing_fields)}. Re-enable WHATSAPP_MOCK_MODE or configure the missing values."
            )

        if not settings.whatsapp_real_send_enabled:
            logger.error("WhatsApp transport blocked mode=cloud_api real_send_enabled=%s", settings.whatsapp_real_send_enabled)
            raise RuntimeError(
                "Real WhatsApp send is disabled. Set WHATSAPP_REAL_SEND_ENABLED=true only in controlled environments."
            )

        # Envio real só com o webhook seguro (assinatura da Meta conferida, token de verificação próprio) e com uma
        # versão da Graph API que a Meta ainda atende (v26.0 em diante).
        problems = whatsapp_real_send_problems(settings)
        if problems:
            logger.error("WhatsApp transport blocked mode=cloud_api insecure_configuration=%s", len(problems))
            raise RuntimeError("Real WhatsApp send is refused until the configuration is safe: " + "; ".join(problems) + ".")

    @property
    def _base_url(self) -> str:
        return f"https://graph.facebook.com/{settings.whatsapp_api_version.strip()}"

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }


whatsapp_service = WhatsAppService()
