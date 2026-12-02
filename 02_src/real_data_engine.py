"""
Gate 4: Real-Data Model Adapter & Multi-Configuration Evaluator.

Wraps the exact DCTA mathematical definitions (MassFunction, EnsembleTrustEngine)
for real-world normalized telemetry streams, supporting:
  - Partial domain observability (vacuous mass m(Theta)=1.0 for missing domains)
  - Rolling variance estimation over sliding window W
  - All 11 model configurations & ablations
  - Per-step conflict K, epistemic uncertainty m(Theta), and computation latency
"""

import math
import time
from collections import deque
from typing import Dict, List, Optional, Tuple
import numpy as np

from ds_utils import MassFunction


class RealDataTrustEvaluator:
    DOMAINS = ["Network", "Data", "App", "Device"]

    def __init__(
        self,
        model_name: str = "dcta_ensemble_hysteresis",
        alpha: float = 10.0,
        window_size: int = 10,
        lambda_long: float = 3.0 / 2880.0,
        mu_short: float = 0.1,
        tau_full: float = 0.75,
        tau_deny: float = 0.45,
        delta_up: float = 0.03,
        delta_down: float = 0.02,
    ):
        self.model_name = model_name
        self.alpha = alpha
        self.window_size = window_size
        self.lambda_long = lambda_long
        self.mu_short = mu_short
        self.tau_full = tau_full
        self.tau_deny = tau_deny
        self.delta_up = delta_up
        self.delta_down = delta_down

        self.use_hysteresis = model_name in ("dcta_ensemble_hysteresis", "dcta_ensemble_alpha100")
        self.reset()

    def reset(self):
        self.current_tier = "Limited Access"
        self.prev_trust = 0.5
        self.beta_alpha = 2.0
        self.beta_beta = 2.0
        self.param_hist: Dict[str, Dict[str, deque]] = {d: {} for d in self.DOMAINS}
        self.domain_hist: Dict[str, deque] = {d: deque(maxlen=self.window_size) for d in self.DOMAINS}

    @staticmethod
    def _var(seq) -> float:
        if len(seq) < 2:
            return 0.0
        arr = np.asarray(seq, dtype=float)
        return float(np.var(arr, ddof=1))

    def _static_tier(self, score: float) -> str:
        if score > self.tau_full:
            return "Full Access"
        elif score >= self.tau_deny:
            return "Limited Access"
        return "No Access"

    def _hysteresis_tier(self, score: float) -> str:
        if self.current_tier == "Full Access":
            if score < self.tau_full - self.delta_down:
                self.current_tier = "No Access" if score < self.tau_deny - self.delta_down else "Limited Access"
        elif self.current_tier == "Limited Access":
            if score > self.tau_full + self.delta_up:
                self.current_tier = "Full Access"
            elif score < self.tau_deny - self.delta_down:
                self.current_tier = "No Access"
        elif self.current_tier == "No Access":
            if score > self.tau_deny + self.delta_up:
                self.current_tier = "Full Access" if score > self.tau_full + self.delta_up else "Limited Access"
        return self.current_tier

    def _decide(self, score: float) -> str:
        if self.use_hysteresis:
            return self._hysteresis_tier(score)
        return self._static_tier(score)

    def step(
        self,
        domain_readings: Dict[str, Dict[str, Optional[float]]],
        dt_minutes: float = 1.0,
        session_age_minutes: float = 1.0,
    ) -> Dict[str, object]:
        t0 = time.perf_counter()

        # 1. Intra-domain aggregation
        domain_scores: Dict[str, float] = {}
        for d in self.DOMAINS:
            readings = domain_readings.get(d, {})
            valid = {k: v for k, v in readings.items() if v is not None and not math.isnan(v)}
            if not valid:
                continue
            for k, v in valid.items():
                if k not in self.param_hist[d]:
                    self.param_hist[d][k] = deque(maxlen=self.window_size)
                self.param_hist[d][k].append(v)

            if self.model_name in ("dcta_fixed_weight_ds", "raw_averaging", "static_threshold_abac"):
                s_d = float(np.mean(list(valid.values())))
            else:
                raw_w = {k: 1.0 / (1.0 + self.alpha * self._var(self.param_hist[d][k])) for k in valid}
                tot = sum(raw_w.values())
                s_d = sum(valid[k] * (raw_w[k] / tot) for k in valid)
            domain_scores[d] = float(s_d)
            self.domain_hist[d].append(s_d)

        if not domain_scores:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "trust_score": self.prev_trust,
                "decision": self._decide(self.prev_trust),
                "conflict_K": 0.0,
                "uncertainty": 1.0,
                "latency_ms": latency_ms,
                "weights": {},
            }

        # 2. Baseline non-DS models
        if self.model_name == "single_domain":
            score = domain_scores.get("Network", float(np.mean(list(domain_scores.values()))))
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "trust_score": score,
                "decision": self._decide(score),
                "conflict_K": 0.0,
                "uncertainty": 0.0,
                "latency_ms": latency_ms,
                "weights": {"Network": 1.0},
            }

        if self.model_name == "raw_averaging":
            score = float(np.mean(list(domain_scores.values())))
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "trust_score": score,
                "decision": self._decide(score),
                "conflict_K": 0.0,
                "uncertainty": 0.0,
                "latency_ms": latency_ms,
                "weights": {d: 1.0 / len(domain_scores) for d in domain_scores},
            }

        if self.model_name == "static_threshold_abac":
            score = float(min(domain_scores.values()))
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "trust_score": score,
                "decision": self._static_tier(score),
                "conflict_K": 0.0,
                "uncertainty": 0.0,
                "latency_ms": latency_ms,
                "weights": {},
            }

        if self.model_name == "bayesian_beta":
            obs = float(np.mean(list(domain_scores.values())))
            self.beta_alpha = 0.9 * self.beta_alpha + obs
            self.beta_beta = 0.9 * self.beta_beta + (1.0 - obs)
            score = self.beta_alpha / (self.beta_alpha + self.beta_beta)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "trust_score": score,
                "decision": self._decide(score),
                "conflict_K": 0.0,
                "uncertainty": 0.0,
                "latency_ms": latency_ms,
                "weights": {},
            }

        # 3. Inter-domain weights & DS Fusion
        if self.model_name == "dcta_fixed_weight_ds":
            weights = {d: 1.0 / len(domain_scores) for d in domain_scores}
        else:
            raw_dw = {d: 1.0 / (1.0 + self.alpha * self._var(self.domain_hist[d])) for d in domain_scores}
            tot_dw = sum(raw_dw.values())
            weights = {d: w / tot_dw for d, w in raw_dw.items()}

        # Note: if temporal decay is applied to weights inside DS, w_short discounts spatial evidence
        decay_factor = 1.0
        if self.model_name in ("dcta_ensemble_hysteresis", "dcta_ensemble_alpha100", "dcta_no_hysteresis", "dcta_short_horizon_only"):
            decay_factor = math.exp(-self.mu_short * min(session_age_minutes, 30.0))

        fused = None
        total_conflict = 0.0
        for d, s_d in domain_scores.items():
            w_d = weights[d] * decay_factor
            m_safe = max(0.0, min(1.0, s_d * w_d))
            m_unsafe = max(0.0, min(1.0, (1.0 - s_d) * w_d))
            m_unc = max(0.0, 1.0 - m_safe - m_unsafe)
            ev = MassFunction({("safe",): m_safe, ("unsafe",): m_unsafe, ("safe", "unsafe"): m_unc})
            if fused is None:
                fused = ev
            else:
                # Compute pairwise conflict K before combining
                k_pair = (
                    fused.masses.get(frozenset(("safe",)), 0.0) * ev.masses.get(frozenset(("unsafe",)), 0.0)
                    + fused.masses.get(frozenset(("unsafe",)), 0.0) * ev.masses.get(frozenset(("safe",)), 0.0)
                )
                total_conflict = 1.0 - (1.0 - total_conflict) * (1.0 - k_pair)
                try:
                    fused = fused.combine(ev)
                except ValueError:
                    pass

        t_instant = fused.pignistic().get("safe", 0.5) if fused else 0.5
        unc_mass = fused.masses.get(frozenset(("safe", "unsafe")), 0.0) if fused else 1.0

        # 4. Temporal combination
        if self.model_name in ("dcta_spatial_ds", "dcta_fixed_weight_ds"):
            total_trust = t_instant
        elif self.model_name == "dcta_short_horizon_only":
            total_trust = t_instant
        elif self.model_name == "dcta_long_horizon_only":
            d_long = math.exp(-self.lambda_long * dt_minutes)
            total_trust = 0.5 * t_instant + 0.5 * (self.prev_trust * d_long)
        else:
            d_long = math.exp(-self.lambda_long * dt_minutes)
            w_short = math.exp(-self.mu_short * min(session_age_minutes, 30.0))
            w_hist = 1.0 - w_short
            total_trust = w_short * t_instant + w_hist * (self.prev_trust * d_long)

        total_trust = max(0.0, min(1.0, total_trust))
        self.prev_trust = total_trust
        decision = self._decide(total_trust)
        latency_ms = (time.perf_counter() - t0) * 1000.0

        return {
            "trust_score": total_trust,
            "decision": decision,
            "conflict_K": total_conflict,
            "uncertainty": unc_mass,
            "latency_ms": latency_ms,
            "weights": weights,
        }
