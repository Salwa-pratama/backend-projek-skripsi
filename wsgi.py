"""Entry point WSGI untuk gunicorn / flask run."""

from app import create_app

app = create_app()

# Dengan `gunicorn --preload`, model SBERT dimuat sekali di master lalu
# di-share ke worker lewat fork. Matikan lewat SBERT_PRELOAD=false (default).
if app.config.get("SBERT_PRELOAD"):
    app.extensions["ai"].warmup()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=app.config["DEBUG"])
