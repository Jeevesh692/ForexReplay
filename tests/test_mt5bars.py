"""The 28-pair exporter (decision 0045): what it writes is what datapipe reads."""

import gzip

from forex_replay import datapipe
from forex_replay.mt5bars import PAIRS, broker_name, export_text, file_name, write


def test_the_28_pairs_are_named_the_usual_way_round():
    assert len(PAIRS) == 28 and len(set(PAIRS)) == 28
    for pair in ["EURUSD", "GBPJPY", "EURGBP", "AUDNZD", "USDCHF", "CADJPY", "NZDCAD", "CHFJPY"]:
        assert pair in PAIRS
    assert "USDEUR" not in PAIRS and "JPYCHF" not in PAIRS


def test_every_pair_is_priced_by_the_pipeline():
    for pair in PAIRS:
        spec = datapipe.SYMBOLS[pair]
        assert spec.timeframe == "M1" and spec.pip_points == 10
        assert spec.digits == (3 if pair.endswith("JPY") else 5), pair


def test_broker_suffixes_are_found():
    assert broker_name("EURGBP", ["EURGBP", "EURUSD"]) == "EURGBP"
    assert broker_name("EURGBP", ["EURGBP.r", "EURUSD.r"]) == "EURGBP.r"
    assert broker_name("GBPJPY", ["GBPJPYm"]) == "GBPJPYm"
    assert broker_name("NZDCHF", ["EURUSD"]) is None


def test_an_export_reads_back_through_datapipe(tmp_path):
    t0 = 1785492000  # 2026-07-31 10:00:00, as MT5 gives it (server clock)
    rates = [{"time": t0 + 60 * i, "open": 0.85123 + i * 1e-5, "high": 0.8514, "low": 0.851, "close": 0.85125,
              "tick_volume": 40 + i, "real_volume": 0, "spread": 3} for i in range(3)]
    path = tmp_path / file_name("EURGBP", "M1", rates)
    assert path.name == "EURGBP_M1_mt5_2026-07_2026-07.csv.gz"
    write(path, export_text(rates, 5))
    with gzip.open(path, "rt") as f:
        assert f.readline().startswith("<DATE>\t<TIME>\t<OPEN>")
    df = datapipe.read_mt5_csv(path)
    assert len(df) == 3
    assert str(df.index[0]) == "2026-07-31 10:00:00"
    assert df["open"].iloc[1] == 0.85124 and df["volume"].tolist() == [40, 41, 42] and df["spread"].iloc[0] == 3
