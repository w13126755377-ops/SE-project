"""Adapt shared D1/D2/D3/D4 services to the existing planning contract."""
import json
from src.leadership_service import diagnose_shortages
from src.query_service import enterprise_profile, list_enterprises, match_policies
from src.scoring.service import score_one
from .schemas import EnterpriseListItem, EnterpriseProfile, PolicyItem, ScoreResult, ShortboardItem


class ServiceUpstreamRepository:
    def list_shortboards(self):
        diagnosis = diagnose_shortages()
        return [ShortboardItem(
            shortboard_id=f"SB-{item['segment']}", link_node=item['segment'],
            gap_type='样本未覆盖' if item['status'] == 'missing' else '覆盖偏薄',
            gap_desc=f"样本企业 {item['count']} 家，占比 {item['ratio']:.1%}；仅为样本覆盖判断。",
            basis_source='D1 短板诊断（企业名录与环节字典）', candidate_count=item['count'],
        ) for item in diagnosis['shortages']]

    def get_shortboard(self, shortboard_id):
        for item in self.list_shortboards():
            if item.shortboard_id == shortboard_id:
                return item
        raise ValueError('补链任务不存在或已不在当前短板清单中')

    def list_candidates(self, shortboard_id=None):
        segment = self.get_shortboard(shortboard_id).link_node if shortboard_id else None
        result, page = [], 1
        while True:
            data = list_enterprises(segments=segment, page=page, page_size=100)
            for item in data['items']:
                item = dict(item)
                for field in ('production_bases', 'tech_qualifications', 'investment_events'):
                    if isinstance(item.get(field), str):
                        item[field] = json.loads(item[field])
                result.append(EnterpriseListItem(**item))
            if len(result) >= data['total'] or not data['items']:
                return result
            page += 1

    def get_profile(self, enterprise_id):
        data = enterprise_profile(enterprise_id)
        if data is None:
            raise ValueError('企业不存在')
        return EnterpriseProfile(**data)

    def get_score(self, enterprise_id, target_segment):
        data = score_one(enterprise_id, target_segment)
        if data is None:
            raise ValueError('企业不存在')
        note = (f"资料覆盖度 {data['coverage']:.0%}；分数区间 "
                f"{data['total_score']}–{data['score_upper_bound']}，不代表落地成功概率。")
        return ScoreResult(
            enterprise_id=enterprise_id, fit_score=data['total_score'],
            reasons=[d['reason'] for d in data['dimensions']], risk_note=note,
            score_version=data['rule_version'], scored_at=data['as_of'],
        )

    def get_policies(self, enterprise_id, limit=5):
        data = match_policies(enterprise_id)
        if data is None:
            raise ValueError('企业不存在')
        return [PolicyItem(**item) for item in data['items'][:limit]]
