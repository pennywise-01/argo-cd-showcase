from flask import Flask, jsonify
import os
import socket
import requests

app = Flask(__name__)

GREETER_URL = os.environ.get("GREETER_URL", "http://greeter:8080")

@app.route("/api/info")
def info():
    return jsonify({
        "service": "api",
        "hostname": socket.gethostname(),
        "version": "2.0.0",
        "endpoints": ["/api/info", "/api/greet", "/health"]
    })

@app.route("/api/greet")
def greet():
    try:
        resp = requests.get(f"{GREETER_URL}/greet", timeout=3)
        data = resp.json()
        return jsonify({
            "api_hostname": socket.gethostname(),
            "greeter_response": data
        })
    except Exception as e:
        return jsonify({
            "api_hostname": socket.gethostname(),
            "error": str(e)
        }), 502

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
