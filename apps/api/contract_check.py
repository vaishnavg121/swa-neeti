import json
import sys

def check_contract():
    try:
        with open('docs/openapi-v2.json') as f:
            frozen = json.load(f)
    except FileNotFoundError:
        print("No frozen schema found.")
        sys.exit(0)
        
    import os
    sys.path.insert(0, os.path.abspath('apps/api'))
    from app.main import app
    
    current = app.openapi()
    breaking = False
    
    for path, methods in frozen.get('paths', {}).items():
        if path not in current.get('paths', {}):
            print(f"BREAKING: Removed path {path}")
            breaking = True
            continue
            
        for method, op in methods.items():
            if method not in current['paths'][path]:
                print(f"BREAKING: Removed method {method} from {path}")
                breaking = True
                continue
                
            # Check for new required parameters
            old_params = {p['name']: p for p in op.get('parameters', [])}
            new_params = {p['name']: p for p in current['paths'][path][method].get('parameters', [])}
            
            for param_name, param in new_params.items():
                if param.get('required') and param_name not in old_params:
                    print(f"BREAKING: New required parameter {param_name} in {method} {path}")
                    breaking = True

    if breaking:
        sys.exit(1)
    else:
        print("Contract verified.")
        sys.exit(0)

if __name__ == '__main__':
    check_contract()
