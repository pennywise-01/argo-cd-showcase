from flask import Flask, jsonify
import os
import socket

app = Flask(__name__)

GREETINGS = [
    "Hello there, fellow developer!",
    "Welcome to the microservices world!",
    "Greetings from the greeter service!",
    "Hey! Hope your deployment is going well!",
    "Salutations! You're looking at the greeter pod.",
    "Pipeline v2 is live — change detected and deployed!",
]

@app.route("/greet")
def greet():
    return jsonify({
        "message": GREETINGS[os.urandom(1)[0] % len(GREETINGS)],
        "hostname": socket.gethostname(),
        "service": "greeter"
    })

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
