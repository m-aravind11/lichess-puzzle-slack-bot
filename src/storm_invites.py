import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time

from slack_sdk.webhook import WebhookClient

from constants import SlackActions

logger = logging.getLogger(__name__)

STORM_INVITE_SECRET = os.environ.get('STORM_INVITE_SECRET')
STORM_BASE_URL = os.environ.get('STORM_BASE_URL', '').rstrip('/')
INVITE_TTL_SECONDS = 3600
_CODE_RE = re.compile(r'^[a-z0-9]{6}$')


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def sign_invite(secret: str, code: str, user_id: str, name: str, expires_at: int) -> str:
    claims = json.dumps({'s': code, 'u': user_id, 'n': name, 'exp': expires_at}, separators=(',', ':'))
    payload = _b64(claims.encode())
    signature = _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())
    return f'{payload}.{signature}'


def _configured() -> bool:
    return bool(STORM_INVITE_SECRET and STORM_BASE_URL)


def send_invite(payload: dict, now: float | None = None) -> None:
    """Reply to a Join click with a link only the clicker can see."""
    webhook = WebhookClient(payload['response_url'])
    code = payload['actions'][0].get('value', '')
    if not _configured() or not _CODE_RE.match(code):
        webhook.send(response_type='ephemeral', replace_original=False, text='Could not create your storm link.')
        return
    user = payload['user']
    expires_at = int(now if now is not None else time.time()) + INVITE_TTL_SECONDS
    token = sign_invite(STORM_INVITE_SECRET, code, user['id'], user['username'], expires_at)
    url = f'{STORM_BASE_URL}/s/{code}?invite={token}'
    logger.info("Sent storm invite for %s to %s", code, user['id'])
    webhook.send(
        response_type='ephemeral',
        replace_original=False,
        text=f'Your personal storm link: {url}',
        blocks=[
            {
                'type': 'section',
                'text': {
                    'type': 'mrkdwn',
                    'text': "Here's your personal link. It joins you as yourself, so don't share it. "
                            "It works for an hour; click *Join* again for a new one.",
                },
                'accessory': {
                    'type': 'button',
                    'style': 'primary',
                    'text': {'type': 'plain_text', 'text': 'Open storm'},
                    'action_id': SlackActions.OPEN_STORM,
                    'url': url,
                },
            }
        ],
    )
