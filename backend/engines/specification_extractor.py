import re
import json
import logging
from typing import Optional
import requests

from backend.config import LLM_API_KEY

logger = logging.getLogger("trustgate.specification_extractor")


class SpecificationExtractorEngine:
    """
    Specification Extractor Engine.
    Uses Gemini / LLM or deterministic specification rule extraction to turn raw PDF page snippets
    and noisy manual excerpts into clean, concise, human-understandable trusted specification values.
    """

    def __init__(self, api_key: str = LLM_API_KEY):
        self.api_key = api_key

    def extract_clean_value(self, raw_text: str, car_model: Optional[str] = None, attribute: Optional[str] = None) -> str:
        """
        Extracts a clean, human-understandable specification value from raw PDF text.
        """
        if not raw_text or not raw_text.strip():
            return "N/A"

        text = raw_text.strip()
        attr_low = (attribute or "").strip().lower()

        # If text is already very short (< 40 chars) and clean, return formatted version
        if len(text) < 40 and not re.search(r'\b(WARNING|TABLE OF CONTENTS|NOTICE|CHAPTER|PAGE)\b', text, re.IGNORECASE):
            clean_short = re.sub(r'^\d+-\d+\s+SPECIFICATIONS\s*', '', text, flags=re.IGNORECASE).strip()
            if clean_short and not re.search(r'•|\.{3,}', clean_short):
                return clean_short

        # Attempt LLM / Gemini extraction if API key is configured
        if self.api_key and self.api_key != "your_api_key_here":
            try:
                llm_val = self._extract_with_gemini(text, car_model, attribute)
                if llm_val and len(llm_val) > 2:
                    return llm_val
            except Exception as e:
                logger.warning(f"Gemini specification extraction fallback to rule engine: {e}")

        # Deterministic Rule-Based Specification Cleaner
        return self._clean_rule_based(text, car_model, attribute)

    def _clean_rule_based(self, text: str, car_model: Optional[str] = None, attribute: Optional[str] = None) -> str:
        """
        Rule-based deterministic specification cleaner for PDF text snippets.
        """
        text_low = text.lower()
        attr_low = (attribute or "").lower()

        # 1. Fuel Tank Capacity
        if "tank" in attr_low or "capacity" in attr_low or ("fuel" in text_low and any(u in text_low for u in ["litre", "liter", "37 l", "37l", "45 l", "45l", "60 l", "60l"])):
            m = re.search(r'(\d+(?:\.\d+)?)\s*(l|litres|liters|litre|liter)\b', text, re.IGNORECASE)
            if m:
                return f"{m.group(1)} Litres"

        # 2. Fuel Type / Fuel Recommendation
        if "fuel" in attr_low or "type" in attr_low or "unleaded" in text_low or "gasoline" in text_low or "octane" in text_low or "petrol" in text_low or "diesel" in text_low:
            has_unleaded = any(w in text_low for w in ["unleaded", "petrol", "gasoline"])
            has_octane = "octane" in text_low or "91" in text
            has_cng = "cng" in text_low
            has_diesel_warning = "diesel" in text_low and ("do not" in text_low or "harmful" in text_low or "notice" in text_low or "prohibited" in text_low or "leaded" in text_low)

            if has_cng and has_unleaded:
                return "Petrol / CNG"
            elif has_unleaded:
                details = []
                if has_octane:
                    details.append("Octane 91 or higher")
                if has_diesel_warning:
                    details.append("Strictly Unleaded Petrol; Diesel/Leaded fuel prohibited")
                
                if details:
                    return f"Petrol / Unleaded Gasoline ({'; '.join(details)})"
                return "Petrol / Unleaded Gasoline"

        # 3. Boot Space
        if "boot" in attr_low or "cargo" in attr_low or "trunk" in attr_low:
            m = re.search(r'(\d+(?:\.\d+)?)\s*(?:l|litres|liters|litre|liter)?', text, re.IGNORECASE)
            if m:
                return f"{m.group(1)} Litres"

        # 4. Engine & Displacement
        if "displace" in attr_low or "engine" in attr_low:
            cc_m = re.search(r'(\d{3,4})\s*cc\b', text, re.IGNORECASE)
            eng_m = re.search(r'\b(z12e|k12n|k15c|k10c|g13bb)\b', text, re.IGNORECASE)
            if cc_m and eng_m:
                return f"{cc_m.group(1)} cc ({eng_m.group(1).upper()} Engine)"
            elif cc_m:
                return f"{cc_m.group(1)} cc"
            elif eng_m:
                return f"{eng_m.group(1).upper()} Engine"

        # 5. Mileage / Fuel Economy
        if "mileage" in attr_low or "economy" in attr_low or "km/l" in text_low or "kmpl" in text_low:
            m = re.search(r'(\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?)\s*(?:km/l|kmpl|km/kg|kmkg)?', text, re.IGNORECASE)
            if m:
                return f"{m.group(1)} kmpl"

        # 6. Power & Torque
        if "power" in attr_low:
            m = re.search(r'(\d+(?:\.\d+)?(?:\s*\([^)]+\))?(?:\s*/\s*\d+(?:\.\d+)?(?:\s*\([^)]+\))?)?)\s*bhp', text, re.IGNORECASE)
            if m:
                return f"{m.group(1)} bhp"
        if "torque" in attr_low:
            m = re.search(r'(\d+(?:\.\d+)?(?:\s*\([^)]+\))?(?:\s*/\s*\d+(?:\.\d+)?(?:\s*\([^)]+\))?)?)\s*Nm', text, re.IGNORECASE)
            if m:
                return f"{m.group(1)} Nm"

        # 7. General cleaning of long PDF paragraph excerpts
        clean = re.sub(r'^\s*\d+-\d+\s+(SPECIFICATIONS|OTHER CONTROLS AND EQUIPMENT|TABLE OF CONTENTS)?\s*', '', text, flags=re.IGNORECASE)
        clean = re.sub(r'\bWARNING\s*\([^)]*\)', '', clean, flags=re.IGNORECASE)
        clean = re.sub(r'\bNOTICE\b', '', clean, flags=re.IGNORECASE)
        clean = re.sub(r'•', '', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()

        # Extract first clean sentence or spec phrase
        sentences = [s.strip() for s in re.split(r'[.!;\n]', clean) if len(s.strip()) > 5]
        if sentences:
            first_s = sentences[0]
            if len(first_s) > 90:
                words = first_s.split()
                return " ".join(words[:12]) + "..."
            return first_s

        words = clean.split()
        if len(words) > 12:
            return " ".join(words[:12]) + "..."
        return clean or text[:80]

    def _extract_with_gemini(self, text: str, car_model: Optional[str], attribute: Optional[str]) -> Optional[str]:
        """Calls Gemini API (or OpenAI compatible fallback) to extract concise spec string."""
        prompt = (
            f"You are a factual vehicle specification extractor.\n"
            f"Given raw text extracted from a {car_model or 'vehicle'} manual PDF regarding attribute '{attribute or 'specification'}', "
            f"extract a concise, precise, human-understandable specification value (under 15 words) suitable to display as 'TRUSTED PDF VALUE' to an end user.\n"
            f"Raw Text: {text}\n"
            f"Concise Specification Value:"
        )

        # Gemini API REST Endpoint
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0, "maxOutputTokens": 40}
        }
        res = requests.post(url, json=payload, timeout=5)
        if res.status_code == 200:
            res_data = res.json()
            candidates = res_data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()
        return None
