"""Async client for the ARPAT Toscana public air API."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    BASE_URL,
    DAILY_BULLETIN_PATH,
    NETWORK_PATH,
    NRT_HISTORY_PATH,
    NRT_LAST_PATH,
    POLLUTANT_INFO,
    REQUEST_TIMEOUT_SECONDS,
)
from .parsers import canonical_parameter

_LOGGER = logging.getLogger(__name__)


class ArpatApiError(Exception):
    """ARPAT transport or data error."""


class ArpatApi:
    """Adapt ARPAT REST rows to the existing coordinator and config flow."""

    def __init__(self, session: ClientSession) -> None:
        self._session = session
        self._unit_warnings: set[tuple[str, str]] = set()

    async def _items(self, path: str, **params: str) -> list[dict[str, Any]]:
        """Read pages from the configured host, without following arbitrary links."""
        url = f"{BASE_URL}/{path}"
        rows: list[dict[str, Any]] = []
        for _ in range(32):
            if rows:
                params["offset"] = str(len(rows))
            try:
                async with self._session.get(
                    url,
                    params=params,
                    timeout=ClientTimeout(total=REQUEST_TIMEOUT_SECONDS),
                    headers={"Accept": "application/json"},
                ) as response:
                    response.raise_for_status()
                    if response.content_type in ("text/html", "application/xhtml+xml"):
                        raise ArpatApiError(
                            f"Expected JSON from {url}, received HTTP {response.status} "
                            f"{response.content_type} at {response.url}"
                        )
                    try:
                        data = await response.json(content_type=None)
                    except ValueError as err:
                        raise ArpatApiError(
                            f"Invalid JSON at {response.url} "
                            f"(HTTP {response.status}, {response.content_type}): {err}"
                        ) from err
            except (ClientError, TimeoutError) as err:
                raise ArpatApiError(
                    f"ARPAT {url}: {type(err).__name__}: {err}"
                ) from err

            items = data.get("items") if isinstance(data, dict) else None
            if not isinstance(items, list) or not all(isinstance(r, dict) for r in items):
                raise ArpatApiError(f"Invalid ARPAT items at {url}")
            if data.get("offset", len(rows)) != len(rows):
                raise ArpatApiError(f"Unexpected ARPAT page offset at {url}")
            rows.extend(items)
            if data.get("hasMore", False) is False:
                return rows
            if not items or data.get("hasMore") is not True:
                raise ArpatApiError(f"Invalid ARPAT pagination at {url}")
        raise ArpatApiError(f"Too many ARPAT pages at {url}")

    async def async_get_stations(self) -> list[dict[str, Any]]:
        """Keep the original station identifier and metadata keys."""
        stations = {}
        for row in await self._items(NETWORK_PATH, rete="REGIONALE"):
            name = str(row.get("stazione") or "").strip().upper()
            if name and row.get("rete", "REGIONALE") == "REGIONALE":
                stations[name] = {
                    "NOME_STAZIONE": name,
                    "COMUNE": row.get("comune"),
                    "PROVINCIA": row.get("provincia"),
                    "TIPO_ZONA": row.get("tipo_zona"),
                    "TIPO_STAZIONE": row.get("tipo_stazione"),
                    "NOME_AGGLOMERATO": row.get("zona_omogenea"),
                }
        if not stations:
            raise ArpatApiError("No regional stations returned by ARPAT")
        return sorted(
            stations.values(),
            key=lambda r: (r["PROVINCIA"] or "", r["COMUNE"] or "", r["NOME_STAZIONE"]),
        )

    async def _nrt(self, path: str, station: str) -> list[dict[str, Any]]:
        """Pivot per-pollutant records, never combining different hours."""
        station = station.strip().upper()
        samples: dict[str, dict[str, Any]] = {}
        for row in await self._items(path, stazione=station):
            if str(row.get("stazione") or "").strip().upper() != station:
                continue
            parameter = canonical_parameter(row.get("inquinante") or "")
            stamp = str(row.get("data_ora_osservazione") or "")
            if not parameter or "T" not in stamp or "valore" not in row:
                raise ArpatApiError(f"Malformed NRT row for {station} at {path}")
            try:
                observed = datetime.fromisoformat(stamp)
            except ValueError as err:
                raise ArpatApiError(f"Invalid NRT timestamp for {station}: {stamp}") from err
            record = samples.setdefault(observed.isoformat(), {
                "NOME_STAZIONE": station,
                "DATA_OSSERVAZIONE": observed.date().isoformat(),
                "ORA": observed.strftime("%H:%M"),
            })
            # Do not silently relabel a concentration if the API reports a
            # different scale from the unit configured for the HA entity.
            unit = str(row.get("unita_di_misura") or "").strip()
            normalized = unit.replace("m3", "m³").replace("μ", "µ").replace("perc", "%")
            expected = POLLUTANT_INFO.get(parameter, {}).get("unit")
            if expected and unit and normalized != expected:
                if (parameter, unit) not in self._unit_warnings:
                    _LOGGER.warning(
                        "ARPAT %s %s: received unit %s, expected %s. Value withheld",
                        station, parameter, unit, expected,
                    )
                    self._unit_warnings.add((parameter, unit))
                record[parameter] = None
            else:
                record[parameter] = row["valore"]
        return [samples[stamp] for stamp in sorted(samples)]

    async def async_get_nrt_history(self, station: str) -> list[dict[str, Any]]:
        """Return available samples for discovery only."""
        return await self._nrt(NRT_HISTORY_PATH, station)

    async def async_get_nrt_last(self, station: str) -> dict[str, Any]:
        """Only report measurements belonging to the most recent station hour."""
        records = await self._nrt(NRT_LAST_PATH, station)
        if not records:
            raise ArpatApiError(f"No NRT data for {station}")
        return records[-1]

    async def async_get_bulletin(self, station: str) -> dict[str, Any]:
        """Read one complete bulletin for both daily selections."""
        for row in await self._items(DAILY_BULLETIN_PATH):
            if str(row.get("stazione") or "").strip().upper() == station.strip().upper():
                if not row.get("data_osservazione") or not any(
                    key in row for key in ("pm10", "pm2.5", "no2", "co", "so2", "o3")
                ):
                    raise ArpatApiError(f"Invalid bulletin for {station}")
                return row
        raise ArpatApiError(f"Station {station} missing from ARPAT bulletin")
