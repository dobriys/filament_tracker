"""Пофиловый расход из gcode на принтере, когда его нет в истории Moonraker.

Случай Snapmaker U1 (OrcaSlicer, четыре головки): в истории только типы
филамента и общий вес, а строка «filament used [g]» есть лишь в самом файле.
"""
from types import SimpleNamespace

import httpx

from app.services.moonraker import (
    MoonrakerClient,
    enrich_from_gcode,
    job_to_parsed,
    usage_from_gcode,
)
from app.services.moonraker_sync import resolve_slot_mappings

# Хвост gcode в формате Orca для U1: блок настроек, затем итоги расхода.
U1_TAIL = """G1 X56.998 Y210.886 E.51961
; CONFIG_BLOCK_START
; filament_colour = #080A0D;#D9DFE5;#E72F1D;#F4C032
; filament_density = 1.23,1.23,1.23,1.23
; filament_diameter = 1.75,1.75,1.75,1.75
; filament_type = PLA;PLA;PLA;PLA
; CONFIG_BLOCK_END

; filament used [mm] = 2332.62, 0.00, 0.00, 0.00
; filament used [cm3] = 5.61, 0.00, 0.00, 0.00
; filament used [g] = 6.90, 0.00, 0.00, 0.00
; filament cost = 13.80, 0.00, 0.00, 0.00
; total filament used [g] = 6.90
; estimated printing time (normal mode) = 11m 46s
"""

U1_JOB = {
    "job_id": "00003D",
    "filename": "part_PLA_6.9g_11m46s.gcode",
    "status": "completed",
    "filament_used": 2332.62,
    "metadata": {
        "slicer": "OrcaSlicer",
        "filament_type": "PLA;PLA;PLA;PLA",
        "filament_weight_total": 6.9,
    },
}


def _printer(handler):
    return MoonrakerClient("http://u1.local:7125", transport=httpx.MockTransport(handler))


def _serving(body: bytes, *, ranges=True, calls=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        assert request.url.path.startswith("/server/files/gcodes/")
        rng = request.headers.get("Range")
        if ranges and rng and rng.startswith("bytes=-"):
            n = int(rng[len("bytes=-"):])
            return httpx.Response(206, content=body[-n:])
        return httpx.Response(200, content=body)

    return handler


def test_history_without_weights_gives_unused_tools():
    """Исходная поломка: четыре инструмента, ни у одного нет расхода."""
    p = job_to_parsed(U1_JOB)
    assert len(p["tools"]) == 4
    assert all(not t["used_g"] and not t["used_mm"] for t in p["tools"])


def test_usage_from_gcode_per_tool():
    tools = usage_from_gcode(U1_TAIL.encode(), "part.gcode")
    assert [t["used_g"] for t in tools] == [6.9, 0.0, 0.0, 0.0]
    assert tools[0]["material"] == "PLA"
    assert tools[0]["color_hex"] == "#080A0D"


def test_usage_from_gcode_needs_per_tool_list():
    """Один общий вес не говорит, какой головкой печатали, — не угадываем."""
    tail = "; filament_type = PLA;PLA\n; total filament used [g] = 6.90\n"
    assert usage_from_gcode(tail.encode(), "part.gcode") is None


def test_enrich_fills_usage_and_maps_to_slot():
    parsed = job_to_parsed(U1_JOB)
    calls = []
    assert enrich_from_gcode(_printer(_serving(U1_TAIL.encode(), calls=calls)), U1_JOB, parsed)

    assert [t["used_g"] for t in parsed["tools"]] == [6.9, 0.0, 0.0, 0.0]
    assert parsed["total_filament_used_g"] == 6.9
    assert calls[0].url.path == "/server/files/gcodes/part_PLA_6.9g_11m46s.gcode"
    # Теперь автосписание сопоставит гейт 0 со слотом 1.
    slots = [SimpleNamespace(slot_index=i, current_spool_id=f"s{i}", id=f"slot{i}") for i in range(1, 5)]
    assert resolve_slot_mappings(parsed["tools"], slots) == [{"tool_index": 0, "slot_id": "slot1"}]


def test_fetch_tail_without_range_support_keeps_only_tail():
    body = (b"G1 X1 Y1 E.1\n" * 20000) + U1_TAIL.encode()
    c = _printer(_serving(body, ranges=False))
    tail = c.fetch_gcode_tail("a.gcode", tail_bytes=4096)
    assert len(tail) == 4096
    assert tail.endswith(U1_TAIL.encode())


def test_enrich_skips_when_file_is_gone():
    parsed = job_to_parsed(U1_JOB)
    before = [dict(t) for t in parsed["tools"]]
    c = _printer(lambda r: httpx.Response(404))
    assert enrich_from_gcode(c, U1_JOB, parsed) is False
    assert parsed["tools"] == before


def test_enrich_survives_unreachable_printer():
    def boom(request):
        raise httpx.ConnectError("offline")

    parsed = job_to_parsed(U1_JOB)
    assert enrich_from_gcode(_printer(boom), U1_JOB, parsed) is False


def test_enrich_not_needed_when_history_has_weights():
    job = {**U1_JOB, "metadata": {**U1_JOB["metadata"], "filament_weights": [6.9, 0, 0, 0]}}
    calls = []
    parsed = job_to_parsed(job)
    assert enrich_from_gcode(_printer(_serving(U1_TAIL.encode(), calls=calls)), job, parsed) is False
    assert calls == []


def test_enrich_skips_interrupted_print():
    """У оборванной печати вес слайсера — на всю модель; оставляем длину."""
    job = {**U1_JOB, "status": "cancelled", "filament_used": 800.0}
    calls = []
    parsed = job_to_parsed(job)
    assert enrich_from_gcode(_printer(_serving(U1_TAIL.encode(), calls=calls)), job, parsed) is False
    assert calls == []
    assert parsed["tools"][0]["used_mm"] == 800.0


# Metadata того же файла, как её отдаёт Moonraker Snapmaker U1 (сокращено):
# пофиловые данные есть, но под своими именами.
U1_REAL_META = {
    "slicer": "OrcaSlicer",
    "slicer_version": "2.6.0-dev",
    "estimated_time": 706,
    "filament_type": "PLA;PLA;PLA;PLA",
    "filament_weight": [6.9, 0.0, 0.0, 0.0],
    "filament_colour": "#080A0D;#D9DFE5;#E72F1D;#F4C032",
    "filament_total": 2332.62,
    "filament_weight_total": 6.9,
    "filament_used_mm": [2332.62, 0.0, 0.0, 0.0],
}


def test_u1_history_fields_are_read_without_download():
    job = {**U1_JOB, "metadata": U1_REAL_META}
    parsed = job_to_parsed(job)

    assert [t["used_g"] for t in parsed["tools"]] == [6.9, 0.0, 0.0, 0.0]
    assert [t["used_mm"] for t in parsed["tools"]] == [2332.62, 0.0, 0.0, 0.0]
    assert [t["color_hex"] for t in parsed["tools"]] == ["#080A0D", "#D9DFE5", "#E72F1D", "#F4C032"]
    assert parsed["total_filament_used_g"] == 6.9

    # Граммы уже есть — файл с принтера качать незачем.
    calls = []
    assert enrich_from_gcode(_printer(_serving(U1_TAIL.encode(), calls=calls)), job, parsed) is False
    assert calls == []


def test_u1_lengths_only_still_count_as_usage():
    """Нет весов, есть длины по головкам — граммы посчитаются из катушки."""
    meta = {k: v for k, v in U1_REAL_META.items() if k != "filament_weight"}
    parsed = job_to_parsed({**U1_JOB, "metadata": meta})
    slots = [SimpleNamespace(slot_index=i, current_spool_id=f"s{i}", id=f"slot{i}") for i in range(1, 5)]
    assert resolve_slot_mappings(parsed["tools"], slots) == [{"tool_index": 0, "slot_id": "slot1"}]


def test_u1_interrupted_ignores_per_tool_lengths():
    """Оборванная печать: пофиловые длины слайсера — на всю модель, берём факт."""
    job = {**U1_JOB, "status": "cancelled", "filament_used": 800.0, "metadata": U1_REAL_META}
    parsed = job_to_parsed(job)
    assert len(parsed["tools"]) == 1
    assert parsed["tools"][0]["used_mm"] == 800.0
