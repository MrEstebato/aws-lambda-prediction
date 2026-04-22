import json
import re
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "CarPricePrediction.csv"
OUTPUT_JSON_PATH = BASE_DIR / "car_feature_summary.json"
OUTPUT_CLEAN_CSV_PATH = BASE_DIR / "CarPricePrediction_clean.csv"


def unique_sorted(values: pd.Series) -> list:
	return sorted(values.dropna().astype(str).str.strip().unique().tolist())


def to_numeric_series(values: pd.Series) -> pd.Series:
	return pd.to_numeric(values, errors="coerce")


def min_max(values: pd.Series) -> dict:
	numeric = to_numeric_series(values).dropna()
	return {
		"min": float(numeric.min()),
		"max": float(numeric.max()),
	}


def manufacturer_model_map(df: pd.DataFrame) -> dict:
	result = (
		df.groupby("Manufacturer")["Model"]
		.apply(lambda series: sorted(series.dropna().astype(str).str.strip().unique().tolist()))
		.to_dict()
	)
	return {manufacturer: models for manufacturer, models in sorted(result.items())}


def decode_doors(raw: str) -> str:
	if pd.isna(raw):
		return raw

	value = str(raw).strip()
	if value == "04-May":
		return "4/5"
	if value == "02-Mar":
		return "2/3"
	return value


def extract_engine_volume(raw: str) -> float:
	if pd.isna(raw):
		return pd.NA
	match = re.search(r"\d+(?:\.\d+)?", str(raw))
	return float(match.group()) if match else pd.NA


def extract_turbo(raw: str) -> str:
	if pd.isna(raw):
		return "no"
	return "yes" if "turbo" in str(raw).lower() else "no"


def main() -> None:
	df = pd.read_csv(CSV_PATH)

	df = df.replace("-", pd.NA)
	object_cols = df.select_dtypes(include="object").columns
	df[object_cols] = df[object_cols].apply(lambda col: col.str.strip())

	required_cols = [
		"Price",
		"Levy",
		"Manufacturer",
		"Model",
		"Prod. year",
		"Category",
		"Leather interior",
		"Fuel type",
		"Engine volume",
		"Mileage",
		"Cylinders",
		"Gear box type",
		"Drive wheels",
		"Doors",
		"Wheel",
		"Color",
		"Airbags",
	]
	df = df.dropna(subset=required_cols).copy()

	df["Price"] = pd.to_numeric(df["Price"], errors="coerce")
	df["Levy"] = pd.to_numeric(df["Levy"], errors="coerce")
	df["Prod. year"] = pd.to_numeric(df["Prod. year"], errors="coerce")
	df["Mileage"] = pd.to_numeric(df["Mileage"].str.replace("km", "", regex=False).str.strip(), errors="coerce")
	df["Cylinders"] = pd.to_numeric(df["Cylinders"], errors="coerce")
	df["Airbags"] = pd.to_numeric(df["Airbags"], errors="coerce")

	df["Doors"] = df["Doors"].apply(decode_doors)

	df["Engine turbo"] = df["Engine volume"].apply(extract_turbo)
	df["Engine volume clean"] = df["Engine volume"].apply(extract_engine_volume)

	numeric_required = [
		"Price",
		"Levy",
		"Prod. year",
		"Mileage",
		"Engine volume clean",
		"Cylinders",
		"Airbags",
	]
	df = df.dropna(subset=numeric_required).copy()

	df["Prod. year"] = df["Prod. year"].astype(int)
	df["Airbags"] = df["Airbags"].astype(int)

	summary = {
		"Price": min_max(df["Price"]),
		"Levy": min_max(df["Levy"]),
		"Manufacturer": manufacturer_model_map(df),
		"Prod. year": min_max(df["Prod. year"]),
		"Category": unique_sorted(df["Category"]),
		"Leather interior": unique_sorted(df["Leather interior"]),
		"Fuel type": unique_sorted(df["Fuel type"]),
		"Engine volume": {
			**min_max(df["Engine volume clean"]),
			"turbo": unique_sorted(df["Engine turbo"]),
		},
		"Mileage": min_max(df["Mileage"]),
		"Cylinders": sorted(df["Cylinders"].dropna().unique().tolist()),
		"Gear box type": unique_sorted(df["Gear box type"]),
		"Drive wheels": unique_sorted(df["Drive wheels"]),
		"Doors": unique_sorted(df["Doors"]),
		"Wheel": unique_sorted(df["Wheel"]),
		"Color": unique_sorted(df["Color"]),
		"Airbags": sorted(df["Airbags"].dropna().unique().tolist()),
	}

	with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
		json.dump(summary, f, ensure_ascii=False, indent=2)

	df.to_csv(OUTPUT_CLEAN_CSV_PATH, index=False)

	print(f"Cleaned rows: {len(df)}")
	print(f"Saved cleaned CSV to: {OUTPUT_CLEAN_CSV_PATH}")
	print(f"Saved summary JSON to: {OUTPUT_JSON_PATH}")


if __name__ == "__main__":
	main()