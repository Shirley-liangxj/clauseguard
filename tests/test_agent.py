"""Agent 轨迹与护栏测试。"""
import io
import unittest

from src import agent


ZOOM = "data/contracts/raw/zoom-terms.txt"


class AgentTraceTest(unittest.TestCase):
    def test_zoom_runs_full_plan(self):
        with io.open(ZOOM, encoding="utf-8", errors="ignore") as fh:
            text = fh.read()
        out = agent.run(text)
        self.assertEqual(out["steps"], 6)
        self.assertEqual([s["tool"] for s in out["trace"]["steps"]],
                         ["inspect", "scan", "check_missing", "rank", "draft", "verdict"])
        self.assertIn(out["verdict"]["code"], ("reject", "negotiate", "insufficient"))
        self.assertLessEqual(len(out["must_fix"]), 3)
        self.assertTrue(out["trace"]["state"]["doc_type"])

    def test_empty_text_is_refused(self):
        with self.assertRaises(ValueError):
            agent.run("   \n  ")

    def test_unknown_tool_rejected(self):
        tr = agent.Trace()
        with self.assertRaises(ValueError):
            tr.add("shell", {}, "", 0)

    def test_llm_planner_is_off_by_default(self):
        with self.assertRaises(RuntimeError):
            agent.plan_with_llm("随便一段文字")

    def test_trace_is_json_serialisable(self):
        import json
        out = agent.run("本协议自双方签署之日起生效。" * 3)
        json.dumps(out["trace"])


if __name__ == "__main__":
    unittest.main()
