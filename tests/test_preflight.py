from datetime import date
from types import SimpleNamespace

import pandas as pd

from quant_research_engine.data.catalog import FactorFieldRequest
from quant_research_engine.preflight import PreflightRequest, PreflightRunner
from quant_research_engine.strategies.missing_factor import extract_missing_factors


class FakePreflightStore:
    factor_engine = object()

    def table_exists(self, table_name, *, engine=None):
        return table_name in {"factors.stock_daily_momentum_close", "public.stock_daily"}

    def get_table_columns(self, table_name, *, engine=None):
        if table_name == "factors.stock_daily_momentum_close":
            return ["ts_code", "trade_date", "rsi_2"]
        if table_name == "public.stock_daily":
            return ["ts_code", "trade_date", "close"]
        return []

    def load_daily_bars(self, ts_codes, start, end, fields=None, limit=None):
        return pd.DataFrame(
            {
                "ts_code": ["000001.SZ", "000001.SZ", "000002.SZ"],
                "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-05"]),
                "open": [10.0, 10.5, 20.0],
                "close": [10.5, 10.8, 20.5],
                "amount": [500.0, 1000.0, 10.0],
            }
        )

    def load_factor_history(self, ts_codes, field_requests, start, end):
        return pd.DataFrame(
            {
                "ts_code": ["000001.SZ", "000001.SZ", "000002.SZ"],
                "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-05"]),
                "rsi_2": [8.0, None, 12.0],
            }
        )

    def load_security_metadata(self, ts_codes=None, *, benchmark_code=None, as_of=None):
        return pd.DataFrame(
            {
                "ts_code": ["000001.SZ", "000002.SZ"],
                "list_date": pd.to_datetime(["1991-04-03", "2026-01-01"]),
                "board": ["main_board", "main_board"],
                "is_st": [False, True],
                "is_risk_warning": [False, False],
                "is_suspended": [False, True],
            }
        )

    def load_benchmark_bars(self, table_name, ts_codes, start, end, fields, limit=None):
        assert table_name == "public.stock_daily"
        assert ts_codes == ["000002.SZ"]
        assert fields == ["close"]
        return pd.DataFrame(
            {
                "ts_code": ["000002.SZ", "000002.SZ"],
                "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05"]),
                "close": [20.0, 20.5],
            }
        )


def test_preflight_runner_reports_market_factor_join_metadata_and_benchmark():
    request = PreflightRequest(
        ts_codes=["000001.SZ", "000002.SZ", "600000.SH"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[FactorFieldRequest.from_target("rsi_2", "factors.stock_daily_momentum_close.rsi_2")],
        benchmark_table="public.stock_daily",
        benchmark_code="000002.SZ",
        benchmark_value_column="close",
    )

    report = PreflightRunner(FakePreflightStore()).run(request)

    assert report.status == "warning"
    assert report.market_rows == 3
    assert report.latest_market_date == "2026-01-05"
    assert report.missing_symbols == ["600000.SH"]
    assert report.factor_coverages["rsi_2"].non_null_rows == 2
    assert report.factor_coverages["rsi_2"].coverage_ratio == 2 / 3
    assert report.joined_rows == 3
    assert report.join_coverage_ratio == 1.0
    assert report.metadata_rows == 2
    assert report.benchmark_rows == 2
    assert report.benchmark_non_null_rows == 2
    assert any(check.name == "symbol_coverage" and check.status == "warning" for check in report.checks)


def test_preflight_universe_diagnostics_with_passthrough_metadata_columns():
    class FakeStoreWithPassthroughMetadata:
        factor_engine = object()

        def table_exists(self, table_name, *, engine=None):
            return table_name in {"factors.stock_daily_momentum_close", "public.stock_daily"}

        def get_table_columns(self, table_name, *, engine=None):
            if table_name == "factors.stock_daily_momentum_close":
                return ["ts_code", "trade_date", "rsi_2"]
            if table_name == "public.stock_daily":
                return ["ts_code", "trade_date", "close"]
            return []

        def load_daily_bars(self, ts_codes, start, end, fields=None, limit=None):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ", "000001.SZ", "000002.SZ"],
                    "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-05"]),
                    "open": [10.0, 10.5, 20.0],
                    "close": [10.5, 10.8, 20.5],
                    "amount": [500.0, 1000.0, 10.0],
                }
            )

        def load_factor_history(self, ts_codes, field_requests, start, end):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ", "000001.SZ", "000002.SZ"],
                    "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-05"]),
                    "rsi_2": [8.0, None, 12.0],
                }
            )

        def load_security_metadata(self, ts_codes=None, *, benchmark_code=None, as_of=None):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ", "000002.SZ"],
                    "list_date": pd.to_datetime(["1991-04-03", "2026-01-01"]),
                    "board": ["main_board", "main_board"],
                    "is_st": [False, True],
                    "is_risk_warning": [False, False],
                    "is_suspended": [False, True],
                    "industry": ["Banking", "Tech"],
                    "sector": ["Finance", "IT"],
                }
            )

    request = PreflightRequest(
        ts_codes=["000001.SZ", "000002.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close", "amount"],
        factor_fields=[],
        min_listing_days=120,
        exclude_st=True,
        exclude_suspended=True,
        exclude_risk_warning=True,
    )

    report = PreflightRunner(FakeStoreWithPassthroughMetadata()).run(request)

    # Universe diagnostics must still work correctly with extra metadata columns
    assert report.status == "warning"
    assert report.universe_total_symbols == 2
    assert report.universe_eligible_symbols == ["000001.SZ"]
    assert report.universe_excluded_symbols["st"] == ["000002.SZ"]
    assert report.universe_excluded_symbols["suspended"] == ["000002.SZ"]


def test_preflight_runner_reports_universe_filter_diagnostics():
    request = PreflightRequest(
        ts_codes=["000001.SZ", "000002.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close", "amount"],
        factor_fields=[],
        min_listing_days=120,
        min_amount=100.0,
        exclude_st=True,
        exclude_suspended=True,
        exclude_risk_warning=True,
    )

    report = PreflightRunner(FakePreflightStore()).run(request)

    assert report.status == "warning"
    assert report.universe_total_symbols == 2
    assert report.universe_eligible_symbols == ["000001.SZ"]
    assert report.universe_excluded_symbols["new_listing"] == ["000002.SZ"]
    assert report.universe_excluded_symbols["st"] == ["000002.SZ"]
    assert report.universe_excluded_symbols["suspended"] == ["000002.SZ"]
    assert report.universe_excluded_symbols["low_amount"] == ["000002.SZ"]
    assert any(check.name == "universe" and check.status == "warning" for check in report.checks)


def test_preflight_threads_benchmark_code_to_load_security_metadata():
    captured_benchmark_code = []

    class FakeStoreWithBenchmarkCapture:
        factor_engine = object()

        def table_exists(self, table_name, *, engine=None):
            return True

        def get_table_columns(self, table_name, *, engine=None):
            return ["ts_code", "trade_date", "close"]

        def load_daily_bars(self, ts_codes, start, end, fields=None, limit=None):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ", "000001.SZ"],
                    "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05"]),
                    "open": [10.0, 10.5],
                    "close": [10.5, 10.8],
                    "amount": [500.0, 1000.0],
                }
            )

        def load_factor_history(self, ts_codes, field_requests, start, end):
            return pd.DataFrame()

        def load_security_metadata(self, ts_codes=None, *, benchmark_code=None, as_of=None):
            captured_benchmark_code.append(benchmark_code)
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ"],
                    "list_date": pd.to_datetime(["1991-04-03"]),
                    "board": ["main_board"],
                    "is_st": [False],
                    "is_risk_warning": [False],
                    "is_suspended": [False],
                }
            )

        def load_benchmark_bars(self, table_name, ts_codes, start, end, fields, limit=None):
            return pd.DataFrame()

    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[],
        benchmark_code="000300.SH",
    )

    PreflightRunner(FakeStoreWithBenchmarkCapture()).run(request)
    assert captured_benchmark_code == ["000300.SH"]


def test_preflight_benchmark_code_none_when_not_provided():
    captured_benchmark_code = []

    class FakeStoreWithBenchmarkCapture:
        factor_engine = object()

        def table_exists(self, table_name, *, engine=None):
            return True

        def get_table_columns(self, table_name, *, engine=None):
            return ["ts_code", "trade_date", "close"]

        def load_daily_bars(self, ts_codes, start, end, fields=None, limit=None):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ", "000001.SZ"],
                    "trade_date": pd.to_datetime(["2026-01-02", "2026-01-05"]),
                    "open": [10.0, 10.5],
                    "close": [10.5, 10.8],
                    "amount": [500.0, 1000.0],
                }
            )

        def load_factor_history(self, ts_codes, field_requests, start, end):
            return pd.DataFrame()

        def load_security_metadata(self, ts_codes=None, *, benchmark_code=None, as_of=None):
            captured_benchmark_code.append(benchmark_code)
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ"],
                    "list_date": pd.to_datetime(["1991-04-03"]),
                    "board": ["main_board"],
                    "is_st": [False],
                    "is_risk_warning": [False],
                    "is_suspended": [False],
                }
            )

        def load_benchmark_bars(self, table_name, ts_codes, start, end, fields, limit=None):
            return pd.DataFrame()

    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[],
    )

    PreflightRunner(FakeStoreWithBenchmarkCapture()).run(request)
    assert captured_benchmark_code == [None]


def test_preflight_threads_metadata_as_of_to_load_security_metadata():
    captured_as_of = []

    class FakeStoreWithAsOfCapture:
        factor_engine = object()

        def table_exists(self, table_name, *, engine=None):
            return True

        def get_table_columns(self, table_name, *, engine=None):
            return ["ts_code", "trade_date", "close"]

        def load_daily_bars(self, ts_codes, start, end, fields=None, limit=None):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ"],
                    "trade_date": pd.to_datetime(["2026-01-05"]),
                    "open": [10.0],
                    "close": [10.5],
                    "amount": [500.0],
                }
            )

        def load_factor_history(self, ts_codes, field_requests, start, end):
            return pd.DataFrame()

        def load_security_metadata(self, ts_codes=None, *, benchmark_code=None, as_of=None):
            captured_as_of.append(as_of)
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ"],
                    "list_date": pd.to_datetime(["1991-04-03"]),
                    "board": ["main_board"],
                    "is_st": [False],
                    "is_risk_warning": [False],
                    "is_suspended": [False],
                }
            )

    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[],
        metadata_as_of=date(2025, 12, 31),
    )

    PreflightRunner(FakeStoreWithAsOfCapture()).run(request)
    assert captured_as_of == [date(2025, 12, 31)]


def test_preflight_metadata_as_of_none_when_omitted():
    captured_as_of = []

    class FakeStoreWithAsOfCapture:
        factor_engine = object()

        def table_exists(self, table_name, *, engine=None):
            return True

        def get_table_columns(self, table_name, *, engine=None):
            return ["ts_code", "trade_date", "close"]

        def load_daily_bars(self, ts_codes, start, end, fields=None, limit=None):
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ"],
                    "trade_date": pd.to_datetime(["2026-01-05"]),
                    "open": [10.0],
                    "close": [10.5],
                    "amount": [500.0],
                }
            )

        def load_factor_history(self, ts_codes, field_requests, start, end):
            return pd.DataFrame()

        def load_security_metadata(self, ts_codes=None, *, benchmark_code=None, as_of=None):
            captured_as_of.append(as_of)
            return pd.DataFrame(
                {
                    "ts_code": ["000001.SZ"],
                    "list_date": pd.to_datetime(["1991-04-03"]),
                    "board": ["main_board"],
                    "is_st": [False],
                    "is_risk_warning": [False],
                    "is_suspended": [False],
                }
            )

    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[],
    )

    PreflightRunner(FakeStoreWithAsOfCapture()).run(request)
    assert captured_as_of == [None]



class TrackingFakePreflightStore(FakePreflightStore):
    def __init__(self):
        self.loaded_field_requests: list = []

    def load_factor_history(self, ts_codes, field_requests, start, end):
        self.loaded_field_requests = list(field_requests)
        return super().load_factor_history(ts_codes, field_requests, start, end)


def test_preflight_missing_factor_column_completes_with_handoff():
    store = TrackingFakePreflightStore()
    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[
            FactorFieldRequest.from_target("rsi_2", "factors.stock_daily_momentum_close.rsi_2"),
            FactorFieldRequest.from_target("sma_99", "factors.stock_daily_momentum_close.sma_99"),
        ],
    )
    report = PreflightRunner(store).run(request)

    assert report.status == "error"
    schema_errors = [c for c in report.checks if c.name == "factor_schema:sma_99"]
    assert schema_errors and schema_errors[0].status == "error"
    # only schema-valid factors are loaded (no UndefinedColumn crash)
    assert [f.logical_name for f in store.loaded_field_requests] == ["rsi_2"]
    # missing-factor handoff works end-to-end (M8.3 contract)
    spec = SimpleNamespace(name="test_strategy", factor_fields=request.factor_fields)
    missing = extract_missing_factors(report, spec, request)
    assert [r.alias for r in missing] == ["sma_99"]
    assert missing[0].expected_column == "sma_99"
    assert missing[0].required is True


def test_preflight_missing_factor_table_completes_with_handoff():
    store = TrackingFakePreflightStore()
    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[
            FactorFieldRequest.from_target("atr_10", "factors.stock_daily_volatility_close.atr_10"),
        ],
    )
    report = PreflightRunner(store).run(request)

    assert report.status == "error"
    assert store.loaded_field_requests == []
    spec = SimpleNamespace(name="test_strategy", factor_fields=request.factor_fields)
    missing = extract_missing_factors(report, spec, request)
    assert [r.alias for r in missing] == ["atr_10"]
    assert missing[0].expected_table == "factors.stock_daily_volatility_close"


def test_preflight_available_factors_path_unchanged():
    store = TrackingFakePreflightStore()
    request = PreflightRequest(
        ts_codes=["000001.SZ"],
        start=date(2026, 1, 2),
        end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[FactorFieldRequest.from_target("rsi_2", "factors.stock_daily_momentum_close.rsi_2")],
    )
    report = PreflightRunner(store).run(request)

    assert [f.logical_name for f in store.loaded_field_requests] == ["rsi_2"]
    assert report.factor_coverages["rsi_2"].non_null_rows == 2


def test_preflight_carries_reusable_research_frame_without_serializing_it():
    request = PreflightRequest(
        ts_codes=["000001.SZ", "000002.SZ"],
        start=date(2026, 1, 2), end=date(2026, 1, 5),
        market_fields=["open", "close"],
        factor_fields=[FactorFieldRequest.from_target("rsi_2", "factors.stock_daily_momentum_close.rsi_2")],
        include_metadata=False,
    )
    report = PreflightRunner(FakePreflightStore()).run(request)
    frame = report._research_frame
    assert len(frame) == 3
    assert list(frame.columns) == ["ts_code", "trade_date", "open", "close", "amount", "rsi_2"]
    assert "_research_frame" not in report.to_dict()
