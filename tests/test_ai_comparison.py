import io
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.main import app


class AiComparisonTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch("src.db.DB_PATH", Path(directory) / "test.db"))
        stack.enter_context(patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}))
        self.client = stack.enter_context(TestClient(app))
        self.path = "/api/v1/enterprises/ai-comparison"
        companies = self.client.get("/api/v1/enterprises", params={"page_size": 3}).json()["data"]["items"]
        self.selected = companies[:2]
        self.body = {
            "enterprises": [
                {"enterprise_id": row["id"], "target_segment": row["chain_segment"]}
                for row in self.selected
            ],
            "question": "这两家企业的基本信息有什么区别？",
        }

    def test_uses_only_selected_companies_and_returns_original_evidence(self):
        def respond(request, timeout):
            self.assertEqual(request.full_url, "https://api.deepseek.com/chat/completions")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
            self.assertEqual(timeout, 25)
            sent = json.loads(json.loads(request.data)["messages"][1]["content"])
            self.assertEqual(sent["question"], self.body["question"])
            self.assertEqual({item["enterprise_name"] for item in sent["evidence"]},
                             {item["name"] for item in self.selected})
            self.assertTrue(all("source_url" not in item for item in sent["evidence"]))
            first = sent["evidence"][0]
            content = json.dumps({"answer": f"见 [{first['id']}]。", "evidence_ids": [first["id"]]})
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())

        with patch("src.ai_comparison.urlopen", side_effect=respond):
            response = self.client.post(self.path, json=self.body)
        self.assertEqual(response.status_code, 200, response.text)
        citation, = response.json()["data"]["evidence"]
        self.assertEqual(citation["enterprise_name"], self.selected[0]["name"])
        self.assertEqual(citation["label"], "成立年份")
        self.assertEqual(citation["value"], str(self.selected[0]["founded_year"]))
        self.assertEqual(citation["source_url"], self.selected[0]["source_url"])

    def test_missing_key_never_calls_provider(self):
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": ""}), patch("src.ai_comparison.urlopen") as provider:
            response = self.client.post(self.path, json=self.body)
        self.assertEqual(response.status_code, 503)
        self.assertIn("DEEPSEEK_API_KEY", response.json()["detail"]["message"])
        provider.assert_not_called()

    def test_rejects_invalid_selection_and_unknown_citation(self):
        with patch("src.ai_comparison.urlopen") as provider:
            too_few = self.client.post(self.path, json={**self.body, "enterprises": self.body["enterprises"][:1]})
            duplicate = self.client.post(self.path, json={**self.body, "enterprises": self.body["enterprises"][:1] * 2})
        self.assertEqual(too_few.status_code, 422)
        self.assertEqual(duplicate.status_code, 400)
        provider.assert_not_called()

        with patch("src.ai_comparison.ask_deepseek", return_value=("引用了 [E999]。", ["E999"])):
            response = self.client.post(self.path, json=self.body)
        self.assertEqual(response.status_code, 502)

    def test_wraps_provider_timeout(self):
        with patch("src.ai_comparison.urlopen", side_effect=TimeoutError):
            response = self.client.post(self.path, json=self.body)
        self.assertEqual(response.status_code, 504)
