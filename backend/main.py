import os
import logging
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response

from backend.schemas import (
    VerifyRequest, VerifyResponse, DatasetInfoResponse, VerificationResult
)
from backend.engines.data_loader import get_data_loader
from backend.engines.claim_extractor import ClaimExtractorEngine
from backend.engines.evidence_retriever import EvidenceRetrieverEngine
from backend.engines.context_analyzer import ContextAnalysisEngine
from backend.engines.semantic_verifier import SemanticVerifierEngine
from backend.engines.trust_engine import TrustScoreEngine
from backend.engines.explanation_generator import ExplanationGeneratorEngine

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("trustgate.main")

# Initialize FastAPI App
app = FastAPI(
    title="TrustGate AI API",
    description="Real-Time Hallucination Detection & Factual Grounding Layer for Production LLMs",
    version="1.0.0"
)

# Enable CORS for local development & frontend interaction
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Verification Engines
data_loader = get_data_loader()
claim_extractor = ClaimExtractorEngine()
evidence_retriever = EvidenceRetrieverEngine(data_loader)
context_analyzer = ContextAnalysisEngine()
semantic_verifier = SemanticVerifierEngine()
trust_engine = TrustScoreEngine()
explanation_generator = ExplanationGeneratorEngine()


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "app": "TrustGate AI", "version": "1.0.0"}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """Favicon endpoint to prevent 404 log clutter."""
    return Response(status_code=204)


@app.get("/dataset-info", response_model=DatasetInfoResponse)
def get_dataset_info():
    """Returns dataset statistics and metadata from the trusted CSV extracted from 7 PDFs."""
    try:
        info = data_loader.get_dataset_info()
        return DatasetInfoResponse(**info)
    except Exception as e:
        logger.error(f"Error fetching dataset info: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load dataset info: {str(e)}")


@app.post("/verify", response_model=VerifyResponse)
def verify_response(request: VerifyRequest):
    """
    Main Verification Middleware Pipeline.
    Pipeline: Question -> LLM Answer -> Extract Claims -> Retrieve Evidence
             -> Context Analysis -> Semantic Verification -> Trust Score -> Explanation
    """
    try:
        question = request.question.strip() if request.question else ""
        demo_mode_param = (request.demo_mode or "").lower()

        if not question and not demo_mode_param:
            raise HTTPException(status_code=400, detail="Question prompt cannot be empty.")

        # 1. Determine Generated Answer (Supports Deterministic Demo Scenarios & Live Query)
        generated_answer = ""
        
        if demo_mode_param == "supported" or "demo: supported" in question.lower():
            generated_answer = (
                "The Maruti Suzuki Swift uses a Petrol Engine with fuel recommendation of unleaded gasoline "
                "and features a 37 Litre fuel tank capacity."
            )
        elif demo_mode_param == "hallucinated" or "demo: hallucinated" in question.lower():
            generated_answer = (
                "The Maruti Suzuki Swift operates on a high-efficiency Diesel engine delivering a fuel economy of 35 km/l "
                "with a massive 60 litre fuel tank capacity."
            )
        elif demo_mode_param == "unsupported" or "demo: unsupported" in question.lower():
            generated_answer = (
                "The Maruti Suzuki Swift comes equipped with a 5-star Euro NCAP safety rating and a full panoramic electric sunroof."
            )
        else:
            # Live question flow
            if any(question.lower().startswith(w) for w in ["what", "does", "is", "how", "can", "which"]):
                generated_answer = f"According to vehicle specifications: {question}"
            else:
                generated_answer = question

        # 2. Extract ATOMIC Claims
        extracted_claims = claim_extractor.extract_claims(generated_answer, user_question=question)

        # 3. Process Each Atomic Claim independently
        results = []
        claim_scores = []
        has_contradiction = False
        all_supported = True

        for claim in extracted_claims:
            # Step A: Retrieve Evidence strictly scoped by Model & Attribute
            evidence = evidence_retriever.retrieve_evidence(claim)

            # Step B: Context Analysis
            context = context_analyzer.analyze_context(claim, evidence)

            # Step C: Semantic & Numerical Verification
            status, reason, gen_val, trusted_val, checklist = semantic_verifier.verify_claim(claim, evidence, context)

            # Track overall status counters
            if status == "CONTRADICTED":
                has_contradiction = True
                all_supported = False
            elif status == "UNSUPPORTED":
                all_supported = False

            # Step D: Trust Score Calculation (Grounding Score strictly 0-100)
            score = trust_engine.calculate_grounding_score(claim, evidence, context, status)
            claim_scores.append(score)

            # Step E: Explanation & Provenance Generation
            explanation = explanation_generator.generate_explanation(
                claim=claim,
                evidence=evidence,
                context=context,
                status=status,
                grounding_score=score,
                reason=reason,
                gen_val=gen_val or "N/A",
                trusted_val=trusted_val or "N/A"
            )

            results.append(
                VerificationResult(
                    claim_text=claim.claim_text,
                    entity=claim.entity,
                    attribute=claim.attribute,
                    claimed_value=claim.claimed_value,
                    unit=claim.unit,
                    category=claim.category,
                    status=status,
                    evidence_match_score=evidence.match_score,
                    grounding_score=score,
                    evidence=evidence,
                    checklist=checklist,
                    explanation=explanation,
                    reason=reason
                )
            )

        # 4. Compute Overall Aggregated Status (Fix #13)
        if has_contradiction:
            overall_status = "CONTRADICTED"
        elif all_supported and results:
            overall_status = "SUPPORTED"
        else:
            overall_status = "UNSUPPORTED"

        overall_grounding_score = round(sum(claim_scores) / len(claim_scores), 1) if claim_scores else 0.0

        return VerifyResponse(
            question=question or f"Demo: {overall_status}",
            generated_answer=generated_answer,
            overall_status=overall_status,
            overall_grounding_score=overall_grounding_score,
            claims=results,
            trusted_dataset_info=data_loader.get_dataset_info()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error during verification pipeline: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Verification pipeline error: {str(e)}")


# Mount Static Frontend Files if frontend directory exists
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/")
    def read_root():
        return FileResponse(FRONTEND_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)

