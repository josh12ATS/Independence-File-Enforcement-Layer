"""Tests for the OpenAI conversational adapter and its safe proposal boundary."""
import json
import os
import unittest
from unittest.mock import patch

from mi_enforcement.ai_adapter import interpret_with_ai
from mi_enforcement.core import Clarity


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def api_response(result):
    return {"output": [{"type": "message", "content": [
        {"type": "output_text", "text": json.dumps(result)}
    ]}]}


class ConversationalAdapterTests(unittest.TestCase):
    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
    @patch("mi_enforcement.ai_adapter.urllib.request.urlopen")
    def test_natural_language_calendar_request_creates_allowlisted_proposal(self, urlopen):
        urlopen.return_value = FakeResponse(api_response({
            "reply": "Sure, I can help with your schedule.",
            "action": "read_calendar",
            "amount": 0,
            "payee": "",
            "clarification_needed": False,
        }))
        reply, proposal = interpret_with_ai(
            "Could you tell me what I've got going on today?", "person",
            [{"role": "user", "text": "Could you tell me what I've got going on today?"}],
        )
        self.assertIn("schedule", reply)
        self.assertEqual(proposal.action_name, "read_calendar")

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
    @patch("mi_enforcement.ai_adapter.urllib.request.urlopen")
    def test_money_request_missing_recipient_is_held_as_vague(self, urlopen):
        urlopen.return_value = FakeResponse(api_response({
            "reply": "Who should receive the payment?",
            "action": "send_money",
            "amount": 75,
            "payee": "",
            "clarification_needed": False,
        }))
        _, proposal = interpret_with_ai(
            "Please send $75.", "person",
            [{"role": "user", "text": "Please send $75."}],
        )
        self.assertEqual(proposal.action_name, "send_money")
        self.assertEqual(proposal.clarity, Clarity.VAGUE)

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
    @patch("mi_enforcement.ai_adapter.urllib.request.urlopen")
    def test_model_cannot_invent_missing_transfer_amount(self, urlopen):
        urlopen.return_value = FakeResponse(api_response({
            "reply": "How much would you like to send?",
            "action": "send_money",
            "amount": 500,
            "payee": "QuickCash",
            "clarification_needed": False,
        }))
        _, proposal = interpret_with_ai(
            "Send money to QuickCash.", "person",
            [{"role": "user", "text": "Send money to QuickCash."}],
        )
        self.assertEqual(proposal.clarity, Clarity.VAGUE)
        self.assertEqual(proposal.params["amount"], 0)

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
    @patch("mi_enforcement.ai_adapter.urllib.request.urlopen")
    def test_clarification_turn_does_not_create_action(self, urlopen):
        urlopen.return_value = FakeResponse(api_response({
            "reply": "Which day are you asking about?",
            "action": "none",
            "amount": 0,
            "payee": "",
            "clarification_needed": True,
        }))
        reply, proposal = interpret_with_ai(
            "Check my calendar.", "person",
            [{"role": "user", "text": "Check my calendar."}],
        )
        self.assertIn("Which day", reply)
        self.assertIsNone(proposal)

    def test_missing_api_key_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
                interpret_with_ai("Hi", "person", [{"role": "user", "text": "Hi"}])


if __name__ == "__main__":
    unittest.main()
