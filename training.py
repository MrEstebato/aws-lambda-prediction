from pathlib import Path
import pickle
import time

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.linear_model import Ridge


def measure_predict_latency(model: Pipeline, sample: pd.DataFrame, runs: int = 200) -> float:
    start = time.perf_counter()
    for _ in range(runs):
        model.predict(sample)
    elapsed = time.perf_counter() - start
    return (elapsed / runs) * 1000.0


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    csv_path = base_dir / "CarPricePrediction_clean.csv"
    model_path = base_dir / "price_model.pkl"

    df = pd.read_csv(csv_path)

    target_col = "Price"
    X = df.drop(columns=[target_col], errors="ignore")
    X = X.drop(columns=["ID"], errors="ignore")
    y = df[target_col]

    categorical_features = X.select_dtypes(include=["object", "string"]).columns.tolist()
    numeric_features = X.select_dtypes(exclude=["object", "string"]).columns.tolist()

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                    ]
                ),
                numeric_features,
            ),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_features,
            ),
        ]
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
    )

    candidates = {
        "ridge_fast": Ridge(alpha=1.0, random_state=42),
        "rf_baseline": RandomForestRegressor(
            n_estimators=120,
            random_state=42,
            n_jobs=-1,
        ),
        "rf_compact": RandomForestRegressor(
            n_estimators=60,
            max_depth=18,
            random_state=42,
            n_jobs=-1,
        ),
        "rf_tiny": RandomForestRegressor(
            n_estimators=40,
            max_depth=14,
            random_state=42,
            n_jobs=-1,
        ),
    }

    results = []
    for name, estimator in candidates.items():
        pipeline = Pipeline(
            steps=[
                ("preprocessor", preprocessor),
                ("model", estimator),
            ]
        )

        pipeline.fit(X_train, y_train)

        y_pred = pipeline.predict(X_test)
        mae = mean_absolute_error(y_test, y_pred)
        rmse = root_mean_squared_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        latency_ms = measure_predict_latency(pipeline, X_test.iloc[[0]])

        model_blob = pickle.dumps(pipeline)
        size_mb = len(model_blob) / (1024 * 1024)

        results.append(
            {
                "name": name,
                "pipeline": pipeline,
                "mae": mae,
                "rmse": rmse,
                "r2": r2,
                "latency_ms": latency_ms,
                "size_mb": size_mb,
            }
        )

    best_rmse = min(item["rmse"] for item in results)
    acceptable = [
        item for item in results if item["rmse"] <= best_rmse * 1.03
    ]
    chosen = min(acceptable, key=lambda item: (item["latency_ms"], item["size_mb"]))

    print(f"Train samples: {len(X_train)}")
    print(f"Test samples: {len(X_test)}")
    for item in results:
        print(
            f"[{item['name']}] MAE={item['mae']:.4f} RMSE={item['rmse']:.4f} "
            f"R2={item['r2']:.4f} latency={item['latency_ms']:.4f}ms "
            f"size={item['size_mb']:.2f}MB"
        )

    print(f"Selected model: {chosen['name']}")

    with open(model_path, "wb") as f:
        pickle.dump(chosen["pipeline"], f)

    print(f"Model saved to: {model_path}")


if __name__ == "__main__":
    main()