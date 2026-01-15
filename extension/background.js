// background.js

console.log("[Background] Service worker started.");

// Listen for tab updates (page loads)
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
    if (changeInfo.status === 'complete' && tab.url && tab.url.startsWith('http')) {
        console.log(`[Background] Tab updated: ${tab.url} (ID: ${tabId})`);

        // Reset badge
        chrome.action.setBadgeText({ text: "...", tabId: tabId });
        chrome.action.setBadgeBackgroundColor({ color: "#888", tabId: tabId });

        // Analyze the URL
        analyzeUrl(tab.url, tabId);
    }
});

async function analyzeUrl(url, tabId) {
    try {
        console.log(`Analyzing ${url}...`);
        const response = await fetch('http://localhost:8000/analyze-url', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url: url, model: 'bert' })
        });

        if (!response.ok) throw new Error('Network response was not ok');

        const data = await response.json();

        if (data.error) {
            console.warn("Analysis error:", data.error);
            chrome.action.setBadgeText({ text: "ERR", tabId: tabId });
            chrome.action.setBadgeBackgroundColor({ color: "#000", tabId: tabId });
            return;
        }

        // Store results for popup
        const results = data.results;
        chrome.storage.local.set({ [url]: results });

        // Update badge based on risk
        updateBadge(results, tabId);

    } catch (error) {
        console.error('Analysis failed:', error);
        chrome.action.setBadgeText({ text: "OFF", tabId: tabId });
        chrome.action.setBadgeBackgroundColor({ color: "#ccc", tabId: tabId });
    }
}

function updateBadge(results, tabId) {
    let riskText = "LOW";
    let color = "#4CAF50"; // Green

    if (results.risks.includes("high")) {
        riskText = "HIGH";
        color = "#f44336"; // Red
    } else if (results.risks.includes("medium")) {
        riskText = "MED";
        color = "#ff9800"; // Orange
    }

    chrome.action.setBadgeText({ text: riskText, tabId: tabId });
    chrome.action.setBadgeBackgroundColor({ color: color, tabId: tabId });
}
