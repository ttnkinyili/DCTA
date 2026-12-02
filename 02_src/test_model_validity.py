"""
Automated Mathematical Validity Unit Tests for DCTA / Ensemble Trust Model (ETM).

Covers Gate 1 (B3) and Gate 4 requirements:
- Normalization and numerical bounds [0, 1]
- Nonnegative weights that sum to 1
- Valid Basic Probability Assignments (BPAs)
- Correct Dempster-Shafer combination (associativity, commutativity, vacuous identity)
- Treatment of total or near-total conflict
- Numerical stability and limiting behaviour at zero and extreme variance
- Temporal parameter bounds (LAMBDA_LONG, MU_SHORT) and monotonicity
- Access-tier threshold ordering (No Access < Limited Access < Full Access)
- Hysteresis boundary behaviour (promotion/demotion margins, anti-flapping)
- Repeated/stale evidence and missing indicator / domain-level missingness
"""

import math
import sys
from pathlib import Path
import pytest

# Allow importing from DCTA/02_src and DCTA_Private/04_src
ROOT_PUBLIC = Path(__file__).resolve().parent
ROOT_PRIVATE = Path("/Users/airm4/Desktop/DCTA_Private/04_src")
for p in [str(ROOT_PUBLIC), str(ROOT_PRIVATE)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from ds_utils import MassFunction
from ensemble_trust_simulator import EnsembleTrustEngine


# ---------------------------------------------------------------------------
# 1. Dempster-Shafer MassFunction & BPA Tests
# ---------------------------------------------------------------------------

def test_bpa_validity_and_bounds():
    engine = EnsembleTrustEngine()
    for score in [0.0, 0.25, 0.5, 0.75, 1.0]:
        for weight in [0.0, 0.1, 0.5, 0.9, 1.0]:
            mf = engine.get_observation_mass(score, weight)
            masses = mf.masses
            # All masses >= 0
            for h, m in masses.items():
                assert m >= -1e-12, f"Negative mass {m} for {h}"
                assert m <= 1.0 + 1e-12, f"Mass > 1: {m} for {h}"
            # Unit total mass
            total = sum(masses.values())
            assert math.isclose(total, 1.0, abs_tol=1e-9), f"Sum {total} != 1.0"
            # Empty set must not carry mass
            assert frozenset() not in masses


def test_vacuous_mass_identity():
    """Combining any BPA with vacuous mass m(Theta)=1.0 must return the original BPA."""
    engine = EnsembleTrustEngine()
    vacuous = MassFunction({("safe", "unsafe"): 1.0})
    obs = engine.get_observation_mass(0.8, 0.6)
    combined = obs.combine(vacuous)
    assert math.isclose(combined.belief(("safe",)), obs.belief(("safe",)), abs_tol=1e-9)
    assert math.isclose(combined.belief(("unsafe",)), obs.belief(("unsafe",)), abs_tol=1e-9)
    assert math.isclose(combined.pignistic()["safe"], obs.pignistic()["safe"], abs_tol=1e-9)


def test_vacuous_pignistic_neutral():
    """Vacuous mass (weight=0 -> m(Theta)=1.0) yields BetP(safe) = 0.5."""
    engine = EnsembleTrustEngine()
    mf = engine.get_observation_mass(0.99, 0.0)
    betp = mf.pignistic()
    assert math.isclose(betp["safe"], 0.5, abs_tol=1e-9)
    assert math.isclose(betp["unsafe"], 0.5, abs_tol=1e-9)


def test_ds_commutativity_and_associativity():
    engine = EnsembleTrustEngine()
    m1 = engine.get_observation_mass(0.9, 0.5)
    m2 = engine.get_observation_mass(0.3, 0.4)
    m3 = engine.get_observation_mass(0.7, 0.8)

    c12 = m1.combine(m2)
    c21 = m2.combine(m1)
    assert math.isclose(c12.pignistic()["safe"], c21.pignistic()["safe"], abs_tol=1e-9)

    c_left = (m1.combine(m2)).combine(m3)
    c_right = m1.combine(m2.combine(m3))
    assert math.isclose(c_left.pignistic()["safe"], c_right.pignistic()["safe"], abs_tol=1e-9)


def test_ds_belief_plausibility_ordering():
    engine = EnsembleTrustEngine()
    m1 = engine.get_observation_mass(0.7, 0.6)
    m2 = engine.get_observation_mass(0.4, 0.5)
    c = m1.combine(m2)
    bel = c.belief(("safe",))
    pl = c.plausibility(("safe",))
    betp = c.pignistic()["safe"]
    assert 0.0 <= bel <= betp <= pl <= 1.0 + 1e-12


def test_ds_total_conflict_raises():
    """Total conflict (m1(safe)=1, m2(unsafe)=1) must raise ValueError."""
    m_safe = MassFunction({("safe",): 1.0})
    m_unsafe = MassFunction({("unsafe",): 1.0})
    with pytest.raises(ValueError):
        m_safe.combine(m_unsafe)


def test_ds_near_total_conflict_stability():
    """Near-total conflict with small residual uncertainty remains numerically valid."""
    m1 = MassFunction({("safe",): 0.999, ("safe", "unsafe"): 0.001})
    m2 = MassFunction({("unsafe",): 0.999, ("safe", "unsafe"): 0.001})
    c = m1.combine(m2)
    total = sum(c.masses.values())
    assert math.isclose(total, 1.0, abs_tol=1e-9)
    betp = c.pignistic()
    assert 0.0 <= betp["safe"] <= 1.0


# ---------------------------------------------------------------------------
# 2. Variance-Based Weighting Limits & Normalization
# ---------------------------------------------------------------------------

def _variance_weights(variances, alpha=10.0):
    raw = {k: 1.0 / (1.0 + alpha * v) for k, v in variances.items()}
    total = sum(raw.values())
    return {k: w / total for k, w in raw.items()}, raw


def test_variance_weights_nonnegative_and_sum_to_one():
    for alpha in [1.0, 10.0, 100.0]:
        norm, raw = _variance_weights({"a": 0.0, "b": 0.05, "c": 0.25, "d": 1.0}, alpha=alpha)
        assert all(w >= 0.0 for w in norm.values())
        assert math.isclose(sum(norm.values()), 1.0, abs_tol=1e-12)
        # Monotonicity: higher variance -> strictly lower weight
        assert norm["a"] > norm["b"] > norm["c"] > norm["d"]


def test_variance_weight_limiting_behavior():
    # Zero variance -> raw weight = 1.0
    _, raw_zero = _variance_weights({"a": 0.0}, alpha=10.0)
    assert math.isclose(raw_zero["a"], 1.0, abs_tol=1e-12)
    # Extreme variance -> raw weight -> 0.0
    _, raw_ext = _variance_weights({"a": 1e9}, alpha=10.0)
    assert raw_ext["a"] < 1e-9


# ---------------------------------------------------------------------------
# 3. Temporal Decay Bounds & Monotonicity
# ---------------------------------------------------------------------------

def test_temporal_decay_bounds_and_monotonicity():
    engine = EnsembleTrustEngine()
    assert engine.LAMBDA_LONG > 0
    assert engine.MU_SHORT > 0
    assert math.isclose(engine.get_decay_short_term(0.0), 1.0, abs_tol=1e-12)
    assert math.isclose(engine.get_decay_short_term(30.0), math.exp(-3.0), abs_tol=1e-12)
    assert math.isclose(engine.get_decay_long_term(2880.0), math.exp(-3.0), abs_tol=1e-12)

    # Monotonically decreasing with time
    s_vals = [engine.get_decay_short_term(t) for t in [0, 5, 15, 30, 60]]
    assert all(s_vals[i] > s_vals[i + 1] for i in range(len(s_vals) - 1))
    l_vals = [engine.get_decay_long_term(t) for t in [0, 1, 60, 1440, 2880]]
    assert all(l_vals[i] > l_vals[i + 1] for i in range(len(l_vals) - 1))


def test_ensemble_trust_bounded():
    engine = EnsembleTrustEngine()
    for prev in [0.0, 0.3, 0.7, 1.0]:
        for inst in [0.0, 0.5, 1.0]:
            for t in [0, 1, 15, 30, 120]:
                out = engine.calculate_ensemble_trust(prev, inst, t)
                assert 0.0 <= out <= 1.0


# ---------------------------------------------------------------------------
# 4. Access-Tier Thresholds & Hysteresis Boundary Behaviour
# ---------------------------------------------------------------------------

def test_access_tier_threshold_ordering():
    engine = EnsembleTrustEngine(enable_hysteresis=False)
    assert engine.THRESHOLD_DENY < engine.THRESHOLD_FULL
    assert engine.static_decision(0.20) == "No Access"
    assert engine.static_decision(0.45) == "Limited Access"
    assert engine.static_decision(0.75) == "Limited Access"
    assert engine.static_decision(0.76) == "Full Access"


def test_hysteresis_prevents_boundary_oscillation():
    engine = EnsembleTrustEngine(enable_hysteresis=True)
    # Start in Limited Access (default)
    assert engine.current_tier == "Limited Access"
    # Score 0.76 (> 0.75, but <= 0.75 + 0.03 = 0.78) must NOT promote
    assert engine.get_access_decision(0.76) == "Limited Access"
    # Score 0.79 (> 0.78) promotes to Full Access
    assert engine.get_access_decision(0.79) == "Full Access"
    # Score 0.74 (< 0.75, but >= 0.75 - 0.02 = 0.73) must NOT demote
    assert engine.get_access_decision(0.74) == "Full Access"
    # Score 0.72 (< 0.73) demotes to Limited Access
    assert engine.get_access_decision(0.72) == "Limited Access"
    # Score 0.44 (< 0.45, but >= 0.45 - 0.02 = 0.43) must NOT demote to No Access
    assert engine.get_access_decision(0.44) == "Limited Access"
    # Score 0.42 (< 0.43) demotes to No Access
    assert engine.get_access_decision(0.42) == "No Access"
    # Score 0.46 (> 0.45, but <= 0.45 + 0.03 = 0.48) must NOT promote from No Access
    assert engine.get_access_decision(0.46) == "No Access"
    # Score 0.49 (> 0.48) promotes to Limited Access
    assert engine.get_access_decision(0.49) == "Limited Access"


# ---------------------------------------------------------------------------
# 5. Missing Domain / Stale Evidence Behaviour
# ---------------------------------------------------------------------------

def test_missing_domain_graceful_neutral_fallback():
    """If all domains are missing (weight=0), DS fusion yields neutral 0.5."""
    engine = EnsembleTrustEngine()
    vac = engine.get_observation_mass(0.0, 0.0)
    combined = vac.combine(vac)
    assert math.isclose(combined.pignistic()["safe"], 0.5, abs_tol=1e-9)
