"""
Unified 50-Run Multi-Seed Simulation Harness
=============================================
Runs all simulated trust models (proposed + baselines) across
6 canonical scenarios × 50 independent random seeds.

Produces per-run detail CSVs and summary metric CSVs for downstream
statistical analysis (Wilcoxon signed-rank, Cliff's delta).

Models:
    Proposed:  base, time_decay, time_decay_exp, ensemble, ensemble_hysteresis
    Baselines: raw_averaging, fixed_weight_ds, bayesian_beta

Usage:
    python run_50_simulations.py --model all                 # Proposed models only
    python run_50_simulations.py --model all_with_baselines   # All 8 models
    python run_50_simulations.py --model raw_averaging         # Single baseline
    python run_50_simulations.py --model baselines             # All 3 baselines
"""

import argparse
import os
import sys
import random
import math
import json
import pandas as pd

# Local imports
from ds_utils import MassFunction
from dynamic_trust_weighting import TrustSimulator as BaseSimulator
from dynamic_trust_weighting_time import TrustSimulator as TimeSimulator
from dynamic_trust_weighting_time_exp import TrustSimulator as TimeExpSimulator
from ensemble_trust_simulator import EnsembleTrustEngine
from weighted_belief_fusion import get_observation_mass as base_get_mass
from weighted_belief_fusion import get_access_decision as base_decision
from weighted_belief_fusion_2_newest import get_observation_mass as time_get_mass
from weighted_belief_fusion_2_newest import get_access_decision as time_decision
from baseline_models import (run_raw_averaging, run_fixed_weight_ds, run_bayesian_averaging,
                             run_no_policy, run_single_domain, run_hierarchical)

# ── Configuration ──────────────────────────────────────────────────────────────

SCENARIOS = [
    'corporate_office',
    'remote_vpn',
    'public_wifi',
    'byod',
    'compromised',
    'untrusted_device_geofence'
]

GROUND_TRUTH = {
    'corporate_office': 'Full Access',
    'remote_vpn': 'Full Access',
    'public_wifi': 'Limited Access',
    'byod': 'Limited Access',
    'compromised': 'No Access',
    'untrusted_device_geofence': 'No Access'
}

NUM_RUNS = 50
NUM_STEPS = 30
BASE_OUTPUT = os.path.join(os.path.dirname(__file__), '..', '05_results')

# ── Model Runners ─────────────────────────────────────────────────────────────

def run_base_model(scenario, steps=NUM_STEPS):
    """Run the base spatial-only model (dynamic_trust_weighting + weighted_belief_fusion)."""
    sim = BaseSimulator(scenario=scenario)
    cumulative_belief = MassFunction({('safe', 'unsafe'): 1.0})
    results = []

    for i in range(steps):
        readings = sim.step()
        step_fusion = None

        current_scores = {}
        for d in sim.domains:
            current_scores[d] = sim.calculate_domain_score(d, readings[d])

        ctx_weights = sim.get_normalized_domain_weights()

        for d in sim.domains:
            evidence = base_get_mass(current_scores[d], ctx_weights[d])
            if step_fusion is None:
                step_fusion = evidence
            else:
                try:
                    step_fusion = step_fusion.combine(evidence)
                except ValueError:
                    pass

        if step_fusion:
            try:
                cumulative_belief = cumulative_belief.combine(step_fusion)
            except ValueError:
                cumulative_belief = step_fusion

        betp = cumulative_belief.pignistic()
        trust_score = betp.get('safe', 0.0)
        decision = base_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
            'Belief_Safe': cumulative_belief.belief({'safe'}),
            'Uncertainty': cumulative_belief.plausibility({'safe'}) - cumulative_belief.belief({'safe'})
        })

    return results


def run_time_decay_model(scenario, simulator_class, steps=NUM_STEPS):
    """Run a temporal decay model (linear or exponential variant)."""
    sim = simulator_class(scenario=scenario, session_duration=steps)
    cumulative_belief = MassFunction({('safe', 'unsafe'): 1.0})
    results = []

    for i in range(steps):
        readings = sim.step()
        step_fusion = None

        current_scores = {}
        for d in sim.domains:
            current_scores[d] = sim.calculate_domain_score(d, readings[d])

        ctx_weights = sim.get_normalized_domain_weights()
        decay_factor = sim.get_temporal_decay_factor()

        for d in sim.domains:
            evidence = time_get_mass(current_scores[d], ctx_weights[d])
            if step_fusion is None:
                step_fusion = evidence
            else:
                try:
                    step_fusion = step_fusion.combine(evidence)
                except ValueError:
                    pass

        if step_fusion:
            try:
                cumulative_belief = cumulative_belief.combine(step_fusion)
            except ValueError:
                cumulative_belief = step_fusion

        betp = cumulative_belief.pignistic()
        trust_score = betp.get('safe', 0.0) * decay_factor

        decision = time_decision(trust_score)

        results.append({
            'Step': i,
            'Trust_Score': trust_score,
            'Decision': decision,
            'Decay_Factor': decay_factor,
            'Belief_Safe': cumulative_belief.belief({'safe'}),
            'Uncertainty': cumulative_belief.plausibility({'safe'}) - cumulative_belief.belief({'safe'})
        })

    return results


def run_ensemble_model(scenario, enable_hysteresis=False, steps=NUM_STEPS):
    """Run the ensemble model (freshness + inertia), optionally with hysteresis."""
    sim = TimeSimulator(scenario=scenario, session_duration=steps)
    engine = EnsembleTrustEngine(enable_hysteresis=enable_hysteresis)
    engine.reset_hysteresis()

    current_ensemble_trust = 0.5
    results = []
    prev_decision = engine.current_tier
    tier_transitions = 0

    for i in range(steps):
        readings = sim.step()

        # Get raw (undecayed) weights for spatial fusion
        ctx_weights = sim.get_normalized_domain_weights()
        sim_decay = sim.get_temporal_decay_factor()
        if sim_decay > 0.001:
            raw_weights = {d: w / sim_decay for d, w in ctx_weights.items()}
        else:
            total_w = sum(ctx_weights.values())
            if total_w > 0:
                raw_weights = {d: w / total_w for d, w in ctx_weights.items()}
            else:
                raw_weights = {d: 0.25 for d in sim.domains}

        # Calculate domain scores
        current_scores = {}
        for d in sim.domains:
            current_scores[d] = sim.calculate_domain_score(d, readings[d])

        # Spatial fusion
        step_fusion = None
        for d in sim.domains:
            evidence = engine.get_observation_mass(current_scores[d], raw_weights[d])
            if step_fusion is None:
                step_fusion = evidence
            else:
                try:
                    step_fusion = step_fusion.combine(evidence)
                except ValueError:
                    pass

        if step_fusion:
            betp = step_fusion.pignistic()
            instant_trust = betp.get('safe', 0.0)
        else:
            instant_trust = 0.5

        # Ensemble: blend instant trust with historical inertia
        prev_trust = current_ensemble_trust
        d_long = engine.get_decay_long_term(delta_t_minutes=1)
        trust_history = prev_trust * d_long
        w_short = engine.get_decay_short_term(session_time_minutes=i)
        w_history = 1.0 - w_short

        final_trust = min(1.0, max(0.0, instant_trust * w_short + trust_history * w_history))
        current_ensemble_trust = final_trust

        # Access decision (with or without hysteresis)
        decision = engine.get_access_decision(final_trust)

        if decision != prev_decision:
            tier_transitions += 1
        prev_decision = decision

        results.append({
            'Step': i,
            'Trust_Score': final_trust,
            'Instant_Trust': instant_trust,
            'Inertia_Component': trust_history * w_history,
            'Freshness_Component': instant_trust * w_short,
            'Decision': decision,
            'Short_Term_Weight': w_short,
            'Tier_Transitions_Cumulative': tier_transitions
        })

    return results


# ── Summary Metric Extraction ─────────────────────────────────────────────────

def compute_run_summary(run_results, scenario, run_id, model_name):
    """Extract summary metrics from a single simulation run."""
    gt = GROUND_TRUTH[scenario]
    steps = len(run_results)

    trust_scores = [r['Trust_Score'] for r in run_results]
    decisions = [r['Decision'] for r in run_results]

    # Classification accuracy: fraction of steps where decision == ground truth
    correct = sum(1 for d in decisions if d == gt)
    accuracy = correct / steps

    # False positive rate:
    # For safe scenarios (Full/Limited expected): FP = steps wrongly denied
    # For unsafe scenarios (No Access expected): FP = steps wrongly granted access
    if gt == "No Access":
        # FP = granting access when it should be denied
        fp = sum(1 for d in decisions if d != "No Access")
    else:
        # FP = denying access when it should be granted (false alarm / revocation)
        fp = sum(1 for d in decisions if d == "No Access")
    fpr = fp / steps

    # Count tier transitions
    transitions = 0
    for j in range(1, len(decisions)):
        if decisions[j] != decisions[j - 1]:
            transitions += 1

    # Convergence step: first step where trust stabilises within ±0.02 of terminal
    terminal = trust_scores[-1]
    convergence_step = steps  # default: never converged
    for j in range(steps):
        if all(abs(trust_scores[k] - terminal) <= 0.02 for k in range(j, steps)):
            convergence_step = j
            break

    return {
        'Run': run_id,
        'Model': model_name,
        'Scenario': scenario,
        'Trust_Step0': trust_scores[0],
        'Trust_Step15': trust_scores[min(15, steps - 1)],
        'Trust_Step29': trust_scores[min(29, steps - 1)],
        'Mean_Trust': sum(trust_scores) / len(trust_scores),
        'Std_Trust': (sum((t - sum(trust_scores) / len(trust_scores))**2 for t in trust_scores) / len(trust_scores))**0.5,
        'Final_Decision': decisions[-1],
        'Accuracy': accuracy,
        'FPR': fpr,
        'Tier_Transitions': transitions,
        'Convergence_Step': convergence_step
    }


# ── Main Orchestrator ─────────────────────────────────────────────────────────

def run_model(model_name, runner_fn, output_dir):
    """Run a model across all scenarios × 50 seeds."""
    os.makedirs(output_dir, exist_ok=True)

    all_detail = []
    all_summary = []

    for scenario in SCENARIOS:
        print(f"  {scenario}: ", end="", flush=True)
        for run_id in range(NUM_RUNS):
            # Set deterministic seed
            random.seed(run_id * 1000 + hash(scenario) % 10000)

            # Run simulation
            run_results = runner_fn(scenario)

            # Add run/scenario metadata to detail rows
            for row in run_results:
                row['Run'] = run_id
                row['Scenario'] = scenario
                row['Model'] = model_name
            all_detail.extend(run_results)

            # Compute summary
            summary = compute_run_summary(run_results, scenario, run_id, model_name)
            all_summary.append(summary)

        print(f"{NUM_RUNS} runs ✓")

    # Save outputs
    df_detail = pd.DataFrame(all_detail)
    df_summary = pd.DataFrame(all_summary)

    df_detail.to_csv(os.path.join(output_dir, 'simulation_data_50runs.csv'), index=False)
    df_summary.to_csv(os.path.join(output_dir, 'summary_metrics_50runs.csv'), index=False)

    # Generate aggregate report
    _write_aggregate_report(df_summary, output_dir, model_name)

    return df_summary


def _write_aggregate_report(df, output_dir, model_name):
    """Write human-readable aggregate report."""
    with open(os.path.join(output_dir, 'aggregate_report.txt'), 'w') as f:
        f.write(f"AGGREGATE REPORT: {model_name} (n={NUM_RUNS} runs)\n")
        f.write("=" * 80 + "\n\n")

        for scenario in SCENARIOS:
            sub = df[df['Scenario'] == scenario]
            f.write(f"Scenario: {scenario}\n")
            f.write(f"  Ground Truth: {GROUND_TRUTH[scenario]}\n")
            f.write(f"  Mean Trust (step 29): {sub['Trust_Step29'].mean():.4f} ± {sub['Trust_Step29'].std():.4f}\n")
            f.write(f"  Mean Accuracy:        {sub['Accuracy'].mean():.4f} ± {sub['Accuracy'].std():.4f}\n")
            f.write(f"  Mean FPR:             {sub['FPR'].mean():.4f} ± {sub['FPR'].std():.4f}\n")
            f.write(f"  Mean Tier Transitions: {sub['Tier_Transitions'].mean():.1f} ± {sub['Tier_Transitions'].std():.1f}\n")
            f.write(f"  Mean Convergence Step: {sub['Convergence_Step'].mean():.1f} ± {sub['Convergence_Step'].std():.1f}\n")
            f.write("-" * 40 + "\n")

        # Overall
        f.write(f"\nOVERALL ({model_name})\n")
        f.write(f"  Mean Accuracy:  {df['Accuracy'].mean():.4f} ± {df['Accuracy'].std():.4f}\n")
        f.write(f"  Mean FPR:       {df['FPR'].mean():.4f} ± {df['FPR'].std():.4f}\n")
        f.write(f"  Mean Transitions: {df['Tier_Transitions'].mean():.1f} ± {df['Tier_Transitions'].std():.1f}\n")


def main():
    parser = argparse.ArgumentParser(description='Run 50-seed multi-model trust simulations')
    parser.add_argument('--model', type=str, default='all',
                        choices=['no_policy', 'single_domain', 'hierarchical',
                                 'base', 'time_decay', 'time_decay_exp',
                                 'ensemble', 'ensemble_hysteresis',
                                 'raw_averaging', 'fixed_weight_ds', 'bayesian_beta',
                                 'all', 'baselines', 'progressive', 'all_with_baselines'],
                        help='Which model to run')
    args = parser.parse_args()

    models_to_run = []

    # Progressive models 1-3
    if args.model in ('no_policy', 'progressive', 'all_with_baselines'):
        models_to_run.append(('no_policy', lambda s: run_no_policy(s), 'no_policy_50runs'))

    if args.model in ('single_domain', 'progressive', 'all_with_baselines'):
        models_to_run.append(('single_domain', lambda s: run_single_domain(s), 'single_domain_50runs'))

    if args.model in ('hierarchical', 'progressive', 'all_with_baselines'):
        models_to_run.append(('hierarchical', lambda s: run_hierarchical(s), 'hierarchical_50runs'))

    # Proposed models 4-7
    if args.model in ('base', 'all', 'progressive', 'all_with_baselines'):
        models_to_run.append(('base', lambda s: run_base_model(s), 'base_model_50runs'))

    if args.model in ('time_decay', 'all', 'all_with_baselines'):
        models_to_run.append(('time_decay', lambda s: run_time_decay_model(s, TimeSimulator), 'time_decay_50runs'))

    if args.model in ('time_decay_exp', 'all', 'all_with_baselines'):
        models_to_run.append(('time_decay_exp', lambda s: run_time_decay_model(s, TimeExpSimulator), 'time_decay_exp_50runs'))

    if args.model in ('ensemble', 'all', 'progressive', 'all_with_baselines'):
        models_to_run.append(('ensemble', lambda s: run_ensemble_model(s, enable_hysteresis=False), 'ensemble_50runs'))

    if args.model in ('ensemble_hysteresis', 'all', 'all_with_baselines'):
        models_to_run.append(('ensemble_hysteresis', lambda s: run_ensemble_model(s, enable_hysteresis=True), 'ensemble_hysteresis_50runs'))

    # External baselines
    if args.model in ('raw_averaging', 'baselines', 'all_with_baselines'):
        models_to_run.append(('raw_averaging', lambda s: run_raw_averaging(s), 'raw_averaging_50runs'))

    if args.model in ('fixed_weight_ds', 'baselines', 'all_with_baselines'):
        models_to_run.append(('fixed_weight_ds', lambda s: run_fixed_weight_ds(s), 'fixed_weight_ds_50runs'))

    if args.model in ('bayesian_beta', 'baselines', 'all_with_baselines'):
        models_to_run.append(('bayesian_beta', lambda s: run_bayesian_averaging(s), 'bayesian_beta_50runs'))

    all_summaries = []
    for model_name, runner_fn, dir_name in models_to_run:
        output_dir = os.path.join(BASE_OUTPUT, dir_name)
        print(f"\n{'='*60}")
        print(f"MODEL: {model_name}")
        print(f"{'='*60}")
        summary_df = run_model(model_name, runner_fn, output_dir)
        all_summaries.append(summary_df)

    # Save combined summary for statistical analysis
    if all_summaries:
        combined = pd.concat(all_summaries, ignore_index=True)
        combined_dir = os.path.join(BASE_OUTPUT, 'statistical_analysis')
        os.makedirs(combined_dir, exist_ok=True)
        combined.to_csv(os.path.join(combined_dir, 'combined_summary_all_models.csv'), index=False)
        print(f"\nCombined summary saved to {combined_dir}/combined_summary_all_models.csv")

    print("\n✓ All simulations complete.")


if __name__ == "__main__":
    main()
