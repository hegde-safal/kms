# Privacy Policy Analyzer - Integration Guide

## Overview

This project analyzes privacy policies and terms of service documents using HuggingFace transformer models for multi-label classification. It identifies categories like data collection, third-party sharing, user rights, etc.

---

## Current Project Structure

```
EL sem3/
├── .venv/                      # Python virtual environment
├── backend_fastapi.py          # FastAPI backend with HF model inference
├── frontend_streamlit.py       # Streamlit UI for manual text input
├── web_scrapper.py             # Web scraper for extracting policy content
├── chunk_processor.py          # Text chunking for transformer compatibility
├── test_scraper_processor.py   # Test script for scraper + processor
└── output.txt                  # Latest test results
```

---

## Module Descriptions

### 1. `web_scrapper.py`
Extracts text content from privacy policy/ToS web pages.

**Key Functions:**
| Function | Input | Output | Description |
|----------|-------|--------|-------------|
| `get_terms_text(url)` | Base URL or direct link | `(terms_url, List[str])` | Auto-finds policy page, returns paragraphs |
| `extract_paragraphs_from_url(url)` | Direct URL | `List[str]` | Extracts `<p>` tags as text blocks |
| `extract_sections_from_url(url)` | Direct URL | `List[dict]` | Extracts content grouped by headings |
| `find_terms_url(base_url)` | Base URL | `str` or `None` | Searches for terms/privacy links |

**Features:**
- ✅ Handles both direct policy links and base URLs (auto-discovery)
- ✅ Anti-scraping detection (403/401 handling)
- ✅ Section-aware extraction (preserves heading context)
- ✅ Fallback strategies for different HTML structures

---

### 2. `chunk_processor.py`
Splits large policy text into chunks suitable for BERT/DeBERTa (512 token limit).

**Key Functions:**
| Function | Input | Output | Description |
|----------|-------|--------|-------------|
| `chunk_paragraphs_char_based(paragraphs)` | `List[str]` | `List[str]` | Main chunking function |
| `chunk_with_sections(sections)` | `List[dict]` | `List[dict]` | Section-aware chunking |
| `validate_chunk(chunk)` | `str` | `bool` | Validates chunk quality |
| `ensure_sentence_complete(text)` | `str` | `str` | Trims to complete sentences |

**Features:**
- ✅ Token-safe chunking (1500 chars ≈ 375 tokens, under 512 limit)
- ✅ Sentence-complete enforcement (no mid-sentence cuts)
- ✅ Chunk validation (filters out fragments without verbs/meaning)
- ✅ Overlap for context continuity (200 chars default)
- ✅ Privacy-specific verb detection (collect, share, store, etc.)

**Default Parameters:**
```python
chunk_size_chars = 1500      # ~375 tokens
chunk_overlap_chars = 200    # Context continuity
min_chunk_chars = 30         # Minimum valid chunk
```

---

### 3. `backend_fastapi.py`
FastAPI server for HuggingFace model inference.

**Current Endpoints:**
| Endpoint | Method | Input | Output |
|----------|--------|-------|--------|
| `/predict` | POST | `{"text": str, "model": str}` | Labels, scores, risks |
| `/models` | GET | - | Available models list |

**Models Available:**
- `bert` - BERT base uncased (default)
- `deberta` - DeBERTa v3 base
- `deberta-v2` - DeBERTa v3 base v2

**OPP-115 Labels (12 categories):**
1. First Party Collection/Use
2. Third Party Sharing/Collection
3. User Choice/Control
4. User Access, Edit & Deletion
5. Data Retention
6. Data Security
7. Policy Change
8. Do Not Track
9. International & Specific Audiences
10. Miscellaneous and Other
11. Contact Information
12. User Choices/Consent Mechanisms

---

### 4. `frontend_streamlit.py`
Current Streamlit UI for manual text classification.

**Current Features:**
- Text area for pasting policy content
- Model selection dropdown
- Results table with confidence scores
- Risk level pie chart
- Bar chart for all categories

---

## Integration: Next Steps

### Step 1: Backend - Add URL Analysis Endpoint

**Option A: Simple URL Endpoint (Recommended)**
```python
# Add to backend_fastapi.py

from web_scrapper import get_terms_text, extract_sections_from_url
from chunk_processor import chunk_paragraphs_char_based, chunk_with_sections

class URLInput(BaseModel):
    url: str
    model: str = "bert"
    use_sections: bool = False  # Optional: section-aware mode

@app.post("/analyze-url")
async def analyze_url(data: URLInput):
    # 1. Scrape the URL
    terms_url, paragraphs = get_terms_text(data.url)
    if not paragraphs:
        return {"error": "Could not extract content from URL"}
    
    # 2. Chunk the content
    chunks = chunk_paragraphs_char_based(paragraphs)
    
    # 3. Classify each chunk
    chunk_results = []
    for chunk in chunks:
        result = await predict(TextIn(text=chunk, model=data.model))
        chunk_results.append(result)
    
    # 4. Aggregate results
    aggregated = aggregate_results(chunk_results)
    
    return {
        "url": terms_url,
        "chunk_count": len(chunks),
        "results": aggregated
    }
```

**Option B: Batch Prediction Endpoint**
```python
class BatchInput(BaseModel):
    texts: List[str]
    model: str = "bert"

@app.post("/predict-batch")
async def predict_batch(data: BatchInput):
    results = []
    for text in data.texts:
        result = await predict(TextIn(text=text, model=data.model))
        results.append(result)
    return {"results": results}
```

---

### Step 2: Backend - Label Aggregation Strategy

Choose one of these strategies for combining results across chunks:

**Strategy 1: Weighted Average (Recommended)**
```python
def aggregate_results(chunk_results):
    """Average scores across chunks, then apply threshold."""
    num_chunks = len(chunk_results)
    aggregated_scores = [0.0] * len(LABELS)
    
    for result in chunk_results:
        for i, score in enumerate(result["scores"]):
            aggregated_scores[i] += score / num_chunks
    
    # Apply thresholds
    final_labels = []
    final_risks = []
    for i, avg_score in enumerate(aggregated_scores):
        if avg_score > THRESHOLDS.get(i, THRESHOLD):
            final_labels.append(LABELS[i])
            final_risks.append(DEFAULT_OPP115_RISK[i])
    
    return {
        "labels": final_labels,
        "scores": aggregated_scores,
        "risks": final_risks,
        "risk_percentage": risk_summary(final_risks)
    }
```

**Strategy 2: Union (All detected labels)**
```python
def aggregate_union(chunk_results):
    """Include label if ANY chunk detected it."""
    detected = set()
    max_scores = [0.0] * len(LABELS)
    
    for result in chunk_results:
        for label in result["labels"]:
            detected.add(label)
        for i, score in enumerate(result["scores"]):
            max_scores[i] = max(max_scores[i], score)
    
    return {"labels": list(detected), "scores": max_scores}
```

**Strategy 3: Majority Voting**
```python
def aggregate_majority(chunk_results):
    """Include label if >50% of chunks detected it."""
    from collections import Counter
    label_counts = Counter()
    
    for result in chunk_results:
        for label in result["labels"]:
            label_counts[label] += 1
    
    threshold = len(chunk_results) / 2
    final_labels = [lbl for lbl, count in label_counts.items() if count > threshold]
    return {"labels": final_labels}
```

---

### Step 3: Frontend - Add URL Input

**Changes to `frontend_streamlit.py`:**

```python
# Add URL input option
input_mode = st.radio("Input Mode:", ["Paste Text", "Enter URL"])

if input_mode == "Enter URL":
    url_input = st.text_input("Enter Privacy Policy URL:")
    if st.button("🔍 Analyze URL"):
        response = requests.post(
            "http://localhost:8000/analyze-url",
            json={"url": url_input, "model": selected_model}
        )
        # Display aggregated results...
else:
    # Existing text input code...
```

**Optional Enhancements:**
- [ ] Show per-section breakdown (using section-aware mode)
- [ ] Progress indicator during analysis
- [ ] Display chunk count and processing time
- [ ] Export results as PDF/JSON

---

## Testing

### Run Scraper + Processor Test
```bash
cd "EL sem3"
.venv\Scripts\python.exe test_scraper_processor.py <url>
```

Example:
```bash
.venv\Scripts\python.exe test_scraper_processor.py https://pypi.org
```

### Run Backend
```bash
cd "EL sem3"
.venv\Scripts\activate
uvicorn backend_fastapi:app --reload
```

### Run Frontend
```bash
cd "EL sem3"
.venv\Scripts\activate
streamlit run frontend_streamlit.py
```

---

## Dependencies

Ensure these are installed in the virtual environment:
```bash
pip install fastapi uvicorn transformers torch
pip install streamlit requests matplotlib pandas
pip install beautifulsoup4 langchain-text-splitters
```

---

## Decision Summary

| Component | Decision Needed | Recommended |
|-----------|----------------|-------------|
| Backend endpoint | A, B, or C | **A: /analyze-url** |
| Aggregation strategy | Weighted, Union, or Majority | **Weighted Average** |
| Section-aware mode | Enable/disable | **Optional flag** |
| Frontend display | Per-chunk vs aggregated | **Aggregated + section breakdown** |

---

## Contact

For questions about:
- **Web Scraper / Chunk Processor**: Check `test_scraper_processor.py` for usage examples
- **Backend API**: Check `/docs` endpoint when server is running (Swagger UI)
- **Frontend**: Check Streamlit component structure in `frontend_streamlit.py`
