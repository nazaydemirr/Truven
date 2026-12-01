from time import perf_counter

from app.services.data_engine import parse_csv


def test_csv_parse_of_ten_thousand_rows_stays_within_mvp_smoke_budget():
    content = ("record_id,value\n" + "\n".join(f"r{index},{index}" for index in range(10_000))).encode()

    started = perf_counter()
    dataset = parse_csv("benchmark.csv", content, "ws_benchmark")
    elapsed = perf_counter() - started

    assert len(dataset.rows) == 10_000
    assert elapsed < 4.0
