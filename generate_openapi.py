import sys
import os
import json
sys.path.insert(0, os.path.abspath('apps/api'))
from app.main import app

with open('docs/openapi-v2.json', 'w') as f:
    json.dump(app.openapi(), f, indent=2)
