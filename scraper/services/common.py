import json
from urllib.parse import urlparse
from typing import Any

from .motorcycle_schema import (
    BASIC_COLUMNS,
    IMPORTANT_FIELD_KEYS,
    WORKBOOK_FIELD_KEYS,
    clean_value,
    normalize_motorcycle_record,
)

EXPECTED_COLUMNS = BASIC_COLUMNS


def clamp_page_limit(page_limit: int | None) -> int:
    if page_limit is None:
        return 10
    try:
        value = int(page_limit)
    except (TypeError, ValueError):
        value = 10
    return min(max(value, 3), 20)


def normalize_records(
    payload: Any,
    fallback_sources: list[str] | None = None,
    engine: str = "",
) -> list[dict[str, Any]]:
    fallback_sources = fallback_sources or []
    items = _extract_items(payload)
    normalized: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()

    for item in items:
        if hasattr(item, "model_dump"):
            item = item.model_dump()
        if not isinstance(item, dict):
            continue

        fallback_source = fallback_sources[0] if fallback_sources else ""
        record = normalize_motorcycle_record(item, fallback_source=fallback_source)
        record = with_record_metadata(record, raw_item=item, fallback_sources=fallback_sources, engine=engine)

        if not record["source"] and fallback_sources:
            record["source"] = fallback_sources[0]

        if not record["brand"] and not record["model"]:
            continue

        dedupe_key = (
            record["brand"].lower(),
            record["model"].lower(),
            record.get("year", "").lower(),
            record["source"].lower(),
        )
        if dedupe_key in seen:
            continue

        seen.add(dedupe_key)
        normalized.append(record)

    return normalized


def merge_records(records: list[dict[str, Any]], engine: str = "") -> list[dict[str, Any]]:
    merged: dict[tuple[str, str, str], dict[str, Any]] = {}
    loose_records: list[dict[str, Any]] = []

    for record in normalize_records(records, engine=engine):
        key = _merge_key(record)
        if not key[0] or not key[2]:
            loose_records.append(record)
            continue

        existing = merged.get(key)
        if not existing:
            merged[key] = record
            continue

        _merge_record_into(existing, record)

    output = list(merged.values()) + loose_records
    for record in output:
        refresh_record_metadata(record, engine=engine)
    output.sort(
        key=lambda item: (
            item.get("manufacturer", "").lower(),
            item.get("model", "").lower(),
            item.get("year", ""),
            item.get("source", ""),
        )
    )
    return output


def with_record_metadata(
    record: dict[str, Any],
    raw_item: dict[str, Any] | None = None,
    fallback_sources: list[str] | None = None,
    engine: str = "",
) -> dict[str, Any]:
    raw_item = raw_item or {}
    fallback_sources = fallback_sources or []
    metadata = raw_item.get("_metadata") if isinstance(raw_item.get("_metadata"), dict) else {}
    metadata = dict(metadata)

    source_urls = _unique_values(
        [
            *_metadata_sources(metadata),
            record.get("source", ""),
            record.get("model_url", ""),
            raw_item.get("source", ""),
            raw_item.get("url", ""),
            raw_item.get("source_url", ""),
            raw_item.get("model_url", ""),
            *fallback_sources,
        ]
    )
    metadata["source_urls"] = source_urls
    metadata["source_count"] = len(source_urls)
    if engine:
        metadata["engine"] = engine
    record["_metadata"] = metadata
    refresh_record_metadata(record, engine=engine)
    return record


def refresh_record_metadata(record: dict[str, Any], engine: str = "") -> None:
    metadata = record.get("_metadata")
    if not isinstance(metadata, dict):
        metadata = {}

    source_urls = _unique_values(_metadata_sources(metadata) + [record.get("source", ""), record.get("model_url", "")])
    metadata["source_urls"] = source_urls
    metadata["source_count"] = len(source_urls)
    metadata["filled_field_count"] = _filled_field_count(record)
    metadata["important_field_count"] = sum(1 for key in IMPORTANT_FIELD_KEYS if clean_value(record.get(key)))
    metadata["confidence_score"] = confidence_score(record)
    if engine:
        metadata["engine"] = engine
    record["_metadata"] = metadata


def confidence_score(record: dict[str, Any]) -> float:
    important_count = sum(1 for key in IMPORTANT_FIELD_KEYS if clean_value(record.get(key)))
    important_ratio = important_count / len(IMPORTANT_FIELD_KEYS)
    source_count = len(_metadata_sources(record.get("_metadata", {})))
    source_bonus = min(source_count, 3) * 0.05
    official_bonus = 0.08 if _looks_official_source(record.get("source", "")) else 0
    identity_bonus = sum(
        0.045
        for key in ("manufacturer", "year", "model", "model_url")
        if clean_value(record.get(key))
    )
    score = 0.12 + (important_ratio * 0.55) + source_bonus + official_bonus + identity_bonus
    return round(max(0.0, min(score, 0.98)), 2)


def _extract_items(payload: Any) -> list[Any]:
    if payload is None:
        return []
    if hasattr(payload, "model_dump"):
        payload = payload.model_dump()
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return []
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("bikes", "motorcycles", "results", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        if any(key in payload for key in (*EXPECTED_COLUMNS, *WORKBOOK_FIELD_KEYS)):
            return [payload]
    return []


def _merge_key(record: dict[str, Any]) -> tuple[str, str, str]:
    return (
        clean_value(record.get("manufacturer") or record.get("brand")).lower(),
        clean_value(record.get("year")).lower(),
        clean_value(record.get("model")).lower(),
    )


def _merge_record_into(existing: dict[str, Any], incoming: dict[str, Any]) -> None:
    for key in WORKBOOK_FIELD_KEYS:
        if key == "row_number":
            continue
        current_value = clean_value(existing.get(key))
        incoming_value = clean_value(incoming.get(key))
        if not current_value and incoming_value:
            existing[key] = incoming_value

    existing["brand"] = existing.get("manufacturer", "")
    existing["engine"] = existing.get("engine_size_cc", "") or existing.get("engine", "")
    existing["price"] = existing.get("base_msrp_usd", "") or existing.get("price", "")
    existing["source"] = existing.get("model_url", "") or existing.get("source", "")

    existing_metadata = existing.get("_metadata") if isinstance(existing.get("_metadata"), dict) else {}
    incoming_metadata = incoming.get("_metadata") if isinstance(incoming.get("_metadata"), dict) else {}
    existing_metadata["source_urls"] = _unique_values(
        _metadata_sources(existing_metadata) + _metadata_sources(incoming_metadata)
    )
    if incoming_metadata.get("engine") and not existing_metadata.get("engine"):
        existing_metadata["engine"] = incoming_metadata.get("engine")
    existing["_metadata"] = existing_metadata


def _filled_field_count(record: dict[str, Any]) -> int:
    return sum(1 for key in WORKBOOK_FIELD_KEYS if key != "row_number" and clean_value(record.get(key)))


def _metadata_sources(metadata: Any) -> list[str]:
    if not isinstance(metadata, dict):
        return []
    sources = metadata.get("source_urls") or []
    if isinstance(sources, str):
        return [sources]
    if isinstance(sources, list):
        return [clean_value(source) for source in sources if clean_value(source)]
    return []


def _unique_values(values: list[Any]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = clean_value(value)
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        output.append(cleaned)
    return output


def _looks_official_source(url: Any) -> bool:
    parsed = urlparse(clean_value(url))
    host = parsed.netloc.lower()
    if not host:
        return False
    unofficial_markers = ("cycletrader", "motorcycle.com", "topspeed", "wikipedia", "reddit")
    if any(marker in host for marker in unofficial_markers):
        return False
    official_markers = (
        "honda",
        "yamaha",
        "kawasaki",
        "suzuki",
        "bmw",
        "ducati",
        "ktm",
        "harley",
        "triumph",
        "aprilia",
        "indianmotorcycle",
        "royalenfield",
        "husqvarna",
        "gasgas",
        "zeromotorcycles",
        "cfmoto",
        "benelli",
    )
    return any(marker in host for marker in official_markers)
