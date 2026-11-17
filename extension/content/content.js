// Content Script for NotebookLM Web Clipper

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'GET_PAGE_DATA') {
    const selectedText = window.getSelection() ? window.getSelection().toString().trim() : '';
    const pageTitle = document.title || '';
    const pageUrl = window.location.href;
    
    // Check if YouTube
    const isYouTube = window.location.hostname.includes('youtube.com') || window.location.hostname.includes('youtu.be');

    sendResponse({
      title: pageTitle,
      url: pageUrl,
      selection: selectedText,
      isYouTube: isYouTube
    });
  }
  return true;
});
