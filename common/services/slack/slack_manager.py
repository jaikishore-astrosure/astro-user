import requests
import json
import logging

from django.conf import settings

logger = logging.getLogger(__name__)

class SlackServiceManager:
    def __init__(self):
        self.webhook_url = settings.SLACK_FEEDBACK_WEBHOOK_URL

    def send_message(self, message_header, message, attachments=None, images=None):
        if not self.webhook_url:
            logger.warning("Slack webhook URL is not configured. Skipping Slack notification.")
            return False, "Slack webhook URL not configured."

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{message}"
                }
            }
        ]

        if attachments:
            attachment_urls = ", ".join(attachments)
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Attachments:* {attachment_urls}"
                }
            })

        if images:
            for idx, image_url in enumerate(images, start=1):
                blocks.append({
                    "type": "image",
                    "image_url": image_url,
                    "alt_text": f"image_{idx}"
                })

        payload = {
            "text": message_header,
            "blocks": blocks
        }

        try:
            response = requests.post(
                self.webhook_url, data=json.dumps(payload),
                headers={'Content-Type': 'application/json'}
            )
            response.raise_for_status()
            logger.info("Slack message sent successfully.")
            return True, "Slack message sent successfully."
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send Slack message: {e}")
            return False, f"Failed to send Slack message: {e}"
