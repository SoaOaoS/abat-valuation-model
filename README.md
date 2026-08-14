# Modèle de valorisation ABAT (American Battery Technology Co)

NASDAQ: ABAT · [AmericanBatteryTechnology.com](https://americanbatterytechnology.com/)

Deux modèles de valorisation SOTP, construits à partir d'**informations
publiques uniquement**. **Illustratif — pas un conseil d'investissement.**

## ⚠️ Leçon clé : le modèle déterministe était trop optimiste

Le premier modèle (déterministe, `abat_valuation.py`) sortait **$7.62/action**
mais avait des failles graves : il ignorait la **dilution massive** nécessaire
au financement du TFLP (~$2Md de capex) et utilisait une **P(succès) subjective
de 55%**. Le modèle Monte Carlo corrigé (`abat_valuation_mc.py`) intègre ces
deux réalités et donne un résultat radicalement différent.

## Résultat du modèle Monte Carlo (le plus réaliste)

| Percentile        | Valeur/action |
| ----------------- | ------------- |
| P5                | -$0.03        |
| P25               | $0.07         |
| **P50 (médiane)** | **$0.18**     |
| P75               | $0.34         |
| P95               | $0.72         |

- **P(valeur > cours $2.40) : 0%**
- **P(valeur < 0) : ~10%**
- Actions totales : ~490M (vs 137M aujourd'hui) — dilution massive

**Interprétation** : au cours actuel de $2.40, le marché valorise ABAT au-dessus
de la valeur intrinsèque médiane estimée. C'est cohérent avec la chute du titre
de $11.49 (début 2026) à $2.40 : le marché a déjà intégré le pessimisme sur le
financement et l'exécution du TFLP.

## Pourquoi le MC est plus réaliste que le déterministe

| Facteur              | Déterministe    | Monte Carlo                                                           |
| -------------------- | --------------- | --------------------------------------------------------------------- |
| P(succès TFLP)       | 55% (subjectif) | **11.6%** (décomposé : permis × financement × construction × offtake) |
| Dilution             | ignorée         | **explicite** (~490M actions)                                         |
| Prix du lithium      | statique        | **mean-reverting stochastique**                                       |
| Taux d'actualisation | 12% arbitraire  | **CAPM** (~14.3%)                                                     |
| Sortie               | un point        | **distribution complète**                                             |

## Les deux segments

**1. Recyclage lithium-ion (DCF)**

- Revenue record Q3 FY26 : **$7.8M** (+64% séquentiel), premier trimestre de
  marge brute positive.
- Marge et croissance corrélées au prix du lithium.
- Contribution médiane faible (~-$2M) : le business est en ramp-up, la valeur
  est dominée par la valeur terminale.

**2. Tonopah Flats Lithium — TFLP (NPV pondéré)**

- PFS (oct 2025) : 30 000 t/an LHM, NPV@8% **$2.57 Md**, IRR 21.8%.
- NPV re-scalée par le prix du lithium (mean-reverting).
- P(succès) décomposée : permis × financement × construction × offtake ≈ 11.6%.
- DOE grant $115M réinstauré (juin 2026), FAST-41 prioritaire.
- Contribution médiane : ~$138M.

## Failles identifiées et corrigées (audit)

1. **Dilution ignorée** (faille majeure) → modélisée explicitement.
2. **P(succès) subjective** → décomposée en 4 étapes indépendantes.
3. **Prix du lithium statique** → processus mean-reverting (OU).
4. **Taux d'actualisation arbitraire** → CAPM avec prime de taille.
5. **Sortie en point** → distribution complète (percentiles).
6. **Burn constant** → burn décroissant (recyclage atteint le break-even).
7. **Actions devinées** → distribution.
8. **Corrélation segments** → prix du lithium affecte recyclage ET TFLP.

## Limites résiduelles

1. **Données publiques limitées** : ~5 points de revenus, PFS non audité.
2. **Prix du lithium** : le NPV du PFS est très sensible au prix ; le modèle
   mean-reverting est une approximation.
3. **Financement** : la structure exacte (dette vs equity) est inconnue.
4. **Exécution** : coûts de construction, délais, technologie non prouvée à
   l'échelle commerciale.
5. **Le marché peut rester irrationnel** : la valeur intrinsèque ≠ le prix.

## Usage

```bash
# Modèle déterministe (référence, trop optimiste)
python3 abat_valuation.py

# Modèle Monte Carlo (réaliste, recommandé)
python3 abat_valuation_mc.py --n 20000
```

Sorties : console + `results/abat_valuation.json` / `results/abat_valuation_mc.json`.

## Sources

- Résultats FYQ2 FY26 (fév 2026) : revenue $4.8M, cash $48.7M, zéro dette.
- Résultats FYQ3 FY26 (mai 2026) : revenue $7.8M, premier trimestre de marge
  brute positive, cash ~$38.5M.
- PFS Tonopah Flats (oct 2025) : NPV@8% $2.57 Md, IRR 21.8%, capex ~$2Md.
- DOE grant $115M réinstauré (juin 2026).
- Cibles analystes : $6.50–$7.00 (Alliance Global, Maxim), consensus Buy.
