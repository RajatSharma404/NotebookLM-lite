# NotebookLM Web Clipper (Browser Extension)

A lightweight browser extension (Manifest V3) that clips articles, papers, research notes, and YouTube video transcripts directly into your NotebookLM-lite notebooks.

## Features
- **1-Click Web Clipping**: Parses articles into markdown and imports them directly into your active notebook.
- **YouTube Video Transcripts**: Detects YouTube URLs and extracts timestamped transcripts and video metadata.
- **Selective Clipping**: Highlight any text on any page to clip only the selected excerpt.
- **Paper & Ink Design**: Follows the Scholarly dark theme with keyboard shortcuts and instant feedback.

## Installation in Chrome / Edge / Brave

1. Open your browser and navigate to the Extensions management page:
   - Chrome: `chrome://extensions/`
   - Edge: `edge://extensions/`
   - Brave: `brave://extensions/`
2. Enable **Developer mode** (toggle switch in the top right).
3. Click **Load unpacked**.
4. Select the `extension/` folder inside this repository.
5. The **NotebookLM Clipper** icon (✦) will appear in your browser toolbar!

## Usage
1. Start the NotebookLM-lite backend (`uvicorn api.main:app --reload`).
2. Visit any website, news article, or YouTube video.
3. Click the NotebookLM extension icon in your browser toolbar.
4. Pick your target notebook, choose whether to clip the entire page or selected text, and click **Clip to Notebook**!
