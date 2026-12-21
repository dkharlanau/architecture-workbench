"""Read an offline, source-linked coding-agent comparison."""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / 'labs/ai-observability/agent-capabilities.json'


def report(agent=None):
    data = json.loads(PATH.read_text(encoding='utf-8'))
    if agent is not None:
        matches = [entry for entry in data['agents'] if entry['id'] == agent]
        if not matches:
            raise ValueError('Unknown agent')
        data['agents'] = matches
    return data
