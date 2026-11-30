// ============================================================================
// Store Unit Tests
// Follows: vitest-skill, zustand-store-ts
// ============================================================================

import { describe, it, expect, beforeEach, vi } from 'vitest';
import { useNotebookStore } from '../store/notebookStore';
import { useUiPrefsStore } from '../store/uiPrefsStore';
import { apiClient } from '../api/client';
import { asMessageId, asNotebookId, asSourceId } from '../types';

describe('useNotebookStore', () => {
  beforeEach(() => {
    useNotebookStore.setState({
      notebooks: [],
      activeNotebookId: null,
      sources: [],
      messages: [],
      artifacts: [],
      notes: [],
      isStreaming: false,
      streamingContent: '',
      streamingCitations: []
    });
  });

  it('accumulates streaming tokens correctly', () => {
    const store = useNotebookStore.getState();

    store.appendStreamingToken('First token. ');
    expect(useNotebookStore.getState().streamingContent).toBe('First token. ');

    store.appendStreamingToken('Second token.');
    expect(useNotebookStore.getState().streamingContent).toBe('First token. Second token.');
  });

  it('deduplicates streaming citations by marker number', () => {
    const store = useNotebookStore.getState();

    store.addStreamingCitation({
      kind: 'chunk',
      marker: 1,
      sourceId: asSourceId('src_1'),
      sourceTitle: 'Paper 1'
    });

    store.addStreamingCitation({
      kind: 'chunk',
      marker: 1,
      sourceId: asSourceId('src_1'),
      sourceTitle: 'Duplicate Paper 1'
    });

    store.addStreamingCitation({
      kind: 'chunk',
      marker: 2,
      sourceId: asSourceId('src_2'),
      sourceTitle: 'Paper 2'
    });

    const citations = useNotebookStore.getState().streamingCitations;
    expect(citations).toHaveLength(2);
    expect(citations[0].marker).toBe(1);
    expect(citations[1].marker).toBe(2);
  });

  it('finalizes streaming message and resets streaming state', () => {
    const store = useNotebookStore.getState();

    store.appendStreamingToken('Full answer text.');
    store.addStreamingCitation({
      kind: 'chunk',
      marker: 1,
      sourceId: asSourceId('src_1'),
      sourceTitle: 'Source'
    });

    const msgId = asMessageId('msg_final_1');
    store.finalizeStreamingMessage(msgId);

    const state = useNotebookStore.getState();
    expect(state.isStreaming).toBe(false);
    expect(state.streamingContent).toBe('');
    expect(state.streamingCitations).toEqual([]);
    expect(state.messages).toHaveLength(1);
    expect(state.messages[0].id).toBe(msgId);
    expect(state.messages[0].content).toBe('Full answer text.');
  });

  it('preserves partial streamingContent and surfaces error state on stream error event', async () => {
    useNotebookStore.setState({ activeNotebookId: asNotebookId('nb_1') });
    const spy = vi.spyOn(apiClient, 'streamChat').mockImplementation(async (_nbId, _query, opts) => {
      opts.onEvent({ type: 'token', text: 'Partial grounded answer' });
      opts.onEvent({
        type: 'error',
        code: 'LLM_TIMEOUT',
        message: 'Upstream model timed out',
        retryable: true
      });
    });

    await useNotebookStore.getState().sendMessage('Explain cellular respiration');
    spy.mockRestore();

    const state = useNotebookStore.getState();
    expect(state.isStreaming).toBe(false);
    expect(state.streamingContent).toBe('');
    expect(state.chatState.status).toBe('error');
    if (state.chatState.status === 'error') {
      expect(state.chatState.error.message).toBe('Upstream model timed out');
    }
    expect(state.messages).toHaveLength(2);
    expect(state.messages[1].role).toBe('assistant');
    expect(state.messages[1].isPartial).toBe(true);
    expect(state.messages[1].content).toContain('Partial grounded answer');
    expect(state.messages[1].content).toContain('Upstream model timed out');
  });

  it('preserves partial streamingContent and surfaces error state when streamChat throws', async () => {
    useNotebookStore.setState({ activeNotebookId: asNotebookId('nb_1') });
    const spy = vi.spyOn(apiClient, 'streamChat').mockImplementation(async (_nbId, _query, opts) => {
      opts.onEvent({ type: 'token', text: 'Partial before network drop' });
      throw new Error('Network connection reset');
    });

    await useNotebookStore.getState().sendMessage('Explain ATP');
    spy.mockRestore();

    const state = useNotebookStore.getState();
    expect(state.isStreaming).toBe(false);
    expect(state.streamingContent).toBe('');
    expect(state.chatState.status).toBe('error');
    if (state.chatState.status === 'error') {
      expect(state.chatState.error.message).toBe('Network connection reset');
    }
    expect(state.messages).toHaveLength(2);
    expect(state.messages[1].isPartial).toBe(true);
    expect(state.messages[1].content).toContain('Partial before network drop');
  });

  it('replaces stale nb_default activeNotebookId with valid backend notebook on fetchNotebooks', async () => {
    const validId = asNotebookId('nb_server_real');
    useNotebookStore.setState({ activeNotebookId: asNotebookId('nb_default') });

    const nbSpy = vi.spyOn(apiClient, 'getNotebooks').mockResolvedValue([
      {
        id: validId,
        title: 'My Research Notebook',
        created_at: '2026-11-30T00:00:00Z',
        updated_at: '2026-11-30T00:00:00Z',
        source_count: 0,
        note_count: 0
      }
    ]);
    const srcSpy = vi.spyOn(apiClient, 'getSources').mockResolvedValue([]);
    const thrSpy = vi.spyOn(apiClient, 'getChatThreads').mockResolvedValue([]);
    const noteSpy = vi.spyOn(apiClient, 'getNotes').mockResolvedValue([]);
    const artSpy = vi.spyOn(apiClient, 'getStudioArtifacts').mockResolvedValue([]);

    await useNotebookStore.getState().fetchNotebooks();

    nbSpy.mockRestore();
    srcSpy.mockRestore();
    thrSpy.mockRestore();
    noteSpy.mockRestore();
    artSpy.mockRestore();

    expect(useNotebookStore.getState().activeNotebookId).toBe(validId);
    expect(useNotebookStore.getState().notebooks[0].title).toBe('My Research Notebook');
  });
});

describe('useUiPrefsStore migration and actions', () => {
  it('toggles theme correctly and updates document attribute', () => {
    const store = useUiPrefsStore.getState();
    store.setTheme('dark');
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');

    store.toggleTheme();
    expect(useUiPrefsStore.getState().theme).toBe('light');
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    store.toggleTheme();
    expect(useUiPrefsStore.getState().theme).toBe('dark');
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  });

  it('toggles collapsible panes', () => {
    const store = useUiPrefsStore.getState();
    expect(store.sourcesCollapsed).toBe(false);

    store.toggleSourcesCollapsed();
    expect(useUiPrefsStore.getState().sourcesCollapsed).toBe(true);

    store.toggleStudioCollapsed();
    expect(useUiPrefsStore.getState().studioCollapsed).toBe(true);
  });

  it('toggles userMode between simple and scholar', () => {
    const store = useUiPrefsStore.getState();
    store.setUserMode('simple');
    expect(useUiPrefsStore.getState().userMode).toBe('simple');

    store.toggleUserMode();
    expect(useUiPrefsStore.getState().userMode).toBe('scholar');

    store.toggleUserMode();
    expect(useUiPrefsStore.getState().userMode).toBe('simple');
  });

  it('handles PWA install prompt state', async () => {
    const store = useUiPrefsStore.getState();
    expect(store.isInstallable).toBe(false);

    let promptCalled = false;
    const fakePromptEvent = {
      prompt: () => {
        promptCalled = true;
      },
      userChoice: Promise.resolve({ outcome: 'accepted' })
    };

    store.setInstallPromptEvent(fakePromptEvent);
    expect(useUiPrefsStore.getState().isInstallable).toBe(true);

    const outcome = await useUiPrefsStore.getState().promptInstall();
    expect(outcome).toBe(true);
    expect(promptCalled).toBe(true);
    expect(useUiPrefsStore.getState().isInstallable).toBe(false);
  });
});
