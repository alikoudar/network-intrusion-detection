# Work journal

Notes I kept while building this project: what I tried, what broke, and why I changed direction.
Written as I went, so some early ideas turned out to be wrong; I left them in.

---

## December 2026

### Choosing the data
- I hesitated between **CIC-IDS2017** and **UNSW-NB15**. I went with CIC-IDS2017 because it is the
  most cited, so my numbers can be compared with papers.
- The original CSVs have known problems (a broken character in the web-attack labels, `Infinity`
  values, repeated header rows). I used the cleaned parquet release from Kaggle (`dhoogla/cicids2017`)
  instead of re-doing that cleaning myself. 2,313,810 flows, 77 features, 15 labels.

### Cleaning
- No NaN or infinite values in this release. I kept the checks anyway.
- **82,004 exact duplicates.** Removed. This matters: a lot of the very high scores published on
  CIC-IDS2017 come from duplicates sitting in both train and test.
- `Infiltration` (36 flows) and `Heartbleed` (11 flows): I dropped them from the classification.
  I don't like leaving attacks out, but with ~5 test examples any score for them would be noise.
- Grouped the 13 remaining labels into 7 families (Benign, DoS, DDoS, PortScan, BruteForce,
  WebAttack, Botnet).

### Sampling — first bug
- My machine has 2 CPUs and 7 GB of RAM, so I capped Benign (250k), DoS (80k) and DDoS (80k) and kept
  all the small families. 424,687 flows in total.
- ❌ The first version used `df.groupby(label).apply(lambda g: g.sample(...))`. With pandas 3 the
  grouping column is no longer passed to `apply`, so the `Label` column came back **empty** for every
  capped family. I only found out when `train_test_split` crashed with *"Input contains NaN"*.
  ✅ Replaced with an explicit loop over the groups.

### Exploration — I was wrong about web attacks
- I expected SQL injection / XSS flows to have *bigger* forward payloads (the injected strings).
  The box plots showed the opposite: most of them have **no forward payload**, last ~5 s and share a
  single initial TCP window value. So the model will mostly learn the **tool's fingerprint**, not the
  attack content. I rewrote my notes in notebook 02 after seeing the plots.
- `Init Fwd Win Bytes` is suspiciously good. It is the TCP window chosen by the attacker's OS. Useful
  here, but it says more about this lab than about attacks in general. Flagged as a limitation.
- Feature selection kept simple: drop constant columns, drop one of every pair correlated > 0.99.
  77 → 54 features.

### Models
- ❌ MLflow refused the classic `./mlruns` folder (the file store is deprecated in the version I
  installed). ✅ Switched to a SQLite backend. The database is not committed because it stores
  absolute paths of my machine; `reports/` contains the numbers instead.
- ❌ A small crash when building the per-class F1 table: the classification report dictionary also
  contains `accuracy`, which is a float, not a dict. Fixed by selecting the class keys explicitly.
- Logistic regression: macro-F1 **0.71**, ~10 % false alarms. Clearly not usable; confirms that the
  classes are not linearly separable.
- Random forest 0.983, XGBoost **0.987**, MLP 0.973 (validation). The MLP score moves a little
  between runs (0.972 then 0.973): PyTorch training on CPU is not fully deterministic here.
- I used the **square root** of the balanced class weights on a hunch (full weights are ×42 for
  Botnet, it felt too aggressive). I went back and actually tested it with XGBoost on validation:

  | weights | macro-F1 | false alarms | attacks detected |
  |---|---|---|---|
  | none | 0.9857 | 0.093 % | 99.88 % |
  | square root | 0.9872 | 0.101 % | 99.94 % |
  | full | 0.9876 | 0.112 % | 99.94 % |

  The trade-off goes the way I thought (more weight → slightly more false alarms), but the
  differences are tiny. Lesson for me: test the hunch before writing it down as a fact.

### Tuning
- 25 Optuna trials on a 110k subset (~6 minutes). Best validation macro-F1 after refit: 0.9875 vs
  0.9872 for the defaults. **Basically no gain.** I kept the tuned model only because it uses 66 trees
  per class instead of 185, so the ONNX file for the browser is lighter.

### Test set (used once)
- XGBoost: macro-F1 **0.986**, 99.93 % of attacks detected, 0.12 % false alarms.
- 70 mistakes out of 63,704 flows. The biggest group: **Botnet ↔ Benign (32)**, then 20 benign
  flows taken for DoS. A single flow is not enough to recognise a bot; a next version should add
  per-host features over a time window.
- SHAP confirmed my worry: the two initial TCP window features are the most important overall.

### Demo
- Exported both models to ONNX. Checked on the full test set: identical predictions, probability
  differences below 1e-6.
- The demo runs with ONNX Runtime Web in the browser; no backend, so it can live on GitHub Pages
  for free.

### Ideas I did not have time for
- Train on CIC-IDS2017 and test on CSE-CIC-IDS2018 to measure how much performance drops on
  another network (the honest test of generalisation).
- Per-host time-window features (number of connections per minute, regularity of beacons).
- Drop `Init Fwd/Bwd Win Bytes` and see how much the score depends on them.

### Hosting — the demo was invisible from Cameroon
- Published the demo on GitHub Pages. It worked from abroad, but **not from Yaoundé**, neither on
  mobile 4G nor on the office Wi-Fi. github.com itself opened fine; another site hosted on GitHub
  Pages with its own domain did not, so the problem was reaching GitHub Pages' servers, not the domain.
- I did not try to find out who blocks it. Practical fix: the demo is now hosted on my own
  hosting (`alikoudar.nurustudios.com`), GitHub Pages stays as a mirror.
- Same lesson for dependencies: the page loaded ONNX Runtime and the fonts from public CDNs. I now
  ship them with the page (`docs/assets/vendor/`). Tested with every external request blocked.
- ❌ The full `ort.min.js` bundle tried to load a WebGPU variant file I hadn't copied. ✅ Switched to
  `ort.wasm.min.js`, the WebAssembly-only build, which is all the demo needs.
