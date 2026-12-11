import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import llm


class LlmOffTest(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.get("CLAUSEGUARD_LLM_OFF")
        self._key = os.environ.get("CLAUSEGUARD_LLM_KEY")

    def tearDown(self):
        for k, v in (("CLAUSEGUARD_LLM_OFF", self._old), ("CLAUSEGUARD_LLM_KEY", self._key)):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_off_overrides_key(self):
        os.environ["CLAUSEGUARD_LLM_KEY"] = "sk-anything"
        os.environ["CLAUSEGUARD_LLM_OFF"] = "1"
        self.assertFalse(llm.llm_available())
        self.assertTrue(llm.llm_off())

    def test_off_keeps_all_candidates(self):
        os.environ["CLAUSEGUARD_LLM_KEY"] = "sk-anything"
        os.environ["CLAUSEGUARD_LLM_OFF"] = "true"
        c = [{"rule_id": "R01", "name": "n", "severity": "high", "layer": "L1", "quote": "q", "context": "c"}]
        r = llm.refine_detailed(c, "customer-agreement")
        self.assertEqual(len(r["findings"]), 1)
        self.assertFalse(r["used_llm"])
        self.assertEqual(r["llm_skip"], "disabled")

    def test_off_values(self):
        for v in ("yes", "ON", "True", "1"):
            os.environ["CLAUSEGUARD_LLM_OFF"] = v
            self.assertTrue(llm.llm_off(), v)
        for v in ("0", "", "no"):
            os.environ["CLAUSEGUARD_LLM_OFF"] = v
            self.assertFalse(llm.llm_off(), v)
