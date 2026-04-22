import json
import pickle
import os
import importlib
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Tuple
from urllib.parse import urlparse

if TYPE_CHECKING:
    import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent / "price_model.pkl"
MODEL_S3_URL = os.environ.get(
    "MODEL_S3_URL",
    "https://esteban-s3-bucket.s3.us-east-1.amazonaws.com/price_model.pkl",
)

AWS_INFO_PATH = Path(
    os.environ.get("AWS_INFO_PATH", str(Path(__file__).resolve().parent / "aws-info.json"))
)

_BOTO3 = None
S3_CLIENT = None
_AWS_INFO = None

CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
}


def _parse_s3_url(s3_url: str) -> Tuple[str, str]:
    parsed = urlparse(s3_url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("MODEL_S3_URL must be a valid http/https S3 URL")

    host = parsed.netloc
    if not host.endswith("amazonaws.com") or ".s3." not in host:
        raise ValueError("MODEL_S3_URL must point to an Amazon S3 object")

    bucket = host.split(".s3.")[0]
    key = parsed.path.lstrip("/")

    if not bucket or not key:
        raise ValueError("Could not extract bucket/key from MODEL_S3_URL")

    return bucket, key


def _load_aws_info() -> dict:
    global _AWS_INFO
    if _AWS_INFO is not None:
        return _AWS_INFO

    if not AWS_INFO_PATH.exists():
        _AWS_INFO = {}
        return _AWS_INFO

    with open(AWS_INFO_PATH, "r", encoding="utf-8") as f:
        aws_info = json.load(f)

    # En Lambda se recomienda IAM Role; este JSON queda solo para config no sensible.
    auth_mode = str(aws_info.get("auth_mode", "iam")).lower()
    if auth_mode != "iam":
        raise ValueError("aws-info.json only supports auth_mode='iam' for Lambda deployments")

    _AWS_INFO = aws_info
    return _AWS_INFO


def _get_s3_client():
    global _BOTO3, S3_CLIENT
    if S3_CLIENT is not None:
        return S3_CLIENT

    if _BOTO3 is None:
        try:
            _BOTO3 = importlib.import_module("boto3")
        except ImportError as exc:
            raise RuntimeError(
                "boto3 is not available. Install it locally or run in AWS Lambda runtime."
            ) from exc

    aws_info = _load_aws_info()
    region_name = aws_info.get("region_name") or os.environ.get("AWS_REGION")

    if region_name:
        S3_CLIENT = _BOTO3.client("s3", region_name=region_name)
    else:
        S3_CLIENT = _BOTO3.client("s3")
    return S3_CLIENT

NUMERIC_FEATURES = {
    "Levy",
    "Prod. year",
    "Mileage",
    "Cylinders",
    "Airbags",
    "Engine volume clean",
}

_MODEL = None


def _get_model():
    global _MODEL
    if _MODEL is None:
        if MODEL_S3_URL:
            s3_client = _get_s3_client()
            bucket, key = _parse_s3_url(MODEL_S3_URL)

            try:
                response = s3_client.get_object(Bucket=bucket, Key=key)
                model_bytes = response["Body"].read()
                _MODEL = pickle.load(BytesIO(model_bytes))
            except Exception as exc:
                raise RuntimeError(f"Failed to fetch model from S3: {str(exc)}") from exc
        else:
            # Fallback local para pruebas locales cuando no hay vars de entorno de S3.
            with open(MODEL_PATH, "rb") as f:
                _MODEL = pickle.load(f)
    return _MODEL


def _response(status_code: int, body: dict):
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(body),
    }


def _parse_event_payload(event: dict) -> dict:
    body = event.get("body")
    if isinstance(body, str):
        body = json.loads(body)
    elif body is None:
        body = event

    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object")

    return body


def _build_input_dataframe(payload: dict, model):
    try:
        pd = importlib.import_module("pandas")
    except ImportError as exc:
        raise RuntimeError(
            "pandas is required for prediction input processing. Add pandas to the Lambda package/layer."
        ) from exc

    feature_names = list(getattr(model, "feature_names_in_", []))

    if not feature_names:
        raise ValueError("Loaded model does not expose feature names")

    missing = [col for col in feature_names if col not in payload]
    if missing:
        raise ValueError(f"Missing required fields: {missing}")

    row = {col: payload[col] for col in feature_names}
    df_input = pd.DataFrame([row])

    for col in feature_names:
        if col in NUMERIC_FEATURES:
            df_input[col] = pd.to_numeric(df_input[col], errors="coerce")

    return df_input

def lambda_handler(event, context):
    try:
        http_method = (
            event.get("httpMethod")
            or event.get("requestContext", {}).get("http", {}).get("method")
            or ""
        )

        if http_method.upper() == "OPTIONS":
            return {
                "statusCode": 200,
                "headers": CORS_HEADERS,
                "body": json.dumps({"ok": True}),
            }

        payload = _parse_event_payload(event)
        model = _get_model()
        df_input = _build_input_dataframe(payload, model)

        predicted_price = float(model.predict(df_input)[0])

        return _response(
            200,
            {
                "predicted_price": predicted_price,
                "currency": payload.get("currency", "unknown"),
            },
        )
    except FileNotFoundError:
        return _response(500, {"error": f"Model file not found: {MODEL_PATH.name}"})
    except RuntimeError as e:
        return _response(500, {"error": str(e)})
    except ValueError as e:
        return _response(400, {"error": str(e)})
    except Exception as e:
        return _response(500, {"error": f"Unexpected error: {str(e)}"})
