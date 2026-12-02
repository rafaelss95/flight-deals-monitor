"""Telegram watch commands, storage, and the departure dates they allow."""

from __future__ import annotations

import httpx
import pytest

from flight_deals.alerts.commands import _info, _when, _where, apply_command
from flight_deals.alerts.telegram import TelegramConfig
from flight_deals.alerts.updates import drain_commands, fetch_updates
from flight_deals.configuration.settings import build_routes, build_settings
from flight_deals.configuration.watch import (
    WatchPreferences,
    advance_focus,
    choose_focus,
    default_watch,
    is_month_token,
)
from flight_deals.database.repository import ObservationRepository
from flight_deals.domain.enums import BotCommand, TripKind
from flight_deals.errors import NotifierError


def _sample() -> WatchPreferences:
    return WatchPreferences(
        anywhere=True,
        dates=(),
        destinations=("LIS",),
        enabled_sources=("azul", "google-flights"),
        fare_kinds=("cash", "miles"),
        months=(),
        origins=("GRU",),
        trip=TripKind.ONE_WAY,
    )


def test_commands_edit_the_watch_list() -> None:
    current = _sample()
    added = apply_command(current, "/origins@DealBot add nrt")
    assert added.preferences.origins == ("GRU", "NRT")
    removed = apply_command(added.preferences, "/destinations remove LIS")
    assert removed.preferences.destinations == ()
    assert "none" in removed.text
    refused = apply_command(current, "/origins add NO")
    assert refused.preferences == current
    assert "IATA" in refused.text
    months = apply_command(current, "/months 2027-07 2027-06")
    assert months.preferences.months == ("2027-06", "2027-07")
    assert "2027-13" in apply_command(current, "/months 2027-13").text
    dates = apply_command(current, "/dates 2027-07-02 2027-06-15")
    assert dates.preferences.dates == ("2027-06-15", "2027-07-02")
    cleared = apply_command(dates.preferences, "/dates clear")
    assert cleared.preferences.dates == ()
    off = apply_command(current, "/source azul off")
    assert "azul" not in off.preferences.enabled_sources
    assert "Unknown source" in apply_command(current, "/source nope on").text
    trip = apply_command(current, "/trip round-trip")
    assert trip.preferences.trip is TripKind.ROUND_TRIP
    assert "7 days" in trip.text
    assert "Commands" in apply_command(current, "/help").text
    shown = apply_command(current, "/settings")
    assert "GRU" in shown.text
    assert apply_command(current, "/anywhere off").preferences.anywhere is False


def test_focus_stays_inside_months_and_dates() -> None:
    assert choose_focus("2027-05-01", "2027-05-01", "2027-08-01", (), ()) == "2027-05-01"
    assert choose_focus(None, "2027-05-02", "2027-08-01", (), ("2027-06",)) == "2027-06-01"
    assert choose_focus("2027-01-01", "2027-06-01", "2027-06-30", ("2027-07-02",), ()) is None
    assert (
        choose_focus("2027-06-01", "2027-06-01", "2027-08-01", ("2027-06-15", "2027-07-02"), ())
        == "2027-06-15"
    )
    picked = advance_focus(
        "2027-06-15",
        "2027-06-01",
        "2027-08-01",
        7,
        ("2027-06-15", "2027-07-02"),
        (),
    )
    assert picked == "2027-07-02"
    wrapped = advance_focus("2027-07-02", "2027-06-01", "2027-08-01", 7, ("2027-06-15",), ())
    assert wrapped == "2027-06-15"
    month = advance_focus("2027-06-20", "2027-06-01", "2027-08-01", 7, (), ("2027-08",))
    assert month.startswith("2027-08")


def test_watch_list_round_trip_is_saved() -> None:
    repository = ObservationRepository.open(":memory:")
    defaults = default_watch(build_routes(), build_settings())
    first = repository.load_watch(defaults)
    assert first.trip is TripKind.ONE_WAY
    assert first.origins
    saved = WatchPreferences(
        anywhere=False,
        dates=("2027-06-15",),
        destinations=("JFK",),
        enabled_sources=("latam",),
        fare_kinds=("cash",),
        months=("2027-06",),
        origins=("CDG",),
        trip=TripKind.ROUND_TRIP,
    )
    repository.save_watch(saved)
    assert repository.load_watch(defaults) == saved
    repository.close()


def test_drain_applies_only_the_deal_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []

    def _send(config: TelegramConfig, chat_id: str | None, text: str) -> bool:
        _ = config, chat_id
        sent.append(text)
        return True

    monkeypatch.setattr("flight_deals.alerts.updates.send_telegram", _send)
    body = {
        "ok": True,
        "result": [
            {"message": {"chat": {"id": 9}, "text": "/origins add CDG"}, "update_id": 4},
            {"message": {"chat": {"id": 1}, "text": "/origins add NRT"}, "update_id": 5},
        ],
    }

    def _handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=body)

    repository = ObservationRepository.open(":memory:")
    config = TelegramConfig(admin_chat_id="1", chat_id="1", token="token")
    with httpx.Client(transport=httpx.MockTransport(_handler)) as client:
        updated = drain_commands(config, repository, _sample(), client)
    assert updated.origins == ("GRU", "NRT")
    assert repository.get_update_offset() == 6
    assert sent
    repository.close()


def test_blank_unknown_and_partial_commands() -> None:
    current = _sample()
    assert apply_command(current, "  ").text.startswith("Routes")
    assert "Commands" in apply_command(current, "/nope").text
    assert "Origins: GRU" in apply_command(current, "/origins").text
    assert apply_command(current, "/origins clear").preferences.origins == ()
    assert "add CODE" in apply_command(current, "/origins nope").text
    assert "Anywhere: on" in apply_command(current, "/anywhere").text
    assert "anywhere on" in apply_command(current, "/anywhere maybe").text
    assert "Trip: one way" in apply_command(current, "/trip").text
    assert "round-trip" in apply_command(current, "/trip sideways").text
    assert "every month" in apply_command(current, "/months").text
    assert apply_command(current, "/months clear").preferences.months == ()
    dated = apply_command(current, "/dates 2027-06-15")
    assert "2027-06-15" in apply_command(dated.preferences, "/dates").text
    assert "not a date" in apply_command(current, "/dates 2027-02-31").text
    assert "azul off" in apply_command(current, "/source").text
    assert "on or off" in apply_command(current, "/source azul maybe").text
    turned = apply_command(current, "/source google-flights on")
    assert "google-flights" in turned.preferences.enabled_sources
    assert "azul on" in apply_command(current, "/sources").text
    assert "GRU" in apply_command(current, "/start").text
    miles = apply_command(current, "/fare miles off")
    assert miles.preferences.fare_kinds == ("cash",)
    assert "miles off" in miles.text
    assert "Commands" in _where(current, BotCommand.DATES, ()).text
    assert "Commands" in _when(current, BotCommand.ORIGINS, ()).text
    assert "Commands" in _info(current, BotCommand.ORIGINS).text
    assert not is_month_token("202706")
    assert not is_month_token("abcd-06")


def test_focus_edges() -> None:
    assert choose_focus("2027-06-15", "2027-06-01", "2027-08-01", ("2027-06-15",), ()) == (
        "2027-06-15"
    )
    assert choose_focus("2027-09-01", "2027-06-01", "2027-08-01", ("2027-06-15",), ()) == (
        "2027-06-15"
    )
    assert choose_focus("2027-06-10", "2027-06-01", "2027-06-30", (), ()) == "2027-06-10"
    assert choose_focus("2027-06-01", "2027-06-01", "2027-06-10", (), ("2027-08",)) is None
    assert advance_focus("2027-06-01", "2027-06-01", "2027-06-20", 7, (), ()) == "2027-06-08"
    stuck = advance_focus("2027-01-01", "2027-06-01", "2027-06-30", 7, ("2027-01-02",), ())
    assert stuck == "2027-01-01"


def _expect_update_error(
    handler: object,
    config: TelegramConfig,
) -> None:
    transport = httpx.MockTransport(handler)  # type: ignore[arg-type]
    with httpx.Client(transport=transport) as client, pytest.raises(NotifierError):
        fetch_updates(config, 0, client)


def test_updates_cover_rejected_payloads(monkeypatch: pytest.MonkeyPatch) -> None:
    repository = ObservationRepository.open(":memory:")
    config = TelegramConfig(admin_chat_id="1", chat_id="1", token="token")
    empty = TelegramConfig(admin_chat_id=None, chat_id=None, token=None)
    assert drain_commands(empty, repository, _sample()) == _sample()

    def _status(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="no")

    def _json(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="nope")

    def _shape(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ok": True,
                "result": [
                    "nope",
                    {"update_id": "x"},
                    {"message": {"chat": {"id": "abc"}, "text": "hi"}, "update_id": 1},
                    {"message": {"chat": {"id": 2}}, "update_id": 2},
                ],
            },
        )

    def _empty(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True, "result": {}})

    def _down(_request: httpx.Request) -> httpx.Response:
        message = "down"
        raise httpx.ConnectError(message)

    _expect_update_error(_status, config)
    _expect_update_error(_json, config)
    _expect_update_error(_down, config)
    with httpx.Client(transport=httpx.MockTransport(_empty)) as client:
        assert fetch_updates(config, 4, client) == (4, ())
    with httpx.Client(transport=httpx.MockTransport(_shape)) as client:
        following, updates = fetch_updates(config, 0, client)
    assert following == 2
    assert updates[0].chat_id == "abc"

    def _send(sent_config: TelegramConfig, chat_id: str | None, text: str) -> bool:
        _ = sent_config, chat_id, text
        message = "not sent"
        raise NotifierError(message)

    monkeypatch.setattr("flight_deals.alerts.updates.send_telegram", _send)

    def _one(_request: httpx.Request) -> httpx.Response:
        payload = {
            "ok": True,
            "result": [
                {
                    "message": {"chat": {"id": 1}, "text": "/origins add CDG"},
                    "update_id": 8,
                },
            ],
        }
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(_one)) as client:
        updated = drain_commands(config, repository, _sample(), client)
    assert "CDG" in updated.origins
    with httpx.Client(transport=httpx.MockTransport(_down)) as client:
        assert drain_commands(config, repository, _sample(), client) == _sample()
    repository.close()


def test_a_bad_trip_value_falls_back() -> None:
    repository = ObservationRepository.open(":memory:")
    defaults = default_watch(build_routes(), build_settings())
    repository.save_watch(_sample())
    connection = repository._connection
    connection.execute("UPDATE watch_preference SET trip = 'nope'")
    connection.commit()
    assert repository.load_watch(defaults).trip is TripKind.ONE_WAY
    repository.close()


def test_fetch_updates_rejects_a_bad_payload() -> None:
    def _handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": False, "result": []})

    config = TelegramConfig(admin_chat_id="1", chat_id="1", token="token")
    with (
        httpx.Client(transport=httpx.MockTransport(_handler)) as client,
        pytest.raises(NotifierError),
    ):
        fetch_updates(config, 0, client)
    assert fetch_updates(TelegramConfig(admin_chat_id=None, chat_id=None, token=None), 3) == (3, ())
