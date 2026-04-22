"""
Expected JSON body:
{
  "Manufacturer": "TOYOTA",
  "Model": "Camry",
  "Prod. year": 2015,
  "Category": "Sedan",
  "Leather interior": "Yes",
  "Fuel type": "Petrol",
  "Engine volume": 2.5,
  "Mileage": 80000,
  "Cylinders": 4,
  "Gear box type": "Automatic",
  "Drive wheels": "Front",
  "Doors": 4,
  "Wheel": "Left wheel",
  "Color": "White",
  "Airbags": 12
}
"""

import json
import re
import traceback

# ─── Load model on cold start ────────────────────────────
MODEL_PATH = "/opt/model_export.json"

_model = None


def _load_model():
    global _model
    if _model is None:
        with open(MODEL_PATH, "r") as f:
            _model = json.load(f)
    return _model


# ─── Pure-Python tree prediction ─────────────────────────

def _predict_tree(tree: dict, features: list[float]) -> float:
    """Traverse a single decision tree and return the leaf value."""
    node = 0
    while True:
        left = tree["children_left"][node]
        right = tree["children_right"][node]
        # Leaf node (sklearn uses -1 for no child)
        if left == -1:
            return tree["value"][node]
        # Traverse
        if features[tree["feature"][node]] <= tree["threshold"][node]:
            node = left
        else:
            node = right


def _predict_gbr(model: dict, features: list[float]) -> float:
    """Full GradientBoostingRegressor prediction using exported JSON model."""
    # Scale features: (x - mean) / scale
    mean = model["scaler"]["mean"]
    scale = model["scaler"]["scale"]
    scaled = [(features[i] - mean[i]) / scale[i] for i in range(len(features))]

    # GBR prediction: init + learning_rate * sum(tree_predictions)
    prediction = model["init_value"]
    lr = model["learning_rate"]
    for tree in model["trees"]:
        prediction += lr * _predict_tree(tree, scaled)

    return prediction


# ─── Feature parsing helpers ─────────────────────────────

_ENGINE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(Turbo)?$", re.IGNORECASE)

DOORS_MAP = {"04-May": 4, "02-Mar": 2, ">5": 5}


def _parse_engine(val):
    s = str(val).strip()
    m = _ENGINE_RE.match(s)
    if m:
        return float(m.group(1)), int(m.group(2) is not None)
    try:
        return float(s), 0
    except (ValueError, TypeError):
        return 2.0, 0


def _parse_mileage(val):
    s = str(val).strip().lower().replace("km", "").strip()
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def _parse_doors(val):
    if isinstance(val, (int, float)):
        return int(val)
    return DOORS_MAP.get(str(val).strip(), 4)


def _parse_leather(val):
    if isinstance(val, bool):
        return int(val)
    return 1 if str(val).strip().lower() in ("yes", "true", "1") else 0


# ─── Handler ─────────────────────────────────────────────

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "OPTIONS,POST,GET",
}


def lambda_handler(event, context):
    # CORS preflight
    if event.get("httpMethod") == "OPTIONS":
        return {"statusCode": 200, "headers": CORS_HEADERS, "body": ""}

    try:
        model = _load_model()

        # Parse body
        body = event.get("body", "{}")
        if isinstance(body, str):
            body = json.loads(body)

        engine_vol, turbo = _parse_engine(body.get("Engine volume", 2.0))

        # ── Encode categoricals ──
        row = {}
        for col in model["categorical_cols"]:
            raw = str(body.get(col, "Unknown"))
            classes = model["encoders"][col]["classes"]
            if raw in classes:
                row[col] = classes.index(raw)
            else:
                row[col] = 0  # fallback for unseen category

        # ── Numeric features ──
        row["Levy"] = float(body.get("Levy", 0))
        row["Prod. year"] = int(body.get("Prod. year", 2015))
        row["Engine volume"] = engine_vol
        row["Mileage"] = _parse_mileage(body.get("Mileage", 0))
        row["Cylinders"] = float(body.get("Cylinders", 4))
        row["Airbags"] = int(body.get("Airbags", 0))
        row["Leather interior"] = _parse_leather(body.get("Leather interior", "No"))
        row["Doors"] = _parse_doors(body.get("Doors", 4))
        row["Turbo"] = turbo

        # Assemble feature vector in training order
        features = [float(row[c]) for c in model["feature_cols"]]

        predicted = _predict_gbr(model, features)

        return {
            "statusCode": 200,
            "headers": CORS_HEADERS,
            "body": json.dumps({"predicted_price": round(predicted, 2)}),
        }

    except Exception as e:
        traceback.print_exc()
        return {
            "statusCode": 500,
            "headers": CORS_HEADERS,
            "body": json.dumps({"error": str(e)}),
        }
