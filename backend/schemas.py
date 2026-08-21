from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class Claim(BaseModel):
    claim_text: str = Field(..., description="The raw atomic factual claim text")
    entity: Optional[str] = Field(None, description="Extracted vehicle model e.g. Swift")
    attribute: Optional[str] = Field(None, description="Extracted attribute e.g. Fuel Tank Capacity")
    claimed_value: Optional[str] = Field(None, description="Extracted claimed value e.g. 37 L")
    unit: Optional[str] = Field(None, description="Extracted unit e.g. L, km/l, mm")
    category: Optional[str] = Field(None, description="Extracted category e.g. Technical Specifications")


class Evidence(BaseModel):
    evidence_found: bool = Field(False, description="Whether matching evidence was found in trusted dataset")
    car_model: Optional[str] = Field(None, description="Trusted car model name")
    category: Optional[str] = Field(None, description="Trusted category name")
    attribute: Optional[str] = Field(None, description="Trusted attribute name")
    trusted_value: Optional[str] = Field(None, description="Trusted clean specification value extracted from PDF dataset")
    raw_pdf_snippet: Optional[str] = Field(None, description="Original unformatted raw text snippet from PDF page")
    source_file: Optional[str] = Field(None, description="Original PDF file source")
    page_number: Optional[str] = Field(None, description="Original manual page number")
    row_index: Optional[int] = Field(None, description="CSV row index")
    match_score: float = Field(0.0, description="Evidence match score strictly between 0.0 and 100.0")
    normalized_value: Optional[str] = Field(None, description="Normalized text value")


class ContextAnalysis(BaseModel):
    entity_matched: bool = Field(False, description="Whether claim entity matches evidence model")
    attribute_matched: bool = Field(False, description="Whether claim attribute matches evidence attribute")
    context_valid: bool = Field(False, description="Whether evidence is valid in the context of the claim")
    explanation: str = Field("", description="Context analysis reasoning")


class Checklist(BaseModel):
    model_matched: bool = Field(False)
    attribute_matched: bool = Field(False)
    context_matched: bool = Field(False)
    evidence_found: bool = Field(False)
    value_matched: bool = Field(False)


class VerificationResult(BaseModel):
    claim_text: str = Field(..., description="The atomic factual claim text")
    entity: Optional[str] = Field(None, description="Vehicle entity")
    attribute: Optional[str] = Field(None, description="Attribute name")
    claimed_value: Optional[str] = Field(None, description="LLM claimed value")
    unit: Optional[str] = Field(None, description="Value unit")
    category: Optional[str] = Field(None, description="Attribute category")
    status: str = Field(..., description="Primary state: SUPPORTED, CONTRADICTED, or UNSUPPORTED")
    evidence_match_score: float = Field(..., description="Evidence match score strictly between 0 and 100")
    grounding_score: float = Field(..., description="Explainable grounding score strictly between 0 and 100")
    evidence: Optional[Evidence] = Field(None, description="Source provenance & trusted evidence")
    checklist: Checklist = Field(..., description="5-point evidence verification checklist")
    explanation: str = Field(..., description="Detailed verification explanation")
    reason: str = Field(..., description="Short summary reason")


class VerifyRequest(BaseModel):
    question: str = Field(..., description="User query or prompt regarding Maruti Suzuki cars")
    demo_mode: Optional[str] = Field(None, description="Optional demo mode override: 'supported', 'hallucinated', 'unsupported'")


class VerifyResponse(BaseModel):
    question: str
    generated_answer: str
    overall_status: str  # SUPPORTED, CONTRADICTED, or UNSUPPORTED
    overall_grounding_score: float
    claims: List[VerificationResult]
    trusted_dataset_info: Dict[str, Any]


class DatasetInfoResponse(BaseModel):
    total_rows: int
    total_models: int
    models: List[str]
    attributes: List[str]
    categories: List[str]
    source_files: List[str]
