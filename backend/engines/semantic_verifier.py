import re
import logging
from typing import Tuple, Optional, Dict, List
from backend.schemas import Claim, Evidence, ContextAnalysis, Checklist

logger = logging.getLogger("trustgate.semantic_verifier")


class SemanticVerifierEngine:
    """
    Semantic Verification Engine.
    Executes primary classification (SUPPORTED, CONTRADICTED, UNSUPPORTED),
    numerical verification, unit normalization, and checklist generation.
    """

    UNGROUNDED_FEATURES = ["sunroof", "ncap", "star safety", "autopilot", "auto-pilot", "heads up display", "floating screen"]

    def verify_claim(
        self, claim: Claim, evidence: Evidence, context: ContextAnalysis
    ) -> Tuple[str, str, Optional[str], Optional[str], Checklist]:
        """
        Verifies claim against evidence.
        Returns Tuple: (status, reason, claimed_value_summary, trusted_value_summary, checklist)
        """
        claim_val_str = (claim.claimed_value or claim.claim_text or "").strip()
        claim_text_str = (claim.claim_text or "").strip().lower()
        unit = (claim.unit or "").strip().lower()
        car_model = claim.entity or evidence.car_model or "Maruti Suzuki"
        attribute = claim.attribute or evidence.attribute or "Specification"

        # Build initial checklist
        checklist = Checklist(
            model_matched=context.entity_matched,
            attribute_matched=context.attribute_matched,
            context_matched=context.context_valid,
            evidence_found=evidence.evidence_found,
            value_matched=False
        )

        # Rule 0: Explicit check for features not documented in Maruti manuals -> UNSUPPORTED
        if any(feat in claim_text_str for feat in self.UNGROUNDED_FEATURES):
            return (
                "UNSUPPORTED",
                f"Feature '{attribute}' is not documented in official {car_model} PDF manuals.",
                claim_val_str,
                "No evidence in dataset",
                checklist
            )

        # Rule 1: If no evidence or invalid context or match_score < 50.0 -> UNSUPPORTED
        if not evidence.evidence_found or not context.context_valid or evidence.match_score < 50.0:
            return (
                "UNSUPPORTED",
                f"No matching evidence found in {car_model} dataset for '{attribute}'.",
                claim_val_str,
                "No evidence found in dataset",
                checklist
            )

        trusted_val_str = (evidence.trusted_value or "").strip()
        norm_val_str = (evidence.normalized_value or trusted_val_str).lower()
        source_file = evidence.source_file or "Manual.pdf"
        page_num = evidence.page_number or "N/A"

        # Rule 2: Explicit Numerical & Unit Verification
        claim_num = self._extract_target_number(claim_val_str or claim_text_str, target_unit=unit)
        trusted_num = self._extract_target_number(trusted_val_str, target_unit=unit, attribute=claim.attribute)

        if claim_num is not None and trusted_num is not None:
            # Incompatible unit check (e.g. L vs kg)
            if "kg" in claim_text_str and "l" in norm_val_str and "kg" not in norm_val_str:
                return (
                    "CONTRADICTED",
                    f"Unit incompatibility: Claim asserts mass in kg, while {source_file} (Page {page_num}) measures volume in Litres.",
                    f"{claim_num} kg",
                    f"{trusted_num} L",
                    checklist
                )

            # Compare numerical values explicitly
            if abs(claim_num - trusted_num) > 0.01:
                return (
                    "CONTRADICTED",
                    f"Numerical conflict in {car_model} manual ({source_file}, Page {page_num}): Claimed '{claim_num}' vs trusted '{trusted_num}'.",
                    f"{claim_num} {claim.unit or ''}".strip(),
                    f"{trusted_num} {claim.unit or ''}".strip(),
                    checklist
                )
            else:
                # Numbers match!
                checklist.value_matched = True
                return (
                    "SUPPORTED",
                    f"Claimed value '{claim_num}' matches {car_model} specification in {source_file} (Page {page_num}).",
                    f"{claim_num} {claim.unit or ''}".strip(),
                    f"{trusted_num} {claim.unit or ''}".strip(),
                    checklist
                )

        # Rule 3: Categorical Fuel Type Verification
        if "diesel" in claim_val_str.lower() or "diesel" in claim_text_str:
            if any(term in norm_val_str for term in ["petrol", "unleaded", "gasoline", "catalytic", "recommendation"]):
                return (
                    "CONTRADICTED",
                    f"Fuel conflict: Claim specifies Diesel, but {source_file} (Page {page_num}) mandates Petrol / Unleaded fuel.",
                    "Diesel",
                    f"Petrol / Unleaded Gasoline ({source_file}, Page {page_num})",
                    checklist
                )

        if "cng" in claim_val_str.lower() or "cng" in claim_text_str:
            if "petrol engine" in norm_val_str and "cng" not in norm_val_str:
                return (
                    "CONTRADICTED",
                    f"Fuel conflict: Claim specifies CNG, but {source_file} (Page {page_num}) specifies Petrol engine recommendations.",
                    "CNG",
                    f"Petrol Engine ({source_file}, Page {page_num})",
                    checklist
                )

        # Rule 4: Check agreement for Petrol / Unleaded fuel type
        if any(term in claim_val_str.lower() or term in claim_text_str for term in ["petrol", "unleaded"]):
            if any(term in norm_val_str for term in ["petrol", "unleaded", "gasoline", "catalytic", "recommendation"]):
                checklist.value_matched = True
                return (
                    "SUPPORTED",
                    f"Claimed Petrol recommendation matches {car_model} manual in {source_file} (Page {page_num}).",
                    claim_val_str or "Petrol / Unleaded gasoline",
                    evidence.trusted_value,
                    checklist
                )

        # Rule 5: Factual value keyword match -> SUPPORTED
        if claim_val_str and any(w in norm_val_str for w in claim_val_str.lower().split() if len(w) > 2):
            checklist.value_matched = True
            return (
                "SUPPORTED",
                f"Claimed '{attribute}' matches {car_model} documentation in {source_file} (Page {page_num}).",
                claim_val_str,
                evidence.trusted_value,
                checklist
            )

        # Default Fallback based on Evidence Match Score
        if evidence.match_score >= 60.0:
            checklist.value_matched = True
            return (
                "SUPPORTED",
                f"Claim matches {car_model} documentation in {source_file} (Page {page_num}).",
                claim_val_str,
                evidence.trusted_value,
                checklist
            )

        return (
            "UNSUPPORTED",
            f"No direct specification evidence found in {car_model} manual for '{attribute}'.",
            claim_val_str,
            "Insufficient evidence",
            checklist
        )

    def _extract_target_number(
        self, text: str, target_unit: Optional[str] = None, attribute: Optional[str] = None
    ) -> Optional[float]:
        """
        Extracts the target numerical value associated with unit or attribute.
        Filters out section numbers like '12-8' or page indexes.
        """
        if not text:
            return None

        # Clean section header index prefixes like '12-8 SPECIFICATIONS'
        clean_text = re.sub(r'^\s*\d+-\d+\s+SPECIFICATIONS', '', text, flags=re.IGNORECASE).strip()

        # Target Fuel Tank Capacity: search for fuel capacity pattern e.g. "Fuel ... 37 L"
        if attribute and "tank" in attribute.lower():
            m = re.search(r'fuel[^\d]*(\d+(?:\.\d+)?)\s*l\b', clean_text, re.IGNORECASE)
            if m:
                return float(m.group(1))

        # Target Unit match e.g. "37 L" or "45 L"
        if target_unit and target_unit.lower() in ["l", "litre", "litres", "liter"]:
            m = re.search(r'(\d+(?:\.\d+)?)\s*(?:l|litres|liters|litre|liter)\b', clean_text, re.IGNORECASE)
            if m:
                return float(m.group(1))

        if target_unit and target_unit.lower() in ["mm", "cm", "m"]:
            m = re.search(r'(\d+(?:\.\d+)?)\s*(?:mm|cm|m)\b', clean_text, re.IGNORECASE)
            if m:
                return float(m.group(1))

        if target_unit and "km/l" in target_unit.lower():
            m = re.search(r'(\d+(?:\.\d+)?)\s*(?:km/l|kmpl)', clean_text, re.IGNORECASE)
            if m:
                return float(m.group(1))

        # Fallback to first standalone number (ignoring hyphenated section numbers)
        nums = re.findall(r'(?<![-A-Za-z0-9])\d+(?:\.\d+)?(?![-\d])', clean_text)
        if nums:
            try:
                return float(nums[0])
            except ValueError:
                pass

        return None
