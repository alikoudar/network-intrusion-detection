# Journal de travail

Les notes que j'ai prises en construisant ce projet : ce que j'ai essayé, ce qui a cassé, et pourquoi
j'ai changé de direction. Écrites au fil de l'eau ; certaines idées du début se sont révélées fausses,
je les ai laissées.

---

## Décembre 2026

### Le choix des données
- J'ai hésité entre **CIC-IDS2017** et **UNSW-NB15**. J'ai pris CIC-IDS2017 parce que c'est le plus
  cité, ce qui permet de comparer mes chiffres avec les publications.
- Les CSV d'origine ont des défauts connus (un caractère cassé dans les étiquettes des attaques web,
  des valeurs `Infinity`, des lignes d'en-tête répétées). J'ai utilisé la version parquet nettoyée de
  Kaggle (`dhoogla/cicids2017`) plutôt que de refaire ce nettoyage. 2 313 810 flux, 77 variables,
  15 étiquettes.

### Le nettoyage
- Pas de NaN ni de valeurs infinies dans cette version. J'ai gardé les contrôles quand même.
- **82 004 doublons exacts.** Supprimés. C'est important : beaucoup de scores très élevés publiés sur
  CIC-IDS2017 viennent de doublons présents à la fois dans l'entraînement et dans le test.
- `Infiltration` (36 flux) et `Heartbleed` (11 flux) : écartés de la classification. Je n'aime pas
  laisser des attaques de côté, mais avec environ 5 exemples de test, n'importe quel score serait du bruit.
- Les 13 étiquettes restantes sont regroupées en 7 familles (Benign, DoS, DDoS, PortScan, BruteForce,
  WebAttack, Botnet).

### L'échantillonnage : premier bug
- Ma machine a 2 processeurs et 7 Go de mémoire. J'ai plafonné Benign (250 000), DoS (80 000) et DDoS
  (80 000) et gardé toutes les petites familles. 424 687 flux au total.
- ❌ La première version utilisait `df.groupby(label).apply(lambda g: g.sample(...))`. Avec pandas 3, la
  colonne de regroupement n'est plus transmise à `apply` : la colonne `Label` revenait **vide** pour
  toutes les familles plafonnées. Je ne m'en suis aperçu que quand `train_test_split` a planté avec
  *« Input contains NaN »*.
  ✅ Remplacé par une boucle explicite sur les groupes.

### L'exploration : je me suis trompé sur les attaques web
- Je pensais que les flux d'injection SQL / XSS auraient des requêtes *plus grosses* (le texte injecté).
  Les graphiques ont montré l'inverse : la plupart n'ont **aucune donnée envoyée**, durent environ 5 s et
  partagent une seule valeur de fenêtre TCP initiale. Le modèle va donc surtout apprendre **l'empreinte
  de l'outil**, pas le contenu de l'attaque. J'ai réécrit mes notes du notebook 02 après avoir vu les
  graphiques.
- `Init Fwd Win Bytes` est étrangement efficace. C'est la fenêtre TCP choisie par le système de
  l'attaquant. Utile ici, mais cela en dit plus sur ce laboratoire que sur les attaques en général.
  Noté comme limite.
- Sélection des variables volontairement simple : retirer les colonnes constantes, et une colonne de
  chaque paire corrélée à plus de 0,99. 77 → 54 variables.

### Les modèles
- ❌ MLflow a refusé le dossier classique `./mlruns` (le stockage par fichiers est obsolète dans la
  version installée). ✅ Passage à une base SQLite. Elle n'est pas versionnée car elle contient des
  chemins absolus de ma machine ; les chiffres sont dans `reports/`.
- ❌ Un petit plantage en construisant le tableau des F1 par famille : le dictionnaire du rapport de
  classification contient aussi `accuracy`, qui est un nombre et pas un dictionnaire. Corrigé en
  sélectionnant explicitement les familles.
- Régression logistique : macro-F1 **0,71**, environ 10 % de fausses alertes. Clairement inutilisable ;
  cela confirme que les familles ne sont pas séparables par des frontières droites.
- Forêt aléatoire 0,983, XGBoost **0,987**, réseau de neurones 0,971 (validation).
- ❌ Le score du réseau de neurones changeait légèrement d'une exécution à l'autre (0,972 puis 0,973).
  Cause : je fixais la graine aléatoire *après* avoir créé le réseau, donc ses poids de départ étaient
  différents à chaque fois. ✅ Graine fixée avant la création ; les résultats sont maintenant
  reproductibles (0,971).
- J'ai utilisé la **racine carrée** des poids d'équilibrage par intuition (les poids complets valent
  ×42 pour Botnet, ça me paraissait trop agressif). Je suis revenu le tester pour de vrai avec XGBoost
  sur la validation :

  | Poids | Macro-F1 | Fausses alertes | Attaques détectées |
  |---|---|---|---|
  | aucun | 0,9857 | 0,093 % | 99,88 % |
  | racine carrée | 0,9872 | 0,101 % | 99,94 % |
  | complets | 0,9876 | 0,112 % | 99,94 % |

  L'effet va dans le sens que je pensais (plus de poids → un peu plus de fausses alertes), mais les
  écarts sont minuscules. Leçon pour moi : tester l'intuition avant de l'écrire comme un fait.

### Le réglage
- 25 essais Optuna sur un sous-ensemble de 110 000 flux (environ 7 minutes). Meilleur macro-F1 de
  validation après réentraînement : 0,9875 contre 0,9872 avec les réglages par défaut. **Pratiquement
  aucun gain.** J'ai gardé le modèle réglé uniquement parce qu'il utilise 66 arbres par famille au lieu
  de 185 : le fichier ONNX pour le navigateur est plus léger.

### Le jeu de test (utilisé une seule fois)
- XGBoost : macro-F1 **0,986**, 99,93 % des attaques détectées, 0,12 % de fausses alertes.
- Réseau de neurones : macro-F1 0,969, 99,34 % détectées, 0,25 % de fausses alertes.
- 70 erreurs sur 63 704 flux. Le plus gros groupe : **Botnet ↔ Benign (32)**, puis 20 flux normaux pris
  pour du DoS. Un flux isolé ne suffit pas à reconnaître un bot ; une prochaine version devrait ajouter
  des variables par machine sur une fenêtre de temps.
- SHAP a confirmé mon inquiétude : les deux variables de fenêtre TCP initiale sont les plus importantes.

### La démo
- Les deux modèles sont exportés en ONNX. Vérifié sur tout le jeu de test : prédictions identiques,
  écarts de probabilité inférieurs à un millionième.
- La démo tourne avec ONNX Runtime Web dans le navigateur ; pas de serveur.

### Hébergement : la démo était invisible depuis le Cameroun
- J'ai d'abord publié la démo sur GitHub Pages. Elle fonctionnait depuis l'étranger, mais **pas depuis
  Yaoundé**, ni en 4G ni sur le Wi-Fi du bureau. github.com s'ouvrait normalement ; un autre site hébergé
  sur GitHub Pages avec son propre domaine ne s'ouvrait pas non plus. Le problème venait donc de l'accès
  aux serveurs de GitHub Pages, pas du nom de domaine.
- Je n'ai pas cherché qui bloque. Solution pratique : la démo est maintenant hébergée sur mon propre
  hébergement (`alikoudar.nurustudios.com`), GitHub Pages reste en miroir.
- Même leçon pour les dépendances : la page chargeait ONNX Runtime et les polices depuis des CDN publics.
  Je les livre maintenant avec la page (`docs/assets/vendor/`). Testé avec toutes les requêtes externes
  bloquées.
- ❌ Le paquet complet `ort.min.js` essayait de charger une variante WebGPU que je n'avais pas copiée.
  ✅ Remplacé par `ort.wasm.min.js`, la version WebAssembly seule, qui suffit à la démo.

### Expliquer la démo aux non-spécialistes (français par défaut)
- Ajout d'une section « Pourquoi ce projet », d'une légende sous chaque panneau et d'un lexique. Le
  français est maintenant la langue par défaut de la démo et des notebooks.
- ❌ Dans un premier brouillon de la légende, j'avais écrit « choisissez un flux WebAttack et changez sa
  fenêtre TCP initiale : le verdict bascule souvent ». Avant de publier, je l'ai testé sur les 60 flux
  WebAttack de la démo : il bascule pour **5 d'entre eux au maximum**. Faux.
  ✅ J'ai mesuré chaque curseur sur chaque famille. Pour la plupart des familles, une seule variable ne
  change presque jamais le verdict. **Botnet est l'exception** : bouger la fenêtre TCP fait basculer
  20 bots sur 60, la taille moyenne des paquets retour 18 sur 60. La légende le dit maintenant.

### Les idées que je n'ai pas eu le temps de tester
- Entraîner sur CIC-IDS2017 et tester sur CSE-CIC-IDS2018, pour mesurer la baisse sur un autre réseau
  (le vrai test de généralisation).
- Des variables par machine sur une fenêtre de temps (connexions par minute, régularité des appels).
- Retirer `Init Fwd/Bwd Win Bytes` et voir à quel point le score en dépend.
