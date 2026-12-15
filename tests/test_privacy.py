"""Unit tests for the fail-closed camera privacy controller."""
import unittest

from mi_enforcement.privacy import (
    PrivacyController,
    PrivacyReason,
    PrivacyState,
)


class PrivacyControllerTests(unittest.TestCase):
    def test_startup_is_restricted_until_hardware_acknowledges(self):
        controller = PrivacyController()
        self.assertFalse(controller.policy().photo)
        controller.device_acknowledged(capture_blocked=True)
        self.assertFalse(controller.policy().photo)

    def test_wearer_pause_blocks_all_capture_without_confirmation(self):
        controller = PrivacyController()
        controller.wearer_pause()
        policy = controller.policy()
        self.assertFalse(policy.live_view)
        self.assertFalse(policy.photo)
        self.assertFalse(policy.video)
        self.assertFalse(policy.local_storage)
        self.assertFalse(policy.cloud_upload)
        self.assertEqual(policy.reason, PrivacyReason.WEARER_REQUEST.value)

    def test_direct_wearer_command_blocks_capture(self):
        controller = PrivacyController()
        result = controller.handle_wearer_command("Please don't take pictures")
        self.assertIsNotNone(result)
        self.assertFalse(result.photo)

    def test_more_privacy_phrases_are_recognized(self):
        for command in ("turn the camera off", "I want privacy", "don't capture this"):
            with self.subTest(command=command):
                controller = PrivacyController()
                result = controller.handle_wearer_command(command)
                self.assertIsNotNone(result)
                self.assertFalse(result.photo)

    def test_unrelated_speech_is_not_treated_as_privacy_command(self):
        controller = PrivacyController()
        self.assertIsNone(controller.handle_wearer_command("What time is it?"))

    def test_known_private_space_blocks_capture(self):
        controller = PrivacyController()
        controller.observe_space("bathroom", 0.99)
        self.assertEqual(controller.state, PrivacyState.RESTRICTED)
        self.assertFalse(controller.policy().photo)
        self.assertEqual(controller.reason, PrivacyReason.PRIVATE_SPACE)

    def test_bedroom_and_medical_contexts_are_private(self):
        for label in ("bedroom", "medical-treatment", "changing area"):
            with self.subTest(label=label):
                controller = PrivacyController()
                controller.observe_space(label, 0.99)
                self.assertFalse(controller.policy().photo)
                self.assertEqual(controller.reason, PrivacyReason.PRIVATE_SPACE)

    def test_invalid_confidence_defaults_to_restricted(self):
        for confidence in (-0.1, 1.1, "not-a-score"):
            with self.subTest(confidence=confidence):
                controller = PrivacyController()
                controller.observe_space("unclassified", confidence)
                self.assertFalse(controller.policy().photo)
                self.assertEqual(controller.reason, PrivacyReason.PRIVATE_SPACE_UNCERTAIN)

    def test_uncertain_space_defaults_to_restricted(self):
        controller = PrivacyController()
        controller.observe_space("unknown", 0.40)
        self.assertFalse(controller.policy().photo)
        self.assertEqual(controller.reason, PrivacyReason.PRIVATE_SPACE_UNCERTAIN)

    def test_leaving_private_space_does_not_resume_automatically(self):
        controller = PrivacyController()
        controller.observe_space("bathroom", 0.99)
        controller.clear_private_space()
        self.assertFalse(controller.policy().photo)

    def test_supporter_cannot_resume(self):
        controller = PrivacyController()
        controller.wearer_pause()
        controller.supporter_resume()
        self.assertFalse(controller.policy().photo)

    def test_wearer_resume_requires_confirmed_device_and_no_private_space(self):
        controller = PrivacyController()
        controller.wearer_pause()
        self.assertFalse(controller.wearer_resume(
            actor="wearer", device_state_confirmed=False
        ).photo)
        controller.clear_private_space()
        self.assertTrue(controller.wearer_resume(
            actor="wearer", device_state_confirmed=True
        ).photo)

    def test_supporter_cannot_call_resume_path(self):
        controller = PrivacyController()
        controller.wearer_pause()
        controller.clear_private_space()
        result = controller.wearer_resume(
            actor="supporter", device_state_confirmed=True
        )
        self.assertFalse(result.photo)

    def test_private_space_blocks_resume_even_if_wearer_requests_it(self):
        controller = PrivacyController()
        controller.observe_space("restroom", 0.95)
        self.assertFalse(controller.wearer_resume(
            actor="wearer", device_state_confirmed=True
        ).photo)

    def test_device_failure_fails_closed(self):
        controller = PrivacyController()
        controller.device_failure()
        self.assertFalse(controller.policy().photo)
        self.assertEqual(controller.reason, PrivacyReason.DEVICE_FAILURE)

    def test_restart_restore_preserves_restriction(self):
        controller = PrivacyController()
        controller.wearer_pause()
        restored = PrivacyController.restore(controller.snapshot())
        self.assertFalse(restored.policy().photo)
        self.assertEqual(restored.reason, PrivacyReason.WEARER_REQUEST)

    def test_corrupt_restore_defaults_to_restricted(self):
        restored = PrivacyController.restore({"state": "ready"})
        self.assertFalse(restored.policy().photo)


if __name__ == "__main__":
    unittest.main()
