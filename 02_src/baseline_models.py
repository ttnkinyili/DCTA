"""
Baseline Trust Models for Comparative Evaluation
=================================================
Three baselines against which the proposed Variance-Weighted DS Ensemble
is compared:

  1. Raw Averaging    — arithmetic mean of domain scores, no uncertainty
  2. Fixed-Weight DS  — Dempster-Shafer fusion with w_d = 0.25 per domain
  3. Bayesian Average — Beta(2,2) conjugate prior with sequential updating

All baselines use the SAME domain-score generation pipeline (TrustSimulator)
for fair comparison. Only the *fusion* and *decision* stage differ.

Usage (standalone test):
    python baseline_models.py
"""

import math
from ds_utils import MassFunction
from dynamic_trust_weighting import TrustSimulator


# ── Access Decision (shared) ─────────────────────────────────────────────────

def get_access_decision(trust_score):
    """Three-tier graduated access threshold (consistent across all models)."""
    if trust_score > 0.75:
        return "Full Access"
    elif trust_score >= 0.45:
        return "Limited Access"
    else:
        return "No Access"


# ═══════════════════════════════════════════════════════════════════════════════
# BASELINE 1: Raw Averaging
# ═══════════════════════════════════════════════════════════════════════════════
#
# The simplest possible trust computation: take the arithmetic mean of the
# four domain scores at each time step.  No uncertainty modelling, no
# evidence accumulation, no variance weighting.
#
#   T(t) = (1/4) * Σ  S_d(t)
#
# where S_d(t) is the score for domain d at step t produced by the standard
# intra-domain weighted-sum aggregation (same as in all other models).
#
# This is the "naïve" baseline that treats all domains as equally reliable
# and collapses sensor fusion to a single point estimate.

def run_raw_averaging(scenario, steps=30):
    """Baseline 1: Raw arithmetic mean of domain scores."""
    sim = TrustSimulator(scenario=scenario)
    results = []

    for i in range(steps):
        readings = sim.step()

        # Compute domain scores using the standard intra-domain pipeline
        scores = {}
        for d in sim.domains:
            scores[d] = sim.calculate_domain_score(d, readings[d])

        # Fusion: simple average
        trust_score = sum(scores.values()) / len(scores)
        decision = get_access_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
            'Network_Score': scores.get('Network', 0),
            'Device_Score': scores.get('Device', 0),
            'Data_Score': scores.get('Data', 0),
            'App_Score': scores.get('App', 0),
        })

    return results


# ═══════════════════════════════════════════════════════════════════════════════
# BASELINE 2: Fixed-Weight Dempster-Shafer Fusion
# ═══════════════════════════════════════════════════════════════════════════════
#
# Uses the same Dempster-Shafer combination rule as the proposed model,
# but with FIXED domain weights (w_d = 0.25) instead of variance-derived
# dynamic weights.  This is the "TC3" configuration from the papers.
#
# Mass construction per domain:
#   m({safe})          = S_d * w_d
#   m({unsafe})        = (1 - S_d) * w_d
#   m({safe, unsafe})  = 1 - w_d          (epistemic uncertainty)
#
# With w_d = 0.25 for all domains, each domain contributes 25% committed
# evidence and 75% uncertainty at every step.
#
# Temporal accumulation via Dempster's combination rule is applied
# cumulatively across steps (same as the base model).

FIXED_WEIGHT = 0.25  # Equal weight for all four domains

def _get_fixed_weight_mass(domain_score, weight=FIXED_WEIGHT):
    """Construct a DS mass function with fixed weight."""
    m_safe = domain_score * weight
    m_unsafe = (1.0 - domain_score) * weight
    m_uncertain = max(0.0, 1.0 - weight)

    return MassFunction({
        ('safe',): m_safe,
        ('unsafe',): m_unsafe,
        ('safe', 'unsafe'): m_uncertain
    })


def run_fixed_weight_ds(scenario, steps=30):
    """Baseline 2: Fixed-weight DS fusion (w_d = 0.25 per domain)."""
    sim = TrustSimulator(scenario=scenario)
    cumulative_belief = MassFunction({('safe', 'unsafe'): 1.0})
    results = []

    for i in range(steps):
        readings = sim.step()

        # Compute domain scores
        scores = {}
        for d in sim.domains:
            scores[d] = sim.calculate_domain_score(d, readings[d])

        # Fixed-weight DS fusion across domains (spatial)
        step_fusion = None
        for d in sim.domains:
            evidence = _get_fixed_weight_mass(scores[d], FIXED_WEIGHT)
            if step_fusion is None:
                step_fusion = evidence
            else:
                try:
                    step_fusion = step_fusion.combine(evidence)
                except ValueError:
                    pass

        # Temporal accumulation (same as base model)
        if step_fusion:
            try:
                cumulative_belief = cumulative_belief.combine(step_fusion)
            except ValueError:
                cumulative_belief = step_fusion

        betp = cumulative_belief.pignistic()
        trust_score = betp.get('safe', 0.0)

        # Compute conflict coefficient K for this step
        if step_fusion:
            # K is the mass assigned to the empty set before normalisation
            # in Dempster's rule. We can approximate it from the step fusion.
            k_conflict = 0.0
            if hasattr(step_fusion, '_data'):
                k_conflict = step_fusion._data.get(frozenset(), 0.0)
        else:
            k_conflict = 0.0

        decision = get_access_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
            'Belief_Safe': cumulative_belief.belief({'safe'}),
            'Uncertainty': cumulative_belief.plausibility({'safe'}) - cumulative_belief.belief({'safe'}),
            'Conflict_K': k_conflict
        })

    return results


# ═══════════════════════════════════════════════════════════════════════════════
# BASELINE 3: Bayesian Averaging with Beta(2,2) Priors
# ═══════════════════════════════════════════════════════════════════════════════
#
# Uses a Bayesian conjugate model where the trust estimate for each domain
# is maintained as a Beta distribution.  The prior is Beta(2,2) — a
# symmetric, weakly informative prior centred at 0.5 with moderate
# uncertainty.
#
# At each step, the domain score S_d(t) ∈ [0,1] is treated as a
# "pseudo-observation" that updates the posterior via:
#
#   α_d(t) = α_d(t-1) + S_d(t)
#   β_d(t) = β_d(t-1) + (1 - S_d(t))
#
# The posterior mean for domain d is:
#   E[θ_d] = α_d / (α_d + β_d)
#
# The overall trust score is the mean of the four posterior means:
#   T(t) = (1/4) * Σ E[θ_d(t)]
#
# This is a legitimate alternative to DS fusion that uses probability
# theory rather than belief functions. Its weakness is that it has no
# explicit uncertainty representation — the posterior mean is always a
# point estimate, and conflicting evidence is smoothed rather than detected.

PRIOR_ALPHA = 2.0
PRIOR_BETA = 2.0


def run_bayesian_averaging(scenario, steps=30):
    """Baseline 3: Bayesian averaging with Beta(2,2) conjugate priors."""
    sim = TrustSimulator(scenario=scenario)

    # Per-domain Beta posterior parameters
    alpha = {d: PRIOR_ALPHA for d in sim.domains}
    beta_param = {d: PRIOR_BETA for d in sim.domains}

    results = []

    for i in range(steps):
        readings = sim.step()

        # Compute domain scores
        scores = {}
        for d in sim.domains:
            scores[d] = sim.calculate_domain_score(d, readings[d])

        # Bayesian update: treat domain score as pseudo-observation
        posterior_means = {}
        for d in sim.domains:
            s = scores[d]
            alpha[d] += s
            beta_param[d] += (1.0 - s)
            posterior_means[d] = alpha[d] / (alpha[d] + beta_param[d])

        # Trust score: mean of posterior means
        trust_score = sum(posterior_means.values()) / len(posterior_means)

        # Posterior uncertainty: mean of per-domain variance
        # Var[Beta(α,β)] = αβ / ((α+β)² (α+β+1))
        posterior_vars = {}
        for d in sim.domains:
            a, b = alpha[d], beta_param[d]
            posterior_vars[d] = (a * b) / ((a + b)**2 * (a + b + 1))

        mean_posterior_var = sum(posterior_vars.values()) / len(posterior_vars)

        decision = get_access_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
            'Posterior_Mean_Network': posterior_means.get('Network', 0),
            'Posterior_Mean_Device': posterior_means.get('Device', 0),
            'Posterior_Mean_Data': posterior_means.get('Data', 0),
            'Posterior_Mean_App': posterior_means.get('App', 0),
            'Mean_Posterior_Variance': mean_posterior_var
        })

    return results


# ═══════════════════════════════════════════════════════════════════════════════
# PROGRESSIVE MODEL 1: No Policy (Open Access)
# ═══════════════════════════════════════════════════════════════════════════════
#
# Always grants Full Access regardless of telemetry. This represents the
# pre-ZTA "castle-and-moat" paradigm where authentication at the perimeter
# grants unconditional trust. T(t) = 1.0 for all t.

def run_no_policy(scenario, steps=30):
    """Model 1: No policy — always grant full access."""
    sim = TrustSimulator(scenario=scenario)
    results = []
    for i in range(steps):
        _ = sim.step()  # consume step for parity
        results.append({
            'Step': i,
            'Trust_Score': 1.0,
            'Decision': 'Full Access',
        })
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# PROGRESSIVE MODEL 2: Single-Domain (Identity Only)
# ═══════════════════════════════════════════════════════════════════════════════
#
# Uses only the Data domain (which contains Identity/Integrity/Freshness/
# Authenticity facets) to compute trust. All other domains are ignored.
# This represents legacy identity-only verification.
#
#   T(t) = S_Data(t)

SINGLE_DOMAIN = 'Data'  # The identity-proxy domain

def run_single_domain(scenario, steps=30):
    """Model 2: Single-domain (identity/data only) verification."""
    sim = TrustSimulator(scenario=scenario)
    results = []

    for i in range(steps):
        readings = sim.step()
        # Only use the identity-proxy domain
        for d in sim.domains:
            sim.calculate_domain_score(d, readings[d])  # update history for all
        trust_score = sim.calculate_domain_score(SINGLE_DOMAIN, readings[SINGLE_DOMAIN])
        # Re-read from history to avoid double-counting
        trust_score = sim.domain_score_history[SINGLE_DOMAIN][-1]
        decision = get_access_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
        })
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# PROGRESSIVE MODEL 3: Hierarchical (Fixed-Weight Average, No DS)
# ═══════════════════════════════════════════════════════════════════════════════
#
# Averages all four domain scores with equal weights (0.25 each) but
# WITHOUT Dempster-Shafer fusion. This is a weighted average, not an
# evidential combination. There is no uncertainty representation and
# no evidence accumulation across time steps.
#
#   T(t) = 0.25 * S_Net(t) + 0.25 * S_Dev(t) + 0.25 * S_Data(t) + 0.25 * S_App(t)
#
# This differs from "raw averaging" in that raw averaging uses the
# simulator's intra-domain dynamic weights. This uses strict 0.25 per domain.

def run_hierarchical(scenario, steps=30):
    """Model 3: Hierarchical — fixed 0.25 weights, no DS, no temporal."""
    sim = TrustSimulator(scenario=scenario)
    results = []

    for i in range(steps):
        readings = sim.step()
        scores = {}
        for d in sim.domains:
            scores[d] = sim.calculate_domain_score(d, readings[d])

        # Fixed equal weighting — no variance adjustment
        trust_score = sum(scores.values()) / len(scores)
        decision = get_access_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
        })
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# TEMPORAL ATTACK SCENARIO SUPPORT
# ═══════════════════════════════════════════════════════════════════════════════
#
# These scenarios modify the simulator mid-session to test temporal dynamics.
# They use a wrapper that mutates the simulator's internal state at a
# specified step to simulate real-world attacks.

def _apply_attack_profile(sim, step, attack_type):
    """Mutate simulator state to simulate mid-session attacks.
    
    Called BEFORE sim.step() at the specified step number.
    Returns True if mutation was applied.
    """
    if attack_type == 'session_hijacking' and step == 15:
        # Attacker takes over at step 15: all domains suddenly change
        # Device becomes unmanaged, App patterns change, Network shifts
        sim.param_scores['Device'] = {p: 0.25 for p in sim.parameters['Device']}
        sim.param_variance['Device'] = {p: 0.25 for p in sim.parameters['Device']}
        sim.param_scores['App'] = {p: 0.30 for p in sim.parameters['App']}
        sim.param_variance['App'] = {p: 0.20 for p in sim.parameters['App']}
        sim.param_scores['Network'] = {p: 0.40 for p in sim.parameters['Network']}
        sim.param_variance['Network'] = {p: 0.15 for p in sim.parameters['Network']}
        return True
    
    elif attack_type == 'slow_drift':
        # Gradual degradation: each step after 5, reduce device scores by 0.02
        if step >= 5:
            for p in sim.parameters['Device']:
                sim.param_scores['Device'][p] = max(0.1, sim.param_scores['Device'][p] - 0.02)
            for p in sim.parameters['App']:
                sim.param_scores['App'][p] = max(0.15, sim.param_scores['App'][p] - 0.01)
        return step >= 5
    
    elif attack_type == 'domain_spoofing' and step == 10:
        # One domain suddenly reports perfect scores (spoofed)
        sim.param_scores['Network'] = {p: 0.99 for p in sim.parameters['Network']}
        sim.param_variance['Network'] = {p: 0.30 for p in sim.parameters['Network']}
        return True

    return False


# ── Standalone test ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    scenarios = ['corporate_office', 'compromised', 'public_wifi']

    for scenario in scenarios:
        print(f"\n{'='*60}")
        print(f"SCENARIO: {scenario}")
        print(f"{'='*60}")

        print("\n--- No Policy ---")
        r0 = run_no_policy(scenario)
        print(f"  All steps: Trust=1.0, Decision=Full Access")

        print("\n--- Single-Domain (Data) ---")
        r1 = run_single_domain(scenario)
        for step in [0, 5, 15, 29]:
            if step < len(r1):
                print(f"  Step {step}: Trust={r1[step]['Trust_Score']:.4f}, Decision={r1[step]['Decision']}")

        print("\n--- Hierarchical (0.25 avg) ---")
        r1h = run_hierarchical(scenario)
        for step in [0, 5, 15, 29]:
            if step < len(r1h):
                print(f"  Step {step}: Trust={r1h[step]['Trust_Score']:.4f}, Decision={r1h[step]['Decision']}")

        print("\n--- Raw Averaging ---")
        r1a = run_raw_averaging(scenario)
        for step in [0, 5, 15, 29]:
            if step < len(r1a):
                print(f"  Step {step}: Trust={r1a[step]['Trust_Score']:.4f}, Decision={r1a[step]['Decision']}")

        print("\n--- Fixed-Weight DS (w=0.25) ---")
        r2 = run_fixed_weight_ds(scenario)
        for step in [0, 5, 15, 29]:
            if step < len(r2):
                print(f"  Step {step}: Trust={r2[step]['Trust_Score']:.4f}, Decision={r2[step]['Decision']}")

        print("\n--- Bayesian Beta(2,2) ---")
        r3 = run_bayesian_averaging(scenario)
        for step in [0, 5, 15, 29]:
            if step < len(r3):
                print(f"  Step {step}: Trust={r3[step]['Trust_Score']:.4f}, Decision={r3[step]['Decision']}")
