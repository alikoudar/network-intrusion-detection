# Détection d'intrusion réseau (CIC-IDS2017)

🇬🇧 [English version](README.en.md)

**▶ Démo en ligne : [alikoudar.nurustudios.com/demos/intrusion](https://alikoudar.nurustudios.com/demos/intrusion/)**
(miroir : [alikoudar.github.io/network-intrusion-detection](https://alikoudar.github.io/network-intrusion-detection/))
— les modèles tournent dans votre navigateur, rien n'est envoyé à un serveur.

Un modèle de machine learning qui regarde les statistiques d'un flux réseau (durée, taille des
paquets, délais, drapeaux TCP…) et dit s'il s'agit de trafic normal ou de l'une de six familles
d'attaques : DoS, DDoS, PortScan, BruteForce, WebAttack et Botnet.

Je l'ai construit de bout en bout : collecte des données, nettoyage, exploration, quatre familles de
modèles, réglage, évaluation, explications, export ONNX et démo web. Chaque étape est dans un
notebook, et les erreurs que j'ai faites en chemin sont notées dans [`JOURNAL.md`](JOURNAL.md)
(en anglais ; les notebooks sont en français).

![Démo](reports/figures/demo_screenshot.png)

## Résultats (jeu de test, 63 704 flux jamais utilisés pendant le développement)

| | XGBoost (retenu) | MLP (PyTorch) |
|---|---|---|
| Macro-F1 | **0,986** | 0,969 |
| Attaques détectées | **99,93 %** | 99,34 % |
| Fausses alertes sur le trafic normal | **0,12 %** | 0,25 % |

Par famille (XGBoost) :

| Famille | Précision | Rappel | F1 | Flux de test |
|---|---|---|---|---|
| Benign | 0,9995 | 0,9988 | 0,9991 | 37 501 |
| DoS | 0,9982 | 0,9997 | 0,9990 | 12 001 |
| DDoS | 0,9999 | 0,9998 | 0,9999 | 12 000 |
| PortScan | 0,9830 | 0,9898 | 0,9864 | 293 |
| BruteForce | 0,9993 | 0,9993 | 0,9993 | 1 373 |
| WebAttack | 0,9969 | 0,9844 | 0,9906 | 321 |
| **Botnet** | 0,9031 | 0,9535 | **0,9276** | 215 |

**Merci de lire ces chiffres avec les limites ci-dessous en tête.** 98,6 % sur CIC-IDS2017 ne veut pas
dire 98,6 % sur votre réseau.

### Où le modèle se trompe
70 erreurs sur 63 704 flux. Près de la moitié sont des confusions **Botnet ↔ Benign** (32) : une
machine infectée qui contacte son serveur ressemble à n'importe quelle petite connexion normale quand
on ne voit qu'un seul flux. 20 autres sont des flux normaux pris pour du DoS. Détails dans le notebook 04.

## Ce que j'ai appris / ce qui m'a surpris
- **Le modèle le plus simple a nettement échoué.** La régression logistique atteint un macro-F1 de
  0,71 avec près de 10 % de fausses alertes. Les modèles à base d'arbres (forêt aléatoire, XGBoost)
  sont bien meilleurs ; le réseau de neurones est bon mais n'a jamais battu XGBoost.
- **Le réglage des hyperparamètres n'a presque servi à rien.** 25 essais Optuna ont amélioré le
  macro-F1 de validation de 0,0003. J'ai gardé le modèle réglé uniquement parce qu'il est 40 % plus
  léger, ce qui aide la démo dans le navigateur.
- **Je m'étais trompé sur les attaques web.** Je m'attendais à des requêtes plus grosses (le SQL ou le
  XSS injecté). En réalité, la plupart de ces flux n'ont aucune charge utile et se ressemblent tous :
  le modèle reconnaît l'*outil d'attaque*, pas l'attaque elle-même.
- **Les variables les plus importantes sont les tailles initiales de fenêtre TCP.** C'est une
  propriété des outils et des machines de ce laboratoire, et c'est la raison principale pour laquelle
  je ne me fierais pas à ces scores sur un autre réseau.

## Limites
1. Un seul réseau de laboratoire, une semaine en 2017. Un déploiement réel demanderait de réentraîner
   le modèle sur le trafic local.
2. Découpage train/test aléatoire (un découpage chronologique était impossible : chaque attaque n'a
   lieu qu'un seul jour). C'est optimiste par rapport à un usage réel.
3. `Infiltration` (36 flux) et `Heartbleed` (11 flux) sont exclus : trop peu d'exemples pour apprendre
   ou tester quoi que ce soit.
4. Le modèle voit un flux à la fois, sans mémoire de ce que la même machine a fait avant.

## Comment il a été construit

| Notebook | Contenu |
|---|---|
| [01 · collecte et nettoyage](notebooks/01_data_collection_cleaning.ipynb) | 2,31 M de flux → 82k doublons retirés → 7 familles → échantillon de 424 687 flux → découpage 70/15/15 |
| [02 · exploration](notebooks/02_exploratory_analysis.ipynb) | équilibre des classes, distributions par famille, corrélations, ACP, sélection des variables (77 → 54) |
| [03 · modèles](notebooks/03_modeling_baselines.ipynb) | régression logistique, forêt aléatoire, XGBoost, MLP PyTorch, suivis avec MLflow |
| [04 · réglage, test, explications](notebooks/04_tuning_evaluation_explainability.ipynb) | Optuna, test final, analyse des erreurs, seuil d'alerte, SHAP |
| [05 · export ONNX](notebooks/05_onnx_export_demo_assets.ipynb) | export des deux modèles, vérification des prédictions, fichiers de la démo |

Données : [CIC-IDS2017](https://www.unb.ca/cic/datasets/ids-2017.html) (Canadian Institute for
Cybersecurity), version parquet nettoyée sur Kaggle :
[`dhoogla/cicids2017`](https://www.kaggle.com/datasets/dhoogla/cicids2017).

Outils : pandas, scikit-learn, XGBoost, PyTorch, Optuna, SHAP, MLflow, ONNX / ONNX Runtime Web.

## Le relancer soi-même

```bash
git clone https://github.com/alikoudar/network-intrusion-detection
cd network-intrusion-detection
pip install -r requirements.txt
./scripts/download_data.sh          # nécessite un jeton API Kaggle
cd notebooks && jupyter lab         # exécuter 01 → 05 dans l'ordre (environ 20 min sur 2 CPU)
mlflow ui --backend-store-uri sqlite:///../mlflow.db   # optionnel : parcourir les expériences
```

Pour ouvrir la démo en local : `cd docs && python -m http.server`, puis http://localhost:8000.

## Prochaines étapes que j'aimerais essayer
- Entraîner sur CIC-IDS2017 et tester sur CSE-CIC-IDS2018 pour mesurer la vraie baisse sur un autre réseau.
- Retirer les variables de fenêtre TCP et voir à quel point le score en dépend.
- Ajouter des variables par machine sur une fenêtre de temps, surtout pour détecter les bots.

---
Ali Koudar Mahamat · [LinkedIn](https://www.linkedin.com/in/alikoudar) · [GitHub](https://github.com/alikoudar) · licence MIT
