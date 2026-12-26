# E17　FR-10 候选接口修复复测

2026-12-25 在独立副本上复测小组仓库 [PR #8](https://github.com/w13126755377-ops/SE-project/pull/8) 的提交 `5d1c2b89b08d0b92926718efb443963f8141197b`。需求依据为[规格书 v1.1](../../requirements/08_软件需求规格书_v1.1.md) 的 CR-06。测试环境为 Windows、Python 3.13.7、FastAPI TestClient 和临时 SQLite 样例库。

| 子检查 | 实测结果 | 判定 |
| --- | --- | --- |
| I20-D 候选排序 | 「芯片设计」全部候选企业的 ID 顺序与评分榜一致。前五名 ID 依次为 31、1、14、35、13，分数为 97.0、90.25、85.0、80.25、79.0。 | 通过 |
| I20-E 分页 | 第一页 20 家，第二页 10 家，两页交集为 0，超出末页返回空列表。指定每页 7 家时，各页内容与完整排序分段一致。 | 通过 |
| I20-F 未知环节 | 「未登记测试环节」返回 HTTP 400。字典内但无候选的「半导体材料」返回 HTTP 200、总数 0 和空列表。 | 通过 |

原验收脚本三条断言通过，PR 自带的对应三个测试亦通过。以下命令在 PR #8 的源码目录运行，`<验收脚本目录>` 指测试报告所在分支的 `tests/acceptance` 目录。

```powershell
python -m unittest discover -s tests -p test_planning_candidates.py -v -k test_ranking_and_score_summary -k test_pages_partition -k test_unknown_segment
python -m unittest discover -s '<验收脚本目录>' -p test_specification.py -v -k test_fr10_v11_candidates_follow_target_score_order -k test_fr10_v11_candidate_pages_do_not_repeat_companies -k test_fr10_v11_unknown_candidate_segment_is_rejected
```

I20-A、B、C、G 的记录见 [E11](E11-fr10-v11-results.md)。本次复测仅覆盖 I20-D、E、F。
