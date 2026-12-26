import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.main import _import_lock, app


class SystemDataTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch("src.db.DB_PATH", Path(folder) / "system.db"))
        self.client = stack.enter_context(TestClient(app))

    def test_import_dry_run_and_validation_leave_sample_unchanged(self):
        url = "/api/v1/data/enterprises/import"
        sample = {
            "name": "测试企业", "region": "浙江省杭州市", "source": "test",
            "source_url": "https://example.org/test", "industry_code": "3562",
            "industry_name": "半导体器件专用设备制造", "chain_segment": "半导体设备",
        }
        preview = self.client.post(url, json={"dry_run": True, "records": [sample]}).json()["data"]
        self.assertEqual(preview["created"], 1)
        self.assertEqual(self.client.get("/api/v1/enterprises", params={"keyword": "测试企业"}).json()["data"]["total"], 0)
        bad = self.client.post(url, json={"records": [{**sample, "name": ""}]}).json()["data"]
        self.assertEqual((bad["created"], bad["skipped"], bad["errors"][0]["field"]), (0, 1, "name"))

    def test_enterprise_query_intersection_pagination_and_invalid_bounds(self):
        url = "/api/v1/enterprises"
        params = {"chain_segment": "半导体设备", "page_size": 2}
        first = self.client.get(url, params=params).json()["data"]
        second = self.client.get(url, params={**params, "page": 2}).json()["data"]
        self.assertEqual((first["total"], len(first["items"]), len(second["items"])), (3, 2, 1))
        self.assertEqual(len({row["id"] for row in first["items"] + second["items"]}), 3)
        empty = self.client.get(url, params={**params, "region": "浙江省杭州市", "keyword": "不存在的公司"}).json()["data"]
        self.assertEqual(empty["items"], [])
        for bounds in ({"page": 0}, {"page_size": 101}):
            with self.subTest(bounds=bounds):
                self.assertEqual(self.client.get(url, params=bounds).status_code, 422)

    def test_enterprise_profile_contains_six_dimensions_and_missing_record(self):
        row = self.client.get("/api/v1/enterprises", params={"page_size": 1}).json()["data"]["items"][0]
        url = f"/api/v1/enterprises/{row['id']}/profile"
        profile = self.client.get(url).json()["data"]
        self.assertEqual(profile["name"], row["name"])
        self.assertEqual(set(profile["dimensions"]), {"基础信息", "经营规模", "行业环节", "地域布局", "技术/资质", "投资动向"})
        self.assertEqual(set(profile["missing_dims"]), {key for key, value in profile["dimensions"].items() if value is None})
        self.assertTrue(all(value.get("provenance") for value in profile["dimensions"].values() if value))
        self.assertTrue(row["source_url"].startswith(("https://", "http://")))
        self.assertEqual(self.client.get("/api/v1/enterprises/999999/profile").json()["code"], 404)

    def test_import_lock_rejects_second_request(self):
        self.assertTrue(_import_lock.acquire(blocking=False))
        try:
            result = self.client.post("/api/v1/data/enterprises/import", json={"records": []})
            self.assertEqual(result.json()["code"], 409)
        finally:
            _import_lock.release()
