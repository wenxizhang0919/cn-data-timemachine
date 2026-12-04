from types import SimpleNamespace

import pytest

import collect
from sources import steam_cn

RUN = SimpleNamespace(date="2026-12-04", fetched_at_utc="2026-12-04T13:47:00Z")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(collect, "DATA_DIR", tmp_path)
    monkeypatch.setattr(steam_cn.time, "sleep", lambda s: None)


def fake_lists(monkeypatch, results):
    """results: {key: [(行数, 出错说明), ...]}，按调用顺序返回。"""
    def fetch(session, key, label):
        n, error = results[key].pop(0)
        return [{"list": label, "rank": i + 1, "appid": str(i)} for i in range(n)], error

    monkeypatch.setattr(steam_cn, "fetch_list", fetch)


def save(label, n):
    rows = [
        {"list": label, "rank": i + 1, "appid": str(i), "date": RUN.date,
         "fetched_at_utc": "2026-12-04T12:47:00Z"}
        for i in range(n)
    ]
    collect.write_csv(collect.out_path(steam_cn, RUN.date), rows)


def test_failed_list_gets_second_round(monkeypatch):
    fake_lists(monkeypatch, {"topsellers": [(0, "timeout"), (100, "")], "popularnew": [(100, "")]})
    assert len(steam_cn.collect(None, RUN)) == 200
    assert steam_cn.LAST_WARNING == ""


def test_keeps_complete_list_saved_earlier_today(monkeypatch):
    save("热门新品", 100)
    fake_lists(monkeypatch, {"topsellers": [(100, "")], "popularnew": [(0, "x"), (25, "x")]})
    rows = steam_cn.collect(None, RUN)
    assert len(rows) == 200 and steam_cn.LAST_WARNING == ""
    old = [r for r in rows if r["list"] == "热门新品"]
    assert {r["fetched_at_utc"] for r in old} == {"2026-12-04T12:47:00Z"}


def test_still_warns_when_a_list_is_missing(monkeypatch):
    save("热门新品", 100)
    fake_lists(monkeypatch, {"topsellers": [(0, "topsellers: t")] * 2, "popularnew": [(0, "popularnew: p")] * 2})
    assert len(steam_cn.collect(None, RUN)) == 100
    assert "topsellers" in steam_cn.LAST_WARNING
    assert "popularnew" not in steam_cn.LAST_WARNING


def test_raises_when_nothing_at_all(monkeypatch):
    fake_lists(monkeypatch, {"topsellers": [(0, "t")] * 2, "popularnew": [(0, "p")] * 2})
    with pytest.raises(RuntimeError):
        steam_cn.collect(None, RUN)
