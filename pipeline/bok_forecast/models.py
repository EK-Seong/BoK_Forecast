from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .schema import actual_available_date, inflation_target, period_order, release_date

METHODS = ("ar1", "me", "sd_ar1", "sd_me")
MODEL_VERSION = "seong-lee-2025-replication-exact-v1"


@dataclass(frozen=True)
class Estimate:
    value: float | None
    adjustment: float | None
    observations: int
    window: int | None = None


def _actual_map(actuals: pd.DataFrame, column: str = "actual_latest") -> dict[str, float]:
    clean = actuals.dropna(subset=[column])
    return {str(row.target_period): float(getattr(row, column)) for row in clean.itertuples()}


def _rows_with_errors(
    forecasts: pd.DataFrame,
    actuals: dict[str, float],
    horizon: int,
    as_of: str,
) -> pd.DataFrame:
    origin = release_date(as_of)
    rows = forecasts[forecasts["horizon_quarters"] == horizon].copy()
    rows["actual"] = rows["target_period"].map(actuals)
    rows["actual_available"] = rows["target_period"].map(
        lambda period: pd.Timestamp(year=int(period[:4]) + (1 if period.endswith("H2") else 0), month=1 if period.endswith("H2") else 7, day=1)
    )
    rows = rows[(rows["actual_available"] < pd.Timestamp(origin)) & rows["actual"].notna()]
    rows["error"] = rows["actual"] - rows["bok_forecast"]
    rows.sort_values(["period_order", "release_id"], inplace=True)
    rows.drop_duplicates("target_period", keep="last", inplace=True)
    return rows


def _history(
    cache: dict[tuple[int, str], pd.DataFrame],
    forecasts: pd.DataFrame,
    actuals: dict[str, float],
    horizon: int,
    as_of: str,
) -> pd.DataFrame:
    key = (horizon, as_of)
    if key not in cache:
        cache[key] = _rows_with_errors(forecasts, actuals, horizon, as_of)
    return cache[key]


def _state_for_origin(target_period: str, horizon: int, actuals: dict[str, float]) -> float | None:
    lag = 1 if horizon < 2 else 2
    wanted = period_order(target_period) - lag
    for period, actual in actuals.items():
        if period_order(period) == wanted:
            return float(actual <= inflation_target(period))
    return None


def _ar1(
    row: pd.Series,
    forecasts: pd.DataFrame,
    actuals: dict[str, float],
    state_dependent: bool,
    cache: dict[tuple[int, str], pd.DataFrame],
) -> Estimate:
    history = _history(cache, forecasts, actuals, int(row.horizon_quarters), str(row.release_id))
    if history.empty:
        return Estimate(None, None, 0)
    indexed = {int(item.period_order): item for item in history.itertuples()}
    pairs: list[tuple[float, float, float]] = []
    for order, current in indexed.items():
        previous = indexed.get(order - 1)
        if previous is None:
            continue
        state = float(previous.actual <= inflation_target(previous.target_period))
        pairs.append((float(current.error), float(previous.error), state))
    pairs = pairs[-50:]
    if not pairs:
        return Estimate(None, None, 0)
    latest = history.iloc[-1]
    latest_error = float(latest.error)
    if state_dependent:
        x = np.array([[lag, lag * state] for _, lag, state in pairs], dtype=float)
        y = np.array([current for current, _, _ in pairs], dtype=float)
        if np.linalg.matrix_rank(x) < 2:
            return Estimate(None, None, len(pairs))
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        current_state = _state_for_origin(str(row.target_period), int(row.horizon_quarters), actuals)
        if current_state is None:
            return Estimate(None, None, len(pairs))
        predicted_error = latest_error * (float(beta[0]) + float(beta[1]) * current_state)
    else:
        x = np.array([lag for _, lag, _ in pairs], dtype=float)
        y = np.array([current for current, _, _ in pairs], dtype=float)
        denominator = float(x @ x)
        if denominator == 0:
            return Estimate(None, None, len(pairs))
        predicted_error = latest_error * float((x @ y) / denominator)
    value = round(float(row.bok_forecast) + predicted_error, 1)
    return Estimate(value, round(value - float(row.bok_forecast), 6), len(pairs), 50)


def _mean_adjustment(
    row: pd.Series,
    forecasts: pd.DataFrame,
    actuals: dict[str, float],
    window: int,
    cache: dict[tuple[int, str], pd.DataFrame],
) -> float | None:
    history = _history(cache, forecasts, actuals, int(row.horizon_quarters), str(row.release_id))
    if history.empty:
        return None
    return float(history.tail(window)["error"].mean())


def _me(
    row: pd.Series,
    forecasts: pd.DataFrame,
    actuals: dict[str, float],
    cache: dict[tuple[int, str], pd.DataFrame],
) -> Estimate:
    horizon = int(row.horizon_quarters)
    release_id = str(row.release_id)
    origin = pd.Timestamp(release_date(release_id))
    history = _history(cache, forecasts, actuals, horizon, release_id)
    if history.empty:
        return Estimate(None, None, 0)
    validation = forecasts[
        (forecasts["horizon_quarters"] == horizon)
        & (forecasts["release_id"].astype(str) < release_id)
    ].copy()
    validation["actual"] = validation["target_period"].map(actuals)
    validation["actual_available"] = validation["target_period"].map(
        lambda period: pd.Timestamp(
            year=int(period[:4]) + (1 if period.endswith("H2") else 0),
            month=1 if period.endswith("H2") else 7,
            day=1,
        )
    )
    validation = validation[
        validation["actual"].notna() & (validation["actual_available"] < origin)
    ]
    errors_by_window: dict[int, list[float]] = {window: [] for window in range(1, 51)}
    for candidate in validation.itertuples(index=False):
        candidate_history = _history(
            cache, forecasts, actuals, horizon, str(candidate.release_id)
        )
        history_errors = candidate_history["error"].to_numpy(dtype=float)
        for window in range(1, min(50, len(history_errors)) + 1):
            adjustment = float(history_errors[-window:].mean())
            corrected = float(candidate.bok_forecast) + adjustment
            errors_by_window[window].append(float(candidate.actual) - corrected)
    scores = [
        (float(np.mean(np.square(errors))), window)
        for window, errors in errors_by_window.items()
        if errors
    ]
    window = min(scores)[1] if scores else min(50, len(history))
    adjustment = _mean_adjustment(row, forecasts, actuals, window, cache)
    if adjustment is None:
        return Estimate(None, None, len(history), window)
    value = round(float(row.bok_forecast) + adjustment, 1)
    return Estimate(value, round(value - float(row.bok_forecast), 6), len(history), window)


def _sd_me(
    row: pd.Series,
    forecasts: pd.DataFrame,
    actuals: dict[str, float],
    cache: dict[tuple[int, str], pd.DataFrame],
) -> Estimate:
    history = _history(
        cache, forecasts, actuals, int(row.horizon_quarters), str(row.release_id)
    ).tail(50)
    if history.empty:
        return Estimate(None, None, 0)
    samples: list[tuple[float, float]] = []
    for candidate in history.itertuples():
        state = _state_for_origin(candidate.target_period, int(row.horizon_quarters), actuals)
        if state is not None:
            samples.append((float(candidate.error), state))
    if len(samples) < 2 or len({state for _, state in samples}) < 2:
        return Estimate(None, None, len(samples))
    x = np.array([[1.0, state] for _, state in samples])
    y = np.array([error for error, _ in samples])
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    current_state = _state_for_origin(str(row.target_period), int(row.horizon_quarters), actuals)
    if current_state is None:
        return Estimate(None, None, len(samples))
    adjustment = float(beta[0] + beta[1] * current_state)
    value = round(float(row.bok_forecast) + adjustment, 1)
    return Estimate(value, round(value - float(row.bok_forecast), 6), len(samples), 50)


def _period_from_order(order: int) -> str:
    year, remainder = divmod(order, 2)
    return f"{year}H{remainder + 1}"


def _matlab_round1(value: float) -> float:
    """Match MATLAB round(x, 1), including negative half-way values."""
    return float(np.sign(value) * np.floor(abs(value) * 10.0 + 0.5 + 1e-12) / 10.0)


def _matrix_estimates(
    forecasts: pd.DataFrame, actuals_frame: pd.DataFrame
) -> dict[tuple[str, int, str], Estimate]:
    """Reproduce the paper's target-period matrices without future leakage.

    The replication code indexes half-years by target period, uses information
    through t-u (u=1 for h=0/1 and u=2 for h=2/3), and stores errors as
    BOK-minus-actual.  Keeping that indexing here also makes parity tests against
    the archived MATLAB matrices direct and auditable.
    """
    actual_map = _actual_map(actuals_frame)
    orders = forecasts["period_order"].astype(int)
    minimum = min(int(orders.min()), *(period_order(period) for period in actual_map))
    maximum = int(orders.max())
    periods = [_period_from_order(order) for order in range(minimum, maximum + 1)]
    n = len(periods)
    actual = np.array([actual_map.get(period, np.nan) for period in periods], dtype=float)
    targets = np.array([inflation_target(period) for period in periods], dtype=float)
    lookup = {
        (int(row.period_order), int(row.horizon_quarters)): float(row.bok_forecast)
        for row in forecasts.sort_values("release_id").itertuples(index=False)
        if int(row.horizon_quarters) in {0, 1, 2, 3}
    }
    results: dict[tuple[str, int, str], Estimate] = {}

    for horizon in range(4):
        u = 1 if horizon < 2 else 2
        forecast = np.array(
            [lookup.get((minimum + index, horizon), np.nan) for index in range(n)], dtype=float
        )
        # The archived ME validation driver passes cpi1 as the h=0 forecast
        # vector (while retaining h=0 errors in W0). Preserve that published
        # replication behavior so the Python output is cell-for-cell auditable.
        me_forecast = (
            np.array(
                [lookup.get((minimum + index, 1), np.nan) for index in range(n)], dtype=float
            )
            if horizon == 0
            else forecast
        )
        matlab_error = forecast - actual
        state = np.full(n, np.nan)
        state[:u] = 0.0  # MATLAB comparisons involving the leading lagmatrix NaNs are false.
        for index in range(u, n):
            if np.isfinite(actual[index - u]):
                state[index] = float(actual[index - u] <= targets[index - u])

        me_all = np.full((n, 50), np.nan)
        for index in range(n):
            if not np.isfinite(me_forecast[index]):
                continue
            cutoff = index - u
            history = matlab_error[: cutoff + 1]
            history = history[np.isfinite(history)]
            if not len(history):
                continue
            for window in range(1, 51):
                estimate = float(history[-window:].mean())
                me_all[index, window - 1] = _matlab_round1(me_forecast[index] - estimate)

        for index, period in enumerate(periods):
            if not np.isfinite(forecast[index]):
                continue
            cutoff = index - u
            raw_history = np.flatnonzero(
                np.isfinite(matlab_error) & (np.arange(n) <= cutoff)
            )

            # AR(1), no constant. MATLAB's w=50 uses w-1=49 error pairs.
            pair_indices = np.array(
                [
                    candidate
                    for candidate in range(1, cutoff + 1)
                    if np.isfinite(matlab_error[candidate])
                    and np.isfinite(matlab_error[candidate - 1])
                ],
                dtype=int,
            )
            if len(pair_indices) and len(raw_history):
                selected = pair_indices[-49:]
                x = matlab_error[selected - 1]
                y = matlab_error[selected]
                denominator = float(x @ x)
                if denominator:
                    alpha = float((x @ y) / denominator)
                    prediction = float(matlab_error[raw_history[-1]] * alpha)
                    corrected = _matlab_round1(forecast[index] - prediction)
                    results[(period, horizon, "ar1")] = Estimate(
                        corrected, round(corrected - forecast[index], 6), len(selected), 50
                    )

            # Validation-selected mean error, windows 1...50.
            if cutoff >= 1 and np.isfinite(me_all[index]).any():
                scores: list[tuple[float, int]] = []
                for window in range(50):
                    candidates = me_all[: cutoff + 1, window]
                    mask = np.isfinite(candidates) & np.isfinite(actual[: cutoff + 1])
                    if mask.any():
                        mse = float(np.mean(np.square(candidates[mask] - actual[: cutoff + 1][mask])))
                        scores.append((mse, window + 1))
                if scores:
                    best_window = min(scores)[1]
                    corrected = float(me_all[index, best_window - 1])
                    results[(period, horizon, "me")] = Estimate(
                        corrected,
                        round(corrected - forecast[index], 6),
                        len(raw_history),
                        best_window,
                    )

            # State-dependent AR(1). State is attached to the current error
            # row in W, while projection uses the latest observable error's state.
            sd_pair_indices = np.array(
                [candidate for candidate in pair_indices if np.isfinite(state[candidate])],
                dtype=int,
            )
            if len(sd_pair_indices) and len(raw_history):
                selected = sd_pair_indices[-49:]
                lag = matlab_error[selected - 1]
                x = np.column_stack([lag, lag * state[selected]])
                y = matlab_error[selected]
                beta = np.linalg.lstsq(x, y, rcond=None)[0]
                latest = int(raw_history[-1])
                if np.isfinite(state[latest]):
                    prediction = float(matlab_error[latest] * (beta[0] + beta[1] * state[latest]))
                    corrected = _matlab_round1(forecast[index] - prediction)
                    results[(period, horizon, "sd_ar1")] = Estimate(
                        corrected, round(corrected - forecast[index], 6), len(selected), 50
                    )

            # State-dependent mean error, last 50 observable (error, state) rows.
            sd_indices = np.array(
                [
                    candidate
                    for candidate in range(cutoff + 1)
                    if np.isfinite(matlab_error[candidate]) and np.isfinite(state[candidate])
                ],
                dtype=int,
            )
            if len(sd_indices) and np.isfinite(state[index]):
                selected = sd_indices[-50:]
                x = np.column_stack([np.ones(len(selected)), state[selected]])
                beta = np.linalg.lstsq(x, matlab_error[selected], rcond=None)[0]
                prediction = float(beta[0] + beta[1] * state[index])
                corrected = _matlab_round1(forecast[index] - prediction)
                results[(period, horizon, "sd_me")] = Estimate(
                    corrected, round(corrected - forecast[index], 6), len(selected), 50
                )
    return results


def compute_corrections(forecasts: pd.DataFrame, actuals_frame: pd.DataFrame) -> pd.DataFrame:
    estimates = _matrix_estimates(forecasts, actuals_frame)
    rows: list[dict[str, object]] = []
    ordered = forecasts.sort_values(["release_id", "target_period"]).copy()
    for _, row in ordered.iterrows():
        if int(row.horizon_quarters) not in {0, 1, 2, 3}:
            continue
        for method in METHODS:
            estimate = estimates.get(
                (str(row.target_period), int(row.horizon_quarters), method),
                Estimate(None, None, 0),
            )
            rows.append(
                {
                    "release_id": str(row.release_id),
                    "target_period": row.target_period,
                    "period_order": int(row.period_order),
                    "horizon_quarters": int(row.horizon_quarters),
                    "method": method,
                    "bok_forecast": float(row.bok_forecast),
                    "corrected_forecast": estimate.value,
                    "adjustment": estimate.adjustment,
                    "training_observations": estimate.observations,
                    "selected_window": estimate.window,
                    "model_version": MODEL_VERSION,
                }
            )
    corrections = pd.DataFrame(rows)
    # Keep every original vintage in the explorer, but score at most one
    # pre-realization issue for each target/horizon, shared by all methods.
    keys = ["target_period", "horizon_quarters"]
    issue = keys + ["release_id"]
    eligible = corrections[
        (corrections.release_id.map(release_date) < corrections.target_period.map(actual_available_date))
        & corrections.corrected_forecast.notna()
    ]
    counts = eligible.groupby(issue, as_index=False)["method"].nunique()
    shared = counts[counts.method == len(METHODS)].sort_values("release_id").drop_duplicates(keys, keep="last")
    corrections["in_common_sample"] = pd.MultiIndex.from_frame(corrections[issue]).isin(
        pd.MultiIndex.from_frame(shared[issue])
    )
    return corrections


def compute_performance(
    forecasts: pd.DataFrame,
    corrections: pd.DataFrame,
    actuals_frame: pd.DataFrame,
    start_period: str = "2012H1",
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    start_order = period_order(start_period)
    vintages = [("actual_latest", "historical_latest")]
    if "actual_first_release" in actuals_frame:
        vintages.append(("actual_first_release", "first_release"))
    for actual_column, vintage_type in vintages:
        actuals = _actual_map(actuals_frame, actual_column)
        source = corrections[corrections["in_common_sample"]].copy()
        source["actual"] = source["target_period"].map(actuals)
        source = source[(source["period_order"] >= start_order) & source["actual"].notna()]
        for (horizon, method), group in source.groupby(["horizon_quarters", "method"]):
            group = group.dropna(subset=["corrected_forecast"]).sort_values("period_order")
            if group.empty:
                continue
            for index in range(len(group)):
                sample = group.iloc[: index + 1]
                corrected_error = sample["actual"] - sample["corrected_forecast"]
                bok_error = sample["actual"] - sample["bok_forecast"]
                rmse = float(np.sqrt(np.mean(np.square(corrected_error))))
                bok_rmse = float(np.sqrt(np.mean(np.square(bok_error))))
                rows.append(
                    {
                        "evaluation_end": sample.iloc[-1]["target_period"],
                        "horizon_quarters": int(horizon),
                        "method": method,
                        "n": len(sample),
                        "rmse": round(rmse, 6),
                        "mae": round(float(np.mean(np.abs(corrected_error))), 6),
                        "mean_error": round(float(np.mean(corrected_error)), 6),
                        "bok_rmse": round(bok_rmse, 6),
                        "rrmsfe": round(rmse / bok_rmse, 6) if bok_rmse else pd.NA,
                        "vintage_type": vintage_type,
                    }
                )
    return pd.DataFrame(rows)
