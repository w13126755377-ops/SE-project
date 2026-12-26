"""Run with SE_TEST_API set to the root URL of an isolated demo backend."""
import json
import math
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, ProxyHandler, build_opener


class SystemHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = os.environ.get("SE_TEST_API", "").rstrip("/")
        if not cls.base:
            raise unittest.SkipTest("Set SE_TEST_API to an isolated demo backend")
        server = urlsplit(cls.base)
        if server.scheme != "http" or server.hostname != "127.0.0.1":
            raise ValueError("The system test requires an isolated loopback backend")

    def call(self, path, params=None, payload=None):
        url = self.base + "/api/v1" + path
        if params:
            url += "?" + urlencode(params)
        data = None if payload is None else json.dumps(payload).encode()
        request = Request(url, data=data, headers={"Content-Type": "application/json"})
        opener = build_opener(ProxyHandler({}))
        try:
            with opener.open(request, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def data(self, path, **kwargs):
        status, body = self.call(path, **kwargs)
        self.assertEqual((status, body.get("code")), (200, 0))
        return body["data"]

    def test_single_user_http_p95_for_diagnosis_and_enterprise_list(self):
        for path, threshold in (("/leadership/shortages", 500), ("/enterprises", 800)):
            with self.subTest(path=path):
                self.data(path)
                samples = []
                for _ in range(20):
                    start = time.perf_counter()
                    self.data(path)
                    samples.append((time.perf_counter() - start) * 1000)
                p95 = sorted(samples)[math.ceil(len(samples) * .95) - 1]
                print(f"\n{path}: P95={p95:.2f} ms, limit={threshold} ms, n={len(samples)}")
                print("samples_ms=" + ",".join(f"{s:.2f}" for s in samples))
                self.assertLessEqual(p95, threshold)

    def test_three_concurrent_clients_get_their_own_generated_plans(self):
        segment = "半导体设备"
        companies = self.data("/enterprises", params={"chain_segment": segment})["items"]
        first, second = (row["id"] for row in companies[:2])
        requested = [first, first, second]

        def generate(enterprise_id):
            profile = self.data(f"/enterprises/{enterprise_id}/profile")
            plan = self.data("/plans/generate", payload={
                "enterprise_id": enterprise_id, "target_segment": segment, "mode": "template",
            })
            saved = self.data(f"/plans/{plan['plan_id']}")
            self.assertEqual(saved["enterprise_id"], enterprise_id)
            self.assertEqual(saved["context_ref"]["enterprise_name"], profile["name"])
            return plan["plan_id"]

        with ThreadPoolExecutor(max_workers=3) as pool:
            ids = list(pool.map(generate, requested))
        print(f"\nConcurrent input IDs={requested}; output plan IDs={ids}")
        self.assertEqual(len(set(ids)), 3)

    def test_loopback_without_login_and_ai_without_key(self):
        self.assertEqual(self.data("/health")["status"], "up")
        rows = self.data("/enterprises", params={"page_size": 100})["items"]
        self.assertEqual(len(rows), 50)
        self.assertTrue(all(row["source_url"].startswith(("http://", "https://")) for row in rows))
        enterprises = [
            {"enterprise_id": row["id"], "target_segment": row["chain_segment"]}
            for row in rows[:2]
        ]
        status, result = self.call("/enterprises/ai-comparison", payload={
            "enterprises": enterprises, "question": "比较企业规模",
        })
        print(f"\nUnauthenticated loopback reads available; sample source fields {len(rows)}/50; AI HTTP {status}")
        self.assertEqual(status, 503)
        self.assertIn("DEEPSEEK_API_KEY", result["detail"]["message"])
