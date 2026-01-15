# Privacy Policy Analyzer - Developer Guide

Welcome to the Privacy Policy Analyzer project! This guide is designed to help you get set up, understand the codebase, and start contributing to the frontend and backend.

## 🚀 Quick Start

### 1. Backend Setup (Python/FastAPI)
The backend runs the AI models and handles the analysis logic.

1.  **Prerequisites**: Ensure you have Python 3.8+ installed.
2.  **Navigate to the project root**:
    ```bash
    cd "path/to/Priv_pol-main"
    ```
3.  **Create and activate a virtual environment** (if not already done):
    ```bash
    # Windows
    python -m venv .venv
    .venv\Scripts\activate
    ```
4.  **Install dependencies**:
    ```bash
    pip install fastapi uvicorn transformers torch beautifulsoup4
    ```
5.  **Run the server**:
    ```bash
    uvicorn backend_fastapi:app --reload
    ```
    The API will be available at `http://localhost:8000`. You can view the docs at `http://localhost:8000/docs`.

### 2. Frontend Setup (Chrome Extension)
The frontend is a Chrome extension that interacts with the backend.

1.  Open Chrome and go to `chrome://extensions`.
2.  Enable **Developer mode** (toggle in the top right).
3.  Click **Load unpacked**.
4.  Select the `extension` folder in this project directory.
5.  The extension icon should appear in your browser toolbar.

---

## 🏗️ Project Architecture

### Data Flow
1.  **User Action**: User clicks "Analyze" in the extension popup.
2.  **Frontend (`extension/popup.js`)**:
    - Captures the current tab's URL.
    - Sends a POST request to `http://localhost:8000/analyze-url`.
3.  **Backend (`backend_fastapi.py`)**:
    - Scrapes the privacy policy text from the URL.
    - Chunks the text and runs it through the HuggingFace model.
    - Aggregates the results (labels, risks).
4.  **Frontend**: Receives the JSON response and updates the UI.

### Key Files
-   **Backend**:
    -   `backend_fastapi.py`: Main API server. Defines endpoints like `/analyze-url`.
    -   `web_scrapper.py`: Handles fetching and extracting text from websites.
    -   `chunk_processor.py`: Prepares text for the AI model.
-   **Frontend (`extension/`)**:
    -   `popup.html`: The structure of the extension popup.
    -   `style.css`: Styling for the popup.
    -   `popup.js`: Logic for button clicks, API calls, and updating the DOM.

---

## 👩‍💻 Frontend Development (UI/UX)

If you are working on the UI, you will primarily touch the `extension` folder.

### How to make changes:
1.  Edit `extension/popup.html` or `extension/style.css`.
2.  Go to `chrome://extensions` and click the **refresh icon** on the Privacy Policy Analyzer card.
3.  Open the extension popup to see your changes.

### Connecting to the Backend
The frontend communicates with the backend in `popup.js`. Look for the `fetch` call:

```javascript
fetch('http://localhost:8000/analyze-url', {
    method: 'POST',
    // ...
})
```

If you add new features that need data from the backend, you'll need to:
1.  Update the backend to provide that data (see below).
2.  Update `popup.js` to handle the new response fields.

---

## ⚙️ Backend Development (Features)

### Adding a New Endpoint
To add new functionality (e.g., a new analysis type), modify `backend_fastapi.py`:

1.  Define a new input model (if needed):
    ```python
    class NewFeatureInput(BaseModel):
        data: str
    ```
2.  Create the endpoint:
    ```python
    @app.post("/new-feature")
    async def new_feature(input: NewFeatureInput):
        # Your logic here
        return {"result": "success"}
    ```

### Updating the Model
The current model is defined in `AVAILABLE_MODELS` in `backend_fastapi.py`. You can switch models by changing the `DEFAULT_MODEL` or passing a `model` parameter in the API request.

---

## 🤝 Contribution Workflow
1.  **Pull** the latest changes.
2.  **Create a branch** for your feature (e.g., `feature/new-ui`).
3.  **Make changes** and test locally.
4.  **Push** and let the team know!

Happy coding! 🚀
