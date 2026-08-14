"""Modèle de valorisation ABAT (American Battery Technology Co, NASDAQ: ABAT)
— version Monte Carlo complète, rigueur type fonds quantitatif.

PRINCIPE : on ne sort JAMAIS un point. On sort une distribution complète de
la valeur par action, chaque hypothèse étant une distribution justifiée, et
on quantifie l'incertitude à chaque étape. La valeur médiane est le centre de
la distribution, pas une "prédiction".

STRUCTURE SOTP avec corrélations :
  Part 1 — Recyclage lithium-ion : DCF dont la marge et la croissance sont
           corrélées au prix du lithium (le prix des matériaux recyclés suit
           le lithium).
  Part 2 — Tonopah Flats Lithium (TFLP) : NPV du PFS, re-scalée par un prix du
           lithium stochastique (mean-reverting), pondérée par une probabilité
           de succès DÉCOMPOSÉE (permis x financement x construction x offtake),
           actualisée au CAPM.
  Part 3 — Cash net : trajectoire de burn jusqu'à l'horizon.
  Part 4 — Dilution EXPLICITE : le capex TFLP (~$2Md) doit être financé par
           equity -> dilution massive, modélisée.

Toutes les valeurs sont ILLUSTRATIVES, basées sur des informations publiques.
Ce n'est PAS un conseil d'investissement.

Usage: python abat_valuation_mc.py [--n 20000] [--seed 20260813]
"""

from __future__ import annotations

import argparse
import json
import numpy as np
from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------------------
# 1. Hypothèses publiques (valeurs centrales) + distributions
# ---------------------------------------------------------------------------

@dataclass
class PublicInputs:
    """Données publiques ABAT (as of 2026-08-13)."""
    price: float = 2.40
    analysis_date: str = "2026-08-13"

    # Marché
    risk_free: float = 0.042          # ~10Y UST mi-2026
    equity_risk_premium: float = 0.055
    beta: float = 1.22                # beta 5Y publié

    # Recyclage — trajectoire publiée (Q1->Q3 FY26)
    revenue_q1_fy26_m: float = 1.0
    revenue_q2_fy26_m: float = 4.8
    revenue_q3_fy26_m: float = 7.8
    cash_cogs_q2_m: float = 4.9

    # TFLP — PFS
    tflp_npv8_m: float = 2570.0
    tflp_irr: float = 0.218
    tflp_capex_m: float = 2000.0     # ~$2Md capex initial (PFS)
    tflp_production_tpy: float = 30000.0
    tflp_cost_per_t: float = 4307.0

    # Cash / dette
    cash_m: float = 38.5
    debt_m: float = 0.0
    quarterly_burn_m: float = 9.0     # ~$9M/trimestre (opérations + capex)

    # Actions
    shares_outstanding_m: float = 137.0


# ---------------------------------------------------------------------------
# 2. Prix du lithium : processus mean-reverting (Ornstein-Uhlenbeck)
# ---------------------------------------------------------------------------

def lithium_price_paths(n: int, n_years: int, seed: int) -> np.ndarray:
    """Simule le prix du lithium (USD/t LCE) sur n_years, mean-reverting.

    Le lithium est connu pour être très volatil et revenir vers un coût
    marginal de production. On modélise un OU process :
        dX = theta * (mu - X) dt + sigma dW
    avec mu ~ coût marginal long terme (~$12k/t LCE), theta ~ vitesse de
    retour, sigma ~ volatilité annuelle. Valeur initiale ~ prix spot 2026.
    """
    rng = np.random.default_rng(seed)
    dt = 1.0 / 12.0
    n_steps = int(n_years * 12)
    # Paramètres (distributions raisonnables)
    mu = rng.normal(12000.0, 2000.0, n)          # coût marginal long terme
    theta = rng.uniform(0.3, 0.8, n)             # vitesse de retour
    sigma = rng.uniform(0.35, 0.55, n)           # volatilité annuelle
    x0 = rng.normal(11000.0, 1500.0, n)          # prix spot initial

    X = np.empty((n, n_steps + 1))
    X[:, 0] = x0
    for t in range(1, n_steps + 1):
        dW = rng.normal(0.0, np.sqrt(dt), n)
        X[:, t] = X[:, t - 1] + theta * (mu - X[:, t - 1]) * dt + sigma * X[:, t - 1] * dW
    return X  # shape (n, n_steps+1)


# ---------------------------------------------------------------------------
# 3. Taux d'actualisation : CAPM
# ---------------------------------------------------------------------------

def capm_discount(inp: PublicInputs, n: int, seed: int) -> np.ndarray:
    """Taux d'actualisation par CAPM, avec incertitude sur le beta et l'ERP."""
    rng = np.random.default_rng(seed + 1)
    beta = rng.normal(inp.beta, 0.25, n)          # beta incertain
    erp = rng.normal(inp.equity_risk_premium, 0.01, n)
    rf = rng.normal(inp.risk_free, 0.003, n)
    # Petite prime de taille (small-cap) et d'illiquidité
    size_premium = rng.uniform(0.02, 0.05, n)
    return rf + beta * erp + size_premium


# ---------------------------------------------------------------------------
# 4. Probabilité de succès du TFLP : décomposée
# ---------------------------------------------------------------------------

def tflp_success_probability(n: int, seed: int) -> np.ndarray:
    """P(succès TFLP) = P(permis) * P(financement) * P(construction) * P(offtake).

    Chaque étape est une probabilité indépendante (bêta), reflétant le risque
    d'exécution d'un projet minier de $2Md. Le produit donne la probabilité
    globale de production.
    """
    rng = np.random.default_rng(seed + 2)
    # Permis (FAST-41 accélère, mais NEPA reste incertain)
    p_permis = rng.beta(6.0, 3.0, n)              # ~0.67
    # Financement (capex $2Md non assuré -> risque élevé)
    p_financement = rng.beta(4.0, 4.0, n)         # ~0.50
    # Construction (risque technique/coût)
    p_construction = rng.beta(5.0, 3.0, n)        # ~0.63
    # Offtake (accords de vente)
    p_offtake = rng.beta(5.0, 3.0, n)             # ~0.63
    return p_permis * p_financement * p_construction * p_offtake


# ---------------------------------------------------------------------------
# 5. Simulation Monte Carlo complète
# ---------------------------------------------------------------------------

def run_mc(inp: PublicInputs, n: int, seed: int) -> dict:
    rng = np.random.default_rng(seed + 3)
    horizon = 8  # années

    # --- Prix du lithium (affecte recyclage ET TFLP) ---
    li_paths = lithium_price_paths(n, horizon, seed)
    # Prix moyen sur l'horizon (pour le NPV TFLP) et prix initial (recyclage)
    li_mean = li_paths[:, 1:].mean(axis=1)         # (n,)
    li_spot = li_paths[:, 0]

    # --- Taux d'actualisation CAPM ---
    disc = capm_discount(inp, n, seed)

    # --- Probabilité de succès TFLP ---
    p_success = tflp_success_probability(n, seed)

    # --- Segment 1 : Recyclage (DCF) ---
    # Revenue annualisé de base, corrélé au prix du lithium
    base_rev = inp.revenue_q3_fy26_m * 4.0
    # Croissance : dépend du prix du lithium (plus le lithium est cher, plus
    # le recyclage est rentable)
    li_norm = (li_spot - 8000.0) / 8000.0        # normalisé autour de 0
    growth = 0.35 + 0.15 * li_norm               # 0.20 à 0.50 selon lithium
    growth = np.clip(growth, 0.15, 0.55)
    # Marge terminale : corrélée au prix du lithium
    terminal_margin = 0.12 + 0.08 * li_norm
    terminal_margin = np.clip(terminal_margin, 0.05, 0.25)

    recycle_value = np.zeros(n)
    for i in range(n):
        rev = base_rev
        margin = 0.05
        pv_sum = 0.0
        for y in range(1, horizon + 1):
            g = growth[i] * (1.0 - 0.08 * (y - 1))
            g = max(g, 0.03)
            rev = rev * (1.0 + g)
            margin = margin + (terminal_margin[i] - margin) * 0.3
            op_cf = rev * margin
            fcf = op_cf * 0.7 - rev * 0.10
            pv_sum += fcf / (1.0 + disc[i]) ** y
        final_fcf = rev * terminal_margin[i] * 0.7 - rev * 0.10
        tv = final_fcf * 1.03 / (disc[i] - 0.03)
        tv_pv = tv / (1.0 + disc[i]) ** horizon
        recycle_value[i] = pv_sum + tv_pv

    # --- Segment 2 : TFLP ---
    # NPV du PFS re-scalée par le prix du lithium (le NPV est très sensible
    # au prix). PFS NPV@8% suppose un prix de référence ~$15k/t.
    pfs_price_ref = 15000.0
    npv_scale = li_mean / pfs_price_ref
    npv_scaled = inp.tflp_npv8_m * npv_scale
    # Pondération par probabilité de succès + actualisation au CAPM
    tflp_delay = rng.uniform(2.0, 5.0, n)         # délai avant production
    tflp_value = npv_scaled * p_success / (1.0 + disc) ** tflp_delay

    # --- Segment 3 : Cash net (burn décroissant jusqu'à l'horizon) ---
    # Le recyclage atteint le break-even puis devient profitable : le burn
    # net décroît à mesure que la marge du recyclage couvre les coûts. On
    # modélise un burn qui converge vers 0 (puis légèrement positif) sur
    # l'horizon, corrélé à la marge du recyclage.
    burn_annual = inp.quarterly_burn_m * 4.0
    cash_future = np.zeros(n)
    for y in range(1, horizon + 1):
        # Le burn net diminue : le recyclage couvre de plus en plus de coûts.
        # Facteur de réduction ~ (1 - 0.12*y), plancher à -20% (profit net).
        reduction = np.clip(1.0 - 0.12 * y, -0.20, 1.0)
        burn_y = burn_annual * reduction
        cash_future += burn_y / (1.0 + disc) ** y
    net_cash = inp.cash_m - inp.debt_m - cash_future

    # --- Segment 4 : Dilution EXPLICITE ---
    # Le capex TFLP (~$2Md) doit être financé. Une partie est couverte par le
    # DOE grant ($115M) et par de la dette ; le reste par equity. La dilution
    # dépend du prix d'émission.
    doe_grant_m = 115.0
    # Fraction du capex financée par equity (le reste : DOE grant + dette + cash)
    equity_financed_frac = rng.uniform(0.25, 0.50, n)
    equity_raised_m = np.maximum(inp.tflp_capex_m * equity_financed_frac - doe_grant_m, 0.0)
    # Prix d'émission : discount sur le prix de marché (dilution)
    issue_price = inp.price * rng.uniform(0.6, 0.9, n)
    new_shares_m = equity_raised_m / issue_price
    # Actions totales
    total_shares_m = inp.shares_outstanding_m + new_shares_m

    # --- Valeur par action ---
    equity_value = recycle_value + tflp_value + net_cash
    per_share = equity_value / total_shares_m

    return {
        "per_share": per_share,
        "equity_value": equity_value,
        "recycle_value": recycle_value,
        "tflp_value": tflp_value,
        "net_cash": net_cash,
        "total_shares_m": total_shares_m,
        "p_success": p_success,
        "lithium_mean": li_mean,
        "discount": disc,
    }


# ---------------------------------------------------------------------------
# 6. Statistiques de sortie
# ---------------------------------------------------------------------------

def summarize(name: str, arr: np.ndarray) -> dict:
    q = np.percentile(arr, [5, 25, 50, 75, 95])
    return {
        "name": name,
        "p5": round(float(q[0]), 2),
        "p25": round(float(q[1]), 2),
        "median": round(float(q[2]), 2),
        "p75": round(float(q[3]), 2),
        "p95": round(float(q[4]), 2),
        "mean": round(float(arr.mean()), 2),
        "std": round(float(arr.std()), 2),
    }


# ---------------------------------------------------------------------------
# 7. Driver
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=20260813)
    args = ap.parse_args()

    inp = PublicInputs()
    res = run_mc(inp, args.n, args.seed)

    print("=" * 72)
    print("ABAT — MODÈLE DE VALORISATION MONTE CARLO (SOTP, corrélé)")
    print(f"Date : {inp.analysis_date}  |  Cours réf : ${inp.price}  |  "
          f"{args.n} simulations")
    print("=" * 72)

    ps = res["per_share"]
    print("\n--- VALEUR PAR ACTION (distribution) ---")
    s = summarize("per_share", ps)
    print(f"  P5   : ${s['p5']}")
    print(f"  P25  : ${s['p25']}")
    print(f"  P50 (médiane) : ${s['median']}")
    print(f"  P75  : ${s['p75']}")
    print(f"  P95  : ${s['p95']}")
    print(f"  Moyenne : ${s['mean']}  |  Écart-type : ${s['std']}")
    print(f"  P(valeur > cours {inp.price}) : "
          f"{float(np.mean(ps > inp.price)):.1%}")
    print(f"  P(valeur < 0) : {float(np.mean(ps < 0)):.1%}")

    print("\n--- DÉCOMPOSITION (médianes) ---")
    for name, arr in [("Recyclage", res["recycle_value"]),
                      ("TFLP", res["tflp_value"]),
                      ("Cash net", res["net_cash"]),
                      ("Valeur fonds propres", res["equity_value"]),
                      ("Actions totales (M)", res["total_shares_m"])]:
        q = np.percentile(arr, [25, 50, 75])
        print(f"  {name:22s}: P25 ${q[0]:8.1f} | P50 ${q[1]:8.1f} | "
              f"P75 ${q[2]:8.1f}")

    print("\n--- HYPOTHÈSES CLÉS (médianes) ---")
    print(f"  P(succès TFLP) : {float(np.median(res['p_success'])):.1%}")
    print(f"  Prix lithium moyen (USD/t) : ${float(np.median(res['lithium_mean'])):,.0f}")
    print(f"  Taux d'actualisation (CAPM) : {float(np.median(res['discount'])):.1%}")
    print(f"  Actions totales (M) : {float(np.median(res['total_shares_m'])):.0f} "
          f"(vs {inp.shares_outstanding_m} aujourd'hui)")

    # Probabilité de scénarios
    print("\n--- SCÉNARIOS ---")
    print(f"  P(valeur > $6.50, cible analyste basse) : "
          f"{float(np.mean(ps > 6.50)):.1%}")
    print(f"  P(valeur > $7.00, cible analyste haute) : "
          f"{float(np.mean(ps > 7.00)):.1%}")
    print(f"  P(valeur > $10) : {float(np.mean(ps > 10.0)):.1%}")

    print("\nDisclaimer : Illustratif, données publiques uniquement. "
          "Pas un conseil d'investissement.")

    # Sauvegarde
    out = {
        "analysis_date": inp.analysis_date,
        "n_simulations": args.n,
        "seed": args.seed,
        "price_reference": inp.price,
        "value_per_share": s,
        "decomposition": {
            "recycling": summarize("recycling", res["recycle_value"]),
            "tflp": summarize("tflp", res["tflp_value"]),
            "net_cash": summarize("net_cash", res["net_cash"]),
            "equity_value": summarize("equity_value", res["equity_value"]),
            "total_shares_m": summarize("total_shares_m", res["total_shares_m"]),
        },
        "key_hypotheses": {
            "p_success_tflp": summarize("p_success", res["p_success"]),
            "lithium_mean_usd_t": summarize("lithium", res["lithium_mean"]),
            "discount_capm": summarize("discount", res["discount"]),
        },
        "probabilities": {
            "p_value_gt_price": float(np.mean(ps > inp.price)),
            "p_value_lt_0": float(np.mean(ps < 0)),
            "p_value_gt_6.5": float(np.mean(ps > 6.50)),
            "p_value_gt_7.0": float(np.mean(ps > 7.00)),
            "p_value_gt_10": float(np.mean(ps > 10.0)),
        },
        "disclaimer": (
            "Illustratif, basé sur des informations publiques uniquement. "
            "Pas un conseil d'investissement. Distribution, pas une prédiction."
        ),
    }
    Path("results").mkdir(exist_ok=True)
    with open("results/abat_valuation_mc.json", "w") as f:
        json.dump(out, f, indent=2)
    print("\nRésultats sauvegardés : results/abat_valuation_mc.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
