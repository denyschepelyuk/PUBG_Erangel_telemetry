from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import requests

from . import config


class PUBGApiClient:

    def __init__(self, platform: str = config.DEFAULT_PLATFORM, api_key: str | None = None):
        self.platform = platform
        self.api_key = api_key
        self.base_url = f"{config.PUBG_API_BASE_URL}/{platform}"

    def _headers(self, include_gzip: bool = False) -> dict[str, str]:

        headers = {"Accept": config.PUBG_ACCEPT_HEADER}
        if include_gzip:
            headers["Accept-Encoding"] = "gzip"
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def get_match(self, match_id: str) -> dict[str, Any]:

        url = f"{self.base_url}/matches/{match_id}"
        print(f"Requesting match: {url}")
        response = requests.get(url, headers=self._headers(), timeout=30)

        if response.status_code != 200:
            snippet = response.text[:500].replace("\n", " ")
            raise RuntimeError(
                f"PUBG API returned status {response.status_code} for match {match_id}. "
                f"Response snippet: {snippet}"
            )

        try:
            return response.json()
        except ValueError as exc:
            raise RuntimeError(f"Could not parse match JSON for {match_id}: {exc}") from exc

    def extract_telemetry_url(self, match_json: dict[str, Any]) -> str:

        included = match_json.get("included", [])
        for item in included:
            if item.get("type") != "asset":
                continue
            telemetry_url = item.get("attributes", {}).get("URL")
            if telemetry_url:
                return telemetry_url

        raise RuntimeError("No telemetry asset URL found in the match response.")

    def download_telemetry(self, telemetry_url: str) -> list[dict[str, Any]]:

        print(f"Downloading telemetry: {telemetry_url}")
        response = requests.get(
            telemetry_url,
            headers={"Accept-Encoding": "gzip"},
            timeout=60,
        )

        if response.status_code != 200:
            snippet = response.text[:500].replace("\n", " ")
            raise RuntimeError(
                f"Telemetry download returned status {response.status_code}. "
                f"Response snippet: {snippet}"
            )

        try:
            telemetry_events = response.json()
        except ValueError:


            try:
                text = gzip.decompress(response.content).decode("utf-8")
                telemetry_events = json.loads(text)
            except (OSError, UnicodeDecodeError, ValueError) as exc:
                raise RuntimeError(f"Could not parse telemetry JSON: {exc}") from exc

        if not isinstance(telemetry_events, list):
            raise RuntimeError("Telemetry response was not a JSON list of events.")

        return [event for event in telemetry_events if isinstance(event, dict)]

    def save_telemetry(self, telemetry_events: list[dict[str, Any]], output_path: Path | str) -> Path:

        output_path = Path(output_path)
        if output_path.suffix != ".gz":
            output_path = output_path.with_suffix(output_path.suffix + ".gz")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        print(f"Saving telemetry: {output_path}")
        with gzip.open(output_path, "wt", encoding="utf-8") as file:
            json.dump(telemetry_events, file)

        return output_path

    def download_match_telemetry(
        self,
        match_id: str,
        output_dir: Path | str = config.RAW_DATA_PATH,
    ) -> Path:

        output_dir = Path(output_dir)
        output_path = output_dir / f"{self.platform}_{match_id}_telemetry.json.gz"

        match_json = self.get_match(match_id)
        telemetry_url = self.extract_telemetry_url(match_json)
        telemetry_events = self.download_telemetry(telemetry_url)
        return self.save_telemetry(telemetry_events, output_path)
