"""Project-wide configuration: paths, label taxonomy and sampling policy."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
DOCS_ASSETS = ROOT / "docs" / "assets"
MLFLOW_URI = f"sqlite:///{ROOT / 'mlflow.db'}"
MLFLOW_ARTIFACTS = ROOT / "mlartifacts"
MLFLOW_EXPERIMENT = "cicids2017-multiclass"


def setup_mlflow():
    """Point MLflow at the local SQLite store and create the experiment once."""
    import mlflow

    mlflow.set_tracking_uri(MLFLOW_URI)
    if mlflow.get_experiment_by_name(MLFLOW_EXPERIMENT) is None:
        mlflow.create_experiment(MLFLOW_EXPERIMENT, artifact_location=MLFLOW_ARTIFACTS.as_uri())
    mlflow.set_experiment(MLFLOW_EXPERIMENT)

KAGGLE_DATASET = "dhoogla/cicids2017"
SEED = 42
LABEL_COL = "Label"
TARGET_COL = "family"

# Original CIC-IDS2017 labels grouped into attack families.
# The web-attack labels contain an encoding artefact ("�") in the source
# files; it is normalised to "-" before mapping.
FAMILY_MAP: dict[str, str] = {
    "Benign": "Benign",
    "DoS Hulk": "DoS",
    "DoS GoldenEye": "DoS",
    "DoS slowloris": "DoS",
    "DoS Slowhttptest": "DoS",
    "DDoS": "DDoS",
    "PortScan": "PortScan",
    "FTP-Patator": "BruteForce",
    "SSH-Patator": "BruteForce",
    "Web Attack - Brute Force": "WebAttack",
    "Web Attack - XSS": "WebAttack",
    "Web Attack - Sql Injection": "WebAttack",
    "Bot": "Botnet",
    # Too few samples to learn reliably (36 and 11 flows): excluded from the
    # multi-class task and reported separately.
    "Infiltration": None,
    "Heartbleed": None,
}

CLASSES: list[str] = ["Benign", "DoS", "DDoS", "PortScan", "BruteForce", "WebAttack", "Botnet"]

# Per-class cap applied after de-duplication to fit a 7 GB / 2-CPU budget while
# keeping every minority class complete.
SAMPLING_CAPS: dict[str, int] = {"Benign": 250_000, "DoS": 80_000, "DDoS": 80_000}

TEST_SIZE = 0.15
VAL_SIZE = 0.15
CORR_THRESHOLD = 0.99
