"""Pinned academic fixture identities, never secrets or live credentials."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = PROJECT_ROOT / "evidence" / "stage_02b"
VALUATION_FILE = "valuation_evidence_2026-12-16_v1.json"
VALUATION_SHA256 = "0x9264c389865de09a3817d0ab2769a95280dd53da0a8b97f9f96acfe23356b018"
FINANCIAL_MODEL = PROJECT_ROOT / "evidence" / "stage_01" / "financial_feasibility.json"
CONTROLLER = "0x70c001c84C723e3EfbF852D3e6AdaEb69A8a304B"
SHARE = "0x9A84568a5EAAEa0363527E9dBB5AeE7d8324df59"
CASH = "0x85F05208B6C3613f42366dE27BAFBd4df40a8ceb"

