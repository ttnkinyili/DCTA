"""
Generate Publication-Quality Graphs for All Tables & Results Across Papers 1, 2, and 3.
Combines verified simulation/testbed tables from the manuscripts with verified
50-run multi-dataset empirical outputs from 03_results/real_data_validation/.
"""

import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REAL_DIR = Path("/Users/airm4/Desktop/DCTA/03_results/real_data_validation")
FIG_DIR = REAL_DIR / "figures_papers"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "figure.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def gen_paper1_figures():
    # --- Fig P1-1: Table VI & VIb (Model Progression + External Baselines) ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

    models = ["No Policy", "Single", "Hierarchical", "Base DS", "Linear", "Exponential", "ETM"]
    acc = [50.0, 62.3, 71.8, 82.4, 85.1, 87.6, 94.2]
    acc_std = [0.0, 3.8, 2.9, 2.1, 1.9, 1.7, 1.3]
    fpr = [0.0, 28.4, 19.2, 14.7, 11.3, 8.9, 3.8]
    fpr_std = [0.0, 3.5, 2.8, 2.3, 2.0, 1.8, 1.1]

    x = np.arange(len(models))
    w = 0.36
    ax1.bar(x - w / 2, acc, w, yerr=acc_std, capsize=3, label="Trust Accuracy (%)", color="#2b5c8f")
    ax1.bar(x + w / 2, fpr, w, yerr=fpr_std, capsize=3, label="FPR (%)", color="#d95f02")
    ax1.set_xticks(x)
    ax1.set_xticklabels(models, rotation=20, ha="right")
    ax1.set_ylabel("Percentage (%)")
    ax1.set_title("Paper 1 Table VI: 7-Model Progression (n=50)")
    ax1.set_ylim(0, 108)
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", alpha=0.3)

    ext_models = ["Raw Averaging", "Fixed-Weight DS", "Bayesian Beta(2,2)", "ETM"]
    ext_acc = [100.0, 71.8, 92.9, 100.0]
    ext_conv = [22.0, 9.0, 14.1, 5.2]
    x2 = np.arange(len(ext_models))
    ax2_twin = ax2.twinx()
    b1 = ax2.bar(x2 - 0.18, ext_acc, 0.35, label="Ground-Truth Acc (%)", color="#1b9e77")
    b2 = ax2_twin.bar(x2 + 0.18, ext_conv, 0.35, label="Convergence (steps)", color="#7570b3")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(ext_models, rotation=15, ha="right")
    ax2.set_ylabel("Ground-Truth Accuracy (%)", color="#1b9e77")
    ax2_twin.set_ylabel("Convergence (steps)", color="#7570b3")
    ax2.set_ylim(0, 115)
    ax2_twin.set_ylim(0, 28)
    ax2.set_title("Paper 1 Table VIb: Accuracy vs. Convergence Speed")
    lines = [b1, b2]
    labels = [l.get_label() for l in lines]
    ax2.legend(lines, labels, loc="upper right", fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p1_model_progression.png")
    plt.close()

    # --- Fig P1-2: Table VII (Empirical ETM Trust Score Evolution across 6 Scenarios) ---
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    t_pts = [0, 15, 29]
    traj = {
        "Corporate Office (Full)": ([0.795, 0.796, 0.792], "#1b9e77", "-o"),
        "Remote VPN (Full)": ([0.787, 0.787, 0.783], "#2b5c8f", "--s"),
        "Public Wi-Fi (Limited)": ([0.570, 0.606, 0.604], "#e6ab02", "-^"),
        "BYOD Home (Limited)": ([0.558, 0.607, 0.599], "#d95f02", "--d"),
        "Untrusted + Geofence (Deny)": ([0.360, 0.343, 0.346], "#7570b3", "-v"),
        "Compromised (Deny)": ([0.227, 0.302, 0.299], "#e7298a", "-x"),
    }
    for label, (vals, col, fmt) in traj.items():
        ax.plot(t_pts, vals, fmt, color=col, linewidth=2, markersize=6, label=label)
    ax.axhline(0.75, color="green", linestyle=":", linewidth=1.2, label=r"$\tau_{\mathrm{full}} = 0.75$")
    ax.axhline(0.45, color="red", linestyle=":", linewidth=1.2, label=r"$\tau_{\mathrm{deny}} = 0.45$")
    ax.axhspan(0.75, 1.0, color="green", alpha=0.05)
    ax.axhspan(0.45, 0.75, color="orange", alpha=0.05)
    ax.axhspan(0.0, 0.45, color="red", alpha=0.05)
    ax.set_xticks(t_pts)
    ax.set_xticklabels(["t = 0", "t = 15", "t = 29"])
    ax.set_ylabel(r"Trust Score $\Psi(t)$")
    ax.set_ylim(0.1, 0.95)
    ax.set_title("Paper 1 Table VII: Empirical ETM Trust Score Evolution (Testbed)")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p1_scenario_trajectories.png")
    plt.close()

    # --- Fig P1-3: Real-Telemetry Track A, Track B, Track C Synthesis ---
    ta = pd.read_csv(REAL_DIR / "track_a_summary.csv")
    tb = pd.read_csv(REAL_DIR / "track_b_summary.csv")
    tc = pd.read_csv(REAL_DIR / "track_c_scenarios_summary.csv")

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.5))
    # Panel A: Track A
    ds_list = ["unsw_nb15_4", "hikari2021", "ton_iot_network", "edge_iiotset_test"]
    ds_lbls = ["UNSW-NB15", "HIKARI-2021", "TON_IoT", "Edge-IIoT"]
    m_list = ["dcta_spatial_ds", "dcta_long_horizon_only", "dcta_ensemble_hysteresis", "raw_averaging"]
    x = np.arange(len(ds_list))
    w = 0.19
    for i, m in enumerate(m_list):
        vals = [ta[(ta["dataset_id"] == d) & (ta["model"] == m)]["auroc_mean"].values[0] for d in ds_list]
        axes[0].bar(x + (i - 1.5) * w, vals, w, label=m)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(ds_lbls, rotation=15)
    axes[0].set_ylabel("Mean AUROC (50 runs)")
    axes[0].set_title("Track A: Cross-Dataset AUROC")
    axes[0].set_ylim(0.2, 1.05)
    axes[0].legend(fontsize=7)
    axes[0].grid(axis="y", alpha=0.3)

    # Panel B: Track B LODO & Pooled
    tb_cases = [("Track_B_LODO", "hikari2021", "LODO: HIKARI"), ("Track_B_LODO", "unsw_nb15_4", "LODO: UNSW"), ("Track_B_Pooled", "POOLED_ALL", "Pooled All")]
    xb = np.arange(len(tb_cases))
    for i, m in enumerate(["dcta_ensemble_hysteresis", "dcta_fixed_weight_ds", "raw_averaging"]):
        vals = [tb[(tb["pathway"] == pw) & (tb["held_out_dataset"] == hd) & (tb["model"] == m)]["auroc_mean"].values[0] for pw, hd, _ in tb_cases]
        axes[1].bar(xb + (i - 1) * 0.25, vals, 0.25, label=m)
    axes[1].set_xticks(xb)
    axes[1].set_xticklabels([c[2] for c in tb_cases])
    axes[1].set_ylabel("Mean AUROC (50 runs)")
    axes[1].set_title("Track B: LODO & Pooled Transfer")
    axes[1].set_ylim(0.1, 0.95)
    axes[1].legend(fontsize=7)
    axes[1].grid(axis="y", alpha=0.3)

    # Panel C: Track C 6 Scenarios
    scens = ["corporate_office", "remote_vpn", "public_wifi", "byod", "untrusted_device_geofence", "compromised"]
    sc_lbls = ["Corp", "VPN", "Wi-Fi", "BYOD", "Geofence", "Compromised"]
    xc = np.arange(len(scens))
    for i, m in enumerate(["dcta_ensemble_hysteresis", "dcta_spatial_ds", "raw_averaging"]):
        vals = [tc[(tc["scenario"] == s) & (tc["model"] == m)]["bal_acc_mean"].values[0] for s in scens]
        axes[2].bar(xc + (i - 1) * 0.25, vals, 0.25, label=m)
    axes[2].set_xticks(xc)
    axes[2].set_xticklabels(sc_lbls, rotation=20, ha="right")
    axes[2].set_ylabel("Mean Balanced Accuracy")
    axes[2].set_title("Track C: 6 Scenarios (Composite)")
    axes[2].set_ylim(0, 1.1)
    axes[2].legend(fontsize=7)
    axes[2].grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p1_real_track_a_b_c.png")
    plt.close()


def gen_paper2_figures():
    # --- Fig P2-1: Table VIII (Public Wi-Fi) & Table X (All Scenarios) ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    methods = ["No Weighting", "Fixed-Weight DS", "Bayesian Avg", "Variance-Weighted DS"]
    fpr_wifi = [34.2, 28.4, 19.7, 7.5]
    acc_wifi = [58.3, 65.8, 73.4, 94.2]
    x = np.arange(len(methods))
    ax1.bar(x - 0.18, acc_wifi, 0.35, label="Correct Classification (%)", color="#2b5c8f")
    ax1.bar(x + 0.18, fpr_wifi, 0.35, label="FPR (%)", color="#d95f02")
    ax1.set_xticks(x)
    ax1.set_xticklabels(methods, rotation=15, ha="right")
    ax1.set_ylabel("Percentage (%)")
    ax1.set_title("Paper 2 Table VIII: Public Wi-Fi FPR & Accuracy")
    ax1.set_ylim(0, 105)
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", alpha=0.3)

    acc_all = [58.3, 71.8, 78.4, 94.2]
    fpr_all = [34.2, 28.4, 19.7, 7.5]
    ax2.bar(x - 0.18, acc_all, 0.35, label="Trust Accuracy (%)", color="#1b9e77")
    ax2.bar(x + 0.18, fpr_all, 0.35, label="Mean FPR (%)", color="#e7298a")
    ax2.set_xticks(x)
    ax2.set_xticklabels(methods, rotation=15, ha="right")
    ax2.set_ylabel("Percentage (%)")
    ax2.set_title("Paper 2 Table X: All-Scenario Comparison")
    ax2.set_ylim(0, 105)
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p2_public_wifi_and_methods.png")
    plt.close()

    # --- Fig P2-2: Table IX (Conflict Detection) & Table XIIa (Ablation) ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3))
    c_metrics = ["Conflict K", "Fused m(Theta)", "BetP(Safe)"]
    fixed_c = [0.18, 0.22, 0.55]
    var_c = [0.42, 0.55, 0.48]
    xc = np.arange(len(c_metrics))
    ax1.bar(xc - 0.18, fixed_c, 0.35, label="Fixed-Weight DS", color="#7570b3")
    ax1.bar(xc + 0.18, var_c, 0.35, label="Variance-Weighted DS", color="#2b5c8f")
    ax1.axhline(0.45, color="red", linestyle=":", label=r"$\tau_{\mathrm{deny}}=0.45$")
    ax1.set_xticks(xc)
    ax1.set_xticklabels(c_metrics)
    ax1.set_ylabel("Mass / Probability Value")
    ax1.set_ylim(0, 0.7)
    ax1.set_title("Paper 2 Table IX: Compromised Host Conflict")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", alpha=0.3)

    abl_m = ["Variance + Avg", "Fixed + DS", "Variance + DS"]
    abl_acc = [82.6, 71.8, 94.2]
    abl_fpr = [16.8, 28.4, 7.5]
    xa = np.arange(len(abl_m))
    ax2.bar(xa - 0.18, abl_acc, 0.35, label="Trust Accuracy (%)", color="#1b9e77")
    ax2.bar(xa + 0.18, abl_fpr, 0.35, label="Mean FPR (%)", color="#d95f02")
    ax2.set_xticks(xa)
    ax2.set_xticklabels(abl_m)
    ax2.set_ylabel("Percentage (%)")
    ax2.set_ylim(0, 105)
    ax2.set_title("Paper 2 Table XIIa: Component Ablation")
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p2_conflict_and_ablation.png")
    plt.close()

    # --- Fig P2-3: Table XI (Latency Breakdown) ---
    fig, ax = plt.subplots(figsize=(8.5, 4.0))
    comps = ["Pignistic", "Weight Norm", "Mass Constr.", "Variance Calc", "OPA Eval", "DS Fusion", "Redis I/O"]
    lats = [0.1, 0.3, 0.4, 2.1, 3.2, 3.8, 8.4]
    y = np.arange(len(comps))
    bars = ax.barh(y, lats, color=["#66a61e", "#66a61e", "#66a61e", "#2b5c8f", "#7570b3", "#2b5c8f", "#d95f02"])
    ax.set_yticks(y)
    ax.set_yticklabels(comps)
    ax.set_xlabel("Latency (ms) — Total = 18.3 ms (Target ≤ 20 ms)")
    ax.set_title("Paper 2 Table XI: Testbed Evaluation Epoch Latency Breakdown")
    for b, v in zip(bars, lats):
        ax.text(v + 0.15, b.get_y() + b.get_height() / 2, f"{v:.1f} ms", va="center", fontsize=8.5)
    ax.set_xlim(0, 10.2)
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p2_latency_breakdown.png")
    plt.close()

    # --- Fig P2-4: Alpha Sensitivity (Sim Table XIIb vs Real Telemetry) & Missingness ---
    sens = pd.read_csv(REAL_DIR / "sensitivity_sweeps.csv")
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))

    alphas_sim = [1, 5, 10, 20, 50]
    acc_sim = [74.3, 87.1, 94.2, 91.8, 85.6]
    fpr_sim = [22.1, 13.4, 7.5, 9.2, 14.8]
    axes[0].plot(alphas_sim, acc_sim, "-o", color="#1b9e77", label="Trust Accuracy (%)")
    axes[0].plot(alphas_sim, fpr_sim, "--s", color="#d95f02", label="Mean FPR (%)")
    axes[0].axvline(10, color="gray", linestyle=":", label=r"Canonical $\alpha=10$")
    axes[0].set_xscale("log")
    axes[0].set_xlabel(r"$\alpha$ (log scale)")
    axes[0].set_ylabel("Percentage (%)")
    axes[0].set_title("Sim (Table XIIb): Inverted-U")
    axes[0].legend(fontsize=7.5)
    axes[0].grid(alpha=0.3)

    for ds, lbl, col in [("hikari2021", "HIKARI-2021", "#2b5c8f"), ("unsw_nb15_4", "UNSW-NB15", "#e7298a")]:
        sa = sens[(sens["dataset_id"] == ds) & (sens["sweep"] == "alpha")]
        axes[1].plot(sa["param_value"], sa["auroc"], "-o", color=col, label=lbl)
    axes[1].axvline(10, color="green", linestyle=":", label=r"Paper $\alpha=10$")
    axes[1].axvline(100, color="red", linestyle=":", label=r"Code $\alpha=100$")
    axes[1].set_xscale("log")
    axes[1].set_xlabel(r"$\alpha$ (log scale)")
    axes[1].set_ylabel("AUROC")
    axes[1].set_title(r"Real Data: $\alpha=10$ vs. $\alpha=100$")
    axes[1].legend(fontsize=7.5)
    axes[1].grid(alpha=0.3)

    for ds, lbl, col in [("hikari2021", "HIKARI-2021", "#2b5c8f"), ("unsw_nb15_4", "UNSW-NB15", "#e7298a")]:
        sm = sens[(sens["dataset_id"] == ds) & (sens["sweep"] == "missingness")]
        axes[2].plot(sm["param_value"] * 100, sm["auroc"], "-s", color=col, label=lbl)
    axes[2].set_xlabel("Random Indicator Missingness (%)")
    axes[2].set_ylabel("AUROC")
    axes[2].set_ylim(0.5, 0.95)
    axes[2].set_title("Real Data: Vacuous-Mass Robustness")
    axes[2].legend(fontsize=7.5)
    axes[2].grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p2_alpha_sim_vs_real_and_missingness.png")
    plt.close()


def gen_paper3_figures():
    # --- Fig P3-1: Table X (Decay Trajectories) & Table XI (False Revocation Rate) ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    t = [0, 15, 29]
    ax1.plot(t, [0.709, 0.202, 0.050], "--o", color="#d95f02", label="Corp: Linear")
    ax1.plot(t, [0.706, 0.202, 0.050], ":s", color="#e7298a", label="Corp: Exponential")
    ax1.plot(t, [0.795, 0.796, 0.792], "-o", color="#1b9e77", linewidth=2.2, label="Corp: Ensemble")
    ax1.plot(t, [0.570, 0.606, 0.604], "-^", color="#2b5c8f", linewidth=2.0, label="Wi-Fi: Ensemble")
    ax1.plot(t, [0.227, 0.302, 0.299], "-x", color="#7570b3", linewidth=2.0, label="Compromised: Ensemble")
    ax1.axhline(0.75, color="green", linestyle=":", alpha=0.7)
    ax1.axhline(0.45, color="red", linestyle=":", alpha=0.7)
    ax1.set_xticks(t)
    ax1.set_xticklabels(["t = 0", "t = 15", "t = 29"])
    ax1.set_ylabel(r"Trust Score $\Psi(t)$")
    ax1.set_title("Paper 3 Table X: Pure Decay Collapse vs. Ensemble")
    ax1.legend(fontsize=7.5)
    ax1.grid(alpha=0.3)

    scens = ["Corporate", "Remote VPN", "Public Wi-Fi", "BYOD"]
    lin_fpr = [72.4, 68.9, 89.3, 91.2]
    exp_fpr = [86.2, 83.7, 94.1, 95.8]
    ens_fpr = [0.0, 0.0, 3.2, 4.8]
    x = np.arange(len(scens))
    ax2.bar(x - 0.25, lin_fpr, 0.25, label="Linear Decay", color="#d95f02")
    ax2.bar(x, exp_fpr, 0.25, label="Exponential Decay", color="#e7298a")
    ax2.bar(x + 0.25, ens_fpr, 0.25, label="Dual-Horizon Ensemble", color="#1b9e77")
    ax2.set_xticks(x)
    ax2.set_xticklabels(scens)
    ax2.set_ylabel("False Revocation Rate (%)")
    ax2.set_ylim(0, 108)
    ax2.set_title("Paper 3 Table XI: False Revocation Rate (n=50)")
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p3_decay_trajectories_and_fpr.png")
    plt.close()

    # --- Fig P3-2: Table XIIa (Ablation) & XIIb (Lambda Sensitivity) ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    configs = ["Full Ensemble", "No Hysteresis", "No Inertia", "No Exp. Decay"]
    acc = [99.89, 99.99, 36.16, 99.89]
    conv = [5.0, 5.0, 23.6, 12.8]
    x = np.arange(len(configs))
    ax1_t = ax1.twinx()
    b1 = ax1.bar(x - 0.18, acc, 0.35, label="Ground-Truth Acc (%)", color="#2b5c8f")
    b2 = ax1_t.bar(x + 0.18, conv, 0.35, label="Convergence (steps)", color="#e6ab02")
    ax1.set_xticks(x)
    ax1.set_xticklabels(configs, rotation=15, ha="right")
    ax1.set_ylabel("Accuracy (%)", color="#2b5c8f")
    ax1_t.set_ylabel("Convergence (steps)", color="#b38200")
    ax1.set_ylim(0, 115)
    ax1_t.set_ylim(0, 28)
    ax1.set_title("Paper 3 Table XIIa: Temporal Ablation Study")
    ax1.legend([b1, b2], [b1.get_label(), b2.get_label()], loc="lower left", fontsize=8)
    ax1.grid(axis="y", alpha=0.3)

    lams = [1.0, 2.0, 3.0, 5.0, 7.0]
    lam_conv = [24.9, 7.7, 5.0, 9.2, 12.3]
    ax2.plot(lams, lam_conv, "-o", color="#7570b3", linewidth=2.2, markersize=7)
    ax2.axvline(3.0, color="green", linestyle=":", label=r"Optimal $\lambda=3.0$ (5.0 steps)")
    ax2.set_xlabel(r"Decay Rate $\lambda$")
    ax2.set_ylabel("Convergence Time (steps)")
    ax2.set_title(r"Paper 3 Table XIIb: U-Shaped Convergence vs. $\lambda$")
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p3_ablation_and_lambda.png")
    plt.close()

    # --- Fig P3-3: Real-Data Non-Stationary Temporal Blinding & Hysteresis Stability ---
    ta = pd.read_csv(REAL_DIR / "track_a_summary.csv")
    tc = pd.read_csv(REAL_DIR / "track_c_scenarios_summary.csv")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

    ctx = ["UNSW-NB15\n(Track A)", "HIKARI-2021\n(Track A)", "Compromised\n(Track C 90-step)"]
    ens_auroc = [
        ta[(ta["dataset_id"] == "unsw_nb15_4") & (ta["model"] == "dcta_ensemble_hysteresis")]["auroc_mean"].values[0],
        ta[(ta["dataset_id"] == "hikari2021") & (ta["model"] == "dcta_ensemble_hysteresis")]["auroc_mean"].values[0],
        tc[(tc["scenario"] == "compromised") & (tc["model"] == "dcta_ensemble_hysteresis")]["auroc_mean"].values[0],
    ]
    spa_auroc = [
        ta[(ta["dataset_id"] == "unsw_nb15_4") & (ta["model"] == "dcta_spatial_ds")]["auroc_mean"].values[0],
        ta[(ta["dataset_id"] == "hikari2021") & (ta["model"] == "dcta_spatial_ds")]["auroc_mean"].values[0],
        tc[(tc["scenario"] == "compromised") & (tc["model"] == "dcta_spatial_ds")]["auroc_mean"].values[0],
    ]
    long_auroc = [
        ta[(ta["dataset_id"] == "unsw_nb15_4") & (ta["model"] == "dcta_long_horizon_only")]["auroc_mean"].values[0],
        ta[(ta["dataset_id"] == "hikari2021") & (ta["model"] == "dcta_long_horizon_only")]["auroc_mean"].values[0],
        np.nan,
    ]
    x = np.arange(len(ctx))
    ax1.bar(x - 0.25, spa_auroc, 0.25, label="Spatial DS (No w_short decay)", color="#1b9e77")
    ax1.bar(x, [v if not np.isnan(v) else 0 for v in long_auroc], 0.25, label="Long-Horizon Only (0.5/0.5)", color="#2b5c8f")
    ax1.bar(x + 0.25, ens_auroc, 0.25, label="Ensemble (w_short session-age decay)", color="#d95f02")
    ax1.set_xticks(x)
    ax1.set_xticklabels(ctx)
    ax1.set_ylabel("Mean AUROC (50 runs)")
    ax1.set_ylim(0.4, 1.05)
    ax1.set_title("Real Data: Late-Session Blinding vs. Constant Freshness")
    ax1.legend(fontsize=7.5)
    ax1.grid(axis="y", alpha=0.3)

    dss = ["unsw_nb15_4", "hikari2021", "ton_iot_network"]
    ds_names = ["UNSW-NB15", "HIKARI-2021", "TON_IoT"]
    noh_flap = [ta[(ta["dataset_id"] == d) & (ta["model"] == "dcta_no_hysteresis")]["flapping_per_100_mean"].values[0] for d in dss]
    hys_flap = [ta[(ta["dataset_id"] == d) & (ta["model"] == "dcta_ensemble_hysteresis")]["flapping_per_100_mean"].values[0] for d in dss]
    x2 = np.arange(len(dss))
    ax2.bar(x2 - 0.18, noh_flap, 0.35, label="Without Hysteresis", color="#d95f02")
    ax2.bar(x2 + 0.18, hys_flap, 0.35, label=r"With Hysteresis ($\delta_{up}=0.03, \delta_{down}=0.02$)", color="#1b9e77")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(ds_names)
    ax2.set_ylabel("Tier Transitions per 100 Steps")
    ax2.set_title("Real Data: Hysteresis Flapping Reduction (p_holm < 0.0001)")
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_p3_real_longitudinal_and_hysteresis.png")
    plt.close()


if __name__ == "__main__":
    gen_paper1_figures()
    gen_paper2_figures()
    gen_paper3_figures()
    print(f"Generated all 10 multi-panel paper figures in {FIG_DIR}")
