import uuid

from flask import Flask, request, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from dotenv import load_dotenv
from signals.llm import get_llm_score
from signals.heuristic import get_heuristic_score
from audit import log_entry, get_log, update_status

load_dotenv()

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)

ATTRIBUTION = {
    "Likely human-written": "likely_human",
    "Likely AI-generated": "likely_ai",
    "Uncertain": "uncertain",
}

def get_label(score):
    if score <= 0.4:
        return "Likely human-written"
    elif score >= 0.6:
        return "Likely AI-generated"
    else:
        return "Uncertain"


@app.route("/analyze", methods=["POST"])
@limiter.limit("10 per minute; 100 per hour")
def analyze():
    data = request.get_json()
    if not data or not data.get("text"):
        return jsonify({"error": "No text provided"}), 400

    text = data["text"]
    p_llm = get_llm_score(text)
    p_heur = get_heuristic_score(text)
    score = round(0.7 * p_llm + 0.3 * p_heur, 4)
    label = get_label(score)

    content_id = str(uuid.uuid4())
    entry = log_entry({
        "content_id": content_id,
        "creator_id": data.get("creator_id"),
        "attribution": ATTRIBUTION[label],
        "confidence": score,
        "llm_score": p_llm,
        "heuristic_score": round(p_heur, 4),
        "status": "classified",
    })

    return jsonify({
        "content_id": content_id,
        "p_llm": p_llm,
        "p_heur": round(p_heur, 4),
        "score": score,
        "label": label,
        "attribution": ATTRIBUTION[label],
        "timestamp": entry["timestamp"],
    })


@app.route("/appeal", methods=["POST"])
@limiter.limit("5 per minute; 30 per hour")
def appeal():
    data = request.get_json()
    if not data or not data.get("content_id") or not data.get("creator_reasoning"):
        return jsonify({"error": "content_id and creator_reasoning are required"}), 400

    content_id = data["content_id"]
    original = update_status(content_id, "under_review")
    if original is None:
        return jsonify({"error": "content_id not found"}), 404

    log_entry({
        "event": "appeal",
        "content_id": content_id,
        "creator_id": original.get("creator_id"),
        "creator_reasoning": data["creator_reasoning"],
        "original_decision": {
            "attribution": original.get("attribution"),
            "confidence": original.get("confidence"),
        },
        "status": "under_review",
    })

    return jsonify({
        "content_id": content_id,
        "status": "under_review",
        "message": "Appeal received and is now under review.",
    })


@app.route("/log", methods=["GET"])
@limiter.limit("30 per minute")
def log():
    return jsonify({"entries": get_log()})


if __name__ == "__main__":
    app.run(debug=True, port=5001)
