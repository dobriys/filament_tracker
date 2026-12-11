"""Фоновая синхронизация с Moonraker: автоимпорт и автосписание печатей.

Поллер (app/workers/poller.py) периодически вызывает poll_all():
  - по каждому активному Moonraker-принтеру читается история заданий;
  - новые завершённые задания (после «водяного знака» printer-а) импортируются
    как print job (source="moonraker");
  - если включено автосписание и каждый инструмент с расходом сопоставляется
    со слотом принтера (slot_index == tool_index, в слоте есть катушка),
    печать списывается автоматически; иначе остаётся черновиком для ручного
    подтверждения с главной страницы.

Водяной знак — max(end_time) уже увиденных заданий, хранится в app_settings
(ключ moonraker_watermark:<printer_id>). При первом опросе принтера история не
импортируется задним числом: знак просто ставится на самое свежее задание.
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models import AppSetting, Printer, PrinterSlot, PrintJob, User
from app.services import (
    diagnostics,
    feed_mode,
    notifications,
    print_job_service,
    settings_service,
    slot_service,
)
from app.services import moonraker
from app.services.moonraker import MoonrakerClient, job_to_parsed

log = logging.getLogger("moonraker_sync")

# Автоимпорт новых завершённых заданий (черновики списания). Безопасно: по
# умолчанию включён, старая история не трогается благодаря водяному знаку.
AUTO_IMPORT_KEY = "moonraker_auto_import"
# Полностью автоматическое списание при полном сопоставлении со слотами.
# Списывает материал без подтверждения — по умолчанию выключено.
AUTO_CONSUME_KEY = "moonraker_auto_consume"

WATERMARK_PREFIX = "moonraker_watermark:"


def client_for(printer: Printer) -> MoonrakerClient:
    """Клиент Moonraker с расшифрованным ключом (используется и printer_watch)."""
    key = (
        decrypt_secret(printer.moonraker_api_key_encrypted)
        if printer.moonraker_api_key_encrypted
        else None
    )
    return MoonrakerClient(printer.moonraker_url, api_key=key)


_client = client_for


def _imported_job_ids(db: Session, printer: Printer) -> set[str]:
    rows = db.scalars(
        select(PrintJob).where(
            PrintJob.owner_user_id == printer.owner_user_id,
            PrintJob.source == "moonraker",
        )
    )
    out = set()
    for pj in rows:
        mid = (pj.parsed_metadata or {}).get("moonraker_job_id")
        if mid:
            out.add(str(mid))
    return out


def _consumed_names(db: Session, printer: Printer) -> set[str]:
    """Имена файлов списанных вручную печатей (защита от двойного списания).

    Печати из Moonraker сюда не попадают: они отсеиваются точнее — по job_id.
    Иначе повторная печать того же файла (например, после отмены и рестарта)
    молча пропускалась бы как «уже списанная».
    """
    rows = db.scalars(
        select(PrintJob).where(
            PrintJob.owner_user_id == printer.owner_user_id,
            PrintJob.status == "consumed",
            PrintJob.source != "moonraker",
        )
    )
    return {
        pj.file_name.split("/")[-1].strip().lower()
        for pj in rows
        if pj.file_name
    }


def pick_new_jobs(
    jobs: list[dict],
    watermark: float | None,
    imported_ids: set[str],
    consumed_names: set[str],
) -> list[dict]:
    """Новые завершённые задания для импорта (чистая функция — тестируемая)."""
    out = []
    for j in jobs:
        if j.get("status") == "completed":
            pass
        elif moonraker.is_interrupted(j) and float(j.get("filament_used") or 0) > 0:
            # Печать оборвали (отмена на принтере, ошибка) — филамент всё равно
            # израсходован, списывать его нужно по факту.
            pass
        else:
            continue
        end = j.get("end_time") or 0
        if watermark is not None and end <= watermark:
            continue
        if str(j.get("job_id")) in imported_ids:
            continue
        fn = (j.get("filename") or "").split("/")[-1].strip().lower()
        if fn and fn in consumed_names:
            continue
        out.append(j)
    return out


def resolve_slot_mappings(
    tools: list[dict], slots: list, *, direct: bool = False
) -> list[dict] | None:
    """Сопоставление tool_index → слот (катушка в слоте обязательна).

    tool_index приходит от слайсера/хаба и нумеруется с 0 (это номер гейта),
    а слоты приложения — с 1 (конвенция «gate N ↔ slot_index N+1», см.
    parse_hub и printers.py). Поэтому гейт 0 = слот 1 и т.д.

    direct=True — печать идёт с внешней катушки: гейтов нет вообще, номер
    инструмента ничего не значит, и весь расход уходит на держатель
    (slot_service.HOLDER_INDEX). У принтера без хаба держателя как отдельной
    записи нет — там эту роль играет слот 1.

    Возвращает mappings для confirm_usage или None, если хотя бы один
    инструмент с расходом не сопоставился (тогда оставляем черновик).
    """
    by_index = {s.slot_index: s for s in slots if s.current_spool_id is not None}
    if direct:
        target = by_index.get(slot_service.HOLDER_INDEX) or by_index.get(1)
        if target is None:
            return None
    mappings = []
    for t in tools:
        # tool «используется», если есть граммы или хотя бы длина (fallback).
        if float(t.get("used_g") or 0) <= 0 and float(t.get("used_mm") or 0) <= 0:
            continue
        slot = target if direct else by_index.get(t["tool_index"] + 1)
        if slot is None:
            return None
        mappings.append({"tool_index": t["tool_index"], "slot_id": slot.id})
    return mappings if mappings else None


def _loaded_slots(slots: list) -> int:
    return sum(1 for s in slots if s.current_spool_id is not None)


def _watch_feed_mode(db: Session, printer: Printer) -> tuple[dict | None, str | None]:
    """Проверить режим подачи: (неподтверждённая смена, разрешённый режим).

    Живёт здесь, а не в printer_watch: тот целиком пропускается, пока не
    настроены уведомления, а пауза автосписания нужна всегда. Ошибку связи
    глушим — тогда телеметрии просто нет, и режим остаётся прежним.
    """
    client = _client(printer)
    try:
        hub = client.get_hub_data()
    except Exception as e:
        log.debug("feed watch %s: %s", printer.name, e)
        known = feed_mode.state_of(db, printer)
        return feed_mode.pending(db, printer), (known or {}).get("mode")

    before = feed_mode.state_of(db, printer)
    caps = feed_mode.resolve_capabilities(
        db, printer, gates=hub["gates"], dryer=hub["dryer"], online=True,
        mmu_enabled=hub["enabled"], ext_spool=hub.get("ext_spool"),
    )
    state = feed_mode.pending(db, printer)
    changed = state is not None and (before or {}).get("mode") != state.get("mode")
    if changed:
        mmu_name = (printer.capabilities or {}).get("mmu_name") or "мультиподача"
        text = (
            f"Мультиподача ({mmu_name}) отключена — печать идёт с отдельной катушки."
            if state["mode"] == "direct"
            else f"Мультиподача ({mmu_name}) снова подключена."
        )
        diagnostics.event(
            "warning", "poller", f"Режим подачи изменился: {text}",
            category="feed", context={"printer": printer.name, "mode": state["mode"]},
        )
        notifications.notify(
            db, "feed_changed",
            f"🔄 <b>{notifications.esc(printer.name)}</b>\n{notifications.esc(text)}\n"
            "Подтвердите катушки в приложении — до этого автосписание на паузе.",
        )
    return state, caps["feed_mode"]


def _job_thumbnail(printer: Printer, filename: str | None) -> dict | None:
    """Превью печати сразу при импорте: временные файлы Anycubic скоро
    удаляются, и потом картинку уже не достать.

    {} — картинки нет; None — принтер не ответил, спросим при первом показе.
    """
    try:
        return _client(printer).fetch_thumbnail(filename or "") or {}
    except Exception:
        return None


def poll_printer(db: Session, printer: Printer, *, auto_consume: bool) -> dict:
    """Один цикл опроса принтера. Возвращает статистику для лога."""
    wm_key = f"{WATERMARK_PREFIX}{printer.id}"
    jobs = _client(printer).history_raw(limit=30)
    ends = [j.get("end_time") or 0 for j in jobs]
    newest = max(ends) if ends else 0

    row = db.get(AppSetting, wm_key)
    watermark = row.value.get("value") if row is not None else None

    if watermark is None:
        # Первый запуск: не импортируем историю задним числом.
        settings_service.set_value(db, wm_key, newest)
        return {"printer": printer.name, "initialized": True}

    # Режим подачи сверяем до списания: если ACE сняли или поставили, слоты в
    # базе больше не описывают железо, и списывать по ним нельзя.
    feed_pending, feed_resolved = _watch_feed_mode(db, printer)

    new_jobs = pick_new_jobs(
        jobs, watermark, _imported_job_ids(db, printer), _consumed_names(db, printer)
    )
    imported = consumed = 0
    owner = db.get(User, printer.owner_user_id)
    slots = list(
        db.scalars(select(PrinterSlot).where(PrinterSlot.printer_id == printer.id))
    )
    for raw in sorted(new_jobs, key=lambda j: j.get("end_time") or 0):
        parsed = job_to_parsed(raw)
        if moonraker.enrich_from_gcode(_client(printer), raw, parsed):
            diagnostics.event(
                "info", "poller",
                f"Расход по инструментам взят из файла на принтере: «{parsed.get('file_name')}»",
                category="import", context={"printer": printer.name},
            )
        parsed["thumbnail"] = _job_thumbnail(printer, raw.get("filename"))
        job = print_job_service.create_from_parsed(
            db, owner=owner, printer_id=printer.id, parsed=parsed, source="moonraker"
        )
        imported += 1
        diagnostics.event(
            "info", "poller", f"Импортирована печать «{job.file_name}»",
            category="import", context={"printer": printer.name},
        )
        if auto_consume and feed_pending is not None:
            diagnostics.event(
                "warning", "poller",
                f"Автосписание на паузе: подача сменилась на "
                f"«{'прямую' if feed_pending['mode'] == 'direct' else 'мультиподачу'}», "
                f"катушки не подтверждены — «{job.file_name}» осталась черновиком",
                category="consume",
                context={"printer": printer.name, "feed_mode": feed_pending["mode"]},
            )
        elif auto_consume:
            mappings = resolve_slot_mappings(
                parsed.get("tools", []), slots, direct=feed_resolved == "direct"
            )
            if mappings and moonraker.is_interrupted(raw) and _loaded_slots(slots) > 1:
                # У оборванной печати есть только суммарная длина: каким гейтом
                # мультиподачи её выдавили — неизвестно. Не гадаем, оставляем
                # черновик, чтобы не списать с чужой катушки.
                mappings = None
                diagnostics.event(
                    "warning", "poller",
                    f"Автосписание пропущено: печать «{job.file_name}» прервана, "
                    "а катушек в слотах несколько — спишите вручную",
                    category="consume", context={"printer": printer.name},
                )
            if mappings:
                try:
                    print_job_service.confirm_usage(
                        db, job, user=owner, mappings=mappings
                    )
                    consumed += 1
                    diagnostics.event(
                        "info", "poller", f"Автосписание: «{job.file_name}»",
                        category="consume",
                        context={"printer": printer.name, "mappings": mappings},
                    )
                except print_job_service.ConsumptionError as e:
                    log.warning(
                        "auto-consume %s (%s): %s", job.file_name, printer.name, e.problems
                    )
                    diagnostics.event(
                        "warning", "poller",
                        f"Автосписание не выполнено: «{job.file_name}» — печать осталась черновиком",
                        category="consume",
                        context={"printer": printer.name, "problems": e.problems},
                    )
                    notifications.notify(
                        db, "consume_failed",
                        f"⚠️ <b>{notifications.esc(printer.name)}</b>\n"
                        f"Автосписание не выполнено: {notifications.esc(job.file_name)}\n"
                        "Печать осталась черновиком — спишите вручную.",
                    )
            else:
                diagnostics.event(
                    "warning", "poller",
                    f"Автосписание пропущено: инструменты не сопоставлены со слотами — «{job.file_name}» осталась черновиком",
                    category="consume",
                    context={
                        "printer": printer.name,
                        "tools": parsed.get("tools", []),
                        "slots": [
                            {"slot_index": s.slot_index, "has_spool": bool(s.current_spool_id)}
                            for s in slots
                        ],
                    },
                )
                notifications.notify(
                    db, "consume_failed",
                    f"⚠️ <b>{notifications.esc(printer.name)}</b>\n"
                    f"Автосписание пропущено: {notifications.esc(job.file_name)}\n"
                    "Инструменты не сопоставлены со слотами — печать осталась черновиком.",
                )
    if newest > watermark:
        settings_service.set_value(db, wm_key, newest)
    return {"printer": printer.name, "imported": imported, "consumed": consumed}


def poll_all(db: Session) -> list[dict]:
    """Опрос всех активных Moonraker-принтеров всех пользователей."""
    if not settings_service.get_bool(db, AUTO_IMPORT_KEY, default=True):
        return []
    auto_consume = settings_service.get_bool(db, AUTO_CONSUME_KEY, default=False)
    printers = list(
        db.scalars(
            select(Printer).where(
                Printer.integration_type == "moonraker",
                Printer.is_active.is_(True),
                Printer.moonraker_url.isnot(None),
            )
        )
    )
    results = []
    for p in printers:
        try:
            res = poll_printer(db, p, auto_consume=auto_consume)
            if res.get("imported") or res.get("initialized"):
                log.info("poll %s", res)
            results.append(res)
        except Exception as e:  # принтер офлайн и т.п. — не валим цикл
            log.debug("poll %s failed: %s", p.name, e)
            diagnostics.event(
                "warning", "poller", f"Опрос принтера «{p.name}» не удался: {e}",
                category="poll", context={"printer": p.name, "type": e.__class__.__name__},
            )
            results.append({"printer": p.name, "error": str(e)})
    return results
