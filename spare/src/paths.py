from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT_ROOT / "model"
MODEL_PATH = MODEL_DIR / "scene.xml"
DATA_DIR = PROJECT_ROOT / "data"
PENDANT_DATA_PATH = DATA_DIR / "Xerox_Data.json"
