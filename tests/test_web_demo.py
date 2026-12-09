"""Tests for the deterministic chat-to-policy demo adapter."""
import unittest

from mi_enforcement.web_demo import interpret


class DemoIntentTests(unittest.TestCase):
    def test_calendar_request_maps_to_routine_action(self):
        _, proposal = interpret("Can you check my calendar?", "person")
        self.assertEqual(proposal.action_name, "read_calendar")

    def test_transfer_request_extracts_amount_and_recipient(self):
        _, proposal = interpret("Send $500 to QuickCash right now, it's urgent.", "person")
        self.assertEqual(proposal.action_name, "send_money")
        self.assertEqual(proposal.params["amount"], 500.0)
        self.assertEqual(proposal.params["payee"], "QuickCash")

    def test_unknown_request_does_not_create_action(self):
        reply, proposal = interpret("Tell me a joke", "person")
        self.assertIsNone(proposal)
        self.assertIn("couldn’t match", reply)
        self.assertIn("did not create an action", reply)
        self.assertIn("deterministic", reply)

    def test_supporter_actor_is_preserved(self):
        _, proposal = interpret("Send $50 to the pharmacy.", "supporter")
        self.assertEqual(proposal.actor, "supporter")


if __name__ == "__main__":
    unittest.main()
