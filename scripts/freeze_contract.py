import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

def get_hash(file_path):
    with open(file_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def get_git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"]).decode("utf-8").strip()
    except Exception:
        return "unknown"

def main():
    root = Path(__file__).parent.parent
    openapi_path = root / "docs" / "openapi-v2.json"
    frontend_types_path = root / "apps" / "web" / "lib" / "api" / "generated.d.ts"
    manifest_path = root / "config" / "api_contract_manifest.json"
    
    with open(openapi_path, "r", encoding="utf-8-sig") as f:
        openapi = json.load(f)
        
    schemas = openapi.get("components", {}).get("schemas", {})
    enums = {}
    for name, schema in schemas.items():
        if "enum" in schema:
            enums[name] = schema["enum"]
            
    enum_snapshot = json.dumps(enums, sort_keys=True)
    enum_sha256 = hashlib.sha256(enum_snapshot.encode("utf-8")).hexdigest()
    
    manifest = {
        "contract_version": "1.0",
        "openapi_sha256": get_hash(openapi_path),
        "generated_types_sha256": get_hash(frontend_types_path),
        "enum_snapshot_sha256": enum_sha256,
        "sse_contract_version": "v2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "baseline_commit": get_git_commit()
    }
    
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8-sig") as f:
        json.dump(manifest, f, indent=2)
    print(f"Contract frozen to {manifest_path}")

if __name__ == '__main__':
    main()
