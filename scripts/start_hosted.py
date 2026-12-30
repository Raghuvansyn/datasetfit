"""Start one hosted worker; never uploads or uses a local Codex login."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    if os.environ.get("DATASETFIT_HOSTED") != "1":
        raise SystemExit("Set DATASETFIT_HOSTED=1 for the public server.")
    if os.environ.get("MODEL_BACKEND", "api") != "api":
        raise SystemExit("Hosted mode requires MODEL_BACKEND=api.")
    origin = os.environ.get("DATASETFIT_PUBLIC_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL", "")
    if not origin.startswith("https://"):
        raise SystemExit("Set the HTTPS DATASETFIT_PUBLIC_ORIGIN or RENDER_EXTERNAL_URL.")
    os.environ["DATASETFIT_PUBLIC_ORIGIN"] = origin.rstrip("/")
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.environ.get("PORT", "10000")),
                workers=1, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
