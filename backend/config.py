import os
from pathlib import Path
from dotenv import load_dotenv

# TrustGate AI Configuration Settings
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Dataset Configuration
DATASET_PATH = BASE_DIR / "data" / "maruti_cars.csv"
if not DATASET_PATH.exists():
    # Fallback to root directory if running from nested directory
    ROOT_DATASET = Path(__file__).resolve().parent.parent.parent / "maruti_dataset.csv"
    if ROOT_DATASET.exists():
        DATASET_PATH = ROOT_DATASET

# Environment / Feature Settings
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() in ("true", "1", "yes")

# Server Config
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

# Trust Score Weightings (Sum = 100)
WEIGHT_ENTITY = 20
WEIGHT_ATTRIBUTE = 20
WEIGHT_VALUE = 40
WEIGHT_CONTEXT = 10
WEIGHT_EVIDENCE = 10

# Recognized Car Models
VALID_CAR_MODELS = ["Brezza", "Celerio", "Dzire", "Eeco", "Ertiga", "Swift", "Wagonr"]
