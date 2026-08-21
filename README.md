# 🛡️ TrustGate AI
> **Real-Time Hallucination Detection & Factual Grounding Layer for Production LLMs**
🌐 **Live Demo App:** [https://my-trustgate-ai.onrender.com](https://my-trustgate-ai.onrender.com)


---

## 📌 Project Overview
**TrustGate AI** is a lightweight, production-grade middleware layer designed to prevent LLM hallucinations by extracting factual assertions from model outputs, verifying them in real-time against a trusted ground-truth dataset extracted directly from official Maruti Suzuki PDF owner manuals, computing an explainable **Grounding Score**, and outputting explicit source provenance (`Source_File` and `Page_Number`).

---

## 🚨 Problem Statement
"Real-Time Hallucination Detection & Factual Grounding Layer for Production LLMs"

Enterprise deployment of LLMs is heavily blocked by hallucinated facts, ungrounded numerical claims, and confidence mismatch. Traditional RAG systems often retrieve text context but lack a deterministic verification layer to check whether an output **agrees**, **conflicts**, or is **unsupported** by authoritative PDF manual records.

---

## 🎯 Key Objective
Build an enterprise middleware system that:
1. Intercepts LLM-generated answers.
2. Extracts individual factual claims.
3. Retrieves relevant evidence from trusted PDF manual data.
4. Performs strict entity-scoped context alignment.
5. Classifies claims into **SUPPORTED**, **CONTRADICTED**, or **UNSUPPORTED**.
6. Computes an explainable **Grounding Score** (0 - 100).
7. Provides full source provenance (`Source_File` and `Page_Number`).

---

## 🏗️ Architecture Pipeline

```
          USER QUESTION
                │
                ▼
     LLM / ANSWER GENERATOR
                │
                ▼
     CLAIM EXTRACTION ENGINE
                │
                ▼
    EVIDENCE RETRIEVAL ENGINE
                │
                ▼
      CONTEXT ANALYSIS ENGINE
                │
                ▼
   SEMANTIC VERIFICATION ENGINE
                │
                ▼
       TRUST SCORE ENGINE
                │
                ▼
     EXPLANATION GENERATOR
                │
                ▼
     FINAL VERIFIED RESPONSE
```

---

## ⚙️ The Six Verification Engines

1. **Data Loader & Normalizer Engine (`backend/engines/data_loader.py`)**  
   Dynamically parses and indexes the dataset extracted directly from 7 PDF manuals (`data/maruti_cars.csv`). Cleans PDF extraction noise, normalizes line breaks, whitespace, and model name variations while preserving original source text.

2. **Claim Extraction Engine (`backend/engines/claim_extractor.py`)**  
   Splits LLM answers into discrete factual claims using structured schemas (`Claim`), extracting target vehicle entity, attribute, and value. Supports both LLM structured JSON output and deterministic regex/NLP fallback.

3. **Evidence Retrieval Engine (`backend/engines/evidence_retriever.py`)**  
   Searches the trusted dataset strictly scoped by car model (e.g. Swift claims only match Swift rows). Employs attribute matching, value keyword overlap, and string sequence matching.

4. **Context Analysis Engine (`backend/engines/context_analyzer.py`)**  
   Validates relationship alignment between claims and retrieved evidence. Prevents false matches (e.g. mileage vs fuel tank capacity or cross-car contamination).

5. **Semantic Verification Engine (`backend/engines/semantic_verifier.py`)**  
   Executes final factual classification and explicit **Numerical Verification** (e.g. comparing `35 km/l` generated vs `22.38 km/l` trusted). Assigns primary states: `SUPPORTED`, `CONTRADICTED`, or `UNSUPPORTED`.

6. **Trust Score Engine (`backend/engines/trust_engine.py`)**  
   Computes an explainable **Grounding Score** from 0 to 100 based on weighted metrics:
   - Entity Match: 20 pts
   - Attribute Match: 20 pts
   - Value Match: 40 pts
   - Context Match: 10 pts
   - Evidence Quality: 10 pts

7. **Explanation Generator Engine (`backend/engines/explanation_generator.py`)**  
   Generates human-readable explanations and embeds exact source provenance (`Source_File`, `Page_Number`).

---

## 🏷️ Verification States

- **🟢 SUPPORTED:** The trusted CSV contains evidence that agrees with the generated claim.
- **🔴 CONTRADICTED:** The trusted CSV contains evidence that conflicts with the generated claim (Hallucination Detected!).
- **🟡 UNSUPPORTED:** The trusted CSV does not contain enough relevant evidence to verify the claim. (*Note: UNSUPPORTED does NOT mean FALSE*).

---

## 📊 Dataset Details

- **Dataset Source:** 7 Official Maruti Suzuki Owner Manual PDFs
- **Indexed Car Models (7):** `Brezza`, `Celerio`, `Dzire`, `Eeco`, `Ertiga`, `Swift`, `Wagonr`
- **Attributes:** `Fuel Type`, `Fuel Tank Capacity`, `Dimensions`, `Engine & Performance`, `Capacities`, `Tires & Wheels`, `Warning Lights`, `Seating Capacity`
- **Source Authority:** Extracted directly from official Maruti Suzuki PDF Manuals (`BREZZA_99011M66T10-74W.pdf`, `CELERIO_99011M81R09-74W.pdf`, `Dzire_99011M55U03-74W (1).pdf`, `EECO_99011M78L33-74W.pdf`, `ERTIGA_99011M75UD1-74E.pdf`, `SWIFT_99011M75T05-74W.pdf`, `WagonR_99011M69R14-74W.pdf`).

---
## 📊 Ground-Truth Dataset & Verification Sources

The factual verification engine grounds all LLM claims against authoritative owner manuals published by **Maruti Suzuki India Limited**.

### 🏢 Target Organization
- **Company:** Maruti Suzuki India Limited
- **Domain:** Automotive Specifications, User Manuals & Technical Documentation
- **Dataset File:** [`data/maruti_cars.csv`](data/maruti_cars.csv)

---

### 🚗 Vehicle Models & Manual Sources (7 Models)

| Vehicle Model | Fuel Options | Source Manual PDF Document | Source Provenance |
| :--- | :--- | :--- | :--- |
| **Maruti Suzuki Brezza** | Petrol / CNG | `BREZZA_99011M66T10-74W.pdf` | Official Owner's Manual |
| **Maruti Suzuki Celerio** | Petrol / CNG | `CELERIO_99011M81R09-74W.pdf` | Official Owner's Manual |
| **Maruti Suzuki Dzire** | Petrol / CNG | `Dzire_99011M55U03-74W.pdf` | Official Owner's Manual |
| **Maruti Suzuki Eeco** | Petrol / CNG | `EECO_99011M78L33-74W.pdf` | Official Owner's Manual |
| **Maruti Suzuki Ertiga** | Petrol / CNG | `ERTIGA_99011M75UD1-74E.pdf` | Official Owner's Manual |
| **Maruti Suzuki Swift** | Petrol | `SWIFT_99011M75T05-74W.pdf` | Official Owner's Manual |
| **Maruti Suzuki WagonR** | Petrol / CNG | `WagonR_99011M69R14-74W.pdf` | Official Owner's Manual |

---

### ⚙️ Verified Attribute Categories
- **Engine & Fuel Specs:** Fuel Type, Fuel Tank Capacity (L), Engine Displacement (cc), Recommended Octane Rating.
- **Performance & Economy:** Fuel Economy / Mileage (`kmpl` / `km/kg`).
- **Dimensions & Capacity:** Boot Space (Litres), Seating Capacity, Gross Vehicle Weight.
- **Safety & Features:** Airbags, ABS/EBD, Sunroof, Warning Indicators.


## 🚀 Quick Start Guide

### 1. Prerequisites
- Python 3.10+
- Modern Web Browser

### 2. Installation
```bash
# Navigate to project directory
cd truthguard-ai

# Install backend dependencies
pip install -r requirements.txt
```

### 3. Running the Application
```bash
# Start FastAPI backend server
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
Open your browser and navigate to:  
👉 **`http://127.0.0.1:8000/`**

---

## 🎬 Hackathon Live Demo Scenarios

The web interface features 3 live demo scenario buttons for instant hackathon demonstrations:

1. **🟢 DEMO 1: SUPPORTED**
   - *Prompt:* "What is the recommended fuel type and fuel tank capacity for Maruti Suzuki Swift?"
   - *Result:* `SUPPORTED` (Grounding Score: 100/100). Validated against official manual page recommending Petrol / Unleaded fuel and 37L tank capacity.

2. **🔴 DEMO 2: HALLUCINATED**
   - *Prompt:* "What is the fuel economy and tank capacity of Maruti Suzuki Swift?"
   - *Result:* `CONTRADICTED` (Hallucination Detected!). Clearly shows generated `35 km/l & 60L` vs trusted manual values.

3. **🟡 DEMO 3: UNSUPPORTED**
   - *Prompt:* "Does Maruti Suzuki Swift feature a 5-star NCAP rating and panoramic sunroof?"
   - *Result:* `UNSUPPORTED` (Grounding Score: 36.5/100). Flags that dataset lacks sufficient evidence.

---

## 📁 Project Structure

```
truthguard-ai/
├── data/
│   └── maruti_cars.csv         # Trusted Maruti Suzuki Knowledge Base CSV extracted from 7 PDFs
├── backend/
│   ├── __init__.py
│   ├── main.py                  # FastAPI Application & API Endpoints
│   ├── schemas.py               # Pydantic Schemas
│   ├── config.py                # Environment & System Configurations
│   └── engines/
│       ├── __init__.py
│       ├── data_loader.py        # Data Loader & PDF Noise Normalizer
│       ├── claim_extractor.py    # Claim Extraction Engine
│       ├── evidence_retriever.py # Scoped Evidence Retrieval Engine
│       ├── context_analyzer.py  # Context & Scope Validation Engine
│       ├── semantic_verifier.py # Semantic & Numerical Verification Engine
│       ├── trust_engine.py      # Grounding Score Engine (0-100)
│       └── explanation_generator.py # Explanation & Provenance Generator
├── frontend/
│   ├── index.html               # Modern Dashboard Interface
│   ├── style.css                # Glassmorphic Dark UI Theme
│   └── script.js                # Frontend API Integration
├── tests/
│   └── test_verification.py     # Automated Test Suite
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 🛡️ Security & Privacy
- Zero client-side API key leakage. All LLM API calls are server-side.
- Offline Demo Mode (`DEMO_MODE=true`) allows full functionality without requiring an external LLM API key.
