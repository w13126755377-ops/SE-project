"""Acceptance checks for the FR-07 correction and v1.1 FR-10."""
import tempfile
import unittest
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.db import connect
from src.main import app
from src.planning.plan_repo import InMemoryPlanRepository


class SpecificationAcceptanceTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch("src.db.DB_PATH", Path(folder) / "acceptance.db"))
        self.client = stack.enter_context(TestClient(app))

    def test_fr01_duplicate_credit_code_preserves_original_record(self):
        rows = self.client.get("/api/v1/enterprises", params={"page_size": 100}).json()["data"]["items"]
        original = next(item for item in rows if item["credit_code"])
        record = {**original, "employee_scale": "测试覆盖值"}
        result = self.client.post("/api/v1/data/enterprises/import", json={"records": [record]}).json()["data"]
        current = self.client.get(f"/api/v1/enterprises/{original['id']}/profile").json()["data"]
        self.assertEqual(
            (result["updated"], result["skipped"], current["dimensions"]["经营规模"]["employee_scale"]),
            (0, 1, original["employee_scale"]),
        )

    def test_fr01_same_batch_duplicates_have_matching_preview_and_write_counts(self):
        row = {
            "name": "导入复测企业", "credit_code": "TEST-ONLY-IMPORT-001",
            "region": "浙江省杭州市", "source": "test",
            "source_url": "https://example.org/test", "industry_code": "3562",
            "industry_name": "半导体器件专用设备制造", "chain_segment": "半导体设备",
            "employee_scale": "100-499 人",
        }
        endpoint = "/api/v1/data/enterprises/import"
        records = [row, {**row, "employee_scale": "测试覆盖值"}]
        preview = self.client.post(endpoint, json={"records": records, "dry_run": True}).json()["data"]
        self.assertEqual(self.client.get("/api/v1/enterprises", params={"keyword": row["name"]}).json()["data"]["total"], 0)
        saved = self.client.post(endpoint, json={"records": records}).json()["data"]
        for result in (preview, saved):
            self.assertEqual((result["created"], result["updated"], result["skipped"]), (1, 0, 1))
        data = self.client.get("/api/v1/enterprises", params={"keyword": row["name"]}).json()["data"]
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["employee_scale"], row["employee_scale"])

    def test_fr07_sample_gaps_follow_the_confirmed_ten_percent_threshold(self):
        diagnosis = self.client.get("/api/v1/leadership/shortages").json()["data"]
        self.assertEqual(diagnosis["total"], 50)
        gaps = {item["supply_segment"]: item["status"] for item in diagnosis["support_gaps"]}
        self.assertEqual(gaps, dict.fromkeys(("晶圆制造", "先进封装", "半导体设备"), "pending_verification"))
        materials = next(item for item in diagnosis["segments"] if item["segment"] == "半导体材料")
        self.assertEqual((materials["count"], materials["ratio"], materials["status"]), (9, 0.18, "covered"))

    def test_fr10_v11_five_options_include_all_leadership_shortages(self):
        diagnosis = self.client.get("/api/v1/leadership/shortages").json()["data"]
        tasks = self.client.get("/api/v1/planning/segments").json()["data"]
        names = {task["segment"] for task in tasks}
        self.assertEqual(len(tasks), 5)
        self.assertEqual(names, {"芯片设计", "晶圆制造", "先进封装", "半导体设备", "半导体材料"})
        shortages = {item["segment"] for item in diagnosis["shortages"]}
        self.assertEqual(shortages, {"晶圆制造", "先进封装", "半导体设备"})
        self.assertTrue(shortages <= names)
        print(f"\nPlanning segments: {sorted(names)}; D1 shortages: {sorted(shortages)}")

    def test_fr10_v11_non_shortage_can_load_candidate_and_generate_plan(self):
        segment = "芯片设计"
        response = self.client.get("/api/v1/planning/candidates", params={"segment": segment})
        self.assertEqual(response.status_code, 200)
        items = response.json()["data"]["items"]
        self.assertEqual(len(items), 30)
        self.assertTrue(all(item["chain_segment"] == segment for item in items))
        enterprise_id = items[0]["id"]
        with patch("src.planning.api_routes._plan_repo", InMemoryPlanRepository()):
            response = self.client.post("/api/v1/plans/generate", json={
                "enterprise_id": enterprise_id, "target_segment": segment, "mode": "template",
            })
        self.assertEqual(response.status_code, 200)
        plan = response.json()["data"]
        self.assertEqual((plan["enterprise_id"], plan["target_segment"], plan["status"]), (enterprise_id, segment, "draft"))
        self.assertIsNotNone(plan["context_ref"]["score"]["fit_score"])

    def test_fr10_v11_candidates_follow_target_score_order(self):
        # Seeded design companies have an ID order different from their score order.
        segment = "芯片设计"
        ranked = self.client.get("/api/v1/scoring/rankings", params={"target_segment": segment, "page_size": 100}).json()["data"]["items"]
        candidates = self.client.get("/api/v1/planning/candidates", params={"segment": segment}).json()["data"]["items"]
        expected = [item["enterprise_id"] for item in ranked]
        actual = [item["id"] for item in candidates]
        print(f"\nFirst five candidate IDs: {actual[:5]}; first five by score: {[(item['enterprise_id'], item['total_score']) for item in ranked[:5]]}")
        self.assertEqual(actual, expected)

    def test_fr10_v11_candidate_pages_do_not_repeat_companies(self):
        url = "/api/v1/planning/candidates"
        ids = []
        for page in (1, 2):
            response = self.client.get(url, params={"segment": "芯片设计", "page": page})
            self.assertEqual(response.status_code, 200)
            ids.append({item["id"] for item in response.json()["data"]["items"]})
        print(f"\nCandidate pages sizes: {len(ids[0])}, {len(ids[1])}; overlapping IDs: {len(ids[0] & ids[1])}")
        self.assertTrue(ids[0])
        self.assertFalse(ids[0] & ids[1])

    def test_fr10_v11_unknown_candidate_segment_is_rejected(self):
        response = self.client.get("/api/v1/planning/candidates", params={"segment": "未登记测试环节"})
        self.assertEqual(response.status_code, 400, response.text)

    def test_fr10_v11_registered_segment_without_candidates_returns_empty_list(self):
        with closing(connect()) as connection, connection:
            connection.execute("UPDATE enterprise SET chain_segment = ? WHERE chain_segment = ?", ("芯片设计", "半导体材料"))
        response = self.client.get("/api/v1/planning/candidates", params={"segment": "半导体材料"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], {"total": 0, "items": []})
