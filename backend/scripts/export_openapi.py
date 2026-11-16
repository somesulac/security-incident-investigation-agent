import json
from pathlib import Path
from app.api import app

Path(__file__).resolve().parents[1].joinpath('openapi.json').write_text(
    json.dumps(app.openapi(), indent=2) + '\n', encoding='utf-8')
print('Generated backend/openapi.json')
