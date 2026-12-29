"""Entry point: `python main.py` starts the API on http://127.0.0.1:8000."""
import uvicorn

if __name__ == "__main__":
    # The import string (not the app object) is required for reload to work.
    # Only watch app/ for code changes: data/ changes constantly (databases,
    # uploads) and a restart there would kill a running RFP pipeline.
    uvicorn.run(
        "app.main_app:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        reload_dirs=["app"],
    )
