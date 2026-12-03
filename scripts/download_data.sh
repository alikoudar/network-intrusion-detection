#!/usr/bin/env bash
# Download CIC-IDS2017 (cleaned parquet release by dhoogla) from Kaggle.
# Requires a Kaggle API token: https://www.kaggle.com/settings -> API -> Create New Token
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw
kaggle datasets download dhoogla/cicids2017 -p data/raw --unzip
ls -lh data/raw
