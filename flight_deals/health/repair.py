"""Save an incident locally and, when configured, open a GitHub issue."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

from flight_deals.domain.enums import LogLevel
from flight_deals.errors import NotifierError
from flight_deals.health.issue import IncidentReport, build_issue_body, issue_title
from flight_deals.log_event import log_event

_CLIENT_ERROR = 400
_LABEL = "scraper-broken"
_LABEL_COLOR = "b60205"
_CREATED = 201
_NO_CONTENT = 204
_UNPROCESSABLE = 422
_DETAIL_LIMIT = 500


@dataclass(frozen=True, slots=True)
class RepairConfiguration:
    """GitHub credentials and the incident directory."""

    incident_directory: str
    ref: str
    repository: str | None
    token: str | None


@dataclass(frozen=True, slots=True)
class HttpReply:
    """Status and body from one HTTP call."""

    status: int
    text: str


class HttpClient(Protocol):
    """Minimal client the repair hook needs."""

    def request(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None,
        headers: dict[str, str],
    ) -> HttpReply:
        """Perform one request."""


def read_repair_configuration(environment: dict[str, str]) -> RepairConfiguration:
    """Read repair settings from the process environment."""
    return RepairConfiguration(
        incident_directory=_blank_to_default(environment.get("INCIDENT_DIR"), "data/incidents"),
        ref=_blank_to_default(environment.get("GITHUB_REF_NAME"), "main"),
        repository=_blank_to_null(environment.get("GITHUB_REPOSITORY")),
        token=_blank_to_null(environment.get("GITHUB_TOKEN")),
    )


def record_breakage(
    configuration: RepairConfiguration,
    report: IncidentReport,
    client: HttpClient | None = None,
) -> None:
    """Write the incident files and notify GitHub when a token is set."""
    directory = Path(configuration.incident_directory)
    directory.mkdir(parents=True, exist_ok=True)
    base = directory / report.incident_id
    payload = {
        "consecutive_failures": report.consecutive_failures,
        "detail": report.detail,
        "display_name": report.display_name,
        "html_bytes": 0 if report.html_snapshot is None else len(report.html_snapshot),
        "incident_id": report.incident_id,
        "observed_at": report.observed_at,
        "outcome": report.outcome.value,
        "scraper_id": report.scraper_id,
    }
    base.with_suffix(".json").write_text(
        json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
    )
    base.with_suffix(".html").write_text(report.html_snapshot or "", encoding="utf-8")
    log_event(LogLevel.WARN, "Incident saved.", path=str(base.with_suffix(".json")))
    if configuration.token is None or configuration.repository is None:
        log_event(
            LogLevel.WARN,
            "GITHUB_TOKEN or GITHUB_REPOSITORY is missing. The issue was not opened.",
            scraper=report.scraper_id,
        )
        return
    http = client if client is not None else HttpxClient()
    _notify(configuration, report, http)


class HttpxClient:
    """``httpx`` adapter for :class:`HttpClient`."""

    def request(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None,
        headers: dict[str, str],
    ) -> HttpReply:
        """Send one request and return the status and body."""
        response = httpx.request(method, url, content=content, headers=headers, timeout=30)
        return HttpReply(status=response.status_code, text=response.text)


def _notify(configuration: RepairConfiguration, report: IncidentReport, client: HttpClient) -> None:
    try:
        _ensure_label(configuration, client)
        existing = _find_open_issue(configuration, client, issue_title(report.scraper_id))
        body = build_issue_body(report)
        if existing is None:
            _create_issue(configuration, client, issue_title(report.scraper_id), body)
        else:
            _comment(configuration, client, existing, body)
        _dispatch(configuration, client, report)
    except NotifierError as error:
        log_event(
            LogLevel.ERROR,
            "Failed to notify GitHub. The local incident was kept.",
            detail=str(error),
        )


def _ensure_label(configuration: RepairConfiguration, client: HttpClient) -> None:
    reply = _github(
        configuration,
        client,
        "POST",
        f"/repos/{configuration.repository}/labels",
        {"color": _LABEL_COLOR, "description": "Scraper with no readable price", "name": _LABEL},
    )
    if reply.status in {_CREATED, _UNPROCESSABLE} or reply.status < _CLIENT_ERROR:
        return
    log_event(LogLevel.WARN, "Could not create the scraper-broken label.", status=reply.status)


def _find_open_issue(
    configuration: RepairConfiguration, client: HttpClient, title: str
) -> int | None:
    reply = _github(
        configuration,
        client,
        "GET",
        f"/repos/{configuration.repository}/issues?state=open&labels={_LABEL}&per_page=50",
        None,
    )
    if reply.status >= _CLIENT_ERROR:
        return None
    parsed = json.loads(reply.text)
    if not isinstance(parsed, list):
        return None
    for item in parsed:
        if (
            isinstance(item, dict)
            and item.get("title") == title
            and isinstance(item.get("number"), int)
        ):
            number = item["number"]
            if isinstance(number, int):
                return number
    return None


def _create_issue(
    configuration: RepairConfiguration, client: HttpClient, title: str, body: str
) -> None:
    reply = _github(
        configuration,
        client,
        "POST",
        f"/repos/{configuration.repository}/issues",
        {"body": body, "labels": [_LABEL], "title": title},
    )
    if reply.status == _UNPROCESSABLE:
        reply = _github(
            configuration,
            client,
            "POST",
            f"/repos/{configuration.repository}/issues",
            {"body": body, "title": title},
        )
    if reply.status >= _CLIENT_ERROR:
        message = f"Creating the issue failed ({reply.status}): {reply.text[:300]}"
        raise NotifierError(message)
    log_event(LogLevel.INFO, "Repair issue opened.", title=title)


def _comment(
    configuration: RepairConfiguration, client: HttpClient, number: int, body: str
) -> None:
    reply = _github(
        configuration,
        client,
        "POST",
        f"/repos/{configuration.repository}/issues/{number}/comments",
        {"body": body},
    )
    if reply.status >= _CLIENT_ERROR:
        message = f"Commenting on the issue failed ({reply.status}): {reply.text[:300]}"
        raise NotifierError(message)


def _dispatch(
    configuration: RepairConfiguration, client: HttpClient, report: IncidentReport
) -> None:
    reply = _github(
        configuration,
        client,
        "POST",
        f"/repos/{configuration.repository}/actions/workflows/repair-scraper.yml/dispatches",
        {
            "inputs": {
                "detail": report.detail[:_DETAIL_LIMIT],
                "incident_id": report.incident_id,
                "scraper": report.scraper_id,
            },
            "ref": configuration.ref,
        },
    )
    if reply.status >= _CLIENT_ERROR and reply.status != _NO_CONTENT:
        log_event(
            LogLevel.WARN,
            "workflow_dispatch was not accepted. The issue, if opened, is still valid.",
            body=reply.text[:300],
            status=reply.status,
        )
        return
    log_event(
        LogLevel.INFO,
        "workflow_dispatch sent. This flow does not merge anything.",
        scraper=report.scraper_id,
    )


def _github(
    configuration: RepairConfiguration,
    client: HttpClient,
    method: str,
    path: str,
    body: dict[str, object] | None,
) -> HttpReply:
    content = None if body is None else json.dumps(body).encode()
    headers = {
        "accept": "application/vnd.github+json",
        "authorization": f"Bearer {configuration.token or ''}",
        "user-agent": "flight-deals-monitor",
        "x-github-api-version": "2022-11-28",
    }
    return client.request(method, f"https://api.github.com{path}", content=content, headers=headers)


def _blank_to_null(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    return trimmed


def _blank_to_default(value: str | None, default: str) -> str:
    return _blank_to_null(value) or default
