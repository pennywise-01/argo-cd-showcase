from flask import Flask, jsonify, Response
import os
import socket
import requests

app = Flask(__name__)

API_URL = os.environ.get("API_URL", "http://api:8080")

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <title>Multi-Service Demo - CI/CD Pipeline v11</title>
    <style>
        body {{ font-family: 'Segoe UI', sans-serif; background: #1a1a2e; color: #eee; margin: 0; padding: 40px; }}
        .container {{ max-width: 800px; margin: auto; }}
        h1 {{ color: #e94560; }}
        .card {{ background: #16213e; border-radius: 12px; padding: 24px; margin: 16px 0; border: 1px solid #0f3460; }}
        .label {{ color: #e94560; font-weight: bold; }}
        .value {{ color: #a8b2d1; }}
        pre {{ background: #0f3460; padding: 16px; border-radius: 8px; overflow-x: auto; }}
        .footer {{ margin-top: 32px; color: #555; font-size: 0.85em; }}
    </style>
</head>
<body>
<div class="container">
    <h1>Microservices Demo App</h1>
    <div class="card">
        <p><span class="label">Web Pod:</span> <span class="value">{web_host}</span></p>
        <p><span class="label">API Pod:</span> <span class="value">{api_host}</span></p>
    </div>
    <div class="card">
        <p class="label">Test API /api/info response:</p>
        <pre>{api_info}</pre>
    </div>
    <div class="card">
        <p class="label">API /api/greet response (calls greeter service):</p>
        <pre>{api_greet}</pre>
    </div>
    <div class="footer">
        Frontend: {web_host} | Backend: {api_host} | Greeter: see response above
    </div>
</div>
</body>
</html>"""

def fetch(url):
    try:
        r = requests.get(url, timeout=3)
        return r.json()
    except Exception as e:
        return {"error": str(e)}

@app.route("/")
def home():
    api_info = fetch(f"{API_URL}/api/info")
    api_greet = fetch(f"{API_URL}/api/greet")
    api_host = api_info.get("hostname", "unknown") if isinstance(api_info, dict) else "unknown"
    return Response(HTML_TEMPLATE.format(
        web_host=socket.gethostname(),
        api_host=api_host,
        api_info=api_info,
        api_greet=api_greet
    ), content_type="text/html")

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
