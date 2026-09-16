import sys
import os
sys.path.insert(0, os.path.abspath('apps/api'))
from app.main import app

for route in app.routes:
    if hasattr(route, 'methods'):
        methods = ','.join(route.methods)
        path = route.path
        name = route.name
        print(f"{methods} {path} - {name}")
