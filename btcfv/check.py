import sys
from pathlib import Path
import pandas as pd

EXPECTED_PER_DAY = 288  # 1 snapshot every 5 mins , 12 snaps per hour, 288 in a day.
GAP_MINUTES = 7


def load(venue: str, day: str, folder: str = "data/raw") -> pd.DataFrame:
    path = Path(f"{folder}/{venue}/{day}.parquet")
    if path.exists():
        df = pd.read_parquet(path)
        return df
    return pd.DataFrame()


def snapshot_times(df: pd.DataFrame) -> pd.Series:
    ts = df["ts"]
    ts_new = ts.drop_duplicates()
    return ts_new.sort_values().reset_index(drop=True)


def find_gaps(times: pd.Series) -> list[tuple]:
    """Every pause longer than GAP_MINUTES, as (start, end, minutes)."""
    rows = []
    prev_snap = times.diff()
    prev_snap_min = prev_snap.dt.total_seconds() / 60
    for i in prev_snap_min[prev_snap_min > GAP_MINUTES].index:
        rows.append((times[i - 1], times[i], prev_snap_min[i]))
    return rows


def off_grid(times: pd.Series) -> pd.Series:
    """Timestamps that are NOT on a :x0 / :x5 mark (restarts, first start)."""
    return times[(times.dt.minute % 5 != 0) | (times.dt.second > 5)]


def rows_per_snapshot(df: pd.DataFrame) -> tuple[int, int]:
    """(min, max) number of rows in one snapshot."""
    rows = df.groupby("ts").size()
    return (int(rows.min()), int(rows.max()))


def only_in_one(poly_times: pd.Series, dbit_times: pd.Series) -> tuple[set, set]:
    """(timestamps only in Polymarket, timestamps only in Deribit)."""
    p = set(poly_times)
    d = set(dbit_times)
    return (p - d, d - p)


def book_problems(poly: pd.DataFrame) -> dict:
    """Polymarket only: counts of crossed books, missing bids, missing asks."""
    return {
        "crossed": int((poly["bid"] >= poly["ask"]).sum()),
        "missing_bid": int(poly["bid"].isna().sum()),
        "missing_ask": int(poly["ask"].isna().sum()),
    }


# ---------- putting it together ----------


def report(day: str, folder: str = "data/raw") -> None:
    """Load both venues for one day, run every check, print a readable report."""
    poly = load("poly", day, folder)
    dbit = load("dbit", day, folder)
    for venue, df in [("poly", poly), ("dbit", dbit)]:
        if df.empty:
            print(f"{venue}: no data")
            continue  # skip to the next venue
        times = snapshot_times(df)
        print(f"{venue} : {len(times)} VS  {EXPECTED_PER_DAY}")
        print(f"{venue} :{rows_per_snapshot(df)}")
        print(f"{venue} : {find_gaps(times)}")
        print(f"{venue} :{off_grid(times)}")
    if not (poly.empty) and not (dbit.empty):
        only_poly, only_dbit = only_in_one(snapshot_times(poly), snapshot_times(dbit))
        print(f"only in poly: {len(only_poly)} timestamps")
        print(f"only in dbit: {len(only_dbit)} timestamps")
    if not poly.empty:
        print(f"poly books: {book_problems(poly)}")


if __name__ == "__main__":
    day = sys.argv[1]
    folder = sys.argv[2] if len(sys.argv) > 2 else "data/raw"
    report(day, folder)
