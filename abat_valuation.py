"""Modèle de valorisation ABAT (American Battery Technology Co, NASDAQ: ABAT).

Approche SOTP (sum-of-the-parts), données publiques uniquement :
  Part 1 — Recyclage lithium-ion (business opérationnel en ramp-up) : DCF
           simplifié basé sur la trajectoire de revenus publiée.
  Part 2 — Projet Tonopah Flats Lithium (TFLP) : NPV@8% du PFS pondéré par la
           probabilité de réalisation et le timing (permis, financement, FID).

Hypothèses et données publiques intégrées (as of 2026-08-13) :
  - Revenue Q3 FY26 : $7.8M (record, +64% séquentiel)
  - Revenue Q2 FY26 : $4.8M, Q1 FY26 : ~$1M (rampe du centre de recyclage)
  - Cash Q2 FY26 : ~$48.7M (Q3 : ~$38.5M après capex), zéro dette
  - TFLP : PFS oct 2025, 30k tpy LHM, NPV@8% $2.57Md, IRR 21.8%, coût $4,307/t
  - DOE grant $115M réinstauré (juin 2026)
  - Analystes : cible $6.50–$7.00, consensus Buy

Toutes les valeurs sont ILLUSTRATIVES, basées sur des informations publiques.
Ce n'est PAS un conseil d'investissement ni une garantie de valorisation réelle.

Usage: python abat_valuation.py
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# 1. Hypothèses publiques
# ---------------------------------------------------------------------------

@dataclass
class PublicInputs:
    """Toutes les données publiques ABAT intégrées au modèle."""
    # Marché / structure
    price: float = 2.40                # cours de référence (mi-août 2026)
    shares_outstanding_m: float = 137.0  # ~$316M mcap / $2.32 (ordre de grandeur)
    analysis_date: str = "2026-08-13"

    # Recyclage — trajectoire de revenus (Q1->Q3 FY26)
    revenue_q1_fy26_m: float = 1.0
    revenue_q2_fy26_m: float = 4.8
    revenue_q3_fy26_m: float = 7.8
    cash_cogs_q2_m: float = 4.9
    gross_margin_q3: float = 0.08       # premier trimestre de marge brute positive

    # Recyclage — hypothèses DCF
    revenue_growth_rate: float = 0.35   # croissance annuelle post-rampe (conservateur)
    terminal_margin: float = 0.15       # marge opérationnelle long terme
    discount_rate: float = 0.12         # taux d'actualisation (small-cap, élevé)
    terminal_growth: float = 0.03
    recycle_horizon_years: int = 8

    # TFLP — NPV PFS et pondération
    tflp_npv8_m: float = 2570.0         # NPV@8% du PFS (30k tpy LHM, LOM 45 ans)
    tflp_irr: float = 0.218
    tflp_probability: float = 0.55      # P(le projet aboutit à la production)
    tflp_discount_years: float = 3.0    # décalage moyen avant production
    tflp_discount_rate: float = 0.12    # taux pour ramener la NPV à aujourd'hui

    # Cash / dettes
    cash_m: float = 38.5                # cash Q3 FY26 (~31/03/2026)
    debt_m: float = 0.0


# ---------------------------------------------------------------------------
# 2. Valorisation du recyclage (DCF simplifié)
# ---------------------------------------------------------------------------

def recycle_dcf(inp: PublicInputs) -> dict:
    """DCF du segment recyclage à partir de la trajectoire de revenus.

    On part du revenue annualisé actuel (Q3 * 4, conservateur) et on applique
    une croissance décroissante puis une marge terminale, le tout actualisé.
    """
    base_rev_annual_m = inp.revenue_q3_fy26_m * 4.0
    cashflows = []
    rev = base_rev_annual_m
    margin = max(inp.gross_margin_q3, 0.0)
    for y in range(1, inp.recycle_horizon_years + 1):
        # Croissance décroissante vers le taux terminal
        growth = inp.revenue_growth_rate * (1.0 - 0.08 * (y - 1))
        growth = max(growth, inp.terminal_growth)
        rev = rev * (1.0 + growth)
        # Marge converge vers la marge terminale
        margin = margin + (inp.terminal_margin - margin) * 0.3
        op_cf = rev * margin
        # Cash-flow disponible simplifié : op_cf - 30% d'impôt - capex (10% rev)
        fcf = op_cf * 0.7 - rev * 0.10
        pv = fcf / (1.0 + inp.discount_rate) ** y
        cashflows.append({
            "year": y,
            "revenue_m": round(float(rev), 1),
            "margin": round(margin, 3),
            "fcf_m": round(float(fcf), 1),
            "pv_m": round(float(pv), 1),
        })

    # Valeur terminale (Gordon)
    final_fcf = cashflows[-1]["fcf_m"]
    tv = final_fcf * (1.0 + inp.terminal_growth) / (
        inp.discount_rate - inp.terminal_growth
    )
    tv_pv = tv / (1.0 + inp.discount_rate) ** inp.recycle_horizon_years
    pv_sum = sum(c["pv_m"] for c in cashflows)
    value_m = pv_sum + tv_pv

    return {
        "method": "DCF simplifié (recyclage)",
        "base_annualized_revenue_m": round(float(base_rev_annual_m), 1),
        "cashflows": cashflows,
        "terminal_value_m": round(float(tv), 1),
        "terminal_value_pv_m": round(float(tv_pv), 1),
        "pv_explicit_m": round(float(pv_sum), 1),
        "recycle_value_m": round(float(value_m), 1),
    }


# ---------------------------------------------------------------------------
# 3. Valorisation du projet TFLP (NPV pondéré)
# ---------------------------------------------------------------------------

def tflp_value(inp: PublicInputs) -> dict:
    """Valeur actuelle du projet Tonopah Flats.

    On prend la NPV@8% du PFS, on la pondère par la probabilité de réalisation
    et on l'actualise sur le délai moyen avant production.
    """
    npv_today = inp.tflp_npv8_m * inp.tflp_probability / (
        (1.0 + inp.tflp_discount_rate) ** inp.tflp_discount_years
    )
    return {
        "method": "NPV PFS pondéré (TFLP)",
        "npv8_pfs_m": inp.tflp_npv8_m,
        "probability_of_success": inp.tflp_probability,
        "discount_years": inp.tflp_discount_years,
        "npv_discounted_probability_weighted_m": round(float(npv_today), 1),
        "irr_pfs": inp.tflp_irr,
        "note": "NPV du PFS ramenée à aujourd'hui (probabilité x actualisation).",
    }


# ---------------------------------------------------------------------------
# 4. SOTP complet
# ---------------------------------------------------------------------------

def sotp(inp: PublicInputs) -> dict:
    recycle = recycle_dcf(inp)
    tflp = tflp_value(inp)

    total_asset_value_m = recycle["recycle_value_m"] + tflp["npv_discounted_probability_weighted_m"]
    # + cash net
    net_cash_m = inp.cash_m - inp.debt_m
    equity_value_m = total_asset_value_m + net_cash_m

    per_share = equity_value_m / inp.shares_outstanding_m

    # Upside / downside vs cours actuel
    upside = per_share / inp.price - 1.0

    return {
        "analysis_date": inp.analysis_date,
        "price_reference": inp.price,
        "shares_outstanding_m": inp.shares_outstanding_m,
        "segments": {
            "recycling": recycle,
            "tonopah_flats_lithium": tflp,
        },
        "net_cash_m": round(float(net_cash_m), 1),
        "total_asset_value_m": round(float(total_asset_value_m), 1),
        "equity_value_m": round(float(equity_value_m), 1),
        "value_per_share": round(float(per_share), 2),
        "upside_vs_current": round(float(upside), 3),
        "disclaimer": (
            "Illustratif, basé sur des informations publiques uniquement. "
            "Pas un conseil d'investissement. La valorisation réelle dépend "
            "de l'exécution, du prix du lithium, du financement et des permis."
        ),
    }


# ---------------------------------------------------------------------------
# 5. Sensibilité au prix du lithium / probabilité TFLP
# ---------------------------------------------------------------------------

def sensitivity(inp: PublicInputs) -> dict:
    """Sensibilité de la valeur/action à la probabilité de succès du TFLP et
    à la marge du recyclage."""
    probs = [0.3, 0.45, 0.55, 0.7, 0.85]
    margins = [0.08, 0.12, 0.15, 0.18, 0.22]
    grid = []
    for p in probs:
        for m in margins:
            alt = PublicInputs(
                tflp_probability=p,
                terminal_margin=m,
                price=inp.price,
            )
            res = sotp(alt)
            grid.append({
                "p_tflp": p,
                "recycle_margin": m,
                "value_per_share": res["value_per_share"],
            })
    return {"grid": grid, "axis": ["p_tflp", "recycle_margin"]}


# ---------------------------------------------------------------------------
# 6. Driver
# ---------------------------------------------------------------------------

def main() -> None:
    inp = PublicInputs()
    res = sotp(inp)
    sens = sensitivity(inp)

    print("=" * 60)
    print("MODÈLE DE VALORISATION ABAT (SOTP) — American Battery Technology")
    print(f"Date d'analyse : {inp.analysis_date}  |  Cours réf : ${inp.price}")
    print("=" * 60)
    print(f"\nActions en circulation (approx) : {inp.shares_outstanding_m}M")

    print("\n--- Segment 1 : Recyclage (DCF) ---")
    r = res["segments"]["recycling"]
    print(f"  Revenue annualisé de base : ${r['base_annualized_revenue_m']}M")
    print(f"  Valeur du recyclage : ${r['recycle_value_m']}M")
    print(f"    (dont TV PV : ${r['terminal_value_pv_m']}M, "
          f"explicite : ${r['pv_explicit_m']}M)")
    for cf in r["cashflows"]:
        print(f"    Y{cf['year']}: rev ${cf['revenue_m']}M, "
              f"marge {cf['margin']:.1%}, FCF ${cf['fcf_m']}M")

    print("\n--- Segment 2 : Tonopah Flats Lithium (TFLP) ---")
    t = res["segments"]["tonopah_flats_lithium"]
    print(f"  NPV@8% PFS : ${t['npv8_pfs_m']}M  (IRR {t['irr_pfs']:.1%})")
    print(f"  P(succès) : {t['probability_of_success']:.0%}  "
          f"décalage : {t['discount_years']} ans")
    print(f"  Valeur TFLP actualisée/pondérée : ${t['npv_discounted_probability_weighted_m']}M")

    print("\n--- SOTP ---")
    print(f"  Actifs (recyclage + TFLP) : ${res['total_asset_value_m']}M")
    print(f"  + Cash net : ${res['net_cash_m']}M")
    print(f"  = Valeur des fonds propres : ${res['equity_value_m']}M")
    print(f"  => Valeur par action : ${res['value_per_share']}")
    print(f"  Upside vs cours ({inp.price}) : {res['upside_vs_current']:.1%}")

    print("\n--- Sensibilité (valeur/action) ---")
    print("  p_TFLP \\ marge | " + " | ".join(f"{m:.0%}" for m in [0.08, 0.15, 0.22]))
    for p in [0.3, 0.55, 0.85]:
        row = [str(round(res2["value_per_share"], 2))
               for m in [0.08, 0.15, 0.22]
               for res2 in [sotp(PublicInputs(tflp_probability=p, terminal_margin=m))]]
        print(f"      {p:.0%}        | " + " | ".join(row))

    print("\nDisclaimer :", res["disclaimer"])

    # Sauvegarde JSON
    out = {
        "analysis_date": inp.analysis_date,
        "inputs": {
            "price": inp.price,
            "shares_outstanding_m": inp.shares_outstanding_m,
            "revenue_q3_fy26_m": inp.revenue_q3_fy26_m,
            "tflp_npv8_m": inp.tflp_npv8_m,
            "tflp_probability": inp.tflp_probability,
            "cash_m": inp.cash_m,
        },
        "sotp": res,
        "sensitivity": sens,
    }
    with open("results/abat_valuation.json", "w") as f:
        json.dump(out, f, indent=2)
    print("\nRésultats sauvegardés : results/abat_valuation.json")


if __name__ == "__main__":
    main()
