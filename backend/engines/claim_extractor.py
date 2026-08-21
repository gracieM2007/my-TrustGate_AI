import re
import json
import logging
from typing import List, Optional
import requests
from backend.config import LLM_API_KEY, VALID_CAR_MODELS
from backend.schemas import Claim

logger = logging.getLogger("trustgate.claim_extractor")


class ClaimExtractorEngine:
    """
    Claim Extraction Engine.
    Parses LLM-generated answers into discrete ATOMIC factual claims.
    Never combines distinct attributes (e.g. Fuel Type, Boot Space, Mileage, Displacement) into a single claim.
    """

    def __init__(self, api_key: str = LLM_API_KEY):
        self.api_key = api_key

    def extract_claims(self, text: str, user_question: Optional[str] = None) -> List[Claim]:
        """
        Extracts atomic claims from text.
        Attempts LLM-assisted extraction if API key is valid, otherwise uses atomic rule-based parser.
        """
        if not text or not text.strip():
            return []

        # Attempt LLM extraction if key is present
        if self.api_key and self.api_key != "your_api_key_here":
            try:
                llm_claims = self._extract_with_llm(text, user_question)
                if llm_claims:
                    return llm_claims
            except Exception as e:
                logger.warning(f"LLM claim extraction failed ({e}), using rule-based atomic engine.")

        # Fallback to deterministic atomic rule-based claim extraction
        return self._extract_rule_based(text, user_question)

    def _extract_rule_based(self, text: str, user_question: Optional[str] = None) -> List[Claim]:
        """
        Deterministic, regex-driven ATOMIC claim extractor.
        Extracts independent claims for every distinct entity and attribute pattern.
        """
        claims: List[Claim] = []

        # Detect target vehicle entity
        target_entity = self._detect_entity(text) or (self._detect_entity(user_question) if user_question else None) or "Swift"

        # Split input into clauses/phrases around conjunctions ('and', 'with', 'also', commas, periods)
        clauses = [c.strip() for c in re.split(r'[.;!\n]|\band\b|\bwith\b|\bfeatures\b|\bdelivering\b', text, flags=re.IGNORECASE) if c.strip()]

        for clause in clauses:
            clause_entity = self._detect_entity(clause) or target_entity
            clause_low = clause.lower()

            # Pattern A: Fuel Tank Capacity (e.g. 37 L, 45 litres, 60 litre, 32L)
            tank_match = re.search(r'(\d+(?:\.\d+)?)\s*(l|litres|liters|litre|liter)\b', clause, re.IGNORECASE)
            if tank_match and any(w in clause_low for w in ['tank', 'capacity', 'fuel tank', 'volume', 'holds', 'fill', 'massive', 'litre', 'liter']) and "boot" not in clause_low:
                val = f"{tank_match.group(1)} L"
                claims.append(Claim(
                    claim_text=f"The {clause_entity} has a fuel tank capacity of {val}.",
                    entity=clause_entity,
                    attribute="Fuel Tank Capacity",
                    claimed_value=val,
                    unit="L",
                    category="Technical Specifications"
                ))
                continue

            # Pattern B: Boot Space (e.g. 265 L, 328 Litres, 382 litres boot space)
            boot_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:l|litres|liters|litre|liter)?\s*(?:boot|trunk|cargo)', clause, re.IGNORECASE)
            if boot_match or ("boot" in clause_low and re.search(r'\d+', clause)):
                num_m = re.search(r'\d+', clause)
                val = f"{num_m.group(0)} Litres" if num_m else clause
                claims.append(Claim(
                    claim_text=f"The {clause_entity} has a boot space of {val}.",
                    entity=clause_entity,
                    attribute="Boot Space",
                    claimed_value=val,
                    unit="Litres",
                    category="Technical Specifications"
                ))
                continue

            # Pattern C: Mileage / Fuel Economy (e.g. 24.8 kmpl, 19.89 - 25.51 kmpl/kmkg)
            mileage_match = re.search(r'(\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?)\s*(km/l|km/litre|kmpl|km/liter|kmkg|km/kg)', clause, re.IGNORECASE)
            if mileage_match or "mileage" in clause_low or "kmpl" in clause_low:
                num_m = mileage_match.group(1) if mileage_match else (re.search(r'\d+(?:\.\d+)?', clause).group(0) if re.search(r'\d+', clause) else clause)
                val = f"{num_m} kmpl/kmkg"
                claims.append(Claim(
                    claim_text=f"The {clause_entity} delivers a mileage of {val}.",
                    entity=clause_entity,
                    attribute="Mileage",
                    claimed_value=val,
                    unit="kmpl",
                    category="Technical Specifications"
                ))
                continue

            # Pattern D: Transmission (5MT, 6AT, AGS, manual, automatic)
            trans_match = re.search(r'\b(5mt|6at|ags|manual|automatic)\b', clause, re.IGNORECASE)
            if trans_match or "transmission" in clause_low or "gearbox" in clause_low:
                val = trans_match.group(1).upper() if trans_match else clause
                claims.append(Claim(
                    claim_text=f"The {clause_entity} transmission option is {val}.",
                    entity=clause_entity,
                    attribute="Transmission",
                    claimed_value=val,
                    unit=None,
                    category="Technical Specifications"
                ))
                continue

            # Pattern E: Max Power (e.g. 80.46 bhp, 101.65 bhp, 88.5 bhp)
            power_match = re.search(r'(\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?)\s*(bhp|hp|ps|kw)', clause, re.IGNORECASE)
            if power_match or "power" in clause_low or "bhp" in clause_low:
                num_m = power_match.group(1) if power_match else (re.search(r'\d+(?:\.\d+)?', clause).group(0) if re.search(r'\d+', clause) else clause)
                val = f"{num_m} bhp"
                claims.append(Claim(
                    claim_text=f"The {clause_entity} max power output is {val}.",
                    entity=clause_entity,
                    attribute="Max Power",
                    claimed_value=val,
                    unit="bhp",
                    category="Technical Specifications"
                ))
                continue

            # Pattern F: Max Torque (e.g. 136.8 Nm, 111.7 Nm, 89 Nm)
            torque_match = re.search(r'(\d+(?:\.\d+)?(?:\s*-\s*\d+(?:\.\d+)?)?)\s*(nm|torque)', clause, re.IGNORECASE)
            if torque_match or "torque" in clause_low or "nm" in clause_low:
                num_m = torque_match.group(1) if torque_match else (re.search(r'\d+(?:\.\d+)?', clause).group(0) if re.search(r'\d+', clause) else clause)
                val = f"{num_m} Nm"
                claims.append(Claim(
                    claim_text=f"The {clause_entity} max torque output is {val}.",
                    entity=clause_entity,
                    attribute="Max Torque",
                    claimed_value=val,
                    unit="Nm",
                    category="Technical Specifications"
                ))
                continue

            # Pattern G: Body Type (Compact SUV, Hatchback, Sedan, Minivan, MUV)
            body_match = re.search(r'\b(hatchback|sedan|suv|compact suv|minivan|muv)\b', clause, re.IGNORECASE)
            if body_match or "body type" in clause_low or "segment" in clause_low:
                val = body_match.group(1).title() if body_match else clause
                claims.append(Claim(
                    claim_text=f"The {clause_entity} body type is {val}.",
                    entity=clause_entity,
                    attribute="Body Type",
                    claimed_value=val,
                    unit=None,
                    category="General Spec"
                ))
                continue

            # Pattern H: Displacement / Engine Capacity (1462 cc, 1197 cc, 998 cc)
            disp_match = re.search(r'(\d+)\s*cc\b', clause, re.IGNORECASE)
            if disp_match or "displacement" in clause_low:
                val = f"{disp_match.group(1)} cc" if disp_match else clause
                claims.append(Claim(
                    claim_text=f"The {clause_entity} engine displacement is {val}.",
                    entity=clause_entity,
                    attribute="Displacement",
                    claimed_value=val,
                    unit="cc",
                    category="Technical Specifications"
                ))
                continue

            # Pattern I: Engine Type / Model (K15C, K10C, Z12E, K12N, Smart Hybrid)
            eng_match = re.search(r'\b(k15c|k10c|z12e|k12n|g12b|smart hybrid|dualjet)\b', clause, re.IGNORECASE)
            if eng_match or "engine type" in clause_low or "engine model" in clause_low:
                val = eng_match.group(1).upper() if eng_match else clause
                claims.append(Claim(
                    claim_text=f"The {clause_entity} engine type is {val}.",
                    entity=clause_entity,
                    attribute="Engine Type",
                    claimed_value=val,
                    unit=None,
                    category="Technical Specifications"
                ))
                continue

            # Pattern J: Seating Capacity (5 seater, 7 seater, 5 / 7)
            seat_match = re.search(r'(\d+)\s*(?:seater|person|persons|seat|seats)\b', clause, re.IGNORECASE)
            if seat_match or "seating" in clause_low or "capacity" in clause_low:
                val = f"{seat_match.group(1)} Persons" if seat_match else clause
                claims.append(Claim(
                    claim_text=f"The {clause_entity} seating capacity is {val}.",
                    entity=clause_entity,
                    attribute="Seating Capacity",
                    claimed_value=val,
                    unit="Persons",
                    category="Technical Specifications"
                ))
                continue

            # Pattern K: Fuel Type (petrol, diesel, cng, electric, hybrid, unleaded)
            fuel_match = re.search(r'\b(petrol|diesel|cng|electric|hybrid|unleaded)\b', clause, re.IGNORECASE)
            if fuel_match and any(w in clause_low for w in ['fuel', 'uses', 'engine', 'operates', 'runs', 'recommendation', 'type', 'petrol', 'diesel', 'cng', 'unleaded']):
                val = fuel_match.group(1).capitalize()
                if "petrol" in clause_low and "cng" in clause_low:
                    val = "Petrol / CNG"
                elif "unleaded" in clause_low:
                    val = "Petrol / Unleaded gasoline"
                claims.append(Claim(
                    claim_text=f"The {clause_entity} fuel type is {val}.",
                    entity=clause_entity,
                    attribute="Fuel Type",
                    claimed_value=val,
                    unit=None,
                    category="Fuel Recommendation"
                ))
                continue

            # Pattern L: Safety Rating / NCAP (e.g. 5-star, 4 star)
            safety_match = re.search(r'(\d+)\s*[- ]?star\s*(?:safety|ncap)?', clause, re.IGNORECASE)
            if safety_match or 'ncap' in clause_low or 'safety rating' in clause_low:
                val = f"{safety_match.group(1)}-star NCAP rating" if safety_match else "Safety Rating"
                claims.append(Claim(
                    claim_text=f"The {clause_entity} features a {val}.",
                    entity=clause_entity,
                    attribute="Safety Rating",
                    claimed_value=val,
                    unit="star",
                    category="Safety & Operation"
                ))
                continue

            # Pattern M: Sunroof / Panoramic Roof
            if "sunroof" in clause_low or "panoramic" in clause_low:
                claims.append(Claim(
                    claim_text=f"The {clause_entity} features a panoramic electric sunroof.",
                    entity=clause_entity,
                    attribute="Sunroof",
                    claimed_value="Panoramic Sunroof",
                    unit=None,
                    category="Features & Comfort"
                ))
                continue

        # If no specific patterns matched, create an atomic claim from input
        if not claims:
            claims.append(Claim(
                claim_text=text.strip(),
                entity=target_entity,
                attribute="Fuel Type" if "fuel" in text.lower() else "General Spec",
                claimed_value=text.strip(),
                unit=None,
                category="Specifications"
            ))

        # Deduplicate atomic claims by (entity, attribute)
        unique_claims: List[Claim] = []
        seen_keys = set()
        for c in claims:
            key = (c.entity, c.attribute)
            if key not in seen_keys:
                seen_keys.add(key)
                unique_claims.append(c)

        return unique_claims

    def _detect_entity(self, text: Optional[str]) -> Optional[str]:
        """Detects if any recognized Maruti model is mentioned in text."""
        if not text:
            return None
        text_lower = text.lower()
        for model in VALID_CAR_MODELS:
            m_low = model.lower()
            if m_low in text_lower or (m_low == "wagonr" and "wagon r" in text_lower):
                return model
        return None

    def _extract_with_llm(self, text: str, user_question: Optional[str]) -> List[Claim]:
        """Extracts atomic claims using LLM structured JSON output."""
        prompt = f"""Extract independent ATOMIC factual claims from the vehicle text below.
Do NOT combine multiple attributes into a single claim.
Return a JSON array of objects with keys: "claim_text", "entity", "attribute", "claimed_value", "unit", "category".
Text: {text}
Context Question: {user_question or 'N/A'}
JSON Output:"""

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": "gpt-3.5-turbo",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0
        }
        res = requests.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers, timeout=5)
        if res.status_code == 200:
            content = res.json()["choices"][0]["message"]["content"]
            json_start = content.find("[")
            json_end = content.rfind("]") + 1
            if json_start != -1 and json_end != -1:
                raw_json = json.loads(content[json_start:json_end])
                return [Claim(**item) for item in raw_json]
        return []
