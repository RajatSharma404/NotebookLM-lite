// NotebookLM Web Clipper - Popup Script

document.addEventListener('DOMContentLoaded', async () => {
  const selectNotebook = document.getElementById('selectNotebook');
  const inputTitle = document.getElementById('inputTitle');
  const btnClip = document.getElementById('btnClip');
  const clipBtnText = document.getElementById('clipBtnText');
  const clipBtnSpinner = document.getElementById('clipBtnSpinner');
  const statusAlert = document.getElementById('statusAlert');
  const btnSettings = document.getElementById('btnSettings');
  const settingsPanel = document.getElementById('settingsPanel');
  const inputApiUrl = document.getElementById('inputApiUrl');
  const btnSaveSettings = document.getElementById('btnSaveSettings');
  const selectionModeContainer = document.getElementById('selectionModeContainer');
  const selectionPreview = document.getElementById('selectionPreview');
  const labelUrlMode = document.getElementById('labelUrlMode');
  const successPanel = document.getElementById('successPanel');
  const successMessage = document.getElementById('successMessage');
  const btnOpenNotebook = document.getElementById('btnOpenNotebook');

  let currentApiUrl = 'http://localhost:8000';
  let activeTab = null;
  let pageData = { title: '', url: '', selection: '', isYouTube: false };

  // 1. Load Settings
  const stored = await chrome.storage.sync.get(['apiUrl', 'lastNotebookId']);
  if (stored.apiUrl) {
    currentApiUrl = stored.apiUrl;
  }
  inputApiUrl.value = currentApiUrl;

  // Toggle settings
  btnSettings.addEventListener('click', () => {
    settingsPanel.classList.toggle('hidden');
  });

  btnSaveSettings.addEventListener('click', async () => {
    const val = inputApiUrl.value.trim().replace(/\/+$/, '');
    if (val) {
      currentApiUrl = val;
      await chrome.storage.sync.set({ apiUrl: val });
      settingsPanel.classList.add('hidden');
      showAlert('API URL saved', 'info');
      await loadNotebooks();
    }
  });

  function showAlert(msg, type = 'error') {
    statusAlert.textContent = msg;
    statusAlert.className = `alert ${type}`;
    statusAlert.classList.remove('hidden');
  }

  function hideAlert() {
    statusAlert.classList.add('hidden');
  }

  // 2. Query Active Tab
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    activeTab = tab;
    if (activeTab) {
      pageData.url = activeTab.url || '';
      pageData.title = activeTab.title || '';
      inputTitle.value = pageData.title;

      // Ask content script for selection
      try {
        const response = await chrome.tabs.sendMessage(activeTab.id, { action: 'GET_PAGE_DATA' });
        if (response) {
          pageData = { ...pageData, ...response };
          inputTitle.value = pageData.title || activeTab.title;
        }
      } catch {
        // Content script might not be injected on restricted pages (e.g. chrome://)
      }

      // If YouTube
      if (pageData.url.includes('youtube.com') || pageData.url.includes('youtu.be')) {
        pageData.isYouTube = true;
        labelUrlMode.textContent = '🎥 YouTube Video Transcript';
      }

      // If selection exists, show preview
      if (pageData.selection) {
        selectionModeContainer.classList.remove('hidden');
        selectionPreview.textContent = `"${pageData.selection.slice(0, 140)}${pageData.selection.length > 140 ? '...' : ''}"`;
        selectionPreview.classList.remove('hidden');
        const selRadio = document.querySelector('input[name="clipMode"][value="selection"]');
        if (selRadio) selRadio.checked = true;
      } else {
        selectionPreview.classList.add('hidden');
      }
    }
  } catch (err) {
    console.error('Failed to get tab info:', err);
  }

  // 3. Load Notebooks from API
  async function loadNotebooks() {
    hideAlert();
    selectNotebook.innerHTML = '<option value="">Loading notebooks...</option>';
    try {
      const res = await fetch(`${currentApiUrl}/api/notebooks`);
      if (!res.ok) {
        throw new Error(`Server returned ${res.status}`);
      }
      const notebooks = await res.json();
      selectNotebook.innerHTML = '';
      if (!notebooks || notebooks.length === 0) {
        selectNotebook.innerHTML = '<option value="">No notebooks found. Create one first!</option>';
        btnClip.disabled = true;
        return;
      }

      btnClip.disabled = false;
      notebooks.forEach((nb) => {
        const opt = document.createElement('option');
        opt.value = nb.id;
        opt.textContent = `${nb.title} (${nb.source_count || 0} sources)`;
        selectNotebook.appendChild(opt);
      });

      if (stored.lastNotebookId && notebooks.some((n) => n.id === stored.lastNotebookId)) {
        selectNotebook.value = stored.lastNotebookId;
      }
    } catch (err) {
      showAlert(`Cannot connect to NotebookLM at ${currentApiUrl}. Ensure the server is running.`, 'error');
      selectNotebook.innerHTML = '<option value="">Connection error</option>';
      btnClip.disabled = true;
    }
  }

  await loadNotebooks();

  // 4. Handle Clip Click
  btnClip.addEventListener('click', async () => {
    const notebookId = selectNotebook.value;
    if (!notebookId) {
      showAlert('Please select a notebook first.');
      return;
    }

    const title = inputTitle.value.trim() || pageData.title || 'Clipped Source';
    const clipMode = document.querySelector('input[name="clipMode"]:checked').value;

    btnClip.disabled = true;
    clipBtnText.textContent = 'Clipping...';
    clipBtnSpinner.classList.remove('hidden');
    hideAlert();

    try {
      let endpoint = '';
      let payload = {};

      if (clipMode === 'selection' && pageData.selection) {
        endpoint = `${currentApiUrl}/api/notebooks/${notebookId}/sources/paste`;
        payload = {
          title: `Selection: ${title}`,
          content: `${pageData.selection}\n\n*Source: ${pageData.url}*`
        };
      } else if (pageData.isYouTube) {
        endpoint = `${currentApiUrl}/api/notebooks/${notebookId}/sources/youtube`;
        payload = {
          url: pageData.url,
          title: title
        };
      } else {
        endpoint = `${currentApiUrl}/api/notebooks/${notebookId}/sources/url`;
        payload = {
          url: pageData.url,
          title: title
        };
      }

      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.detail || `Server returned ${res.status}`);
      }

      await chrome.storage.sync.set({ lastNotebookId: notebookId });

      // Show success
      document.querySelector('.content').classList.add('hidden');
      successPanel.classList.remove('hidden');
      successMessage.textContent = `"${title}" was saved to your notebook.`;
    } catch (err) {
      showAlert(err.message || 'Failed to clip page.');
    } finally {
      btnClip.disabled = false;
      clipBtnText.textContent = 'Clip to Notebook';
      clipBtnSpinner.classList.add('hidden');
    }
  });

  // 5. Open Notebook button
  btnOpenNotebook.addEventListener('click', () => {
    chrome.tabs.create({ url: currentApiUrl });
  });
});
