// Background Service Worker for NotebookLM Web Clipper

chrome.runtime.onInstalled.addListener(() => {
  console.log('NotebookLM Web Clipper installed successfully.');
  // Initialize default API URL
  chrome.storage.sync.get(['apiUrl'], (result) => {
    if (!result.apiUrl) {
      chrome.storage.sync.set({ apiUrl: 'http://localhost:8000' });
    }
  });
});
