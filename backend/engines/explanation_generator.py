from backend.schemas import Claim, Evidence, ContextAnalysis


class ExplanationGeneratorEngine:
    """
    Explanation Generator Engine.
    Produces concise, highly accurate explanations and source provenance for verified claims.
    """

    def generate_explanation(
        self,
        claim: Claim,
        evidence: Evidence,
        context: ContextAnalysis,
        status: str,
        grounding_score: float,
        reason: str,
        gen_val: str,
        trusted_val: str
    ) -> str:
        """
        Formats concise, PDF-backed explanation according to TrustGate guidelines.
        """
        car_model = evidence.car_model or claim.entity or "Maruti Suzuki"
        attribute = evidence.attribute or claim.attribute or "Specification"
        source_file = evidence.source_file or "Maruti_Manual.pdf"
        page_num = evidence.page_number or "N/A"

        if status == "SUPPORTED":
            short_reason = f"Verified in {car_model} manual ({source_file}, Page {page_num}). Claimed {attribute} matches trusted value '{trusted_val}'."
            return (
                f"🟢 CLAIM VERIFIED\n"
                f"• Status: SUPPORTED ({grounding_score}/100)\n"
                f"• Trusted Value: {trusted_val}\n"
                f"• Provenance: {source_file} (Page {page_num})\n"
                f"• Reason: {short_reason}"
            )
        elif status == "CONTRADICTED":
            short_reason = f"Conflict in {car_model} manual ({source_file}, Page {page_num}). Claimed '{gen_val}' contradicts trusted specification '{trusted_val}'."
            return (
                f"🔴 HALLUCINATION DETECTED\n"
                f"• Status: CONTRADICTED (0/100)\n"
                f"• Generated Value: {gen_val}\n"
                f"• Trusted Value: {trusted_val}\n"
                f"• Provenance: {source_file} (Page {page_num})\n"
                f"• Reason: {short_reason}"
            )
        else:  # UNSUPPORTED
            short_reason = f"Not found in {car_model} PDF manuals. No specification evidence exists for '{attribute}'."
            return (
                f"🟡 CLAIM UNSUPPORTED\n"
                f"• Status: UNSUPPORTED (0/100)\n"
                f"• Evidence: No matching record in trusted dataset\n"
                f"• Reason: {short_reason}"
            )
