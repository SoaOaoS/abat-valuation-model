# Modèle de valorisation ABAT (American Battery Technology Co)

NASDAQ: ABAT · [AmericanBatteryTechnology.com](https://americanbatterytechnology.com/)

Modèle **SOTP (sum-of-the-parts)** de valorisation d'American Battery
Technology Company, construit à partir d'**informations publiques uniquement**
(communiqués, résultats trimestriels FY26, PFS du projet Tonopah Flats).
**Illustratif — pas un conseil d'investissement.**

## Résultat principal

| Métrique                 | Valeur    |
| ------------------------ | --------- |
| Valeur par action (SOTP) | **$7.62** |
| Cours de référence       | $2.40     |
| Upside estimé            | **+217%** |
| Valeur fonds propres     | ~$1 043 M |

La valorisation est **dominée par le projet Tonopah Flats Lithium (TFLP)** :
la valeur du recyclage est encore faible (business en ramp-up, marge mince) et
dépend d'une probabilité de réalisation élevée pour le projet minier.

## Les deux segments

**1. Recyclage lithium-ion (DCF simplifié)**

- Revenue record Q3 FY26 : **$7.8M** (+64% séquentiel), premier trimestre de
  marge brute positive.
- Revenue annualisé de base ~$31M ; croissance +35%/an décroissante vers un
  taux terminal de 3%, marge terminale 15%.
- Le DCF sort légèrement négatif sur l'horizon court (ramp-up, capex) →
  contribution dominée par la valeur terminale. Conservateur.

**2. Tonopah Flats Lithium — TFLP (NPV pondéré)**

- PFS (oct 2025) : 30 000 t/an de lithium hydroxide, NPV@8% **$2.57 Md**,
  IRR **21.8%**, coût $4 307/t.
- Pondération : **P(succès) = 55%**, décalage moyen 3 ans, taux 12%.
- DOE grant **$115M réinstauré** (juin 2026), projet FAST-41 prioritaire.
- Valeur actualisée/pondérée : **~$1 006 M**.

## Sensibilité

| P(TFLP) \ marge recyclage | 8%     | 15%    | 22%    |
| ------------------------- | ------ | ------ | ------ |
| **30%**                   | $3.86  | $4.28  | $4.70  |
| **55%**                   | $7.20  | $7.62  | $8.04  |
| **85%**                   | $11.20 | $11.62 | $12.04 |

## Principales hypothèses

- Actions en circulation : ~137 M (ordre de grandeur à partir du mcap).
- Cash net : $38.5 M (Q3 FY26), zéro dette.
- Taux d'actualisation 12% (small-cap), marge terminale 15%.

## Failles / limites du modèle

1. **Le segment recyclage est dominé par la valeur terminale** : le DCF est
   très sensible à la marge terminale et au taux de croissance, difficile à
   estimer pour un business en ramp-up.
2. **Probabilité TFLP subjective** : 55% est une estimation. À 30% la valeur
   tombe à ~$4/action, à 85% elle monte à ~$11.
3. **Sensibilité au prix du lithium** : le NPV du PFS suppose un prix du
   lithium donné ; un prix bas efface une partie de la valeur.
4. **Financement du TFLP** : la construction (~$2 Md de capex) n'est pas
   financée ; risque de dilution ou de dette massive.
5. **Dilution** : le nombre d'actions a fluctué ; la valeur/action est
   sensible au décompte exact des actions.

## Usage

```bash
python3 abat_valuation.py
```

Sorties : console + `results/abat_valuation.json`.

## Sources

- Résultats FYQ2 FY26 (fév 2026) : revenue $4.8M, cash $48.7M, zéro dette.
- Résultats FYQ3 FY26 (mai 2026) : revenue $7.8M, premier trimestre de marge
  brute positive, cash ~$38.5M.
- PFS Tonopah Flats (oct 2025) : NPV@8% $2.57 Md, IRR 21.8%.
- DOE grant $115M réinstauré (juin 2026).
- Cibles analystes : $6.50–$7.00 (Alliance Global, Maxim), consensus Buy.
