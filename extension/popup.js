document.addEventListener('DOMContentLoaded', function () {
    const analyzeBtn = document.getElementById('analyze-btn');
    const resetBtn = document.getElementById('reset-btn');
    const initialView = document.getElementById('initial-view');
    const loadingView = document.getElementById('loading-view');
    const resultsView = document.getElementById('results-view');
    const errorMsg = document.getElementById('error-msg');
    const riskLevelEl = document.getElementById('risk-level');
    const categoriesList = document.getElementById('categories-list');

    // Check for existing results on load
    chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
        const currentTab = tabs[0];
        if (currentTab && currentTab.url) {
            // Graceful check for storage permission
            if (chrome.storage && chrome.storage.local) {
                chrome.storage.local.get([currentTab.url], function (result) {
                    if (result[currentTab.url]) {
                        displayResults(result[currentTab.url]);
                    } else {
                        showView(initialView);
                    }
                });
            } else {
                console.error("Storage permission missing or extension not reloaded.");
                showError("Extension update required. Please reload the extension in chrome://extensions.");
            }
        }
    });

    analyzeBtn.addEventListener('click', function () {
        chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
            const currentTab = tabs[0];
            if (currentTab && currentTab.url) {
                analyzeUrl(currentTab.url);
            } else {
                showError("Cannot access current tab URL.");
            }
        });
    });

    resetBtn.addEventListener('click', function () {
        showView(initialView);
        errorMsg.classList.add('hidden');
    });

    function analyzeUrl(url) {
        showView(loadingView);
        errorMsg.classList.add('hidden');

        fetch('http://localhost:8000/analyze-url', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                url: url,
                model: 'bert' // Default model
            })
        })
            .then(response => {
                if (!response.ok) {
                    throw new Error('Network response was not ok');
                }
                return response.json();
            })
            .then(data => {
                if (data.error) {
                    showError(data.error);
                    showView(initialView);
                } else {
                    displayResults(data.results);
                    // Also save to storage to sync with background
                    if (chrome.storage && chrome.storage.local) {
                        chrome.storage.local.set({ [url]: data.results });
                    }
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showError("Failed to connect to backend. Is it running on localhost:8000?");
                showView(initialView);
            });
    }

    function displayResults(results) {
        // Calculate overall risk based on highest risk category found
        let overallRisk = "Low";
        let riskClass = "risk-low";

        if (results.risks.includes("high")) {
            overallRisk = "High";
            riskClass = "risk-high";
        } else if (results.risks.includes("medium")) {
            overallRisk = "Medium";
            riskClass = "risk-medium";
        }

        riskLevelEl.textContent = overallRisk;
        riskLevelEl.className = riskClass;

        // Populate categories
        categoriesList.innerHTML = '';
        if (results.labels.length === 0) {
            const li = document.createElement('li');
            li.textContent = "No significant privacy risks detected.";
            categoriesList.appendChild(li);
        } else {
            results.labels.forEach((label, index) => {
                const li = document.createElement('li');
                const risk = results.risks[index];
                li.textContent = label;
                li.className = `risk-${risk}`;

                const riskBadge = document.createElement('span');
                riskBadge.textContent = risk.toUpperCase();
                riskBadge.style.fontSize = '10px';
                riskBadge.style.opacity = '0.7';
                li.appendChild(riskBadge);

                categoriesList.appendChild(li);
            });
        }

        showView(resultsView);
    }

    function showView(view) {
        initialView.classList.add('hidden');
        loadingView.classList.add('hidden');
        resultsView.classList.add('hidden');
        view.classList.remove('hidden');
    }

    function showError(msg) {
        errorMsg.textContent = msg;
        errorMsg.classList.remove('hidden');
    }
});
