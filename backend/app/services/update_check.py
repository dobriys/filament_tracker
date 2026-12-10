"""Проверка новых версий на GitHub.

Релизы публикуются тегом vX.Y.Z (см. .github/workflows/build-images.yml). Версия
образа берётся из `git describe`: у сборки из тега это ровно "v1.26.0", у сборки
из main (образ latest) и у ./build.sh — "v1.26.0-3-gabc1234", то есть «последний
релиз плюс коммиты». Такая версия сравнивается как v1.26.0 — так уведомление о
новом релизе видят все, как бы приложение ни было установлено.

Результат идёт в UI (попап + подвал настроек) и в Telegram — notify_new_release,
его раз за цикл зовёт поллер; одна версия сообщается один раз.

Результат кэшируется в app_settings (а не в памяти процесса, как у Home Assistant):
бэкенд поднят несколькими воркерами плюс отдельный поллер, и общий кэш в БД не даёт
им независимо дёргать GitHub. Любая ошибка запроса — сеть недоступна, лимит запросов,
GitHub недоступен — гасится: страница не должна ломаться из-за внешнего сервиса.
"""
import logging
import re
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services import notifications, settings_service

log = logging.getLogger("update_check")

GITHUB_REPO = "dobriys/filament_tracker"
CACHE_KEY = "update_check_cache"
CACHE_TTL = timedelta(hours=6)
# После неудачи (нет сети, лимит GitHub — 60 запросов в час на адрес) не
# повторяем раньше этого: поллер зовёт проверку каждые полминуты.
FAIL_RETRY = timedelta(hours=1)
TIMEOUT_SEC = 5
USER_AGENT = "filament-tracker-update-check"

NOTIFIED_KEY = "update_notified_version"

# Хвост после X.Y.Z — от git describe ("-3-gabc1234") или пометка сборки.
_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+.].*)?$")


def _parse_version(v: str | None) -> tuple[int, int, int] | None:
    """"vX.Y.Z[-N-gSHA]" → (X, Y, Z). None, если версия неизвестна ("dev", "latest")."""
    if not v:
        return None
    m = _VERSION_RE.match(v.strip())
    if not m:
        return None
    return tuple(int(g) for g in m.groups())


def _fetch_from_api() -> dict:
    """Последний релиз через GitHub API. Без User-Agent API отвечает 403."""
    r = httpx.get(
        f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
        timeout=TIMEOUT_SEC,
    )
    r.raise_for_status()
    payload = r.json()
    return {
        "latest_version": payload.get("tag_name"),
        "release_url": payload.get("html_url"),
    }


def _fetch_from_redirect() -> dict:
    """Запасной путь без API: github.com/…/releases/latest перенаправляет на
    …/releases/tag/vX.Y.Z. У API лимит 60 запросов в час на адрес, и за VPN или
    общим адресом провайдера его выбирают чужие запросы; у страницы такого нет."""
    r = httpx.get(
        f"https://github.com/{GITHUB_REPO}/releases/latest",
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SEC,
        follow_redirects=False,
    )
    location = r.headers.get("location", "")
    tag = location.rsplit("/releases/tag/", 1)[-1] if "/releases/tag/" in location else ""
    if not _parse_version(tag):
        raise RuntimeError(f"нет тега в перенаправлении: HTTP {r.status_code} {location!r}")
    return {"latest_version": tag, "release_url": location}


def _fetch_latest_release() -> dict:
    try:
        return _fetch_from_api()
    except Exception as e:
        log.info("GitHub API не ответил (%s), пробую страницу релизов", e)
        return _fetch_from_redirect()


def get_status(db: Session) -> dict:
    current_version = settings.app_version

    cached = settings_service.get_value(db, CACHE_KEY)
    if not isinstance(cached, dict):
        cached = None
    now = datetime.now(timezone.utc)

    def _age(key: str) -> timedelta | None:
        try:
            return now - datetime.fromisoformat(cached[key]) if cached and cached.get(key) else None
        except ValueError:
            return None

    checked_age, failed_age = _age("checked_at"), _age("failed_at")
    fresh = (checked_age is not None and checked_age < CACHE_TTL) or (
        failed_age is not None and failed_age < FAIL_RETRY
    )

    if fresh:
        release = cached
    else:
        try:
            fetched = _fetch_latest_release()
        except Exception as e:
            log.info("проверка обновлений на GitHub не удалась: %s", e)
            fetched = None
        if fetched is not None:
            release = {**fetched, "checked_at": now.isoformat()}
        else:
            # GitHub недоступен — держим последнее известное значение и
            # запоминаем время сбоя, чтобы не долбить GitHub каждый цикл.
            release = {
                "latest_version": None, "release_url": None, "checked_at": None,
                **(cached or {}), "failed_at": now.isoformat(),
            }
        settings_service.set_value(db, CACHE_KEY, release)

    current_tuple = _parse_version(current_version)
    latest_tuple = _parse_version(release.get("latest_version"))
    update_available = bool(current_tuple and latest_tuple and latest_tuple > current_tuple)

    return {
        "current_version": current_version,
        "latest_version": release.get("latest_version"),
        "update_available": update_available,
        # False у сборок без номера ("dev") — UI тогда просто показывает
        # последний релиз, не утверждая, что он новее.
        "version_known": current_tuple is not None,
        "release_url": release.get("release_url"),
        "checked_at": release.get("checked_at"),
    }


def notify_new_release(db: Session) -> bool:
    """Сообщить в Telegram о новом релизе — один раз на версию.

    Пока уведомление не ушло (Telegram не настроен или событие выключено),
    версия не помечается сообщённой: включат позже — сообщение придёт.
    """
    status = get_status(db)
    latest = status["latest_version"]
    if not status["update_available"] or not latest:
        return False
    if settings_service.get_value(db, NOTIFIED_KEY) == latest:
        return False
    text = (
        f"🆕 Вышла новая версия Filament Tracker: <b>{notifications.esc(latest)}</b>\n"
        f"У вас: {notifications.esc(status['current_version'])}"
    )
    if status.get("release_url"):
        text += f"\n<a href=\"{notifications.esc(status['release_url'])}\">Что нового</a>"
    text += (
        "\n\nКак обновиться (как ставили — так и обновляйте):\n"
        "• скрипт: <code>git pull &amp;&amp; ./setup.sh</code>\n"
        "• вручную: <code>docker compose pull &amp;&amp; docker compose up -d</code>\n"
        "• Portainer: Stacks → ваш стек → Pull and redeploy\n"
        "• из исходников: <code>git pull &amp;&amp; ./build.sh &amp;&amp; docker compose up -d</code>"
    )
    if notifications.notify(db, "update_available", text):
        settings_service.set_value(db, NOTIFIED_KEY, latest)
        return True
    return False
