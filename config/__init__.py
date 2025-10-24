"""Configuration package for the Semantic Spreadsheet Search project."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(__file__).resolve().parent

__all__ = ["BASE_DIR", "CONFIG_DIR"]
