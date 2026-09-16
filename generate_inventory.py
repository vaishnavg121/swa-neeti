import sys
import os
sys.path.insert(0, os.path.abspath('apps/api'))
from app.main import app

with open('docs/API_INVENTORY_J1.md', 'w') as f:
    f.write('# Swa.Neeti API Inventory (J1)\n\n')
    f.write('| Method | Path | Name | Router |\n')
    f.write('|---|---|---|---|\n')
    for route in app.routes:
        if hasattr(route, 'methods'):
            methods = ','.join(route.methods - {'HEAD'}) if route.methods else 'GET'
            path = route.path
            name = route.name
            # Trying to guess router from path
            router_name = path.split('/')[2] if path.startswith('/api/') and len(path.split('/')) > 2 else 'core'
            f.write(f'| {methods} | {path} | {name} | {router_name} |\n')
