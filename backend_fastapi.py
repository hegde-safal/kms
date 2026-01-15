from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import torch
from fastapi.middleware.cors import CORSMiddleware
from web_scrapper import get_terms_text
from chunk_processor import chunk_paragraphs_char_based
from datetime import datetime

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Available models
AVAILABLE_MODELS = {
    "bert": "Hacktrix-121/bert-base-uncased-opp115-multilabel",
    "deberta": "Hacktrix-121/deberta-v3-base-opp115-multilabel",
    "deberta-v2": "Hacktrix-121/deberta-v3-base-opp115-multilabel-v2"
}
DEFAULT_MODEL = "deberta-v2"

LABELS = [
    "First Party Collection/Use", "Third Party Sharing/Collection", "User Choice/Control", 
    "User Access, Edit & Deletion", "Data Retention", "Data Security", "Policy Change", 
    "Do Not Track", "International & Specific Audiences", "Miscellaneous and Other", "Contact Information", 
    "User Choices/Consent Mechanisms"
]

# Risk level mapping for OPP-115 label indices
DEFAULT_OPP115_RISK = {
    0: "medium",   # First Party Collection/Use
    1: "high",     # Third Party Sharing/Collection
    2: "medium",   # User Choice/Control
    3: "low",      # User Access, Edit & Deletion
    4: "high",     # Data Retention
    5: "low",      # Data Security
    6: "medium",   # Policy Change
    7: "high",     # Do Not Track
    8: "medium",   # International & Specific Audiences
    9: "medium",   # Miscellaneous and Other
    10: "low",     # Contact Information
    11: "low",     # User Choices/Consent Mechanisms
}

THRESHOLDS = {
    0: 0.30,
    1: 0.35,
    2: 0.25,
    3: 0.40,
    4: 0.38,
    5: 0.40,
    6: 0.38,
    7: 0.25,
    8: 0.35,
    9: 0.30,
    10: 0.35,
    11: 0.40
}
THRESHOLD = 0.4  # Fallback global threshold

model_cache = {}
tokenizer_cache = {}

def get_model_and_tokenizer(model_key: str):
    if model_key not in AVAILABLE_MODELS:
        model_key = DEFAULT_MODEL
    if model_key not in model_cache:
        model_name = AVAILABLE_MODELS[model_key]
        print(f"Loading model: {model_name}")
        model_cache[model_key] = AutoModelForSequenceClassification.from_pretrained(model_name)
        tokenizer_cache[model_key] = AutoTokenizer.from_pretrained(model_name)
    return model_cache[model_key], tokenizer_cache[model_key]

# Risk scoring helpers
def get_risks(label_indices):
    risks = [DEFAULT_OPP115_RISK.get(i, "medium") for i in label_indices]
    return risks

def risk_summary(risks):
    from collections import Counter
    counts = Counter(risks)
    total = sum(counts.values())
    pct = {lvl: round(100*counts.get(lvl,0)/total, 1) if total else 0 for lvl in ["high","medium","low"]}
    return pct

def aggregate_results(chunk_results):
    """Average scores across chunks, then apply threshold."""
    if not chunk_results:
        return {"labels": [], "scores": [], "risks": [], "risk_percentage": {}}

    num_chunks = len(chunk_results)
    # Initialize aggregated scores with 0.0 for each label
    aggregated_scores = [0.0] * len(LABELS)
    
    for result in chunk_results:
        # result["scores"] is a list of floats
        for i, score in enumerate(result["scores"]):
            # Max Pooling: Keep the highest score found for this label across all chunks
            if score > aggregated_scores[i]:
                aggregated_scores[i] = score
    
    # Apply thresholds
    final_labels = []
    final_risks = []
    final_indices = []
    
    for i, avg_score in enumerate(aggregated_scores):
        if avg_score > THRESHOLDS.get(i, THRESHOLD):
            final_labels.append(LABELS[i])
            final_risks.append(DEFAULT_OPP115_RISK[i])
            final_indices.append(i)
            
    return {
        "labels": final_labels,
        "scores": aggregated_scores,
        "risks": final_risks,
        "risk_percentage": risk_summary(final_risks)
    }

# ---- Models ----
class TextIn(BaseModel):
    text: str
    model: str = DEFAULT_MODEL

class URLInput(BaseModel):
    url: str
    model: str = DEFAULT_MODEL

class PredictionOut(BaseModel):
    labels: list
    scores: list
    model_used: str
    risks: list
    risk_percentage: dict

@app.post("/predict", response_model=PredictionOut)
async def predict(data: TextIn):
    current_model, current_tokenizer = get_model_and_tokenizer(data.model)
    inputs = current_tokenizer(data.text, return_tensors="pt", truncation=True, padding=True)
    with torch.no_grad():
        logits = current_model(**inputs).logits
        scores = torch.sigmoid(logits).squeeze().cpu().numpy().tolist()
        predicted_indices = [
            i for i, score in enumerate(scores) 
            if score > THRESHOLDS.get(i, THRESHOLD)
        ]
        predicted_labels = [
            LABELS[i] for i in predicted_indices
        ]
        risks = get_risks(predicted_indices)
        risk_pct = risk_summary(risks)
    model_name = AVAILABLE_MODELS.get(data.model, AVAILABLE_MODELS[DEFAULT_MODEL])
    return {
        "labels": predicted_labels,
        "scores": scores,
        "model_used": model_name,
        "risks": risks,
        "risk_percentage": risk_pct
    }

@app.post("/analyze-url")
async def analyze_url(data: URLInput):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"\n[{timestamp}] [INFO] 🔍 Analyzing URL: {data.url}")
    
    # 1. Scrape the URL
    terms_url, paragraphs = get_terms_text(data.url)
    if not paragraphs:
        print(f"[{timestamp}] [ERROR] ❌ Could not extract content from {data.url}")
        return {"error": "Could not extract content from URL", "url": data.url}
    
    print(f"[{timestamp}] [INFO] ✅ Scraped {len(paragraphs)} paragraphs from {terms_url}")

    # 2. Chunk the content
    chunks = chunk_paragraphs_char_based(paragraphs)
    print(f"[{timestamp}] [INFO] 🧩 Created {len(chunks)} chunks for analysis")
    
    # 3. Classify each chunk
    chunk_results = []
    current_model, current_tokenizer = get_model_and_tokenizer(data.model)
    
    # We can batch this or do it sequentially. Sequentially for now to keep it simple/safe with memory.
    # But we need to reuse the predict logic. 
    # Let's just call the model directly here to avoid overhead of internal API calls or refactor predict.
    # Refactoring predict logic into a helper function is cleaner.
    
    print(f"[{timestamp}] [INFO] 🤖 Running inference with model: {data.model}...")
    for i, chunk in enumerate(chunks):
        # Show chunk preview
        preview = chunk[:150].replace('\n', ' ') + "..."
        print(f"[{timestamp}] [INFO]   Processing Chunk {i+1}/{len(chunks)}: \"{preview}\"")
        
        inputs = current_tokenizer(chunk, return_tensors="pt", truncation=True, padding=True)
        with torch.no_grad():
            logits = current_model(**inputs).logits
            scores = torch.sigmoid(logits).squeeze().cpu().numpy().tolist()
            # We just need scores for aggregation
            chunk_results.append({"scores": scores})
    
    # 4. Aggregate results
    aggregated = aggregate_results(chunk_results)
    
    print(f"[{timestamp}] [INFO] 📊 Analysis Complete!")
    print(f"[{timestamp}] [INFO]    Risk Level: {aggregated['risks']}")
    for i in chunk_results:
        print(f"{i}\n")
    print(f"[{timestamp}] [INFO]    Detected Labels: {aggregated['labels']}")
    
    return {
        "url": terms_url,
        "chunk_count": len(chunks),
        "results": aggregated
    }

@app.get("/models")
async def get_available_models():
    return {"available_models": list(AVAILABLE_MODELS.keys()), "default_model": DEFAULT_MODEL}
