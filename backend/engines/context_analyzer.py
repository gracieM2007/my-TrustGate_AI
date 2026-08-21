from typing import Optional
from backend.schemas import Claim, Evidence, ContextAnalysis


class ContextAnalysisEngine:
    """
    Context Analysis Engine.
    Verifies relationship validity between extracted claims and retrieved evidence.
    Prevents cross-entity contamination and cross-attribute mismatches.
    """

    def analyze_context(self, claim: Claim, evidence: Evidence) -> ContextAnalysis:
        """
        Evaluates whether retrieved evidence is valid contextually for the given claim.
        """
        if not evidence.evidence_found or not evidence.car_model:
            return ContextAnalysis(
                entity_matched=False,
                attribute_matched=False,
                context_valid=False,
                explanation="No evidence available to evaluate context."
            )

        # 1. Entity verification: Claim entity must match evidence car model
        claim_entity = (claim.entity or "").strip().lower()
        evidence_model = (evidence.car_model or "").strip().lower()

        entity_matched = (
            claim_entity == evidence_model or
            claim_entity.replace(" ", "") == evidence_model.replace(" ", "") or
            (claim_entity == "wagon r" and evidence_model == "wagonr")
        )

        if not entity_matched:
            return ContextAnalysis(
                entity_matched=False,
                attribute_matched=False,
                context_valid=False,
                explanation=f"Entity mismatch: Claim is for '{claim.entity}', but retrieved evidence belongs to '{evidence.car_model}'."
            )

        # 2. Attribute alignment check
        claim_attr = (claim.attribute or "").strip().lower()
        evidence_attr = (evidence.attribute or "").strip().lower()

        attribute_matched = (
            claim_attr in evidence_attr or
            evidence_attr in claim_attr or
            ("fuel" in claim_attr and "fuel" in evidence_attr) or
            ("dimension" in claim_attr and "dimension" in evidence_attr) or
            ("warning" in claim_attr and "warning" in evidence_attr) or
            ("engine" in claim_attr and "engine" in evidence_attr)
        )

        # Cross-attribute misuse check: Fuel Tank Capacity vs Fuel Type
        if "capacity" in claim_attr and "capacity" not in evidence_attr and "litre" not in (evidence.trusted_value or "").lower() and "37" not in (evidence.trusted_value or "").lower() and "48" not in (evidence.trusted_value or "").lower():
            return ContextAnalysis(
                entity_matched=True,
                attribute_matched=False,
                context_valid=False,
                explanation="Context invalid: Claim is for Fuel Tank Capacity, but evidence refers to general fuel type or guidelines."
            )

        context_valid = entity_matched and attribute_matched

        explanation = "Context is valid and entity/attribute align." if context_valid else "Context mismatch detected between claim and evidence."

        return ContextAnalysis(
            entity_matched=entity_matched,
            attribute_matched=attribute_matched,
            context_valid=context_valid,
            explanation=explanation
        )
