"""
Ablation & Sensitivity Experiment Harness
==========================================
Three experiments:
  A) Paper 3 Ablation: no-hysteresis, no-inertia, no-exp-decay (linear), full ensemble
  B) α (variance sensitivity) sweep: α ∈ {1, 5, 10, 20, 50}
  C) λ (decay rate) sweep: λ ∈ {1.0, 2.0, 3.0, 5.0, 7.0}

Usage:
    python run_ablation_sensitivity.py              # Run all three experiments
    python run_ablation_sensitivity.py --exp ablation
    python run_ablation_sensitivity.py --exp alpha
    python run_ablation_sensitivity.py --exp lambda
"""

import argparse
import os
import sys
import random
import math
import pandas as pd

from ds_utils import MassFunction
from dynamic_trust_weighting_time import TrustSimulator as TimeSimulator
from ensemble_trust_simulator import EnsembleTrustEngine

# ── Configuration ──────────────────────────────────────────────────────────────

SCENARIOS = [
    'corporate_office', 'remote_vpn', 'public_wifi',
    'byod', 'compromised', 'untrusted_device_geofence'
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
BASE_OUTPUT = os.path.join(os.path.dirname(__file__), '..', '05_results', 'ablation_sensitivity')


# ── Core Ensemble Runner (parameterised) ──────────────────────────────────────

def run_ensemble_parameterised(scenario, alpha=100, lambda_decay=3.0,
                                enable_hysteresis=True, enable_inertia=True,
                                use_exponential=True, steps=NUM_STEPS):
    """
    Run the ensemble model with configurable parameters.
    
    Args:
        scenario: Scenario name
        alpha: Variance sensitivity parameter (higher = more penalty for variance)
        lambda_decay: Decay rate constant (higher = faster decay)
        enable_hysteresis: Whether to use hysteresis for tier transitions
        enable_inertia: Whether to use dual-window inertia (if False, single-window pure decay)
        use_exponential: Whether to use exponential decay (if False, use linear)
        steps: Number of simulation steps
    """
    sim = TimeSimulator(scenario=scenario, session_duration=steps)
    engine = EnsembleTrustEngine(enable_hysteresis=enable_hysteresis)
    engine.reset_hysteresis()
    
    # Override the alpha scaling factor in the simulator's weight computation
    # The base code uses v * 100 as the scaling factor; we patch it here
    original_get_param_weights = sim.get_dynamic_param_weights
    original_get_domain_weights_base = None
    
    def patched_param_weights(domain):
        """Override intra-domain weight calculation with custom alpha."""
        variances = {}
        for param in sim.parameters[domain]:
            hist = sim.history[domain][param]
            variances[param] = sim._calculate_variance(hist)
        raw_weights = {p: 1.0 / (1.0 + v * alpha) for p, v in variances.items()}
        total_weight = sum(raw_weights.values())
        if total_weight == 0:
            count = len(sim.parameters[domain])
            return {p: 1.0/count for p in sim.parameters[domain]}
        return {p: w / total_weight for p, w in raw_weights.items()}
    
    sim.get_dynamic_param_weights = patched_param_weights
    
    # Patch inter-domain weights with custom alpha
    def patched_domain_weights():
        """Override inter-domain weight calculation with custom alpha."""
        variances = {}
        for domain in sim.domains:
            hist = sim.domain_score_history[domain]
            variances[domain] = sim._calculate_variance(hist)
        raw_weights = {d: 1.0 / (1.0 + v * alpha) for d, v in variances.items()}
        total = sum(raw_weights.values())
        if total == 0:
            normalized = {d: 0.25 for d in sim.domains}
        else:
            normalized = {d: w / total for d, w in raw_weights.items()}
        # Apply temporal decay with custom lambda
        ratio = float(sim.time_step) / float(sim.session_duration)
        if use_exponential:
            decay = math.exp(-lambda_decay * ratio)
        else:
            decay = max(0.0, 1.0 - ratio)
        return {d: w * decay for d, w in normalized.items()}
    
    sim.get_normalized_domain_weights = patched_domain_weights
    
    # Override temporal decay factor
    def patched_decay_factor():
        if sim.time_step >= sim.session_duration:
            return 0.05
        ratio = float(sim.time_step) / float(sim.session_duration)
        if use_exponential:
            return math.exp(-lambda_decay * ratio)
        else:
            return max(0.0, 1.0 - ratio)
    
    sim.get_temporal_decay_factor = patched_decay_factor
    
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
        
        # Ensemble blend or pure decay
        prev_trust = current_ensemble_trust
        
        if enable_inertia:
            # Full dual-window ensemble
            d_long = engine.get_decay_long_term(delta_t_minutes=1)
            trust_history = prev_trust * d_long
            w_short = engine.get_decay_short_term(session_time_minutes=i)
            w_history = 1.0 - w_short
            final_trust = min(1.0, max(0.0, instant_trust * w_short + trust_history * w_history))
        else:
            # No inertia: pure decay on instant trust (single window)
            decay = sim.get_temporal_decay_factor()
            final_trust = min(1.0, max(0.0, instant_trust * decay))
        
        current_ensemble_trust = final_trust
        
        # Access decision
        decision = engine.get_access_decision(final_trust)
        
        if decision != prev_decision:
            tier_transitions += 1
        prev_decision = decision
        
        results.append({
            'Step': i,
            'Trust_Score': final_trust,
            'Instant_Trust': instant_trust,
            'Decision': decision,
            'Short_Term_Weight': engine.get_decay_short_term(session_time_minutes=i) if enable_inertia else 0.0,
            'Tier_Transitions_Cumulative': tier_transitions
        })
    
    return results


# ── Summary Metric Extraction ─────────────────────────────────────────────────

def compute_run_summary(run_results, scenario, run_id, config_name):
    """Extract summary metrics from a single simulation run."""
    gt = GROUND_TRUTH[scenario]
    steps = len(run_results)
    
    trust_scores = [r['Trust_Score'] for r in run_results]
    decisions = [r['Decision'] for r in run_results]
    
    correct = sum(1 for d in decisions if d == gt)
    accuracy = correct / steps
    
    if gt == "No Access":
        fp = sum(1 for d in decisions if d != "No Access")
    else:
        fp = sum(1 for d in decisions if d == "No Access")
    fpr = fp / steps
    
    transitions = 0
    for j in range(1, len(decisions)):
        if decisions[j] != decisions[j - 1]:
            transitions += 1
    
    terminal = trust_scores[-1]
    convergence_step = steps
    for j in range(steps):
        if all(abs(trust_scores[k] - terminal) <= 0.02 for k in range(j, steps)):
            convergence_step = j
            break
    
    # Containment time: for adversarial scenarios, steps until correct No Access
    containment_steps = steps
    if gt == "No Access":
        for j in range(steps):
            if decisions[j] == "No Access":
                containment_steps = j
                break
    
    return {
        'Run': run_id,
        'Config': config_name,
        'Scenario': scenario,
        'Trust_Step0': trust_scores[0],
        'Trust_Step15': trust_scores[min(15, steps - 1)],
        'Trust_Step29': trust_scores[min(29, steps - 1)],
        'Mean_Trust': sum(trust_scores) / len(trust_scores),
        'Final_Decision': decisions[-1],
        'Accuracy': accuracy,
        'FPR': fpr,
        'Tier_Transitions': transitions,
        'Convergence_Step': convergence_step,
        'Containment_Step': containment_steps
    }


# ── Experiment A: Paper 3 Ablation ────────────────────────────────────────────

def run_ablation_experiment():
    """Paper 3 ablation: remove one component at a time from the full ensemble."""
    print("\n" + "=" * 70)
    print("EXPERIMENT A: Paper 3 Component Ablation Study")
    print("=" * 70)
    
    configs = [
        {
            'name': 'full_ensemble',
            'desc': 'Full: Exp decay + Dual window + Hysteresis',
            'params': {'alpha': 100, 'lambda_decay': 3.0, 'enable_hysteresis': True,
                      'enable_inertia': True, 'use_exponential': True}
        },
        {
            'name': 'no_hysteresis',
            'desc': 'Ablation: Exp decay + Dual window (no hysteresis)',
            'params': {'alpha': 100, 'lambda_decay': 3.0, 'enable_hysteresis': False,
                      'enable_inertia': True, 'use_exponential': True}
        },
        {
            'name': 'no_inertia',
            'desc': 'Ablation: Exp decay + Hysteresis (single window, no inertia)',
            'params': {'alpha': 100, 'lambda_decay': 3.0, 'enable_hysteresis': True,
                      'enable_inertia': False, 'use_exponential': True}
        },
        {
            'name': 'no_exp_decay',
            'desc': 'Ablation: Linear decay + Dual window + Hysteresis',
            'params': {'alpha': 100, 'lambda_decay': 3.0, 'enable_hysteresis': True,
                      'enable_inertia': True, 'use_exponential': False}
        }
    ]
    
    return _run_experiment_configs(configs, 'ablation')


# ── Experiment B: α Sensitivity ───────────────────────────────────────────────

def run_alpha_experiment():
    """Variance sensitivity parameter α sweep."""
    print("\n" + "=" * 70)
    print("EXPERIMENT B: α (Variance Sensitivity) Sweep")
    print("=" * 70)
    
    alpha_values = [1, 5, 10, 20, 50]
    configs = []
    for a in alpha_values:
        configs.append({
            'name': f'alpha_{a}',
            'desc': f'α = {a} (variance sensitivity)',
            'params': {'alpha': a, 'lambda_decay': 3.0, 'enable_hysteresis': True,
                      'enable_inertia': True, 'use_exponential': True}
        })
    
    return _run_experiment_configs(configs, 'alpha_sensitivity')


# ── Experiment C: λ Sensitivity ───────────────────────────────────────────────

def run_lambda_experiment():
    """Decay rate λ sweep."""
    print("\n" + "=" * 70)
    print("EXPERIMENT C: λ (Decay Rate) Sweep")
    print("=" * 70)
    
    lambda_values = [1.0, 2.0, 3.0, 5.0, 7.0]
    configs = []
    for l in lambda_values:
        configs.append({
            'name': f'lambda_{l:.1f}',
            'desc': f'λ = {l:.1f} (decay rate)',
            'params': {'alpha': 100, 'lambda_decay': l, 'enable_hysteresis': True,
                      'enable_inertia': True, 'use_exponential': True}
        })
    
    return _run_experiment_configs(configs, 'lambda_sensitivity')


# ── Shared Runner ─────────────────────────────────────────────────────────────

def _run_experiment_configs(configs, experiment_name):
    """Run all configurations for an experiment."""
    all_summaries = []
    all_details = []
    
    for cfg in configs:
        print(f"\n  Config: {cfg['desc']}")
        for scenario in SCENARIOS:
            print(f"    {scenario}: ", end="", flush=True)
            for run_id in range(NUM_RUNS):
                random.seed(run_id * 1000 + hash(scenario) % 10000)
                
                run_results = run_ensemble_parameterised(scenario, **cfg['params'])
                
                # Add metadata
                for row in run_results:
                    row['Run'] = run_id
                    row['Scenario'] = scenario
                    row['Config'] = cfg['name']
                all_details.extend(run_results)
                
                summary = compute_run_summary(run_results, scenario, run_id, cfg['name'])
                all_summaries.append(summary)
            
            print(f"{NUM_RUNS} runs ✓")
    
    # Save results
    output_dir = os.path.join(BASE_OUTPUT, experiment_name)
    os.makedirs(output_dir, exist_ok=True)
    
    df_summary = pd.DataFrame(all_summaries)
    df_detail = pd.DataFrame(all_details)
    
    df_summary.to_csv(os.path.join(output_dir, f'{experiment_name}_summary.csv'), index=False)
    df_detail.to_csv(os.path.join(output_dir, f'{experiment_name}_detail.csv'), index=False)
    
    # Print aggregate report
    _print_report(df_summary, experiment_name, output_dir)
    
    return df_summary


def _print_report(df, experiment_name, output_dir):
    """Print and save aggregate report."""
    report_lines = []
    report_lines.append(f"\nAGGREGATE REPORT: {experiment_name} (n={NUM_RUNS} runs)")
    report_lines.append("=" * 80)
    
    for config in df['Config'].unique():
        sub = df[df['Config'] == config]
        report_lines.append(f"\n  {config}:")
        report_lines.append(f"    Accuracy:       {sub['Accuracy'].mean():.4f} ± {sub['Accuracy'].std():.4f}")
        report_lines.append(f"    FPR:            {sub['FPR'].mean():.4f} ± {sub['FPR'].std():.4f}")
        report_lines.append(f"    Transitions:    {sub['Tier_Transitions'].mean():.1f} ± {sub['Tier_Transitions'].std():.1f}")
        report_lines.append(f"    Convergence:    {sub['Convergence_Step'].mean():.1f} ± {sub['Convergence_Step'].std():.1f}")
        report_lines.append(f"    Containment:    {sub['Containment_Step'].mean():.1f} ± {sub['Containment_Step'].std():.1f}")
        
        # Per-scenario breakdown
        for scenario in SCENARIOS:
            s = sub[sub['Scenario'] == scenario]
            report_lines.append(f"      {scenario:30s}  Acc={s['Accuracy'].mean():.3f}  FPR={s['FPR'].mean():.3f}  Trans={s['Tier_Transitions'].mean():.1f}  Cont={s['Containment_Step'].mean():.1f}")
    
    report_text = "\n".join(report_lines)
    print(report_text)
    
    with open(os.path.join(output_dir, f'{experiment_name}_report.txt'), 'w') as f:
        f.write(report_text)


# ── Statistical Comparison ────────────────────────────────────────────────────

def compute_pairwise_stats(df, reference_config='full_ensemble'):
    """Compute Wilcoxon + Cliff's delta between reference and each other config."""
    from scipy import stats
    
    results = []
    ref = df[df['Config'] == reference_config]
    
    for config in df['Config'].unique():
        if config == reference_config:
            continue
        comp = df[df['Config'] == config]
        
        for metric in ['Accuracy', 'FPR', 'Tier_Transitions']:
            ref_vals = ref[metric].values
            comp_vals = comp[metric].values
            
            # Ensure same length
            min_len = min(len(ref_vals), len(comp_vals))
            ref_v = ref_vals[:min_len]
            comp_v = comp_vals[:min_len]
            
            diff = ref_v - comp_v
            non_zero = diff[diff != 0]
            
            if len(non_zero) > 0:
                try:
                    w_stat, p_val = stats.wilcoxon(non_zero)
                except Exception:
                    w_stat, p_val = float('nan'), 1.0
            else:
                w_stat, p_val = float('nan'), 1.0
            
            # Cliff's delta
            n_ref = len(ref_v)
            n_comp = len(comp_v)
            count = 0
            for rv in ref_v:
                for cv in comp_v:
                    if rv > cv:
                        count += 1
                    elif rv < cv:
                        count -= 1
            cliff_d = count / (n_ref * n_comp) if (n_ref * n_comp) > 0 else 0
            
            effect = 'negligible'
            if abs(cliff_d) >= 0.474:
                effect = 'large'
            elif abs(cliff_d) >= 0.33:
                effect = 'medium'
            elif abs(cliff_d) >= 0.147:
                effect = 'small'
            
            results.append({
                'Reference': reference_config,
                'Comparison': config,
                'Metric': metric,
                'W_stat': w_stat,
                'p_value': p_val,
                'Cliffs_delta': cliff_d,
                'Effect_size': effect
            })
    
    return pd.DataFrame(results)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Ablation & Sensitivity Experiments')
    parser.add_argument('--exp', type=str, default='all',
                        choices=['ablation', 'alpha', 'lambda', 'all'],
                        help='Which experiment to run')
    args = parser.parse_args()
    
    os.makedirs(BASE_OUTPUT, exist_ok=True)
    all_dfs = {}
    
    if args.exp in ('ablation', 'all'):
        df_abl = run_ablation_experiment()
        all_dfs['ablation'] = df_abl
        
        # Statistical comparison
        try:
            stats_df = compute_pairwise_stats(df_abl, reference_config='full_ensemble')
            stats_path = os.path.join(BASE_OUTPUT, 'ablation', 'ablation_statistics.csv')
            stats_df.to_csv(stats_path, index=False)
            print(f"\n  Statistical results saved to {stats_path}")
            print(stats_df.to_string(index=False))
        except ImportError:
            print("  [scipy not available — skipping statistical tests]")
    
    if args.exp in ('alpha', 'all'):
        df_alpha = run_alpha_experiment()
        all_dfs['alpha'] = df_alpha
        
        try:
            stats_df = compute_pairwise_stats(df_alpha, reference_config='alpha_10')
            stats_path = os.path.join(BASE_OUTPUT, 'alpha_sensitivity', 'alpha_statistics.csv')
            stats_df.to_csv(stats_path, index=False)
            print(f"\n  Statistical results saved to {stats_path}")
            print(stats_df.to_string(index=False))
        except ImportError:
            print("  [scipy not available — skipping statistical tests]")
    
    if args.exp in ('lambda', 'all'):
        df_lambda = run_lambda_experiment()
        all_dfs['lambda'] = df_lambda
        
        try:
            stats_df = compute_pairwise_stats(df_lambda, reference_config='lambda_3.0')
            stats_path = os.path.join(BASE_OUTPUT, 'lambda_sensitivity', 'lambda_statistics.csv')
            stats_df.to_csv(stats_path, index=False)
            print(f"\n  Statistical results saved to {stats_path}")
            print(stats_df.to_string(index=False))
        except ImportError:
            print("  [scipy not available — skipping statistical tests]")
    
    print("\n" + "=" * 70)
    print("✓ All experiments complete.")
    print(f"  Results saved to: {os.path.abspath(BASE_OUTPUT)}")
    print("=" * 70)


if __name__ == "__main__":
    main()
