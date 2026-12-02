"""
Gate 3 (E2): Leakage-Controlled Telemetry Normalization & Calibration.

Fits robust statistics exclusively on BENIGN records in the TRAIN partition,
then freezes parameters before transforming calibration or test partitions.
Supports:
  - one_sided_anomaly: higher raw value -> lower trust (typical benign = 1.0)
  - two_sided_log: extreme low or high log1p(x) relative to benign median -> lower trust
  - binary_compliance: deterministic compliance map
  - missing: returns None (handled as vacuous mass m(Theta)=1.0, never benign/malicious)
"""

import math
from typing import Dict, Tuple, Optional
import numpy as np
import pandas as pd


class TelemetryNormalizer:
    def __init__(self, feature_specs: Dict[str, str]):
        """
        feature_specs: {col_name: mode} where mode in
          {'one_sided_anomaly', 'two_sided_log', 'binary_compliance'}
        """
        self.feature_specs = feature_specs
        self.stats: Dict[str, Tuple[float, float, float]] = {}  # (median, mad, q95)
        self.fitted = False

    def fit(self, df_train_benign: pd.DataFrame) -> "TelemetryNormalizer":
        if len(df_train_benign) == 0:
            raise ValueError("Cannot fit TelemetryNormalizer on empty benign training set.")
        for col, mode in self.feature_specs.items():
            if col not in df_train_benign.columns:
                continue
            vals = pd.to_numeric(df_train_benign[col], errors="coerce").dropna().to_numpy(dtype=float)
            if len(vals) == 0:
                self.stats[col] = (0.0, 1.0, 1.0)
                continue
            if mode == "two_sided_log":
                vals = np.log1p(np.maximum(0.0, vals))
            med = float(np.median(vals))
            mad = float(np.median(np.abs(vals - med))) * 1.4826
            q95 = float(np.quantile(vals, 0.95))
            iqr = float(np.quantile(vals, 0.75) - np.quantile(vals, 0.25))
            scale = max(mad, iqr / 1.349, 1e-6)
            self.stats[col] = (med, scale, q95)
        self.fitted = True
        return self

    def transform_value(self, col: str, raw_val: Optional[float]) -> Optional[float]:
        if not self.fitted:
            raise RuntimeError("TelemetryNormalizer must be fitted before transform.")
        if raw_val is None or (isinstance(raw_val, float) and (math.isnan(raw_val) or math.isinf(raw_val))):
            return None
        mode = self.feature_specs.get(col)
        if mode is None or col not in self.stats:
            return None
        med, scale, _ = self.stats[col]

        if mode == "one_sided_anomaly":
            # Typical benign (<= median + 0.5*scale) receives trust ~1.0;
            # positive excursions decay smoothly via Gaussian tail.
            z = max(0.0, (float(raw_val) - med) / scale - 0.5)
            return float(math.exp(-0.25 * (z ** 2)))

        if mode == "two_sided_log":
            v = math.log1p(max(0.0, float(raw_val)))
            z = max(0.0, abs(v - med) / scale - 1.5)
            return float(math.exp(-0.25 * (z ** 2)))

        if mode == "binary_compliance":
            return 1.0 if float(raw_val) > 0.5 else 0.2

        return None

    def transform_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        if not self.fitted:
            raise RuntimeError("TelemetryNormalizer must be fitted before transform.")
        out = pd.DataFrame(index=df.index)
        for col, mode in self.feature_specs.items():
            if col not in df.columns:
                out[col] = np.nan
                continue
            vals = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
            med, scale, _ = self.stats.get(col, (0.0, 1.0, 1.0))
            if mode == "one_sided_anomaly":
                z = np.maximum(0.0, (vals - med) / scale - 0.5)
                out[col] = np.exp(-0.25 * (z ** 2))
            elif mode == "two_sided_log":
                v = np.log1p(np.maximum(0.0, vals))
                z = np.maximum(0.0, np.abs(v - med) / scale - 1.5)
                out[col] = np.exp(-0.25 * (z ** 2))
            elif mode == "binary_compliance":
                out[col] = np.where(vals > 0.5, 1.0, 0.2)
            out.loc[pd.isna(vals), col] = np.nan
        return out
