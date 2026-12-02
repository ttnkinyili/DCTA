# Discussion & Results Interpretation — Paper 3: Dual-Horizon Temporal Decay & Hysteresis

**Target Manuscript:** *Temporal Evidence Discounting and Dual-Horizon Trust Adaptation for Continuous Zero Trust Access Control* (`paper_trust_decay_temporal.md`)  
**Scope:** Interpretation of simulation/testbed tables (Tables IX, X, XI, XIIa, XIIb) alongside longitudinal UNSW-NB15 ($\Delta t \in \{10, 30, 60, 300\}$ s), 90-step compromise-recovery trajectories, and 50-run paired hysteresis tests.

---

## 1. Visual Synthesis of Experimental Outcomes

- **Decay Trajectories & False Revocation Rates (Tables X & XI):** [fig_p3_decay_trajectories_and_fpr.png](file:///Users/airm4/Desktop/DCTA/03_results/real_data_validation/figures_papers/fig_p3_decay_trajectories_and_fpr.png)
- **Temporal Ablation & $\lambda$ Sensitivity (Tables XIIa & XIIb):** [fig_p3_ablation_and_lambda.png](file:///Users/airm4/Desktop/DCTA/03_results/real_data_validation/figures_papers/fig_p3_ablation_and_lambda.png)
- **Real-Data Non-Stationary Blinding & Hysteresis Proof:** [fig_p3_real_longitudinal_and_hysteresis.png](file:///Users/airm4/Desktop/DCTA/03_results/real_data_validation/figures_papers/fig_p3_real_longitudinal_and_hysteresis.png)

---

## 2. Interpretation of Simulation & Testbed Results (Tables IX–XIIb)

1. **The Decay–Usability Paradox (Tables IX, X, XI):** Pure linear and pure exponential decay both drive *every* legitimate session (`Corporate`, `Remote VPN`, `Public Wi-Fi`, `BYOD`) to `No Access` ($\Psi(t=29) \approx 0.050$), yielding catastrophic False Revocation Rates of **80.5%** (Linear) and **89.9%** (Exponential). Coupling 30-minute short-term freshness with 48-hour long-term behavioural inertia reduces FPR to **2.0%** (Table XI) while preserving $>30$-minute usable sessions and immediate ($t=0$) denial for `Compromised` and `Untrusted` entities (Table IX).
2. **Component Necessity in Ablation (Table XIIa):**
   - Removing inertia (`No Inertia`) collapses ground-truth accuracy from **99.89%** to **36.16%** ($\delta = 0.658$, $p < 0.001$) and spikes FPR to **57.38%**.
   - Replacing exponential decay with linear decay (`No Exp. Decay`) preserves accuracy (99.89%) but slows convergence by **2.6$\times$** (**12.8** vs. **5.0** steps).
   - Removing hysteresis (`No Hysteresis`) has negligible effect in low-noise stationary simulations ($\delta = -0.023$), acting as a latent safety net—whose value is dramatically proven on real noisy telemetry below.
3. **U-Shaped Convergence vs. $\lambda$ (Table XIIb):** $\lambda = 3.0$ achieves the fastest convergence (**5.0 steps**). Lower $\lambda = 1.0$ retains stale trust (24.9 steps), while higher $\lambda = 7.0$ induces transient decay-inertia oscillations (12.3 steps).

---

## 3. Interpretation of Real-Telemetry Longitudinal & Hysteresis Validation

1. **Session-Age Decay vs. Evidence-Staleness Decay (Key Real-Data Finding):**
   - On real longitudinal **UNSW-NB15 Part 4** (12,084 s Unix-timestamped flows) and **HIKARI-2021**, `dcta_spatial_ds` (no $w_{\text{short}}$ decay) achieves **AUROC = 0.9545** (UNSW) and **0.8176** (HIKARI), and `dcta_long_horizon_only` (constant 0.50/0.50 mixture with 48-hour inertia $D_{\text{long}}$) achieves **0.8969** (UNSW) and **0.8900** (HIKARI).
   - In contrast, `dcta_ensemble_hysteresis`—which decays $w_{\text{short}}(t) = e^{-0.1t}$ by *elapsed session age*—drops to **0.5617** (UNSW) and **0.7300** (HIKARI), and drops from **0.9619** to **0.5102** on the 90-step Track C benign $\to$ attack $\to$ recovery trace ($p_{\text{holm}} < 0.0001$, paired $r = 1.0$).
   - **Design Lesson:** In stationary simulations, an entity's state is fixed from $t=0$, so letting $w_{\text{history}} \to 0.95$ after 30 minutes is harmless. In real enterprise sessions where compromise happens *after* 30 minutes of benign behaviour, session-age decay blinds the engine to fresh attack evidence. $w_{\text{short}}$ must therefore be driven by **evidence staleness** ($\Delta t$ since last telemetry arrival), not total session duration, while keeping the 0.50/0.50 (or bounded-floor) inertia mixture for recovery smoothing.
2. **Real-World Proof of Hysteresis (50-Run Paired Wilcoxon):** Whereas simulation ablation showed negligible hysteresis impact, real noisy telemetry proves its necessity: $\delta_{\text{up}}=0.03, \delta_{\text{down}}=0.02$ cuts tier flapping from **4.01 $\to$ 2.77** transitions/100 steps on UNSW-NB15 ($r=0.9984$), **5.77 $\to$ 1.61** on HIKARI-2021 ($r=1.0$), and **4.77 $\to$ 1.38** on TON_IoT ($r=1.0$), all $p_{\text{holm}} < 0.0001$, with zero AUROC loss.
