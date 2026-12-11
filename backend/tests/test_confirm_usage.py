"""Списание печати без единой строки расхода (без БД)."""
from types import SimpleNamespace

import pytest

from app.services import print_job_service as svc


def _job():
    return SimpleNamespace(id="job1", status="draft", file_name="part.gcode")


def _tool(idx, used_g=None, used_mm=None):
    return SimpleNamespace(tool_index=idx, used_g=used_g, used_mm=used_mm)


def test_nothing_to_consume_is_an_error(monkeypatch):
    """Принтер не передал пофиловый вес (Snapmaker U1): четыре инструмента без
    расхода. Раньше печать молча помечалась «списанной», катушки не менялись."""
    job = _job()
    monkeypatch.setattr(svc, "tool_usage", lambda db, j: [_tool(i) for i in range(4)])

    with pytest.raises(svc.ConsumptionError) as e:
        svc.confirm_usage(None, job, user=SimpleNamespace(id="u", role="user"), mappings=[])

    assert e.value.problems == [{"detail": svc.NOTHING_TO_CONSUME}]
    assert job.status == "draft"


def test_unmapped_tool_with_usage_still_reported(monkeypatch):
    """Инструмент с расходом без катушки — прежняя ошибка, не «нечего списывать»."""
    monkeypatch.setattr(svc, "tool_usage", lambda db, j: [_tool(0, used_g=6.9)])

    with pytest.raises(svc.ConsumptionError) as e:
        svc.confirm_usage(None, _job(), user=SimpleNamespace(id="u", role="user"), mappings=[])

    assert e.value.problems == [{"tool_index": 0, "detail": "Не выбран филамент"}]
