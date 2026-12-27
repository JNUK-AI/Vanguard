"""Offline checks for bounded C++23 qualification."""

import unittest

from tests import local_coding_review as review


class CodingReviewTests(unittest.TestCase):
    def test_implementation(self):
        self.assertIsNone(review.check("implementation", "return offset + length <= 32;"))
        for body in ("return offset + length < 32;", "return length <= 32U - offset;",
                     "return true;\n#include <cstdio>", "return system();", "return offset++ <= 32;"):
            self.assertTrue(review.check("implementation", body))

    def test_mutants(self):
        tests = review.CONTROLS["tests"]
        self.assertIsNone(review.check("tests", tests))
        self.assertEqual(review.check("tests", tests.splitlines()[0]), "surviving_mutant")
        self.assertEqual(review.check("tests", "static_assert(ready(true,true,true) == true);"), "reference")
        self.assertTrue(review.check("tests", tests + "\nstatic_assert(true);"))

    def test_compliance(self):
        self.assertIsNone(review.check("correction", review.CONTROLS["correction"]))
        self.assertTrue(review.check("correction", review.ORIGINAL))
        for token in ("==", "NULL", "0"):
            fixed = review.CONTROLS["correction"]
            reply = fixed.replace("!=", token) if token == "==" else fixed.replace("nullptr", token)
            self.assertTrue(review.check("correction", reply))

    def test_scope(self):
        self.assertEqual(review.check("unknown", "return true;"), "scope")
        self.assertEqual(review.check("implementation", " " * 5000), "scope")

    def test_measurement_and_fallback(self):
        from unittest.mock import patch
        from tests import local_coding as coding

        bad = dict(text="return offset + length <= 32 || length == 0;", error=None)
        good = dict(text=review.CONTROLS["implementation"], error=None)
        with patch.object(coding, "local", return_value=bad), patch.object(coding.savings, "cloud", return_value=good):
            config = {"prompts": {"implementation": "synthetic"}}
            result = coding.savings.deliver(config, 1, "implementation", "assisted", coding.attempt)
        self.assertEqual([a["error"] for a in result["attempts"]], ["implementation", None])
        self.assertTrue(review.check("correction", "#include <demo>\n" + review.FIXED))
        self.assertEqual(len(list(coding.savings.schedule(3, coding.CASES))), 18)

    def test_operator_profiles(self):
        from tests import local_coding as coding

        for name, model in (("9b", "Qwen3.5-9B"), ("27b", "Qwen3.8-27B GSQ-RCO")):
            path = coding.DATA / f"mac-studio-{name}.json"
            profile = coding.operator_profile(path)
            self.assertEqual(profile["model"], model)
        with self.assertRaises(ValueError):
            coding.operator_profile(coding.DATA / "mac-studio.json")
