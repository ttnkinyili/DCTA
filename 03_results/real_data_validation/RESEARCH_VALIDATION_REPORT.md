# DCTA Multi-Dataset Empirical Validation Report (Gates 1–8)

**Date:** 2026-11-30  
**Repositories:** `/Users/airm4/Desktop/DCTA` (public) and `/Users/airm4/Desktop/DCTA_Private` (private)  
**Reproducibility Artifacts:** `02_src/test_model_validity.py`, `02_src/build_dataset_manifest_and_matrix.py`, `02_src/canonical_schema.py`, `02_src/telemetry_normalizer.py`, `02_src/dataset_adapters.py`, `02_src/real_data_engine.py`, `02_src/run_real_data_experiments.py`, `02_src/run_track_b_and_figures.py`

---

## 1. Gate 1 — Repository & Model Audit
- **Mathematical Model Verified:** `MassFunction` (`02_src/ds_utils.py`), `EnsembleTrustEngine` (`02_src/ensemble_trust_simulator.py`), `TrustSimulator` (`DCTA_Private/04_src/dynamic_trust_weighting_time.py`).
- **Automated Unit Tests:** 14/14 passed (`pytest -v 02_src/test_model_validity.py`), verifying BPA bounds, unit mass sum, vacuous identity, DS commutativity/associativity, total-conflict exception handling, variance weight limits, exponential decay monotonicity, access-tier ordering, and hysteresis margins.
- **Discrepancies Recorded (Not Silently Altered):**
  1. **Variance Penalty $\alpha$:** `dynamic_trust_weighting.py` and `dynamic_trust_weighting_time.py` use `alpha = 100`, whereas `final_consistency_audit.md` and all manuscripts state `alpha = 10`. Both `alpha = 10` (`dcta_ensemble_hysteresis`) and `alpha = 100` (`dcta_ensemble_alpha100`) were evaluated explicitly.
  2. **Domain Naming:** Code domains are `['Network', 'Data', 'Device', 'App']` (with `Identity` as a sub-parameter of `Device`), whereas Paper 1 abstract lists `Identity, Device, Network, Application`.

---

## 2. Gate 2 — Dataset Provenance, Eligibility & Coverage
| Dataset | Status | Rows | SHA-256 (Verified) | Temporal Support | Eligibility |
|:---|:---|---:|:---|:---|:---|
| **UNSW-NB15 Part 4** | Acquired | 440,044 | `cdf56369...` | Real Unix `Stime`/`Ltime` (12,084 s) | Primary longitudinal + static |
| **HIKARI-2021** | Acquired | 555,278 | `fddcf2a9...` | Flow-ordered by `originh` (no epoch ts) | Primary static + sequence |
| **TON_IoT Network** | Acquired | 211,043 | `26ddc513...` | None (static flows) | Primary static fusion |
| **Edge-IIoTset (test)** | Acquired | 381,935 | `d1a0b542...` | None (no entity ID or ts) | Auxiliary IoT (shortcut cols excluded) |
| **LANL 2015** | Blocked | — | — | 404 on direct HTTP; portal-gated | Unavailable in current run |
| **DARPA OpTC** | Excluded | — | — | >1 TB eCAR JSON | Infeasible storage |
| **CSE-CIC-IDS2018** | Excluded | — | — | CICFlowMeter-V3 defects | Excluded quality |

---

## 3. Gate 5–7 — Core Empirical Findings (50-Run Paired Protocol, Seeds 42..91)

### 3.1 Track A: Independent Cross-Dataset Evaluation
- **UNSW-NB15 (Longitudinal Network Telemetry):**
  - `dcta_spatial_ds` (variance-weighted DS without temporal blinding): **AUROC = 0.9545**, **Balanced Acc = 0.8347**, **FPR_deny = 0.0000**.
  - `dcta_long_horizon_only` (`0.5 * T_inst + 0.5 * T_prev * D_long`): **AUROC = 0.8969**, **Balanced Acc = 0.7179**.
  - `dcta_ensemble_hysteresis` (`w_short = exp(-0.1 * t)`): **AUROC = 0.5617**, **Flapping = 2.77/100** (vs `4.01/100` without hysteresis, Holm-corrected $p < 0.0001$, paired $r = 0.9984$).
  - `dcta_ensemble_alpha100`: **AUROC = 0.5344** (worse than $\alpha=10$, $p_{\text{holm}} < 0.0001$).
- **HIKARI-2021 (Encrypted Flows):**
  - `dcta_long_horizon_only`: **AUROC = 0.8900** (best DS variant), `dcta_spatial_ds`: **AUROC = 0.8176**, `dcta_ensemble_hysteresis`: **AUROC = 0.7300** (Flapping **1.61/100** vs `5.77/100` no-hysteresis, $p_{\text{holm}} < 0.0001$).
- **TON_IoT Network & Edge-IIoTset (Static/App-Payload Heavy):**
  - Unsupervised benign-MAD flow indicators yield near-chance AUROC (`0.35–0.49` on TON_IoT, `0.50–0.64` on Edge-IIoTset) because application-layer `password`/`xss`/`injection`/`backdoor` flows mimic normal packet/byte statistics. This defines a clear boundary condition: flow-rate ZTA scoring requires supervised App-layer inspection for payload-borne attacks.

### 3.2 Critical Architectural Discovery: Late-Session Temporal Blinding
In `EnsembleTrustEngine.calculate_ensemble_trust()`, $w_{\text{short}}(t) = e^{-0.1 t}$ decays to $0.05$ by $t = 30$ min and $w_{\text{history}} = 1 - w_{\text{short}} \to 0.95$. While effective in stationary simulations where compromise starts at $t = 0$, on real non-stationary traffic where attacks occur mid-session, this causes **late-session evidence blinding**, dropping AUROC from **0.9545** (`dcta_spatial_ds`) and **0.8969** (`dcta_long_horizon_only`) to **0.5617** on UNSW-NB15, and from **0.9619** to **0.5102** on Track C `compromised` (benign $\to$ attack $\to$ recovery).

### 3.3 Alpha Sensitivity & Missingness Robustness
- **$\alpha$ Sensitivity:** Increasing $\alpha$ from 1 to 100 monotonically degrades AUROC on UNSW-NB15 (`0.6370 -> 0.5959 -> 0.5654`) and HIKARI-2021 (`0.8873 -> 0.8395 -> 0.7576`) because bursty attacks exhibit high variance, causing large $\alpha$ to discount the attacked domain. Thus $\alpha = 10$ (paper canonical) is empirically superior to $\alpha = 100$ (code default).
- **Missingness Robustness:** Under 50% random indicator dropout, vacuous mass $m(\Theta) = 1.0$ preserves AUROC (`0.5959 -> 0.5866` on UNSW-NB15; `0.8395 -> 0.8445` on HIKARI-2021).

### 3.4 Track B (Harmonized Pooled & LODO) & Track C (Controlled 6 Scenarios)
- **Track B LODO (HIKARI-2021 held out):** `dcta_ensemble_hysteresis` achieves **AUROC = 0.7331** vs `0.6705` (`fixed_weight_ds`) and `0.6716` (`raw_averaging`), with flapping **0.013** vs **26.84** transitions/100 steps.
- **Track C (Controlled Composite 6 Scenarios):** `untrusted_device_geofence` achieves **1.0000** balanced accuracy; `compromised` achieves **0.9619** AUROC (`dcta_spatial_ds`) vs **0.5102** (`dcta_ensemble_hysteresis`); `public_wifi` and `byod` show elevated flapping (`25.7–50.1/100`) under `raw_averaging`, reduced to `0.00–0.87/100` by hysteresis.

---

## 4. Traceability Matrix
| Experiment | RQ | Model Component | Primary Paper | Output Artifact |
|:---|:---|:---|:---|:---|
| Track A 50-Run Cross-Dataset | RQ1 | Full Ensemble & Baselines | Paper 1 (Ensemble) | `track_a_summary.csv`, `fig1` |
| Track B LODO & Pooled | RQ1 | Cross-Domain Generalization | Paper 1 (Ensemble) | `track_b_summary.csv` |
| $\alpha$ Sweep & Missingness | RQ4 | Inverse-Variance Weighting | Paper 2 (Variance) | `sensitivity_sweeps.csv`, `fig3` |
| UNSW Longitudinal & $\Delta t$ Sweep | RQ2 | Dual-Horizon Decay | Paper 3 (Temporal) | `unsw_temporal_resolution_sweep.csv`, `fig4` |
| Hysteresis Flapping Analysis | RQ3 | $\delta_{\text{up}}, \delta_{\text{down}}$ | Paper 3 (Temporal) | `track_a_statistical_tests.csv`, `fig2` |
| Track C 6-Scenario Composite | RQ1–2 | Multi-Domain Splicing | Paper 1 (Ensemble) | `track_c_scenarios_summary.csv`, `fig5` |
