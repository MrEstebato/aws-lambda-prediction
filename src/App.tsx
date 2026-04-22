import { useMemo, useState } from "react";
import "./App.css";
import featureSummary from "../car_feature_summary.json";

const API_URL =
  "https://f0wgqaoonj.execute-api.us-east-1.amazonaws.com/default/esteban-act";

type MinMax = {
  min: number;
  max: number;
};

type FeatureSummary = {
  Price: MinMax;
  Levy: MinMax;
  Manufacturer: string[] | Record<string, string[]>;
  Model?: string[];
  "Prod. year": MinMax;
  Category: string[];
  "Leather interior": string[];
  "Fuel type": string[];
  "Engine volume": MinMax & { turbo: string[] };
  Mileage: MinMax;
  Cylinders: number[];
  "Gear box type": string[];
  "Drive wheels": string[];
  Doors: string[];
  Wheel: string[];
  Color: string[];
  Airbags: number[];
};

type FormValues = Record<string, string>;

type AutocompleteField = {
  key: string;
  label: string;
  kind: "autocomplete";
  options: string[];
};

type NumberField = {
  key: string;
  label: string;
  kind: "number";
  min?: number;
  max?: number;
  step?: number;
};

type RangeField = {
  key: string;
  label: string;
  kind: "range";
  min: number;
  max: number;
  step?: number;
  allowedValues?: number[];
};

type Field = AutocompleteField | NumberField | RangeField;

const summary = featureSummary as FeatureSummary;

const getManufacturerModelMap = (): Record<string, string[]> => {
  if (Array.isArray(summary.Manufacturer)) {
    return Object.fromEntries(
      summary.Manufacturer.map((manufacturer) => [
        manufacturer,
        summary.Model ?? [],
      ]),
    );
  }

  return summary.Manufacturer;
};

const manufacturerModelMap = getManufacturerModelMap();
const manufacturerOptions = Object.keys(manufacturerModelMap).sort();

function App() {
  const [formValues, setFormValues] = useState<FormValues>({});
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [isPredicting, setIsPredicting] = useState(false);

  const cylindersMin = Math.min(...summary.Cylinders);
  const cylindersMax = Math.max(...summary.Cylinders);
  const airbagsMin = Math.min(...summary.Airbags);
  const airbagsMax = Math.max(...summary.Airbags);

  const fields = useMemo<Field[]>(
    () => [
      {
        key: "manufacturer",
        label: "Manufacturer",
        kind: "autocomplete",
        options: manufacturerOptions,
      },
      {
        key: "model",
        label: "Model",
        kind: "autocomplete",
        options: [],
      },
      {
        key: "prod_year",
        label: "Prod. year",
        kind: "range",
        min: summary["Prod. year"].min,
        max: summary["Prod. year"].max,
        step: 1,
      },
      {
        key: "category",
        label: "Category",
        kind: "autocomplete",
        options: summary.Category,
      },
      {
        key: "leather_interior",
        label: "Leather interior",
        kind: "autocomplete",
        options: summary["Leather interior"],
      },
      {
        key: "fuel_type",
        label: "Fuel type",
        kind: "autocomplete",
        options: summary["Fuel type"],
      },
      {
        key: "mileage",
        label: "Mileage",
        kind: "number",
        min: summary.Mileage.min,
        max: summary.Mileage.max,
        step: 1,
      },
      {
        key: "cylinders",
        label: "Cylinders",
        kind: "range",
        min: cylindersMin,
        max: cylindersMax,
        step: 1,
      },
      {
        key: "gear_box_type",
        label: "Gear box type",
        kind: "autocomplete",
        options: summary["Gear box type"],
      },
      {
        key: "drive_wheels",
        label: "Drive wheels",
        kind: "autocomplete",
        options: summary["Drive wheels"],
      },
      {
        key: "doors",
        label: "Doors",
        kind: "autocomplete",
        options: summary.Doors,
      },
      {
        key: "wheel",
        label: "Wheel",
        kind: "autocomplete",
        options: summary.Wheel,
      },
      {
        key: "color",
        label: "Color",
        kind: "autocomplete",
        options: summary.Color,
      },
      {
        key: "airbags",
        label: "Airbags",
        kind: "range",
        min: airbagsMin,
        max: airbagsMax,
        step: 1,
        allowedValues: summary.Airbags,
      },
    ],
    [airbagsMax, airbagsMin, cylindersMax, cylindersMin],
  );

  const snapToAllowed = (value: number, allowedValues: number[]) => {
    return allowedValues.reduce((closest, current) => {
      return Math.abs(current - value) < Math.abs(closest - value)
        ? current
        : closest;
    }, allowedValues[0]);
  };

  const handleChange = (field: Field, value: string) => {
    if (field.key === "manufacturer") {
      const selectedModels = manufacturerModelMap[value] ?? [];
      setFormValues((prev) => {
        const currentModel = prev.model ?? "";
        const nextModel = selectedModels.includes(currentModel)
          ? currentModel
          : "";
        return { ...prev, manufacturer: value, model: nextModel };
      });

      if (value.trim() !== "") {
        setFieldErrors((prev) => {
          const next = { ...prev };
          delete next.manufacturer;
          if ((manufacturerModelMap[value] ?? []).length === 0) {
            next.model = "This field is incomplete";
          } else {
            delete next.model;
          }
          return next;
        });
      }
      return;
    }

    if (field.kind === "range" && field.allowedValues?.length) {
      const numericValue = Number(value);
      const snapped = snapToAllowed(numericValue, field.allowedValues);
      setFormValues((prev) => ({ ...prev, [field.key]: String(snapped) }));
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[field.key];
        return next;
      });
      return;
    }

    setFormValues((prev) => ({ ...prev, [field.key]: value }));

    if (value.trim() !== "") {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[field.key];
        return next;
      });
    }
  };

  const validateForm = () => {
    const errors: Record<string, string> = {};

    for (const field of fields) {
      const value =
        formValues[field.key] ??
        (field.kind === "range" ? String(field.min) : "");

      if (value.trim() === "") {
        errors[field.key] = "This field is incomplete";
      }

      if (
        field.key === "model" &&
        value.trim() !== "" &&
        formValues.manufacturer?.trim() !== ""
      ) {
        const availableModels =
          manufacturerModelMap[formValues.manufacturer] ?? [];
        if (!availableModels.includes(value)) {
          errors[field.key] = "Select a valid model for the manufacturer";
        }
      }
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const showCapturedData = async () => {
    if (!validateForm()) {
      return;
    }

    const payload = fields.reduce<Record<string, string>>((acc, field) => {
      const value =
        formValues[field.key] ??
        (field.kind === "range" ? String(field.min) : "");
      acc[field.label] = value;
      return acc;
    }, {});

    const parseNumber = (value: string, fallback = 0) => {
      const n = Number(value);
      return Number.isFinite(n) ? n : fallback;
    };

    const parseDoors = (value: string) => {
      const normalized = value.trim();
      if (normalized === "04-May") return 4;
      if (normalized === "02-Mar") return 2;
      if (normalized === ">5") return 5;
      return parseNumber(normalized, 4);
    };

    const apiPayload = {
      Manufacturer: payload["Manufacturer"],
      Model: payload["Model"],
      "Prod. year": parseNumber(payload["Prod. year"], 2015),
      Category: payload["Category"],
      "Leather interior": payload["Leather interior"],
      "Fuel type": payload["Fuel type"],
      "Engine volume": parseNumber(payload["Engine volume"], 2.0),
      Mileage: parseNumber(payload["Mileage"], 0),
      Cylinders: parseNumber(payload["Cylinders"], 4),
      "Gear box type": payload["Gear box type"],
      "Drive wheels": payload["Drive wheels"],
      Doors: parseDoors(payload["Doors"]),
      Wheel: payload["Wheel"],
      Color: payload["Color"],
      Airbags: parseNumber(payload["Airbags"], 0),
    };

    try {
      setIsPredicting(true);

      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(apiPayload),
      });

      let result: Record<string, unknown> = {};
      try {
        result = (await response.json()) as Record<string, unknown>;
      } catch {
        window.alert(
          `API returned a non-JSON response (status ${response.status}).`,
        );
        return;
      }

      if (!response.ok) {
        const apiError =
          (typeof result?.error === "string" && result.error) ||
          (typeof result?.message === "string" && result.message) ||
          "Unknown error";
        window.alert(`API error: ${apiError}`);
        return;
      }

      const predicted = result?.predicted_price;
      if (typeof predicted !== "number") {
        window.alert(
          `Unexpected API response:\n${JSON.stringify(result, null, 2)}`,
        );
        return;
      }

      window.alert(`Predicted price: ${predicted.toFixed(2)}`);
    } catch (error) {
      window.alert(
        `Request failed: ${error instanceof Error ? error.message : String(error)}`,
      );
    } finally {
      setIsPredicting(false);
    }
  };

  return (
    <main className="app-container">
      <header className="header">
        <h1>Car Input Form</h1>
      </header>

      <section className="form-grid">
        {fields.map((field) => {
          const value =
            formValues[field.key] ??
            (field.kind === "range" ? String(field.min) : "");
          const hasError = Boolean(fieldErrors[field.key]);
          const modelOptions =
            field.key === "model"
              ? (manufacturerModelMap[formValues.manufacturer ?? ""] ?? [])
              : field.kind === "autocomplete"
                ? field.options
                : [];

          return (
            <div className="field" key={field.key}>
              <label htmlFor={field.key}>{field.label}</label>

              {field.kind === "autocomplete" && (
                <>
                  <input
                    id={field.key}
                    list={`${field.key}-list`}
                    value={value}
                    className={hasError ? "input-error" : ""}
                    aria-invalid={hasError}
                    onChange={(event) =>
                      handleChange(field, event.target.value)
                    }
                    placeholder={`Choose ${field.label}`}
                  />
                  <datalist id={`${field.key}-list`}>
                    {modelOptions.map((option) => (
                      <option key={`${field.key}-${option}`} value={option} />
                    ))}
                  </datalist>
                </>
              )}

              {field.kind === "number" && (
                <input
                  id={field.key}
                  type="number"
                  value={value}
                  className={hasError ? "input-error" : ""}
                  aria-invalid={hasError}
                  min={field.min}
                  max={field.max}
                  step={field.step ?? 1}
                  onChange={(event) => handleChange(field, event.target.value)}
                  placeholder={`Enter ${field.label}`}
                />
              )}

              {field.kind === "range" && (
                <>
                  <input
                    id={field.key}
                    type="range"
                    value={value}
                    className={hasError ? "input-error" : ""}
                    aria-invalid={hasError}
                    min={field.min}
                    max={field.max}
                    step={field.step ?? 1}
                    onChange={(event) =>
                      handleChange(field, event.target.value)
                    }
                  />
                  <small>
                    {field.min} - {field.max} | Selected: {value}
                  </small>
                </>
              )}

              {hasError && (
                <small className="field-error">{fieldErrors[field.key]}</small>
              )}
            </div>
          );
        })}
      </section>

      <div className="actions">
        <button
          type="button"
          onClick={showCapturedData}
          disabled={isPredicting}
        >
          {isPredicting ? "Prediciendo..." : "Predecir precio"}
        </button>
      </div>
    </main>
  );
}

export default App;
