import os
import re
import pandas as pd
from pathlib import Path
from typing import List, Dict, Any, Optional
from backend.config import DATASET_PATH, VALID_CAR_MODELS


class DataLoader:
    """
    Data Loader & Normalizer Engine.
    Loads, cleans, indexes and queries the trusted Maruti Suzuki vehicle CSV dataset.
    """

    REQUIRED_COLUMNS = ["Car_Model", "Category", "Attribute", "Value", "Source_File", "Page_Number"]

    def __init__(self, csv_path: Optional[Path] = None):
        self.csv_path = Path(csv_path) if csv_path else DATASET_PATH
        self.df: pd.DataFrame = pd.DataFrame()
        self.cleaned_df: pd.DataFrame = pd.DataFrame()
        self.model_map: Dict[str, str] = {}
        self._load_and_process()

    def _load_and_process(self):
        """Loads CSV, validates schema, cleans noise, and creates normalized lookup structures."""
        if not self.csv_path.exists():
            raise FileNotFoundError(f"Trusted dataset CSV not found at: {self.csv_path}")

        # Load raw CSV
        self.df = pd.read_csv(self.csv_path, dtype=str).fillna("")

        # Validate columns
        missing_cols = [col for col in self.REQUIRED_COLUMNS if col not in self.df.columns]
        if missing_cols:
            raise ValueError(f"CSV missing required columns: {missing_cols}")

        # Build model canonical map (handling case, spaces, e.g., 'wagon r' -> 'Wagonr')
        for model in self.df["Car_Model"].unique():
            if model and str(model).strip():
                canonical = str(model).strip()
                self.model_map[canonical.lower()] = canonical
                self.model_map[canonical.lower().replace(" ", "")] = canonical
                self.model_map[canonical.lower().replace("-", "")] = canonical

        # Pre-process & clean DataFrame for retrieval while preserving original source attributes
        from backend.engines.specification_extractor import SpecificationExtractorEngine
        spec_extractor = SpecificationExtractorEngine()

        processed_rows = []
        for idx, row in self.df.iterrows():
            car_model = str(row["Car_Model"]).strip()
            category = str(row["Category"]).strip()
            attribute = str(row["Attribute"]).strip()
            orig_value = str(row["Value"]).strip()
            source_file = str(row["Source_File"]).strip()
            page_number = str(row["Page_Number"]).strip()

            # Ignore completely empty rows or rows with no content in model or value
            if not car_model or not orig_value:
                continue

            # Normalize value text: collapse extra whitespace & linebreaks
            norm_value = re.sub(r"\s+", " ", orig_value).lower()
            spec_value = spec_extractor.extract_clean_value(orig_value, car_model=car_model, attribute=attribute)

            processed_rows.append({
                "row_index": int(idx),
                "Car_Model": car_model,
                "Car_Model_Norm": car_model.lower().replace(" ", ""),
                "Category": category,
                "Attribute": attribute,
                "Attribute_Norm": attribute.lower(),
                "Value": orig_value,
                "Specification_Value": spec_value,
                "Normalized_Value": norm_value,
                "Source_File": source_file,
                "Page_Number": page_number
            })

        self.cleaned_df = pd.DataFrame(processed_rows)

    def normalize_model_name(self, model_query: str) -> Optional[str]:
        """Maps a given entity string to trusted CSV model name if recognized."""
        if not model_query:
            return None
        clean_q = str(model_query).strip().lower().replace(" ", "").replace("-", "")
        if clean_q in self.model_map:
            return self.model_map[clean_q]
        # Partial match against valid models
        for canonical in VALID_CAR_MODELS:
            if canonical.lower() in clean_q or clean_q in canonical.lower():
                return canonical
        return None

    def get_dataset_info(self) -> Dict[str, Any]:
        """Returns metadata summary of the trusted dataset."""
        if self.cleaned_df.empty:
            return {
                "total_rows": 0,
                "total_models": 0,
                "models": [],
                "attributes": [],
                "categories": [],
                "source_files": []
            }

        unique_models = sorted(self.cleaned_df["Car_Model"].unique().tolist())
        unique_attrs = sorted(self.cleaned_df["Attribute"].unique().tolist())
        unique_cats = sorted(self.cleaned_df["Category"].unique().tolist())
        source_files = sorted(self.cleaned_df["Source_File"].unique().tolist())

        return {
            "total_rows": len(self.cleaned_df),
            "total_models": len(unique_models),
            "models": unique_models,
            "attributes": unique_attrs,
            "categories": unique_cats,
            "source_files": source_files
        }

    def get_rows_for_model(self, car_model: str) -> List[Dict[str, Any]]:
        """Retrieves all rows belonging strictly to a given car model."""
        canonical_model = self.normalize_model_name(car_model)
        if not canonical_model:
            return []
        matching = self.cleaned_df[self.cleaned_df["Car_Model"] == canonical_model]
        return matching.to_dict(orient="records")


# Singleton instance for server reuse
_data_loader_instance: Optional[DataLoader] = None


def get_data_loader() -> DataLoader:
    global _data_loader_instance
    if _data_loader_instance is None:
        _data_loader_instance = DataLoader()
    return _data_loader_instance
