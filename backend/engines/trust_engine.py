from backend.config import (
    WEIGHT_ENTITY, WEIGHT_ATTRIBUTE, WEIGHT_VALUE, WEIGHT_CONTEXT, WEIGHT_EVIDENCE
)
from backend.schemas import Claim, Evidence, ContextAnalysis


class TrustScoreEngine:
    """
    Trust Score Engine.
    Calculates an explainable Grounding Score strictly bounded between 0.0 and 100.0.
    """

    def __init__(
        self,
        w_entity: float = WEIGHT_ENTITY,
        w_attribute: float = WEIGHT_ATTRIBUTE,
        w_value: float = WEIGHT_VALUE,
        w_context: float = WEIGHT_CONTEXT,
        w_evidence: float = WEIGHT_EVIDENCE
    ):
        self.w_entity = w_entity
        self.w_attribute = w_attribute
        self.w_value = w_value
        self.w_context = w_context
        self.w_evidence = w_evidence

    def calculate_grounding_score(
        self,
        claim: Claim,
        evidence: Evidence,
        context: ContextAnalysis,
        status: str
    ) -> float:
        """
        Computes the explainable Grounding Score strictly bounded between 0.0 and 100.0.
        Represents how strongly the claim is supported by trusted evidence.
        """
        if status == "CONTRADICTED":
            # For hallucinated claims, grounding score is 0.0 (conflicts with trusted ground truth)
            return 0.0

        if status == "UNSUPPORTED":
            # For unsupported claims, grounding score is low (lack of evidence)
            return round(min(35.0, (evidence.match_score or 0.0) * 0.35), 1)

        # For SUPPORTED claims: calculate score out of 100 based on weighted metrics
        score = 0.0

        # Entity Match (20 pts)
        if context.entity_matched:
            score += self.w_entity

        # Attribute Match (20 pts)
        if context.attribute_matched:
            score += self.w_attribute

        # Context Match (10 pts)
        if context.context_valid:
            score += self.w_context

        # Evidence Quality & Match Score (10 pts)
        if evidence.evidence_found:
            score += min(10.0, ((evidence.match_score or 50.0) / 100.0) * self.w_evidence)

        # Value Agreement (40 pts)
        score += self.w_value

        # Strict clamping between 0.0 and 100.0
        grounding_score = min(max(score, 0.0), 100.0)
        return round(grounding_score, 1)
