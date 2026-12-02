# Discussion & Results Interpretation — Paper 1: Ensemble Trust Model (ETM)

**Target Manuscript:** *Ensemble Trust Model for Dynamic and Context-Aware Access Control in Zero Trust Architectures: Fusing Dempster-Shafer Evidence Theory with Dual-Horizon Temporal Decay* (`paper_ensemble_flagship.md`)  
**Scope:** Interpretation of simulation/testbed tables (Tables VI, VIb, VII, VIII) alongside the 50-run multi-dataset real-telemetry validation (Tracks A, B, and C).

---

## 1. Visual Synthesis of Experimental Outcomes

- **7-Model Progression & External Baselines (Tables VI & VIb):** [fig_p1_model_progression.png](file:///Users/airm4/Desktop/DCTA/03_results/real_data_validation/figures_papers/fig_p1_model_progression.png)
- **Canonical Scenario Trajectories (Table VII):** [fig_p1_scenario_trajectories.png](file:///Users/airm4/Desktop/DCTA/03_results/real_data_validation/figures_papers/fig_p1_scenario_trajectories.png)
- **Real-Telemetry Tracks A, B, and C:** [fig_p1_real_track_a_b_c.png](file:///Users/airm4/Desktop/DCTA/03_results/real_data_validation/figures_papers/fig_p1_real_track_a_b_c.png)

---

## 2. Interpretation of Simulation & Testbed Results (Tables VI, VIb, VII)

1. **Progressive Architectural Gains (Table VI):** Moving from `No Policy` (50.0% tier accuracy) $\to$ `Single` (62.3%) $\to$ `Hierarchical` (71.8%, 19.2% FPR) $\to$ `Base DS` (82.4%, 14.7% FPR) $\to$ `Exponential` (87.6%, 8.9% FPR) $\to$ **ETM** (**94.2%**, **3.8% FPR**) demonstrates that each stage contributes a distinct, non-redundant capability. The 73.4% FPR reduction from Hierarchical to ETM is driven by variance-weighted discounting of noisy domains (`Public Wi-Fi`), while breach containment drops from 180 s to **4.2 s**.
2. **Why Raw Averaging's 100% Ground-Truth Accuracy (Table VIb) Is Misleading:** Although `Raw Averaging` matches ETM's 100% final ground-truth accuracy in stationary 6-scenario runs, it requires **22.0 steps** to converge (4.2$\times$ slower than ETM's **5.2 steps**), lacks epistemic uncertainty $m(\Theta)$, and cannot isolate conflicting domains.
3. **Trajectory Stability Across 6 Canonical Scenarios (Table VII):** ETM cleanly separates the three access tiers:
   - *Full Access:* `Corporate Office` ($\Psi: 0.795 \to 0.792$) and `Remote VPN` ($0.787 \to 0.783$) remain above $\tau_{\text{full}} = 0.75$.
   - *Limited Access:* `Public Wi-Fi` ($0.570 \to 0.604$) and `BYOD Home` ($0.558 \to 0.599$) stay stably constrained without false lockouts or undeserved escalation ("stability without forgiveness").
   - *No Access:* `Compromised` ($0.227 \to 0.299$) and `Untrusted + Geofence` ($0.360 \to 0.346$) remain locked below $\tau_{\text{deny}} = 0.45$ even against late-session spoofing ("rejection lock").

---

## 3. Interpretation of Real-Telemetry Validation (Tracks A, B, C)

1. **Track A (Independent Cross-Dataset Evaluation):**
   - On **UNSW-NB15 Part 4** (real Unix timestamps, 12,084 s), `dcta_spatial_ds` achieves **AUROC = 0.9545** (Balanced Accuracy **0.8347**, deny FPR **0.0000**) and `dcta_long_horizon_only` achieves **0.8969**. On encrypted **HIKARI-2021**, `dcta_long_horizon_only` achieves **AUROC = 0.8900** and `dcta_spatial_ds` achieves **0.8176**.
   - **Boundary Condition (TON_IoT & Edge-IIoTset):** Unsupervised benign-MAD flow normalization yields near-chance AUROC (0.35–0.64) because application-layer payload attacks (`password`, `xss`, `injection`, `backdoor`) mimic benign packet-rate and byte-volume distributions. This proves that flow-level ZTA telemetry must be paired with supervised Application-layer inspection for payload-borne attacks.
2. **Track B (LODO & Pooled Transfer):** Under Leave-One-Dataset-Out transfer to HIKARI-2021, `dcta_ensemble_hysteresis` achieves **AUROC = 0.7331**, outperforming `dcta_fixed_weight_ds` (0.6705) and `raw_averaging` (0.6716), while cutting flapping from 26.84 to **0.013** transitions/100 steps. Transfer to UNSW-NB15 degrades across all models (0.4787 vs. 0.2289), showing that cross-environment deployment requires local benign baseline calibration.
3. **Track C (6-Scenario Controlled Composite) & The Key Architectural Insight:**
   - On non-stationary real traffic where compromise occurs *mid-session* (step 30 of the 90-step `compromised` trace), `dcta_spatial_ds` achieves **AUROC = 0.9619** (Balanced Accuracy **0.8912**), whereas `dcta_ensemble_hysteresis` drops to **0.5102**. This exposes an important distinction: decaying $w_{\text{short}}(t) = e^{-0.1t}$ by *session age* freezes historical inertia after 30 minutes and blinds the detector to late-session compromises. Switching $w_{\text{short}}$ from *session-age* decay to *evidence-staleness* decay resolves this while preserving ETM's **0.14–0.21 ms** Python latency and hysteresis stability ($p_{\text{holm}} < 0.0001$).
