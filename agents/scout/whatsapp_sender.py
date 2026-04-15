"""
OpenClaw — Scout WhatsApp Sender
Path: /opt/openclaw/agents/scout/whatsapp_sender.py

WhatsApp API integration — briefings send pannum.

NOTE: WhatsApp provider (Meta/Twilio/other) Mani decide pannanum.
      Ippo placeholder implementation — provider confirm aana piragu
      actual API call add pannanum.
"""

import logging
import os

logger = logging.getLogger("scout.whatsapp_sender")

# WhatsApp API config — environment variables la irunthu read pannum
# NEVER hardcode phone numbers or API keys in code
WHATSAPP_API_URL = os.environ.get("WHATSAPP_API_URL", "")
WHATSAPP_API_TOKEN = os.environ.get("WHATSAPP_API_TOKEN", "")
WHATSAPP_PROVIDER = os.environ.get("WHATSAPP_PROVIDER", "none")  # 'twilio', 'meta', 'none'


class WhatsAppSender:
    """WhatsApp messages send pannum."""

    def __init__(self, cfg, db):
        self.cfg = cfg
        self.db = db
        self.provider = WHATSAPP_PROVIDER

    def send(self, phone_number, message):
        """
        Oru WhatsApp message send pannum.

        Returns: True if sent, False if failed

        NOTE: Provider not configured na, message log pannum but send aagaadhu.
              Ithu expected behaviour during development.
        """
        if not phone_number:
            logger.warning("No phone number provided — cannot send")
            return False

        if not message:
            logger.warning("Empty message — not sending")
            return False

        # ----- TWILIO PROVIDER -----
        if self.provider == "twilio":
            return self._send_twilio(phone_number, message)

        # ----- META BUSINESS API -----
        elif self.provider == "meta":
            return self._send_meta(phone_number, message)

        # ----- NO PROVIDER (development mode) -----
        else:
            logger.info(
                "WhatsApp provider not configured (WHATSAPP_PROVIDER=%s). "
                "Message logged but NOT sent. To: %s, Length: %d chars",
                self.provider, phone_number[-4:], len(message),
            )
            # Log the full message to file for testing
            self._log_to_file(phone_number, message)
            return False

    def _send_twilio(self, phone_number, message):
        """Twilio WhatsApp API use pannum."""
        try:
            # Twilio SDK import pannu
            from twilio.rest import Client

            account_sid = os.environ.get("TWILIO_ACCOUNT_SID", "")
            auth_token = os.environ.get("TWILIO_AUTH_TOKEN", "")
            from_number = os.environ.get("TWILIO_WHATSAPP_FROM", "")

            if not all([account_sid, auth_token, from_number]):
                logger.error("Twilio credentials missing in environment variables")
                return False

            client = Client(account_sid, auth_token)
            msg = client.messages.create(
                body=message,
                from_="whatsapp:{}".format(from_number),
                to="whatsapp:{}".format(phone_number),
            )
            logger.info("Twilio message sent: SID=%s, To=%s", msg.sid, phone_number[-4:])
            return True

        except ImportError:
            logger.error("Twilio SDK not installed. Run: pip install twilio")
            return False
        except Exception as e:
            logger.error("Twilio send failed: %s", e)
            return False

    def _send_meta(self, phone_number, message):
        """Meta WhatsApp Business API use pannum."""
        try:
            import requests

            if not WHATSAPP_API_URL or not WHATSAPP_API_TOKEN:
                logger.error("Meta WhatsApp API credentials missing")
                return False

            headers = {
                "Authorization": "Bearer {}".format(WHATSAPP_API_TOKEN),
                "Content-Type": "application/json",
            }
            payload = {
                "messaging_product": "whatsapp",
                "to": phone_number,
                "type": "text",
                "text": {"body": message},
            }
            resp = requests.post(WHATSAPP_API_URL, json=payload, headers=headers, timeout=30)

            if resp.status_code == 200:
                logger.info("Meta WhatsApp sent to %s", phone_number[-4:])
                return True
            else:
                logger.error("Meta WhatsApp failed: %d — %s", resp.status_code, resp.text[:200])
                return False

        except ImportError:
            logger.error("requests library not installed. Run: pip install requests")
            return False
        except Exception as e:
            logger.error("Meta WhatsApp send failed: %s", e)
            return False

    def _log_to_file(self, phone_number, message):
        """
        Development mode — message file la save pannum.
        Later actual WhatsApp send aagum, ippo file la paakalam.
        """
        log_dir = "/opt/openclaw/logs/scout/briefings"
        os.makedirs(log_dir, exist_ok=True)

        from datetime import datetime
        filename = "briefing_{}_{}.txt".format(
            phone_number[-4:] if phone_number else "unknown",
            datetime.now().strftime("%Y%m%d_%H%M%S"),
        )
        filepath = os.path.join(log_dir, filename)

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("To: {}\n".format(phone_number))
                f.write("Time: {}\n".format(datetime.now().isoformat()))
                f.write("=" * 40 + "\n")
                f.write(message)
            logger.info("Briefing saved to %s", filepath)
        except Exception as e:
            logger.error("Failed to save briefing file: %s", e)
