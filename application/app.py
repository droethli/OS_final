"""Fixed fictional product; all state is read-only and local."""
import json
from pathlib import Path
import re

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

CATALOG = json.loads((Path(__file__).parent / "fixtures/catalog.json").read_text())
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2048


@app.get("/")
def index():
    return render_template("index.html", product=CATALOG)


@app.get("/product")
def product():
    return jsonify(CATALOG)


@app.get("/availability")
def availability():
    return jsonify(sku=CATALOG["sku"], available=True)


@app.post("/reserve")
def reserve():
    try:
        body = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        return jsonify(error="invalid JSON"), 400
    if (not isinstance(body, dict)
            or set(body) != {"session_id", "sku", "quantity"}
            or not isinstance(body["session_id"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", body["session_id"])
            or body["sku"] != CATALOG["sku"]
            or type(body["quantity"]) is not int or body["quantity"] != 1):
        return jsonify(error="invalid reservation preview"), 400
    return jsonify(**body, quoted_total_cents=CATALOG["price_cents"],
                   currency=CATALOG["currency"], simulated=True)


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="body too large"), 400


@app.get("/health")
def health():
    return jsonify(status="ok")
