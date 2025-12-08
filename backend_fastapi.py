from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import torch

app = FastAPI()

# Available models
AVAILABLE_MODELS = {
    "bert": "Hacktrix-121/bert-base-uncased-opp115-multilabel",
    "deberta": "Hacktrix-121/deberta-v3-base-opp115-multilabel",
    "deberta-v2": "Hacktrix-121/deberta-v3-base-opp115-multilabel-v2"
}
DEFAULT_MODEL = "bert"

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

# ---- Models ----
class TextIn(BaseModel):
    text: str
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

@app.get("/models")
async def get_available_models():
    return {"available_models": list(AVAILABLE_MODELS.keys()), "default_model": DEFAULT_MODEL}
