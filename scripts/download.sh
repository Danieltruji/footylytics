#!/usr/bin/env bash
# Fetch model weights and data. Everything lands in gitignored folders.
#
#   scripts/download.sh models     # YOLOv8 weights (player, ball, pitch keypoints) + OSNet re-ID weights
#   scripts/download.sh samples    # roboflow/sports sample clips (DFL Bundesliga, local use only)
#   scripts/download.sh gsr valid  # SoccerNet Game State Reconstruction split (train|valid|test|challenge)
#
# Sources: https://github.com/roboflow/sports (MIT code; weights trained on Roboflow Universe datasets)
#          https://github.com/mikel-brostrom/boxmot (OSNet x0.25 trained on MSMT17, from its weight catalogue)
#          https://github.com/SoccerNet/sn-gamestate (SoccerNet downloader, research use)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

gdrive() { uvx gdown -q -O "$1" "https://drive.google.com/uc?id=$2"; echo "  $1"; }

case "${1:-}" in
  models)
    mkdir -p models/reid
    echo "Downloading roboflow/sports and BoxMOT weights -> models/"
    gdrive models/football-player-detection.pt 17PXFNlx-jI7VjVo_vQnB1sONjRyvoB-q
    gdrive models/football-ball-detection.pt   1isw4wx-MK9h9LMr36VvIWlJD6ppUvw7V
    gdrive models/football-pitch-detection.pt  1Ma5Kt86tgpdjCTKfum79YMgNnSjcoOyf
    gdrive models/reid/osnet_x0_25_msmt17.pt   1sSwXSUlj4_tHZequ_iZ8w_Jh0VaRQMqF
    ;;
  samples)
    mkdir -p data/samples
    echo "Downloading roboflow/sports sample clips -> data/samples/ (local use only, see Decision 2)"
    gdrive data/samples/2e57b9_0.mp4 19PGw55V8aA6GZu5-Aac5_9mCy3fNxmEf
    gdrive data/samples/08fd33_0.mp4 1OG8K6wqUw9t7lp9ms1M48DxRhwTYciK-
    gdrive data/samples/0bfacc_0.mp4 12TqauVZ9tLAv8kWxTTBFWtgt2hNQ4_ZF
    gdrive data/samples/573e61_0.mp4 1yYPKuXbHsCxqjA9G-S6aeR2Kcnos8RPU
    gdrive data/samples/121364_0.mp4 1vVwjW1dE1drIdd4ZSILfbCGPD4weoNiu
    ;;
  gsr)
    split="${2:-valid}"
    mkdir -p data/soccernet
    echo "Downloading SoccerNet gamestate-2024 [$split] -> data/soccernet/"
    uv run --with SoccerNet python - "$split" <<'PY'
import sys
from SoccerNet.Downloader import SoccerNetDownloader
SoccerNetDownloader(LocalDirectory="data/soccernet").downloadDataTask(task="gamestate-2024", split=[sys.argv[1]])
PY
    ;;
  *)
    sed -n '2,10p' "$0"; exit 1 ;;
esac
df -h . | tail -1 | awk '{print "Free disk now: " $4}'
