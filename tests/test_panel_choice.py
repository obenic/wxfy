import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import panel_choice


class PanelChoiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / "choice.json"

    def test_resume_cannot_extend_the_original_deadline(self):
        with patch("time.time", return_value=1000):
            self.assertEqual(panel_choice.decide(self.state, "start")["remaining"], 180)
        with patch("time.time", return_value=1179):
            self.assertEqual(panel_choice.decide(self.state, "start")["remaining"], 1)
        with patch("time.time", return_value=1180):
            result = panel_choice.decide(self.state, "status")
            self.assertEqual((result["choice"], result["reason"]), ("whole", "timeout"))
        with patch("time.time", return_value=1181):
            self.assertEqual(panel_choice.decide(self.state, "verify"), result)

    def test_explicit_answers_persist_across_restarts(self):
        for choice in ("verify", "whole"):
            with self.subTest(choice=choice):
                state = self.state.with_name(choice + ".json")
                with patch("time.time", return_value=1000):
                    panel_choice.decide(state, "start")
                with patch("time.time", return_value=1179.9):
                    answer = panel_choice.decide(state, choice)
                    self.assertEqual((answer["choice"], answer["reason"]), (choice, "user"))
                with patch("time.time", return_value=1600):
                    self.assertEqual(panel_choice.decide(state, "status"), answer)

    def test_answer_can_be_processed_after_the_event(self):
        with patch("time.time", return_value=1000):
            panel_choice.decide(self.state, "start")
        with patch("time.time", return_value=1190):
            self.assertEqual(panel_choice.decide(self.state, "verify", 1179)["choice"], "verify")

    def test_late_first_answer_and_invalid_state(self):
        with patch("time.time", return_value=1000):
            panel_choice.decide(self.state, "start")
        with patch("time.time", return_value=1180):
            self.assertEqual(panel_choice.decide(self.state, "verify")["reason"], "timeout")
        self.state.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            panel_choice.decide(self.state, "start")
