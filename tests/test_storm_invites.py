from unittest.mock import MagicMock

import pytest

import storm_invites
from constants import SlackActions

SECRET = "shared-test-secret"
# The storm server's test suite verifies this exact token; keep the two in step.
GOLDEN_TOKEN = (
    "eyJzIjoiYWJjMjM0IiwidSI6IlUxMjMiLCJuIjoibWFnbnVzIiwiZXhwIjoxNzAwMDAzNjAwfQ"
    ".FnhhNM-GTFiS86ieefgtGEH-ff-jMlrS5E2ZUC_nZiM"
)


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(storm_invites, "STORM_INVITE_SECRET", SECRET)
    monkeypatch.setattr(storm_invites, "STORM_BASE_URL", "https://storm.example")


@pytest.fixture
def webhook(monkeypatch):
    client = MagicMock()
    factory = MagicMock(return_value=client)
    monkeypatch.setattr(storm_invites, "WebhookClient", factory)
    return factory, client


def _click(value="abc234"):
    return {
        "response_url": "https://hooks.slack.test/r/1",
        "user": {"id": "U123", "username": "magnus"},
        "actions": [{"action_id": SlackActions.JOIN_STORM, "value": value}],
    }


def test_sign_invite_matches_the_shared_format():
    assert storm_invites.sign_invite(SECRET, "abc234", "U123", "magnus", 1700003600) == GOLDEN_TOKEN


def test_invite_is_private_and_signed_for_the_clicker(configured, webhook):
    factory, client = webhook

    storm_invites.send_invite(_click(), now=1700000000)

    factory.assert_called_once_with("https://hooks.slack.test/r/1")
    sent = client.send.call_args.kwargs
    assert sent["response_type"] == "ephemeral"
    assert sent["replace_original"] is False
    url = sent["blocks"][0]["accessory"]["url"]
    assert url == f"https://storm.example/s/abc234?invite={GOLDEN_TOKEN}"


@pytest.mark.parametrize("value", ["", "abc23", "ABC234", "https://evil.example/s/abc234"])
def test_invite_refuses_a_malformed_storm_code(configured, webhook, value):
    _, client = webhook

    storm_invites.send_invite(_click(value))

    assert "blocks" not in client.send.call_args.kwargs


def test_invite_fails_closed_without_config(monkeypatch, webhook):
    monkeypatch.setattr(storm_invites, "STORM_INVITE_SECRET", None)
    _, client = webhook

    storm_invites.send_invite(_click())

    sent = client.send.call_args.kwargs
    assert "blocks" not in sent
    assert "Could not" in sent["text"]
