# Network intrusion detection (CIC-IDS2017)

🇫🇷 [Version française](README.md)

**▶ Live demo: [alikoudar.nurustudios.com/demos/intrusion](https://alikoudar.nurustudios.com/demos/intrusion/)**
(mirror: [alikoudar.github.io/network-intrusion-detection](https://alikoudar.github.io/network-intrusion-detection/))
— the models run in your browser, nothing is sent to a server.

A machine-learning model that looks at statistics of a network flow (duration, packet sizes, timing,
TCP flags…) and says whether it is normal traffic or one of six families of attacks:
DoS, DDoS, PortScan, BruteForce, WebAttack and Botnet.

I built it end to end: data collection, cleaning, exploration, four model families, tuning,
evaluation, explanations, export to ONNX and a web demo. Every step is in a notebook (in French), and the
mistakes I made along the way are written down in [`JOURNAL.md`](JOURNAL.md) (in French).

![Demo](reports/figures/demo_screenshot.png)

## Results (test set, 63,704 flows never used during development)

| | XGBoost (selected) | MLP (PyTorch) |
|---|---|---|
| Macro-F1 | **0.986** | 0.969 |
| Attacks detected | **99.93 %** | 99.34 % |
| False alarms on normal traffic | **0.12 %** | 0.25 % |

Per family (XGBoost):

| Family | Precision | Recall | F1 | Test flows |
|---|---|---|---|---|
| Benign | 0.9995 | 0.9988 | 0.9991 | 37,501 |
| DoS | 0.9982 | 0.9997 | 0.9990 | 12,001 |
| DDoS | 0.9999 | 0.9998 | 0.9999 | 12,000 |
| PortScan | 0.9830 | 0.9898 | 0.9864 | 293 |
| BruteForce | 0.9993 | 0.9993 | 0.9993 | 1,373 |
| WebAttack | 0.9969 | 0.9844 | 0.9906 | 321 |
| **Botnet** | 0.9031 | 0.9535 | **0.9276** | 215 |

**Please read these numbers with the limitations below in mind.** 98.6 % on CIC-IDS2017 does not mean
98.6 % on your network.

### Where the model is wrong
70 mistakes out of 63,704 flows. Almost half are **Botnet ↔ Benign** (32): a bot checking in with
its server looks like any small, normal connection when you only see one flow. Another 20 are normal
flows taken for DoS. Details in notebook 04.

## What I learned / what surprised me
- **The simplest model failed badly.** Logistic regression reached a macro-F1 of 0.71 with almost 10 %
  false alarms. Tree models (random forest, XGBoost) were far better; the neural network was good
  but never beat XGBoost.
- **Tuning was almost useless here.** 25 Optuna trials improved validation macro-F1 by 0.0003.
  I kept the tuned model only because it is 40 % smaller, which helps the browser demo.
- **I was wrong about web attacks.** I expected bigger requests (the injected SQL/XSS). In fact most
  of these flows have no payload at all and look identical: the model recognises the *attack tool*,
  not the attack itself.
- **The most important features are the initial TCP window sizes.** That is a property of the
  tools and machines used in this lab, which is the main reason I don't trust these scores on another
  network.

## Limitations
1. One lab network, one week in 2017. A real deployment would need retraining on local traffic.
2. Random train/test split (a split in time was not possible: each attack happens on one day only).
   This is optimistic compared to real use.
3. `Infiltration` (36 flows) and `Heartbleed` (11 flows) are excluded: too few examples to learn or
   test anything.
4. The model sees one flow at a time, with no memory of what the same host did before.

## How it was built

| Notebook | What it does |
|---|---|
| [01 · data collection & cleaning](notebooks/01_data_collection_cleaning.ipynb) | 2.31 M flows → remove 82k duplicates → 7 families → sample 424,687 flows → 70/15/15 split |
| [02 · exploration](notebooks/02_exploratory_analysis.ipynb) | class balance, distributions per family, correlations, PCA, feature selection (77 → 54) |
| [03 · models](notebooks/03_modeling_baselines.ipynb) | logistic regression, random forest, XGBoost, PyTorch MLP, tracked with MLflow |
| [04 · tuning, test, explanations](notebooks/04_tuning_evaluation_explainability.ipynb) | Optuna, final test, error analysis, alert threshold, SHAP |
| [05 · ONNX export](notebooks/05_onnx_export_demo_assets.ipynb) | export both models, check predictions are identical, build demo files |

Data: [CIC-IDS2017](https://www.unb.ca/cic/datasets/ids-2017.html) (Canadian Institute for
Cybersecurity), cleaned parquet release on Kaggle:
[`dhoogla/cicids2017`](https://www.kaggle.com/datasets/dhoogla/cicids2017).

Stack: pandas, scikit-learn, XGBoost, PyTorch, Optuna, SHAP, MLflow, ONNX / ONNX Runtime Web.

```
├── src/nids/          reusable code (data, features, metrics, MLP)
├── notebooks/         the five notebooks above, executed
├── models/            trained models (XGBoost JSON, PyTorch weights, feature list)
├── reports/           metrics (JSON) and figures
├── docs/              the web demo (GitHub Pages) and its ONNX models
├── scripts/           data download
└── JOURNAL.md         my work notes, including what went wrong
```

## Run it yourself

```bash
git clone https://github.com/alikoudar/network-intrusion-detection
cd network-intrusion-detection
pip install -r requirements.txt
./scripts/download_data.sh          # needs a Kaggle API token
cd notebooks && jupyter lab         # run 01 → 05 in order (about 20 min on 2 CPUs)
mlflow ui --backend-store-uri sqlite:///../mlflow.db   # optional: browse the experiment runs
```

To open the demo locally: `cd docs && python -m http.server`, then visit http://localhost:8000.

## Next steps I would like to try
- Train on CIC-IDS2017 and test on CSE-CIC-IDS2018 to measure the real drop on another network.
- Remove the TCP window features and see how much of the score depends on them.
- Add per-host features over a time window, mainly to catch bots.

---
Ali Koudar Mahamat · [LinkedIn](https://www.linkedin.com/in/alikoudar) · [GitHub](https://github.com/alikoudar) · MIT licence
