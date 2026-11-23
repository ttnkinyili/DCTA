"""
Statistical Analysis: Wilcoxon Signed-Rank Test & Cliff's Delta
================================================================
Consumes the 50-run summary CSVs produced by run_50_simulations.py.
Performs pairwise statistical comparison between all model pairs.

Outputs:
  - wilcoxon_results.csv       (pairwise Wilcoxon + Cliff's δ, with Holm-adjusted p-values)
  - cliffs_delta_results.csv   (effect sizes extracted from wilcoxon_results)
  - hysteresis_ablation.csv    (ensemble vs ensemble_hysteresis per-scenario)
  - statistical_summary.txt    (human-readable report)
  - Comparison box/violin plots (PNG)

Statistical notes:
  - Wilcoxon signed-rank test is paired by (Run, Scenario): same seed → same
    stochastic realisation → valid pairing across models.
  - Multiple comparison correction: Holm-Bonferroni step-down procedure applied
    across all C(K,2) × M pairwise tests (K models, M metrics).
  - Standard deviations use ddof=1 (sample std) throughout.
  - Cliff's delta thresholds follow Romano et al. (2006).

Usage:
    python run_statistical_analysis.py
"""

import os
import sys
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.join(os.path.dirname(__file__), '..', '05_results')
OUTPUT_DIR = os.path.join(BASE_DIR, 'statistical_analysis')

# ── Cliff's Delta Implementation ─────────────────────────────────────────────

def cliffs_delta(x, y):
    """
    Compute Cliff's delta (non-parametric effect size) — vectorised.

    δ = (#{x_i > y_j} - #{x_i < y_j}) / (n * m)

    Interpretation thresholds (Romano et al., 2006):
        |δ| < 0.147  → negligible
        |δ| < 0.33   → small
        |δ| < 0.474  → medium
        |δ| >= 0.474  → large

    Returns: (delta, magnitude)
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n, m = len(x), len(y)
    if n == 0 or m == 0:
        return 0.0, 'negligible'

    # Vectorised: outer comparison via broadcasting
    diff_matrix = x[:, None] - y[None, :]          # shape (n, m)
    more = np.sum(diff_matrix > 0)
    less = np.sum(diff_matrix < 0)
    delta = (more - less) / (n * m)

    abs_d = abs(delta)
    if abs_d < 0.147:
        magnitude = 'negligible'
    elif abs_d < 0.33:
        magnitude = 'small'
    elif abs_d < 0.474:
        magnitude = 'medium'
    else:
        magnitude = 'large'

    return delta, magnitude


def holm_bonferroni(p_values):
    """
    Apply the Holm-Bonferroni step-down correction for multiple comparisons.

    Returns an array of adjusted p-values, same length as input.
    Each adjusted p-value is min(1.0, max of corrected p-values up to that rank).
    """
    p_arr = np.asarray(p_values, dtype=float)
    n = len(p_arr)
    if n == 0:
        return p_arr

    # Sort indices by ascending raw p-value
    order = np.argsort(p_arr)
    adjusted = np.empty(n)

    # Step-down: p_adj[i] = p_raw[i] * (n - rank_i), then enforce monotonicity
    cummax = 0.0
    for rank, idx in enumerate(order):
        corrected = p_arr[idx] * (n - rank)
        corrected = min(corrected, 1.0)
        cummax = max(cummax, corrected)
        adjusted[idx] = cummax

    return adjusted


# ── Analysis Functions ────────────────────────────────────────────────────────

def load_combined_summary():
    """Load the combined summary CSV from all model runs."""
    path = os.path.join(OUTPUT_DIR, 'combined_summary_all_models.csv')
    if not os.path.exists(path):
        print(f"ERROR: {path} not found. Run run_50_simulations.py --model all first.")
        sys.exit(1)
    return pd.read_csv(path)


def run_pairwise_wilcoxon(df, metric='Accuracy'):
    """
    Run Wilcoxon signed-rank test between all model pairs for a given metric.

    Pairing logic: observations are paired by (Run, Scenario).  Since
    run_50_simulations.py uses the same seed for each Run index across all
    models, observations at the same (Run, Scenario) position share the same
    stochastic realisation and are validly paired.

    Within each scenario, per-run values are collected and concatenated across
    scenarios to form a single paired vector of length (N_runs × N_scenarios).
    """
    models = sorted(df['Model'].unique())
    results = []

    for i in range(len(models)):
        for j in range(i + 1, len(models)):
            m1, m2 = models[i], models[j]

            # Build paired arrays aligned by (Scenario, Run)
            x_vals = []
            y_vals = []

            for scenario in sorted(df['Scenario'].unique()):
                x_sub = df[(df['Model'] == m1) & (df['Scenario'] == scenario)].sort_values('Run')
                y_sub = df[(df['Model'] == m2) & (df['Scenario'] == scenario)].sort_values('Run')

                # Ensure equal length (inner join on Run)
                common_runs = np.intersect1d(x_sub['Run'].values, y_sub['Run'].values)
                x = x_sub[x_sub['Run'].isin(common_runs)][metric].values
                y = y_sub[y_sub['Run'].isin(common_runs)][metric].values

                x_vals.extend(x)
                y_vals.extend(y)

            x_arr = np.array(x_vals, dtype=float)
            y_arr = np.array(y_vals, dtype=float)

            # Wilcoxon signed-rank test (paired)
            # Handle case where differences are all zero
            diffs = x_arr - y_arr
            non_zero_diffs = diffs[diffs != 0]

            if len(non_zero_diffs) < 2:
                stat_val, p_val = np.nan, 1.0
            else:
                try:
                    stat_val, p_val = stats.wilcoxon(x_arr, y_arr, alternative='two-sided')
                except ValueError:
                    stat_val, p_val = np.nan, 1.0

            # Cliff's delta
            delta, magnitude = cliffs_delta(x_arr, y_arr)

            results.append({
                'Model_A': m1,
                'Model_B': m2,
                'Metric': metric,
                'N_Pairs': len(x_arr),
                'Wilcoxon_Statistic': stat_val,
                'P_Value': p_val,
                'Cliffs_Delta': delta,
                'Effect_Size': magnitude,
                'Mean_A': x_arr.mean(),
                'Std_A': x_arr.std(ddof=1),
                'Mean_B': y_arr.mean(),
                'Std_B': y_arr.std(ddof=1)
            })

    return pd.DataFrame(results)


def run_hysteresis_ablation(df):
    """Compare ensemble (no hysteresis) vs ensemble_hysteresis per-scenario."""
    results = []
    metrics = ['Accuracy', 'FPR', 'Tier_Transitions', 'Convergence_Step']

    m1 = 'ensemble'
    m2 = 'ensemble_hysteresis'

    df1 = df[df['Model'] == m1]
    df2 = df[df['Model'] == m2]

    if df1.empty or df2.empty:
        print("WARNING: Missing ensemble or ensemble_hysteresis data for ablation.")
        return pd.DataFrame()

    for metric in metrics:
        for scenario in sorted(df['Scenario'].unique()):
            x_sub = df1[df1['Scenario'] == scenario].sort_values('Run')
            y_sub = df2[df2['Scenario'] == scenario].sort_values('Run')

            if x_sub.empty or y_sub.empty:
                continue

            # Align by Run to ensure valid pairing
            common_runs = np.intersect1d(x_sub['Run'].values, y_sub['Run'].values)
            x = x_sub[x_sub['Run'].isin(common_runs)][metric].values.astype(float)
            y = y_sub[y_sub['Run'].isin(common_runs)][metric].values.astype(float)

            if len(x) == 0:
                continue

            # Wilcoxon
            diffs = x - y
            non_zero = diffs[diffs != 0]
            if len(non_zero) < 2:
                stat_val, p_val = np.nan, 1.0
            else:
                try:
                    stat_val, p_val = stats.wilcoxon(x, y, alternative='two-sided')
                except ValueError:
                    stat_val, p_val = np.nan, 1.0

            delta, magnitude = cliffs_delta(x, y)

            results.append({
                'Scenario': scenario,
                'Metric': metric,
                'NoHysteresis_Mean': x.mean(),
                'NoHysteresis_Std': x.std(ddof=1) if len(x) > 1 else 0.0,
                'Hysteresis_Mean': y.mean(),
                'Hysteresis_Std': y.std(ddof=1) if len(y) > 1 else 0.0,
                'Wilcoxon_P': p_val,
                'Significant': p_val < 0.01,
                'Cliffs_Delta': delta,
                'Effect_Size': magnitude
            })

    return pd.DataFrame(results)


def generate_comparison_plots(df):
    """Generate box plots comparing models across key metrics."""
    metrics = ['Accuracy', 'FPR', 'Tier_Transitions']
    titles = ['Classification Accuracy', 'False Positive Rate', 'Tier Transitions per Session']

    n_runs = df.groupby(['Model', 'Scenario']).size().iloc[0] if len(df) > 0 else 50

    for metric, title in zip(metrics, titles):
        fig, ax = plt.subplots(figsize=(12, 6))

        models = sorted(df['Model'].unique())
        data = [df[df['Model'] == m][metric].values for m in models]
        labels = [m.replace('_', '\n') for m in models]

        bp = ax.boxplot(data, labels=labels, patch_artist=True, widths=0.6)

        colors = ['#4C72B0', '#55A868', '#C44E52', '#8172B2', '#CCB974',
                  '#64B5CD', '#E78AC3', '#A6D854', '#FFD92F', '#B3B3B3', '#E5C494']
        for patch, color in zip(bp['boxes'], colors[:len(models)]):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)

        ax.set_title(f'{title} Across Models (n={n_runs} runs × {df["Scenario"].nunique()} scenarios)', fontsize=13)
        ax.set_ylabel(metric)
        ax.grid(True, alpha=0.3, axis='y')
        plt.tight_layout()
        plt.savefig(os.path.join(OUTPUT_DIR, f'comparison_{metric.lower()}.png'), dpi=150)
        plt.close()


def generate_per_scenario_plots(df):
    """Generate per-scenario violin plots for trust score distributions."""
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    scenarios = sorted(df['Scenario'].unique())

    for idx, scenario in enumerate(scenarios):
        ax = axes[idx // 3][idx % 3]
        sub = df[df['Scenario'] == scenario]
        models = sorted(sub['Model'].unique())
        data = [sub[sub['Model'] == m]['Trust_Step29'].values for m in models]
        labels = [m.replace('_', '\n') for m in models]

        parts = ax.violinplot(data, showmeans=True, showmedians=True)
        ax.set_xticks(range(1, len(models) + 1))
        ax.set_xticklabels(labels, fontsize=7)
        ax.set_title(scenario.replace('_', ' ').title(), fontsize=10)
        ax.set_ylabel('Trust Score (Step 29)')
        ax.axhline(y=0.75, color='green', linestyle=':', alpha=0.5)
        ax.axhline(y=0.45, color='orange', linestyle=':', alpha=0.5)
        ax.grid(True, alpha=0.3, axis='y')

    plt.suptitle('Final Trust Score Distribution by Model and Scenario', fontsize=14)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'per_scenario_trust_distributions.png'), dpi=150)
    plt.close()


def write_summary_report(df, wilcoxon_df, ablation_df):
    """Generate human-readable statistical summary."""
    n_runs = df.groupby(['Model', 'Scenario']).size().iloc[0] if len(df) > 0 else 50
    n_scenarios = df['Scenario'].nunique()
    n_models = df['Model'].nunique()
    n_tests = len(wilcoxon_df)

    with open(os.path.join(OUTPUT_DIR, 'statistical_summary.txt'), 'w') as f:
        f.write("STATISTICAL VALIDATION REPORT\n")
        f.write("=" * 80 + "\n")
        f.write(f"Simulation runs per model per scenario: {n_runs}\n")
        f.write(f"Scenarios: {n_scenarios}\n")
        f.write(f"Models compared: {', '.join(sorted(df['Model'].unique()))}\n")
        f.write(f"Total pairwise tests: {n_tests}\n")
        f.write(f"Multiple comparison correction: Holm-Bonferroni (step-down)\n")
        f.write("=" * 80 + "\n\n")

        # Section 1: Overall Model Performance
        f.write("1. OVERALL MODEL PERFORMANCE (Mean ± Std across all scenarios, ddof=1)\n")
        f.write("-" * 60 + "\n")
        for model in sorted(df['Model'].unique()):
            sub = df[df['Model'] == model]
            f.write(f"\n  {model}:\n")
            f.write(f"    Accuracy:         {sub['Accuracy'].mean():.4f} ± {sub['Accuracy'].std(ddof=1):.4f}\n")
            f.write(f"    FPR:              {sub['FPR'].mean():.4f} ± {sub['FPR'].std(ddof=1):.4f}\n")
            f.write(f"    Tier Transitions: {sub['Tier_Transitions'].mean():.1f} ± {sub['Tier_Transitions'].std(ddof=1):.1f}\n")
            f.write(f"    Convergence Step: {sub['Convergence_Step'].mean():.1f} ± {sub['Convergence_Step'].std(ddof=1):.1f}\n")

        # Section 2: Wilcoxon Results
        f.write("\n\n2. WILCOXON SIGNED-RANK TEST RESULTS (Holm-adjusted p-values)\n")
        f.write("-" * 60 + "\n")
        f.write("Significance threshold: adjusted p < 0.01\n\n")

        for _, row in wilcoxon_df.iterrows():
            sig = "***" if row['Significant_Holm_p01'] else "n.s."
            f.write(f"  {row['Model_A']} vs {row['Model_B']} ({row['Metric']}):\n")
            w_str = f"{row['Wilcoxon_Statistic']:.1f}" if not np.isnan(row['Wilcoxon_Statistic']) else "N/A"
            f.write(f"    W = {w_str}, p_raw = {row['P_Value']:.6f}, p_adj = {row['P_Value_Holm']:.6f} {sig}\n")
            f.write(f"    Cliff's δ = {row['Cliffs_Delta']:.4f} ({row['Effect_Size']})\n")
            f.write(f"    A: {row['Mean_A']:.4f} ± {row['Std_A']:.4f}  |  B: {row['Mean_B']:.4f} ± {row['Std_B']:.4f}\n\n")

        # Section 3: Hysteresis Ablation
        if not ablation_df.empty:
            f.write("\n3. HYSTERESIS ABLATION STUDY\n")
            f.write("-" * 60 + "\n")
            f.write("Comparison: Ensemble (no hysteresis) vs Ensemble (with hysteresis)\n")
            f.write(f"δ_up = 0.03, δ_down = 0.02\n\n")

            for metric in ablation_df['Metric'].unique():
                f.write(f"  Metric: {metric}\n")
                sub = ablation_df[ablation_df['Metric'] == metric]
                for _, row in sub.iterrows():
                    sig = "***" if row['Significant'] else "n.s."
                    f.write(f"    {row['Scenario']}: "
                            f"No Hyst = {row['NoHysteresis_Mean']:.3f}±{row['NoHysteresis_Std']:.3f} | "
                            f"Hyst = {row['Hysteresis_Mean']:.3f}±{row['Hysteresis_Std']:.3f} | "
                            f"p={row['Wilcoxon_P']:.4f} {sig} | "
                            f"δ={row['Cliffs_Delta']:.3f} ({row['Effect_Size']})\n")
                f.write("\n")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("Loading combined summary data...")
    df = load_combined_summary()
    n_models = df['Model'].nunique()
    n_scenarios = df['Scenario'].nunique()
    n_runs = df.groupby(['Model', 'Scenario']).size().iloc[0]
    print(f"  Loaded {len(df)} rows: {n_models} models × {n_scenarios} scenarios × {n_runs} runs")

    # ── Pairwise Wilcoxon + Cliff's delta for key metrics ────────────────────
    print("Running pairwise Wilcoxon signed-rank tests...")
    all_wilcoxon = []
    for metric in ['Accuracy', 'FPR', 'Tier_Transitions', 'Convergence_Step']:
        result = run_pairwise_wilcoxon(df, metric=metric)
        all_wilcoxon.append(result)
    wilcoxon_df = pd.concat(all_wilcoxon, ignore_index=True)

    # Apply Holm-Bonferroni correction across all tests
    raw_p = wilcoxon_df['P_Value'].values
    adjusted_p = holm_bonferroni(raw_p)
    wilcoxon_df['P_Value_Holm'] = adjusted_p
    wilcoxon_df['Significant_Holm_p01'] = adjusted_p < 0.01

    wilcoxon_df.to_csv(os.path.join(OUTPUT_DIR, 'wilcoxon_results.csv'), index=False)
    n_sig_raw = (raw_p < 0.01).sum()
    n_sig_adj = (adjusted_p < 0.01).sum()
    print(f"  Saved wilcoxon_results.csv ({len(wilcoxon_df)} comparisons)")
    print(f"  Significant (raw p<0.01): {n_sig_raw} | after Holm correction: {n_sig_adj}")

    # Cliff's delta separately (already in wilcoxon_df but also standalone)
    cliffs_df = wilcoxon_df[['Model_A', 'Model_B', 'Metric', 'Cliffs_Delta', 'Effect_Size']].copy()
    cliffs_df.to_csv(os.path.join(OUTPUT_DIR, 'cliffs_delta_results.csv'), index=False)
    print(f"  Saved cliffs_delta_results.csv")

    # ── Hysteresis ablation ──────────────────────────────────────────────────
    print("Running hysteresis ablation analysis...")
    ablation_df = run_hysteresis_ablation(df)
    if not ablation_df.empty:
        ablation_df.to_csv(os.path.join(OUTPUT_DIR, 'hysteresis_ablation.csv'), index=False)
        print(f"  Saved hysteresis_ablation.csv ({len(ablation_df)} rows)")
    else:
        print("  WARNING: No ablation data available")

    # ── Generate plots ───────────────────────────────────────────────────────
    print("Generating comparison plots...")
    generate_comparison_plots(df)
    generate_per_scenario_plots(df)
    print("  Saved PNG plots")

    # ── Write human-readable report ──────────────────────────────────────────
    print("Writing statistical summary report...")
    write_summary_report(df, wilcoxon_df, ablation_df)
    print("  Saved statistical_summary.txt")

    print("\n✓ Statistical analysis complete.")


if __name__ == "__main__":
    main()
