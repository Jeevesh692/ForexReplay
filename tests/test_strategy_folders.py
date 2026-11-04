import json
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from forex_replay import backtests
from forex_replay import strategy_folders as strategies
from forex_replay.server import make_server
from tests.test_backtests import backtest, closed_trade


def test_a_label_becomes_a_safe_folder_name():
    assert strategies.slug("Asian sweep (London)") == "asian_sweep_london"
    assert strategies.slug("  NBB / OTE  ") == "nbb_ote"
    assert strategies.slug("Dollar-reversal 2") == "dollar_reversal_2"
    assert strategies.slug("!!!") == ""
    assert len(strategies.slug("x" * 80)) == 48


def test_strategies_list_their_sessions_journal_and_workbooks():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        strategies.save_strategy("liquidity_sweep", {"label": "Liquidity sweep", "logger": "sweep"}, root)
        strategies.save_strategy("nbb", {"label": "NBB", "logger": "nbb"}, root)
        older = backtest([closed_trade(1)], backtest_id="bt-old", journal="liquidity_sweep")
        newer = dict(backtest([], backtest_id="bt-new", journal="liquidity_sweep"), saved="2026-10-13T09:00:00Z")
        backtests.save("liquidity_sweep", "bt-old", older, root)
        backtests.save("liquidity_sweep", "bt-new", newer, root)
        backtests.save("old_journal", "bt-1", backtest([closed_trade(1)], journal="old_journal"), root)
        (root / "liquidity_sweep" / "Sweep_Backtest_Log.xlsx").write_bytes(b"x")
        (root / "liquidity_sweep" / "~$Sweep_Backtest_Log.xlsx").write_bytes(b"x")  # Excel's lock file
        (root / "not a strategy").mkdir()
        (root / "empty").mkdir()

        listed = {s["name"]: s for s in strategies.list_strategies(root)}
        assert set(listed) == {"liquidity_sweep", "nbb", "old_journal"}
        sweep = listed["liquidity_sweep"]
        assert (sweep["label"], sweep["logger"], sweep["sessions"], sweep["trades"]) == ("Liquidity sweep", "sweep", 2, 1)
        assert sweep["latest"]["id"] == "bt-new"  # resume where you left off = the newest save
        assert sweep["workbooks"] == ["Sweep_Backtest_Log.xlsx", "liquidity_sweep_log.xlsx"]  # yours, and the one each save writes
        assert listed["nbb"]["latest"] is None and listed["nbb"]["sessions"] == 0
        assert (listed["old_journal"]["label"], listed["old_journal"]["logger"]) == ("old_journal", "none")
        assert strategies.list_strategies(root)[0]["name"] == "liquidity_sweep"  # most recently used first


def test_changing_a_strategy_keeps_its_sessions_and_bad_input_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        backtests.save("nbb", "bt-1", backtest([closed_trade(1)], journal="nbb"), root)
        assert strategies.save_strategy("nbb", {"label": " NBB OTE ", "logger": "nbb"}, root)["label"] == "NBB OTE"
        assert strategies.read_config("nbb", root) == {"label": "NBB OTE", "logger": "nbb", "checklist": [], "setups": "none", "jump": None}
        assert (root / "nbb" / "backtests" / "bt-1.json").exists()
        assert len(backtests.journal_rows("nbb", root)) == 1
        for name, data in [("../x", {"label": "x"}), ("nbb", {"label": ""}), ("nbb", {"label": "x" * 61}),
                           ("nbb", {"label": "x", "logger": "magic"}), ("nbb", ["x"])]:
            with pytest.raises(backtests.BacktestError):
                strategies.save_strategy(name, data, root)
        (root / "nbb" / "strategy.json").write_text("{ damaged", encoding="utf-8")
        assert strategies.read_config("nbb", root) == {"label": "nbb", "logger": "none", "checklist": [], "setups": "none", "jump": None}


def test_server_lists_and_saves_strategies():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        server = make_server(port=18805, root=root, journals_root=root / "strategies")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}/api/strategies"
        try:
            def put(name, payload, content_type="application/json"):
                request = urllib.request.Request(f"{base}/{name}", data=json.dumps(payload).encode(), method="PUT",
                                                 headers={"Content-Type": content_type})
                return urllib.request.urlopen(request)

            with pytest.raises(urllib.error.HTTPError) as refused:
                put("asian_sweep", {"label": "Asian sweep"}, "text/plain")
            assert refused.value.code == 400
            with put("asian_sweep", {"label": "Asian sweep"}) as r:
                assert json.loads(r.read())["logger"] == "none"
            with pytest.raises(urllib.error.HTTPError) as bad:
                put("asian_sweep", {"label": "Asian sweep", "logger": "magic"})
            assert bad.value.code == 400
            with urllib.request.urlopen(base) as r:
                assert [s["label"] for s in json.loads(r.read())["strategies"]] == ["Asian sweep"]
        finally:
            server.shutdown()
            server.server_close()


def test_setups_choice_is_kept_checked_and_survives_other_changes():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        strategies.save_strategy("asia", {"label": "Asia", "setups": "asia_sweep"}, root)
        assert strategies.read_config("asia", root)["setups"] == "asia_sweep"
        strategies.save_strategy("asia", {"label": "Asia", "checklist": []}, root)  # no setups in the request: kept
        assert strategies.read_config("asia", root)["setups"] == "asia_sweep"
        with pytest.raises(backtests.BacktestError):
            strategies.save_strategy("asia", {"label": "Asia", "setups": "magic"}, root)


def test_each_save_rewrites_the_strategy_workbook():
    import openpyxl
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        strategies.save_strategy("asia", {"label": "Asia"}, root)
        reply = backtests.save("asia", "bt-1", backtest([closed_trade(1), closed_trade(2)], backtest_id="bt-1", journal="asia"), root)
        book = root / "asia" / "asia_log.xlsx"
        assert book.exists() and reply["workbook"]["trades"] == 2
        wb = openpyxl.load_workbook(book)
        assert wb.sheetnames == ["Summary", "Trades"]
        header = [c.value for c in wb["Trades"][1]]
        assert {"SL pips", "Outcome", "Result R", "Result $"} <= set(header)
        summary = {row[0].value: row[1].value for row in wb["Summary"].iter_rows(min_row=2)}
        assert summary["Trades"] == 2


def test_workbook_times_are_india_time():
    import pandas as pd
    from forex_replay.workbook import to_ist
    # 25 Mar 2026: New York is on summer time, so the server clock is UTC + 3; IST is UTC + 5:30
    assert to_ist(pd.Series(pd.to_datetime(["2026-03-25 09:10:00"])))[0] == pd.Timestamp("2026-03-25 11:40:00")



def test_jump_to_setup_time_is_checked_kept_and_a_damaged_one_reads_as_none():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        tokyo_close = {"kind": "session", "session": "asia", "edge": "end", "offset": -15}
        strategies.save_strategy("asia", {"label": "Asia", "jump": tokyo_close}, root)
        assert strategies.read_config("asia", root)["jump"] == tokyo_close
        strategies.save_strategy("asia", {"label": "Asia", "setups": "asia_sweep"}, root)  # no jump in the request: kept
        assert strategies.read_config("asia", root)["jump"] == tokyo_close
        clock = {"kind": "clock", "zone": "America/New_York", "time": "05:00"}
        assert strategies.save_strategy("ny", {"label": "NY", "jump": clock}, root)["jump"] == {**clock, "offset": 0}
        bad = [{"kind": "session", "session": "mars", "edge": "end"}, {"kind": "session", "session": "asia", "edge": "middle"},
               {"kind": "clock", "zone": "Mars/Base", "time": "05:00"}, {"kind": "clock", "zone": "UTC", "time": "25:00"},
               {"kind": "session", "session": "asia", "edge": "end", "offset": 9999},
               {"kind": "session", "session": "asia", "edge": "end", "offset": 1.5}, {"kind": "teleport"}, "tokyo"]
        for value in bad:
            with pytest.raises(backtests.BacktestError):
                strategies.save_strategy("asia", {"label": "Asia", "jump": value}, root)
        # a strategy.json damaged by hand: the strategy still lists, with no jump
        path = root / "asia" / "strategy.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**data, "jump": {"kind": "session", "session": "asia", "edge": "sideways"}}), encoding="utf-8")
        assert strategies.read_config("asia", root)["jump"] is None
        assert strategies.read_config("asia", root)["setups"] == "asia_sweep"
