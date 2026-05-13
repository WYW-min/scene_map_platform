from __future__ import annotations

from app.adapters.datasource.base import DataSourceHealthStatus


FIELD_CATALOG: dict[str, list[dict[str, str]]] = {
    "ODS_print_records": [
        {"source_field_name": "check_ver", "field_type": "string", "default_label": "check_ver"},
        {"source_field_name": "device_id", "field_type": "string", "default_label": "设备id"},
        {"source_field_name": "user_id", "field_type": "string", "default_label": "用户id"},
        {"source_field_name": "printer_sn", "field_type": "string", "default_label": "打印机器SN"},
        {"source_field_name": "printer_model", "field_type": "string", "default_label": "打印机机型"},
        {"source_field_name": "consumable_sku", "field_type": "string", "default_label": "耗材SKU名称"},
        {"source_field_name": "consumable_size", "field_type": "string", "default_label": "耗材尺寸"},
        {"source_field_name": "print_content", "field_type": "string", "default_label": "打印内容"},
        {"source_field_name": "print_count", "field_type": "int", "default_label": "打印张数"},
        {"source_field_name": "recognition_type", "field_type": "string", "default_label": "识别类型"},
        {"source_field_name": "pred_industry", "field_type": "string", "default_label": "行业预测"},
        {"source_field_name": "pred_scene", "field_type": "string", "default_label": "场景预测"},
        {"source_field_name": "pred_usage", "field_type": "string", "default_label": "用途预测"},
    ],
    "DWD_print_quality": [
        {"source_field_name": "check_ver", "field_type": "string", "default_label": "check_ver"},
        {"source_field_name": "device_id", "field_type": "string", "default_label": "设备id"},
        {"source_field_name": "printer_sn", "field_type": "string", "default_label": "打印机器SN"},
        {"source_field_name": "printer_model", "field_type": "string", "default_label": "打印机机型"},
        {"source_field_name": "quality_score", "field_type": "decimal", "default_label": "质量分"},
        {"source_field_name": "defect_code", "field_type": "string", "default_label": "缺陷编码"},
        {"source_field_name": "pred_industry", "field_type": "string", "default_label": "行业预测"},
        {"source_field_name": "pred_scene", "field_type": "string", "default_label": "场景预测"},
        {"source_field_name": "pred_usage", "field_type": "string", "default_label": "用途预测"},
    ],
    "数据源A": [
        {"source_field_name": "segment_id", "field_type": "string", "default_label": "片段ID"},
        {"source_field_name": "text_blob", "field_type": "string", "default_label": "文本内容"},
        {"source_field_name": "noise_tag", "field_type": "string", "default_label": "噪声标签"},
        {"source_field_name": "confidence", "field_type": "decimal", "default_label": "置信度"},
        {"source_field_name": "pred_industry", "field_type": "string", "default_label": "行业预测"},
        {"source_field_name": "pred_scene", "field_type": "string", "default_label": "场景预测"},
        {"source_field_name": "pred_usage", "field_type": "string", "default_label": "用途预测"},
    ],
    "数据源B": [
        {"source_field_name": "segment_id", "field_type": "string", "default_label": "片段ID"},
        {"source_field_name": "text_blob", "field_type": "string", "default_label": "文本内容"},
        {"source_field_name": "noise_tag", "field_type": "string", "default_label": "噪声标签"},
        {"source_field_name": "confidence", "field_type": "decimal", "default_label": "置信度"},
        {"source_field_name": "speaker_id", "field_type": "string", "default_label": "说话人"},
        {"source_field_name": "duration_ms", "field_type": "int", "default_label": "时长(ms)"},
        {"source_field_name": "pred_industry", "field_type": "string", "default_label": "行业预测"},
        {"source_field_name": "pred_scene", "field_type": "string", "default_label": "场景预测"},
        {"source_field_name": "pred_usage", "field_type": "string", "default_label": "用途预测"},
    ],
}


class StaticSampleProvider:
    def list_fields(self, data_source: str) -> list[dict]:
        return [dict(item) for item in FIELD_CATALOG.get(data_source, FIELD_CATALOG["数据源A"])]

    def list_data_sources(self) -> list[dict]:
        return [
            {
                "source_type": "clickhouse",
                "source_name": name,
                "source_table": name,
                "description": "ClickHouse 字段候选当前由本地 mock 提供。",
            }
            for name in FIELD_CATALOG
        ]

    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        return DataSourceHealthStatus(
            provider="static",
            status="healthy",
            latency_ms=0.0,
            message="Static data source provider is ready.",
            details={"catalog_size": len(FIELD_CATALOG)},
        )
