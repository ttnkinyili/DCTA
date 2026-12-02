"""
Pathway 2 (Track B): Harmonized Pooled & Leave-One-Dataset-Out (LODO) Evaluation
+ Publication-Quality Figure Generation (Part I) from Verified Experimental Outputs.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dataset_adapters import load_hikari, load_toniot, load_unsw
from telemetry_normalizer import TelemetryNormalizer
from run_real_data_experiments import _evaluate_sequence, SEEDS

OUT_DIR = Path("/Users/airm4/Desktop/DCTA/03_results/real_data_validation")
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

COMMON_SPECS = {
    "Network": {"n_dur": "two_sided_log", "n_rate": "two_sided_log"},
    "Data": {"d_bytes": "two_sided_log", "d_anom": "one_sided_anomaly"},
    "App": {"a_act": "two_sided_log", "a_anom": "one_sided_anomaly"},
}


def _to_common(df: pd.DataFrame, ds: str) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    if ds == "hikari2021":
        out["n_dur"] = pd.to_numeric(df["flow_duration"], errors="coerce").fillna(0.0)
        out["n_rate"] = pd.to_numeric(df["flow_pkts_per_sec"], errors="coerce").fillna(0.0)
        out["d_bytes"] = pd.to_numeric(df["payload_bytes_per_second"], errors="coerce").fillna(0.0)
        out["d_anom"] = pd.to_numeric(df["flow_RST_flag_count"], errors="coerce").fillna(0.0)
        out["a_act"] = pd.to_numeric(df["active.avg"], errors="coerce").fillna(0.0)
        out["a_anom"] = pd.to_numeric(df["fwd_PSH_flag_count"], errors="coerce").fillna(0.0)
    elif ds == "ton_iot_network":
        out["n_dur"] = pd.to_numeric(df["duration"], errors="coerce").fillna(0.0)
        out["n_rate"] = pd.to_numeric(df["src_pkts"], errors="coerce").fillna(0.0)
        out["d_bytes"] = pd.to_numeric(df["src_bytes"], errors="coerce").fillna(0.0)
        out["d_anom"] = pd.to_numeric(df["missed_bytes"], errors="coerce").fillna(0.0)
        out["a_act"] = pd.to_numeric(df["dst_bytes"], errors="coerce").fillna(0.0)
        out["a_anom"] = (1.0 - pd.to_numeric(df["dns_ok"], errors="coerce").fillna(1.0))
    elif ds == "unsw_nb15_4":
        out["n_dur"] = pd.to_numeric(df["dur"], errors="coerce").fillna(0.0)
        out["n_rate"] = pd.to_numeric(df["Sload"], errors="coerce").fillna(0.0)
        out["d_bytes"] = pd.to_numeric(df["sbytes"], errors="coerce").fillna(0.0)
        out["d_anom"] = pd.to_numeric(df["sloss"], errors="coerce").fillna(0.0)
        out["a_act"] = pd.to_numeric(df["dbytes"], errors="coerce").fillna(0.0)
        out["a_anom"] = pd.to_numeric(df["ct_srv_src"], errors="coerce").fillna(0.0)
    out["label"] = df["label"].to_numpy(dtype=int)
    out["dataset_id"] = ds
    return out


def run_track_b():
    print("=== Running Track B: Harmonized Pooled & LODO Transfer ===")
    df_hik, _ = load_hikari("/Users/airm4/Desktop/DCTA/08_datasets/hikari2021/ALLFLOWMETER_HIKARI2021.csv", max_rows=30000)
    df_ton, _ = load_toniot("/Users/airm4/Desktop/DCTA/08_datasets/ton_iot/train_test_network.csv", max_rows=30000)
    df_unsw, _ = load_unsw("/Users/airm4/Desktop/DCTA/08_datasets/unsw_nb15/UNSW-NB15_4.csv", max_rows=30000)

    parts = {
        "hikari2021": _to_common(df_hik, "hikari2021"),
        "ton_iot_network": _to_common(df_ton, "ton_iot_network"),
        "unsw_nb15_4": _to_common(df_unsw, "unsw_nb15_4"),
    }
    flat_specs = {k: v for d in COMMON_SPECS.values() for k, v in d.items()}
    rows = []

    # 1. LODO: fit normalizer on benign of 2 datasets, evaluate on held-out 3rd dataset
    for held_out in parts.keys():
        train_df = pd.concat([v for k, v in parts.items() if k != held_out], ignore_index=True)
        test_df = parts[held_out].reset_index(drop=True)
        norm = TelemetryNormalizer(flat_specs).fit(train_df[train_df["label"] == 0])
        test_norm = norm.transform_dataframe(test_df)
        labels = test_df["label"].to_numpy(dtype=int)

        # 50-run evaluation on held-out dataset
        for run_id, seed in enumerate(SEEDS):
            rng = np.random.default_rng(seed)
            idx = np.sort(rng.choice(len(test_norm), size=min(600, len(test_norm)), replace=False))
            sub = test_norm.iloc[idx]
            lbl = labels[idx]
            if len(np.unique(lbl)) < 2:
                continue
            for model_name in ["dcta_ensemble_hysteresis", "dcta_fixed_weight_ds", "raw_averaging"]:
                m = _evaluate_sequence(sub, lbl, COMMON_SPECS, model_name, alpha=10.0, reset_every=40)
                m.update({"pathway": "Track_B_LODO", "held_out_dataset": held_out, "run_id": run_id, "model": model_name})
                rows.append(m)

    # 2. Pooled evaluation (fit on 40% train of all 3 combined, test on 60% test of all 3 combined)
    pooled_train, pooled_test = [], []
    for k, df_p in parts.items():
        cut = int(0.4 * len(df_p))
        pooled_train.append(df_p.iloc[:cut])
        pooled_test.append(df_p.iloc[cut:])
    tr = pd.concat(pooled_train, ignore_index=True)
    te = pd.concat(pooled_test, ignore_index=True)
    norm_p = TelemetryNormalizer(flat_specs).fit(tr[tr["label"] == 0])
    te_norm = norm_p.transform_dataframe(te)
    te_lbl = te["label"].to_numpy(dtype=int)
    for run_id, seed in enumerate(SEEDS):
        rng = np.random.default_rng(seed)
        idx = np.sort(rng.choice(len(te_norm), size=900, replace=False))
        sub = te_norm.iloc[idx]
        lbl = te_lbl[idx]
        for model_name in ["dcta_ensemble_hysteresis", "dcta_fixed_weight_ds", "raw_averaging"]:
            m = _evaluate_sequence(sub, lbl, COMMON_SPECS, model_name, alpha=10.0, reset_every=40)
            m.update({"pathway": "Track_B_Pooled", "held_out_dataset": "POOLED_ALL", "run_id": run_id, "model": model_name})
            rows.append(m)

    res_df = pd.DataFrame(rows)
    res_df.to_csv(OUT_DIR / "track_b_lodo_pooled_50runs.csv", index=False)
    summary = res_df.groupby(["pathway", "held_out_dataset", "model"]).agg(
        auroc_mean=("auroc", "mean"),
        auroc_std=("auroc", "std"),
        bal_acc_mean=("balanced_accuracy", "mean"),
        fpr_deny_mean=("fpr_deny", "mean"),
        flapping_mean=("flapping_per_100", "mean"),
    ).reset_index()
    summary.to_csv(OUT_DIR / "track_b_summary.csv", index=False)
    print("Track B saved.")


def generate_figures():
    print("=== Generating Publication-Quality Figures ===")
    plt.rcParams.update({"font.size": 10, "figure.dpi": 150})

    # Fig 1: Track A Cross-Dataset AUROC & Balanced Accuracy Comparison
    sum_df = pd.read_csv(OUT_DIR / "track_a_summary.csv")
    key_models = [
        "dcta_ensemble_hysteresis", "dcta_no_hysteresis", "dcta_spatial_ds",
        "dcta_fixed_weight_ds", "raw_averaging", "bayesian_beta", "single_domain"
    ]
    sub = sum_df[sum_df["model"].isin(key_models)]
    datasets = ["unsw_nb15_4", "hikari2021", "ton_iot_network", "edge_iiotset_test"]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(len(datasets))
    width = 0.11
    for i, m in enumerate(key_models):
        vals = [sub[(sub["dataset_id"] == d) & (sub["model"] == m)]["auroc_mean"].values[0] for d in datasets]
        ax.bar(x + (i - 3) * width, vals, width, label=m)
    ax.set_xticks(x)
    ax.set_xticklabels(["UNSW-NB15", "HIKARI-2021", "TON_IoT", "Edge-IIoTset"])
    ax.set_ylabel("Mean AUROC (50 runs)")
    ax.set_title("Track A: Cross-Dataset Trust-State Discrimination (AUROC)")
    ax.set_ylim(0.3, 1.02)
    ax.legend(fontsize=8, ncol=2)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig1_track_a_auroc_comparison.png")
    plt.savefig(FIG_DIR / "fig1_track_a_auroc_comparison.pdf")
    plt.close()

    # Fig 2: 50-Run Flapping & Hysteresis Effect
    raw_df = pd.read_csv(OUT_DIR / "track_a_50runs_raw.csv")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    hyst_models = ["dcta_ensemble_hysteresis", "dcta_no_hysteresis", "dcta_spatial_ds", "raw_averaging"]
    data_box = [raw_df[(raw_df["dataset_id"] == "unsw_nb15_4") & (raw_df["model"] == m)]["flapping_per_100"].values for m in hyst_models]
    ax.boxplot(data_box, labels=["DCTA + Hysteresis", "DCTA No-Hysteresis", "Spatial DS", "Raw Averaging"])
    ax.set_ylabel("Tier Transitions per 100 Steps")
    ax.set_title("Decision Stability (Flapping Frequency) on Longitudinal UNSW-NB15 (50 Runs)")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig2_flapping_stability_unsw.png")
    plt.close()

    # Fig 3: Sensitivity Sweeps (alpha & missingness)
    sens = pd.read_csv(OUT_DIR / "sensitivity_sweeps.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ds in ["unsw_nb15_4", "hikari2021"]:
        s_a = sens[(sens["dataset_id"] == ds) & (sens["sweep"] == "alpha")]
        axes[0].plot(s_a["param_value"], s_a["auroc"], marker="o", label=ds)
        s_m = sens[(sens["dataset_id"] == ds) & (sens["sweep"] == "missingness")]
        axes[1].plot(s_m["param_value"] * 100, s_m["auroc"], marker="s", label=ds)
    axes[0].set_xscale("log")
    axes[0].set_xlabel("Variance Penalty Alpha (log scale)")
    axes[0].set_ylabel("AUROC")
    axes[0].set_title("Sensitivity to Alpha (10 vs 100)")
    axes[0].legend()
    axes[0].grid(alpha=0.3)
    axes[1].set_xlabel("Random Indicator Missingness (%)")
    axes[1].set_ylabel("AUROC")
    axes[1].set_title("Robustness to Telemetry Missingness")
    axes[1].legend()
    axes[1].grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig3_sensitivity_alpha_missingness.png")
    plt.close()

    # Fig 4: Temporal Resolution Sweep on UNSW-NB15
    res_df = pd.read_csv(OUT_DIR / "unsw_temporal_resolution_sweep.csv")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for m, g in res_df.groupby("model"):
        ax.plot(g["dt_seconds"], g["auroc"], marker="o", label=m)
    ax.set_xlabel("Epoch Aggregation Interval Δt (seconds)")
    ax.set_ylabel("AUROC")
    ax.set_title("UNSW-NB15 Longitudinal Sampling Resolution Sensitivity")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig4_temporal_resolution_unsw.png")
    plt.close()

    # Fig 5: Track C 6-Scenario Comparison
    tc = pd.read_csv(OUT_DIR / "track_c_scenarios_summary.csv")
    fig, ax = plt.subplots(figsize=(10, 5))
    scens = ["corporate_office", "remote_vpn", "public_wifi", "byod", "untrusted_device_geofence", "compromised"]
    x = np.arange(len(scens))
    m_list = ["dcta_ensemble_hysteresis", "dcta_fixed_weight_ds", "raw_averaging"]
    for i, m in enumerate(m_list):
        vals = [tc[(tc["scenario"] == s) & (tc["model"] == m)]["bal_acc_mean"].values[0] for s in scens]
        ax.bar(x + (i - 1) * 0.25, vals, 0.25, label=m)
    ax.set_xticks(x)
    ax.set_xticklabels(scens, rotation=20, ha="right")
    ax.set_ylabel("Mean Balanced Accuracy (50 runs)")
    ax.set_title("Track C (Controlled Composite): 6 Canonical Enterprise Scenarios")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig5_track_c_6_scenarios.png")
    plt.close()
    print(f"Figures saved to {FIG_DIR}")


if __name__ == "__main__":
    run_track_b()
    generate_figures()
