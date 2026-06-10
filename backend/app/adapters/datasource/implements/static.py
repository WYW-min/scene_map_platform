from __future__ import annotations

import random
from typing import Any

from app.adapters.datasource.base import DataSourceProvider, DataSourceSample
from app.adapters.datasource.resource_catalog import FIELD_CATALOG
from app.domains.condition_matching import matches_condition_values
from app.schemas.annotation import AnnotationConditionPayload


class StaticSampleProvider(DataSourceProvider):
    provider_name = "static"

    def __init__(
        self,
        *,
        connection_code: str = "static_local",
        display_name: str = "本地静态数据源",
    ) -> None:
        self.connection_code = connection_code
        self.display_name = display_name

    def list_fields(self, data_source: str) -> list[dict]:
        return [dict(item) for item in FIELD_CATALOG.get(data_source, FIELD_CATALOG["数据源A"])]

    def list_data_sources(self) -> list[dict]:
        return [
            {
                "connection_code": self.connection_code,
                "source_name": name,
                "source_identifier": name,
                "description": "ClickHouse 字段候选当前由本地 mock 提供。",
            }
            for name in FIELD_CATALOG
        ]

    def matching_samples(
        self,
        data_source: str,
        conditions: list[AnnotationConditionPayload],
        *,
        limit: int,
        fields: list[str] | None = None,
    ) -> list[DataSourceSample]:
        del fields
        samples = self._build_static_samples(data_source)
        matched = [
            sample
            for sample in samples
            if matches_condition_values(sample.values, conditions)
        ]
        if len(matched) <= limit:
            return matched
        return random.sample(matched, limit)

    def matching_sample_count(
        self,
        data_source: str,
        conditions: list[AnnotationConditionPayload],
        *,
        limit: int,
    ) -> int:
        samples = self._build_static_samples(data_source)
        matched_count = sum(
            1 for sample in samples if matches_condition_values(sample.values, conditions)
        )
        return min(matched_count, limit)

    def _build_static_samples(self, data_source: str, total: int = 160) -> list[DataSourceSample]:
        industries = ["售后服务", "交易服务", "产品咨询", "内容推荐"]
        level2_values = [
            "票据售后",
            "订单咨询",
            "打印质量",
            "账号服务",
            "预测失败",
            "其他",
        ]
        level3_values = [
            "发票开具咨询",
            "物流进度查询",
            "色带模糊",
            "登录问题",
            "预测失败",
            "",
        ]
        rows: list[DataSourceSample] = []
        for index in range(1, total + 1):
            level2 = level2_values[index % len(level2_values)]
            level3 = level3_values[index % len(level3_values)]
            values: dict[str, Any] = {
                "check_ver": f"v{1 + index % 3}.{index % 10}",
                "device_id": f"DEV{index:06d}",
                "user_id": f"USER{index:06d}",
                "printer_sn": f"SN{index:06d}",
                "printer_model": ["D11", "B21", "K3"][index % 3],
                "consumable_sku": f"SKU-{index % 20:02d}",
                "consumable_size": ["A4", "A5", "B5"][index % 3],
                "print_content": f"{industries[index % len(industries)]} 样本文本 {index}",
                "print_count": index % 100 + 1,
                "recognition_type": "模型" if index % 2 else "规则",
                "pred_industry": industries[index % len(industries)],
                "pred_scene": level2,
                "pred_usage": level3,
                "quality_score": 60 + index % 40,
                "defect_code": ["OK", "D-1", "D-2"][index % 3],
                "segment_id": f"SEG-{index:05d}",
                "text_blob": f"用户原声文本片段 {index}",
                "noise_tag": ["低噪", "中噪", "高噪"][index % 3],
                "confidence": f"{60 + index % 40}%",
            }
            rows.append(
                DataSourceSample(
                    source_sample_id=f"{data_source}-{index:05d}",
                    values=values,
                    prediction_method=str(values["recognition_type"]),
                    predicted_level_2=level2,
                    predicted_level_3=level3,
                )
            )
        return rows
