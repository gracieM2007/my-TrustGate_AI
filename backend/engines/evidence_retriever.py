import re
import difflib
import logging
from typing import Optional, List, Dict, Any
from backend.schemas import Claim, Evidence
from backend.engines.data_loader import DataLoader, get_data_loader

logger = logging.getLogger("trustgate.evidence_retriever")


class EvidenceRetrieverEngine:
    """
    Evidence Retrieval Engine.
    Strictly scoped evidence search enforcing mandatory entity and attribute matching.
    Computes an Evidence Match Score strictly bounded between 0.0 and 100.0.
    """

    def __init__(self, data_loader: Optional[DataLoader] = None):
        self.data_loader = data_loader or get_data_loader()

    def retrieve_evidence(self, claim: Claim) -> Evidence:
        """
        Searches for evidence matching the claim in the trusted dataset.
        Requires strict car model match and strict attribute match.
        """
        if not claim.entity:
            return Evidence(evidence_found=False, match_score=0.0)

        canonical_model = self.data_loader.normalize_model_name(claim.entity)
        if not canonical_model:
            return Evidence(evidence_found=False, match_score=0.0)

        # Retrieve rows belonging strictly to this car model
        model_rows = self.data_loader.get_rows_for_model(canonical_model)
        if not model_rows:
            return Evidence(evidence_found=False, match_score=0.0)

        claim_attr = (claim.attribute or "").strip().lower()
        claim_val = (claim.claimed_value or claim.claim_text or "").strip().lower()

        best_row = None
        best_score = 0.0

        for row in model_rows:
            row_attr = row["Attribute_Norm"]
            row_val = row["Normalized_Value"]
            score = 0.0

            # 1. Entity Match (25 pts) - Pre-filtered for canonical_model
            entity_score = 25.0

            # 2. Attribute Match (25 pts)
            attr_score = 0.0
            if claim_attr == row_attr or claim_attr in row_attr or row_attr in claim_attr:
                attr_score = 25.0
            elif "boot" in claim_attr and "boot" in row_attr:
                attr_score = 25.0
            elif "mileage" in claim_attr and "mileage" in row_attr:
                attr_score = 25.0
            elif "power" in claim_attr and "power" in row_attr:
                attr_score = 25.0
            elif "torque" in claim_attr and "torque" in row_attr:
                attr_score = 25.0
            elif "displace" in claim_attr and "displace" in row_attr:
                attr_score = 25.0
            elif "transmiss" in claim_attr and "transmiss" in row_attr:
                attr_score = 25.0
            elif "body" in claim_attr and "body" in row_attr:
                attr_score = 25.0
            elif "fuel" in claim_attr and "fuel" in row_attr:
                if "tank" in claim_attr and "tank" in row_attr:
                    attr_score = 25.0
                elif "type" in claim_attr and ("type" in row_attr or "recommendation" in row_attr or "petrol" in row_val or "unleaded" in row_val):
                    attr_score = 25.0
                elif "capacity" in claim_attr and "capacity" in row_attr:
                    attr_score = 25.0
                elif claim_attr == "fuel type" and "tank capacity" in row_attr:
                    # Strict rejection: Fuel Tank Capacity evidence is NOT Fuel Type evidence!
                    attr_score = 0.0
            elif "dimen" in claim_attr and "dimen" in row_attr:
                attr_score = 25.0
            elif "engine" in claim_attr and "engine" in row_attr:
                attr_score = 25.0
            elif "seat" in claim_attr and "seat" in row_attr:
                attr_score = 25.0
            elif "warning" in claim_attr and "warning" in row_attr:
                attr_score = 25.0
            elif "tire" in claim_attr and ("tire" in row_attr or "wheel" in row_attr):
                attr_score = 25.0

            # Strict Rejection Rule: If attribute score is 0 (wrong attribute), do NOT accept row!
            if attr_score == 0.0:
                continue

            # 3. Context Match (15 pts)
            context_score = 15.0 if attr_score > 0 else 0.0

            # 4. Value Relevance / Match (25 pts)
            value_score = 0.0
            val_keywords = [k for k in re.findall(r'\w+', claim_val) if len(k) > 1]
            if val_keywords:
                matched_kw = sum(1 for kw in val_keywords if kw in row_val)
                value_score = (matched_kw / len(val_keywords)) * 25.0
            else:
                value_score = 10.0

            # Direct string containment bonus
            if claim_val and claim_val in row_val:
                value_score = min(25.0, value_score + 5.0)

            # 5. Evidence Quality (10 pts)
            quality_score = 10.0 if len(row_val) > 10 else 5.0

            # Total score sum (Max 100)
            total_score = entity_score + attr_score + context_score + value_score + quality_score

            # Strict clamping between 0.0 and 100.0
            clamped_score = min(max(total_score, 0.0), 100.0)

            if clamped_score > best_score:
                best_score = clamped_score
                best_row = row

        # Minimum threshold of 50.0 out of 100 to accept relevant evidence
        if best_row and best_score >= 50.0:
            clean_spec = best_row.get("Specification_Value") or best_row["Value"]
            return Evidence(
                evidence_found=True,
                car_model=best_row["Car_Model"],
                category=best_row["Category"],
                attribute=best_row["Attribute"],
                trusted_value=clean_spec,
                raw_pdf_snippet=best_row["Value"],
                source_file=best_row["Source_File"],
                page_number=best_row["Page_Number"],
                row_index=best_row["row_index"],
                match_score=round(float(best_score), 1),
                normalized_value=best_row["Normalized_Value"]
            )

        return Evidence(evidence_found=False, match_score=0.0)
