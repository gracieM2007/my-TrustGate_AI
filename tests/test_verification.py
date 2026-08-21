import sys
from pathlib import Path

# Add parent directory to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.config import DATASET_PATH, VALID_CAR_MODELS
from backend.schemas import Claim, VerifyRequest
from backend.engines.data_loader import DataLoader, get_data_loader
from backend.engines.claim_extractor import ClaimExtractorEngine
from backend.engines.evidence_retriever import EvidenceRetrieverEngine
from backend.engines.context_analyzer import ContextAnalysisEngine
from backend.engines.semantic_verifier import SemanticVerifierEngine
from backend.engines.trust_engine import TrustScoreEngine
from backend.engines.explanation_generator import ExplanationGeneratorEngine
from backend.main import verify_response, get_dataset_info


def test_1_csv_loading():
    """Verify CSV loading and stats integrity."""
    dl = DataLoader(csv_path=DATASET_PATH)
    info = dl.get_dataset_info()
    assert info["total_rows"] > 500, f"Expected > 500 rows, got {info['total_rows']}"
    assert info["total_models"] == 7, f"Expected 7 models, got {info['total_models']}"
    assert len(info["source_files"]) == 7, f"Expected 7 source PDF files"


def test_2_model_matching():
    """Verify car model normalization."""
    dl = get_data_loader()
    assert dl.normalize_model_name("swift") == "Swift"
    assert dl.normalize_model_name("Wagon R") == "Wagonr"
    assert dl.normalize_model_name("brezza") == "Brezza"
    assert dl.normalize_model_name("invalid_car_xyz") is None


def test_3_atomic_claim_extraction():
    """Verify that multi-statement answers are split into ATOMIC claims."""
    extractor = ClaimExtractorEngine()
    multi_statement = (
        "The Maruti Suzuki Swift uses a Petrol Engine with fuel recommendation of unleaded gasoline "
        "and features a 37 Litre fuel tank capacity."
    )
    claims = extractor.extract_claims(multi_statement)
    assert len(claims) >= 2, f"Expected at least 2 atomic claims, got {len(claims)}"

    attrs = [c.attribute for c in claims]
    assert "Fuel Type" in attrs, "Expected 'Fuel Type' atomic claim"
    assert "Fuel Tank Capacity" in attrs, "Expected 'Fuel Tank Capacity' atomic claim"


def test_4_evidence_retrieval_and_strict_scoping():
    """Verify evidence retrieval restricts scope strictly to target car model and attribute."""
    retriever = EvidenceRetrieverEngine()

    claim = Claim(
        claim_text="The Swift uses Petrol fuel.",
        entity="Swift",
        attribute="Fuel Type",
        claimed_value="petrol",
        unit=None
    )
    ev = retriever.retrieve_evidence(claim)
    assert ev.evidence_found is True
    assert ev.car_model == "Swift"
    assert ev.source_file == "SWIFT_99011M75T05-74W.pdf"
    assert 0.0 <= ev.match_score <= 100.0, f"Match score {ev.match_score} outside 0-100"


def test_5_wrong_model_rejection():
    """Verify Brezza evidence is NEVER used for a Swift claim."""
    analyzer = ContextAnalysisEngine()

    swift_claim = Claim(claim_text="Swift capacity", entity="Swift", attribute="Fuel Tank Capacity")
    brezza_evidence = get_data_loader().get_rows_for_model("Brezza")[0]

    from backend.schemas import Evidence
    ev = Evidence(
        evidence_found=True,
        car_model="Brezza",
        attribute="Fuel Tank Capacity",
        trusted_value="48 Litres",
        source_file="BREZZA_99011M66T10-74W.pdf",
        match_score=80.0
    )
    context = analyzer.analyze_context(swift_claim, ev)
    assert context.entity_matched is False, "Cross-model evidence must be rejected!"
    assert context.context_valid is False


def test_6_wrong_attribute_rejection():
    """Verify Fuel Tank Capacity evidence is NOT used for Fuel Type claim."""
    retriever = EvidenceRetrieverEngine()

    claim = Claim(
        claim_text="Swift fuel type",
        entity="Swift",
        attribute="Fuel Type",
        claimed_value="Petrol"
    )
    ev = retriever.retrieve_evidence(claim)
    assert ev.evidence_found is True
    assert ev.attribute != "Fuel Tank Capacity", "Fuel Tank Capacity evidence must NOT be used for Fuel Type claim"


def test_7_numerical_comparison_and_unit_normalization():
    """Verify explicit numerical comparison: 37 L vs 45 L -> CONTRADICTED; 37 L vs 37 litres -> SUPPORTED."""
    verifier = SemanticVerifierEngine()
    retriever = EvidenceRetrieverEngine()
    analyzer = ContextAnalysisEngine()

    # Contradicted case: LLM claims 45 L vs trusted 37 L
    claim_hal = Claim(
        claim_text="The Swift has a 45 L fuel tank capacity.",
        entity="Swift",
        attribute="Fuel Tank Capacity",
        claimed_value="45 L",
        unit="L"
    )
    ev = retriever.retrieve_evidence(claim_hal)
    ctx = analyzer.analyze_context(claim_hal, ev)
    status_hal, _, _, _, _ = verifier.verify_claim(claim_hal, ev, ctx)
    assert status_hal == "CONTRADICTED", f"Expected CONTRADICTED for 45L vs 37L, got {status_hal}"

    # Supported case: LLM claims 37 litres vs trusted 37 L
    claim_supp = Claim(
        claim_text="The Swift has a 37 litres fuel tank capacity.",
        entity="Swift",
        attribute="Fuel Tank Capacity",
        claimed_value="37 litres",
        unit="litres"
    )
    ev_s = retriever.retrieve_evidence(claim_supp)
    ctx_s = analyzer.analyze_context(claim_supp, ev_s)
    status_supp, _, _, _, _ = verifier.verify_claim(claim_supp, ev_s, ctx_s)
    assert status_supp == "SUPPORTED", f"Expected SUPPORTED for 37 litres vs 37 L, got {status_supp}"


def test_8_score_range_always_bounded_0_to_100():
    """Verify all scores are strictly bounded between 0 and 100."""
    retriever = EvidenceRetrieverEngine()
    trust = TrustScoreEngine()
    analyzer = ContextAnalysisEngine()

    claim = Claim(claim_text="Swift Petrol", entity="Swift", attribute="Fuel Type", claimed_value="Petrol")
    ev = retriever.retrieve_evidence(claim)
    ctx = analyzer.analyze_context(claim, ev)
    score = trust.calculate_grounding_score(claim, ev, ctx, "SUPPORTED")

    assert 0.0 <= ev.match_score <= 100.0, f"Evidence match score {ev.match_score} out of bounds!"
    assert 0.0 <= score <= 100.0, f"Grounding score {score} out of bounds!"


def test_9_supported_state():
    """Verify SUPPORTED state logic."""
    req = VerifyRequest(question="Swift fuel type", demo_mode="supported")
    res = verify_response(req)
    assert res.overall_status == "SUPPORTED"
    assert res.overall_grounding_score == 100.0


def test_10_contradicted_state():
    """Verify CONTRADICTED / HALLUCINATION DETECTED state logic."""
    req = VerifyRequest(question="Swift fuel tank", demo_mode="hallucinated")
    res = verify_response(req)
    assert res.overall_status == "CONTRADICTED"


def test_11_unsupported_state():
    """Verify UNSUPPORTED state logic for unknown feature."""
    req = VerifyRequest(question="Swift sunroof", demo_mode="unsupported")
    res = verify_response(req)
    assert res.overall_status == "UNSUPPORTED"


def test_12_source_provenance():
    """Verify evidence source file and page number presence."""
    req = VerifyRequest(question="Swift fuel type", demo_mode="supported")
    res = verify_response(req)
    for c in res.claims:
        if c.status == "SUPPORTED":
            assert c.evidence is not None
            assert c.evidence.source_file is not None
            assert c.evidence.page_number is not None
