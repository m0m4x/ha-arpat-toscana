"""Tests for ARPAT Toscana pure payload parsers."""

from custom_components.arpat_toscana.parsers import (
    current_nrt_values,
    discover_nrt_parameters,
    normalize_daily_indicators,
    daily_exceedances,
    regional_indicators,
)


def test_nrt_ignores_null_schema_fields() -> None:
    payload = [
        {
            "ORA": "23",
            "PM10": None,
            "PM2.5": None,
            "NO2": "7",
            "O3": "41",
            "SO2": None,
            "CO": None,
            "NOME_STAZIONE": "PT-MONTALE",
        }
    ]

    assert discover_nrt_parameters(payload) == {"NO2", "O3"}


def test_current_nrt_keeps_real_parameter_unknown_when_last_is_null() -> None:
    record = {"NO2": None, "O3": "41"}

    assert current_nrt_values(record, {"NO2", "O3"}) == {
        "NO2": None,
        "O3": 41.0,
    }


def test_daily_indicator_normalization() -> None:
    record = {
        "PM10": "18",
        "PM2dot5": "9",
        "NO2": "32",
        "SO2": "-",
        "CO": "n.d.",
        "CONTATORE_SUPERAMENTI": "4",
        "NOME_STAZIONE": "PT-MONTALE",
    }

    assert normalize_daily_indicators(record) == {
        "PM10": 18.0,
        "PM2.5": 9.0,
        "NO2": 32.0,
        "CO": None,
    }


def _bulletin(**changes):
    return {
        "stazione": "PT-MONTALE",
        "data_osservazione": "2026-12-13",
        "pm10": "50",
        "pm2.5": "59",
        "no2": "200",
        "so2": "350",
        "co": "10,0",
        "o3": "180",
        "contatore_superamenti": "11",
        **changes,
    }


def test_zero_exceedances() -> None:
    result = daily_exceedances(_bulletin())
    assert result["available"] is True
    assert result["count"] == 0
    assert result["date"] == "2026-12-13"
    assert result["records"] == []


def test_count_pollutants_once_and_ignore_annual_counter() -> None:
    row = _bulletin(pm10="51", no2="201", so2="-", co="-", o3="179")
    result = daily_exceedances(row)
    assert result["count"] == 2
    assert {item["sigla"] for item in result["records"]} == {"PM10", "NO2"}
    assert set(result["checked"]) == {"PM10", "NO2", "O3"}


def test_missing_value_prevents_a_partial_count() -> None:
    result = daily_exceedances(_bulletin(pm10="51", no2="n.d."))
    assert result["count"] is None
    assert result["missing"] == ["NO2"]


def test_no_applicable_pollutants_is_unknown() -> None:
    row = _bulletin(pm10="-", no2="-", so2="-", co="-", o3="-")
    assert daily_exceedances(row)["count"] is None


def test_bulletin_keeps_pm10_counter_out_of_measurements() -> None:
    row = regional_indicators(_bulletin(so2="-", co="n.d."))
    assert row["CONTATORE_SUPERAMENTI"] == "11"
    assert normalize_daily_indicators(row) == {
        "PM10": 50.0,
        "PM2.5": 59.0,
        "NO2": 200.0,
        "CO": None,
    }
