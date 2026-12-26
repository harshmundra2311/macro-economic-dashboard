from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "dashboard.db"
SEED_DIR = DATA_DIR / "seed"
MANUAL_FILE = DATA_DIR / "manual" / "manual_data.csv"
CATALOG_FILE = ROOT / "config" / "catalog.yaml"
RAW_DIR = DATA_DIR / "raw"
COMPANIES_FILE = ROOT / "config" / "companies.yaml"
COMPANY_MANUAL_FILE = DATA_DIR / "manual" / "company_kpis.csv"
