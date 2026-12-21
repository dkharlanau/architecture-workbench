"""Offline, source-linked technology comparison; no environment or network inspection."""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / 'labs/ai-observability/capabilities.json'


def report():
    return json.loads(PATH.read_text(encoding='utf-8'))
