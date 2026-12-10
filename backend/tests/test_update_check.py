"""Проверка новых версий на GitHub: кэш, сравнение версий, деградация при ошибке."""
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.services import update_check


class FakeDB:
    """Настройки читаются подменённым settings_service — сессия не нужна."""


@pytest.fixture
def store(monkeypatch):
    values = {}
    monkeypatch.setattr(
        update_check.settings_service, "get_value",
        lambda db, key, default=None: values.get(key, default),
    )
    monkeypatch.setattr(
        update_check.settings_service, "set_value",
        lambda db, key, value: values.__setitem__(key, value),
    )
    return values


def _set_version(monkeypatch, version):
    monkeypatch.setattr(update_check.settings, "app_version", version)


def test_no_update_when_versions_match(monkeypatch, store):
    _set_version(monkeypatch, "v1.2.3")
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v1.2.3", "release_url": "https://x"},
    )
    status = update_check.get_status(FakeDB())
    assert status["update_available"] is False
    assert status["latest_version"] == "v1.2.3"


def test_update_available_and_cached(monkeypatch, store):
    _set_version(monkeypatch, "v1.2.3")
    calls = {"n": 0}

    def fetch():
        calls["n"] += 1
        return {"latest_version": "v1.3.0", "release_url": "https://x/v1.3.0"}

    monkeypatch.setattr(update_check, "_fetch_latest_release", fetch)

    first = update_check.get_status(FakeDB())
    assert first["update_available"] is True
    assert first["latest_version"] == "v1.3.0"
    assert calls["n"] == 1

    # Второй вызов сразу после — кэш свежий, GitHub второй раз не дёргаем.
    second = update_check.get_status(FakeDB())
    assert second["update_available"] is True
    assert calls["n"] == 1


def test_stale_cache_is_refetched(monkeypatch, store):
    _set_version(monkeypatch, "v1.0.0")
    store[update_check.CACHE_KEY] = {
        "latest_version": "v1.0.0",
        "release_url": "https://x",
        "checked_at": (datetime.now(timezone.utc) - update_check.CACHE_TTL - timedelta(hours=1)).isoformat(),
    }
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v1.1.0", "release_url": "https://x/v1.1.0"},
    )
    status = update_check.get_status(FakeDB())
    assert status["latest_version"] == "v1.1.0"
    assert status["update_available"] is True


def test_github_unavailable_falls_back_without_raising(monkeypatch, store):
    _set_version(monkeypatch, "v1.2.3")

    def fetch():
        raise httpx.ConnectError("no network")

    monkeypatch.setattr(update_check, "_fetch_latest_release", fetch)
    status = update_check.get_status(FakeDB())
    assert status["update_available"] is False
    assert status["latest_version"] is None


def test_dev_build_never_reports_update(monkeypatch, store):
    _set_version(monkeypatch, "dev")
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v9.9.9", "release_url": "https://x"},
    )
    status = update_check.get_status(FakeDB())
    assert status["update_available"] is False


def test_git_describe_version_is_compared_as_release(monkeypatch, store):
    """Образ latest и ./build.sh: "последний тег + коммиты" сравнивается как тег."""
    _set_version(monkeypatch, "v1.26.0-3-gabc1234")
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v1.26.0", "release_url": "https://x"},
    )
    assert update_check.get_status(FakeDB())["update_available"] is False

    store.clear()
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v1.27.0", "release_url": "https://x"},
    )
    status = update_check.get_status(FakeDB())
    assert status["update_available"] is True
    assert status["version_known"] is True


def test_telegram_notice_sent_once_per_version(monkeypatch, store):
    _set_version(monkeypatch, "v1.0.0")
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v1.1.0", "release_url": "https://x/v1.1.0"},
    )
    sent = []
    monkeypatch.setattr(
        update_check.notifications, "notify",
        lambda db, event, text, printer=None: sent.append((event, text)) or True,
    )
    assert update_check.notify_new_release(FakeDB()) is True
    assert update_check.notify_new_release(FakeDB()) is False
    assert len(sent) == 1
    assert sent[0][0] == "update_available"
    assert "v1.1.0" in sent[0][1]


def test_telegram_notice_retried_until_delivered(monkeypatch, store):
    """Telegram не настроен — версия не помечается, сообщение придёт позже."""
    _set_version(monkeypatch, "v1.0.0")
    monkeypatch.setattr(
        update_check, "_fetch_latest_release",
        lambda: {"latest_version": "v1.1.0", "release_url": None},
    )
    monkeypatch.setattr(update_check.notifications, "notify", lambda *a, **k: False)
    assert update_check.notify_new_release(FakeDB()) is False
    assert update_check.NOTIFIED_KEY not in store


def test_failure_is_not_retried_every_cycle(monkeypatch, store):
    """Поллер зовёт проверку каждые 30 с — после сбоя GitHub ждём FAIL_RETRY."""
    _set_version(monkeypatch, "v1.0.0")
    calls = {"n": 0}

    def fetch():
        calls["n"] += 1
        raise httpx.HTTPStatusError("403 rate limit", request=None, response=None)

    monkeypatch.setattr(update_check, "_fetch_latest_release", fetch)
    update_check.get_status(FakeDB())
    update_check.get_status(FakeDB())
    assert calls["n"] == 1

    # Прошёл час — пробуем снова, прошлое известное значение не теряется.
    store[update_check.CACHE_KEY]["failed_at"] = (
        datetime.now(timezone.utc) - update_check.FAIL_RETRY - timedelta(minutes=1)
    ).isoformat()
    store[update_check.CACHE_KEY]["latest_version"] = "v1.1.0"
    status = update_check.get_status(FakeDB())
    assert calls["n"] == 2
    assert status["latest_version"] == "v1.1.0"
    assert status["update_available"] is True


def test_falls_back_to_releases_page_when_api_limited(monkeypatch):
    def api():
        raise httpx.HTTPStatusError("403 rate limit", request=None, response=None)

    class Resp:
        status_code = 302
        headers = {"location": "https://github.com/dobriys/filament_tracker/releases/tag/v1.27.0"}

    monkeypatch.setattr(update_check, "_fetch_from_api", api)
    monkeypatch.setattr(update_check.httpx, "get", lambda *a, **k: Resp())
    assert update_check._fetch_latest_release() == {
        "latest_version": "v1.27.0",
        "release_url": "https://github.com/dobriys/filament_tracker/releases/tag/v1.27.0",
    }


def test_releases_page_without_tag_is_an_error(monkeypatch):
    class Resp:
        status_code = 200
        headers = {}

    monkeypatch.setattr(update_check.httpx, "get", lambda *a, **k: Resp())
    with pytest.raises(RuntimeError):
        update_check._fetch_from_redirect()
