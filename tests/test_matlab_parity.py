import io
import zipfile

import numpy as np
import pandas as pd
from scipy.io import loadmat


def test_all_four_methods_match_archived_matlab_to_one_decimal(root):
    methods = {
        "ar1": ("AR1_BC_forecast.mat", "AR1_BC_forecast"),
        "me": ("ME_BC_with_validation_forecast.mat", "ME_BC_with_validation_forecast"),
        "sd_ar1": ("SD_AR1_BC_forecast.mat", "SD_AR1_BC_forecast"),
        "sd_me": ("SD_ME_BC_forecast.mat", "SD_ME_BC_forecast"),
    }
    corrections = pd.read_csv(root / "data" / "processed" / "corrections.csv", dtype={"release_id": str})
    periods = [f"{year}H{half}" for year in range(1999, 2026) for half in (1, 2)]
    with zipfile.ZipFile(root / "SeongLee2025_replication.zip") as archive:
        for method, (filename, variable) in methods.items():
            matlab = loadmat(io.BytesIO(archive.read(f"SeongLee2025_replication/save/{filename}")))[variable]
            compared = 0
            for index, period in enumerate(periods):
                if period > "2023H2":
                    continue
                for horizon in range(4):
                    value = corrections[
                        (corrections.target_period == period)
                        & (corrections.horizon_quarters == horizon)
                        & (corrections.method == method)
                    ].corrected_forecast
                    if len(value) and np.isfinite(value.iloc[-1]) and np.isfinite(matlab[index, horizon]):
                        assert value.iloc[-1] == matlab[index, horizon]
                        compared += 1
            assert compared >= 75
