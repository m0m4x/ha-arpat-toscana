"""Pure parsing helpers for ARPAT Toscana payloads."""

from __future__ import annotations

from math import isfinite
from typing import Any, Iterable

from .const import (
    DAILY_METADATA_FIELDS,
    DAILY_NOT_APPLICABLE_VALUES,
    DAILY_NOT_AVAILABLE_VALUES,
    NRT_METADATA_FIELDS,
    PARAMETER_ALIASES,
)


def parse_numeric(value: Any) -> float | None:
    """Convert an ARPAT numeric value to float when possible."""
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip()
    if not text or text in {"-", "--", "null", "None"}:
        return None

    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def canonical_parameter(value: str) -> str:
    """Return a stable parameter name across the ARPAT datasets."""
    name = str(value).strip().upper()
    return PARAMETER_ALIASES.get(name, name)


def discover_nrt_parameters(
    records: Iterable[dict[str, Any]],
) -> set[str]:
    """Discover parameters that actually published numeric NRT data."""
    parameters: set[str] = set()

    for record in records:
        for key, value in record.items():
            raw_name = str(key).strip().upper()

            if not raw_name or raw_name in NRT_METADATA_FIELDS:
                continue

            if parse_numeric(value) is not None:
                parameters.add(canonical_parameter(raw_name))

    return parameters


def current_nrt_values(
    record: dict[str, Any],
    parameters: Iterable[str],
) -> dict[str, float | None]:
    """Return current NRT values for the already discovered parameters."""
    raw_values = {
        canonical_parameter(str(key)): value
        for key, value in record.items()
        if str(key).strip().upper() not in NRT_METADATA_FIELDS
    }

    return {
        parameter: parse_numeric(raw_values.get(parameter))
        for parameter in parameters
    }


def normalize_daily_indicators(
    record: dict[str, Any],
) -> dict[str, float | None]:
    """Normalize indicators published in a regional daily bulletin row."""
    indicators: dict[str, float | None] = {}

    for key, value in record.items():
        raw_name = str(key).strip().upper()

        if not raw_name or raw_name in DAILY_METADATA_FIELDS:
            continue

        parameter = canonical_parameter(raw_name)
        text = "" if value is None else str(value).strip()
        lowered = text.lower()

        if text in DAILY_NOT_APPLICABLE_VALUES:
            continue

        numeric = parse_numeric(value)
        if numeric is not None:
            indicators[parameter] = numeric
            continue

        # ARPAT usa "n.d." per indicare un indicatore pertinente alla
        # stazione ma non disponibile nel bollettino considerato.
        if value is None or lowered in DAILY_NOT_AVAILABLE_VALUES:
            indicators[parameter] = None

    return indicators


def regional_indicators(row: dict[str, Any]) -> dict[str, Any]:
    """Expose the regional indicators, excluding ozone and numeric metadata."""
    return {
        "DATA_OSSERVAZIONE": row["data_osservazione"],
        "NOME_STAZIONE": row["stazione"],
        "CONTATORE_SUPERAMENTI": row.get("contatore_superamenti"),
        **{
            canonical_parameter(key): row[key]
            for key in ("pm10", "pm2.5", "pm2_5", "no2", "so2", "co", "h2s", "benzene")
            if key in row
        },
    }


# ARPAT, https://www.arpat.toscana.it/limiti-di-riferimento-d-lgs-155-2010/
# Compare only periods actually published in bollettino/completo.
# PM10 daily mean, NO2/SO2 hourly max, CO max rolling 8h, O3 information threshold.
_BULLETIN_THRESHOLDS = {
    "pm10": ("Particolato PM10", 50),
    "no2": ("Biossido di azoto", 200),
    "so2": ("Biossido di zolfo", 350),
    "co": ("Monossido di carbonio", 10),
    "o3": ("Ozono (soglia di informazione)", 180),
}


def daily_exceedances(row: dict[str, Any]) -> dict[str, Any]:
    """Count pollutants above threshold locally, never the annual PM10 total."""
    records = []
    missing = []
    checked = []
    for key, (name, threshold) in _BULLETIN_THRESHOLDS.items():
        raw = row.get(key)
        if str(raw).strip() in DAILY_NOT_APPLICABLE_VALUES:
            continue
        if key == "o3" and raw is None and not row.get("zona_omogenea_o3"):
            continue
        value = parse_numeric(raw)
        if value is None or not isfinite(value):
            missing.append(key.upper())
            continue
        checked.append(key.upper())
        if value > threshold:
            records.append({
                "parametro": name,
                "sigla": key.upper(),
                "valore": value,
                "data_osservazione": row["data_osservazione"],
                "soglia": threshold,
                "unita": "mg/m³" if key == "co" else "µg/m³",
            })
    return {
        "available": True,
        "count": len(records) if checked and not missing else None,
        "date": row["data_osservazione"],
        "records": records,
        "checked": checked,
        "missing": missing,
    }
