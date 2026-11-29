// ============================================================================
// ChatPanel Component (Phase 4)
// Follows: notebooklm-design-system, design-taste-frontend, emil-design-eng
// ============================================================================

import React, { useRef, useEffect } from 'react';
import { useNotebookStore } from '../store/notebookStore';
import { useUiPrefsStore } from '../store/uiPrefsStore';
import { MessageList } from './MessageList';
import { Composer } from './Composer';
import { ErrorState } from './ui/ErrorState';
import { useOptionalToast } from './ui/Toast';
import { formatTokens } from '../utils/text';
import { ArrowUpRight, Sparkles, Dna, Cpu, Landmark } from 'lucide-react';

export const RESEARCH_STARTERS_SCHOLAR = [
  {
    index: '01',
    prompt: 'What are the foundational claims and core methodologies in these sources?'
  },
  {
    index: '02',
    prompt: 'Synthesize cross-cutting insights and reconcile contradictions across the papers.'
  },
  {
    index: '03',
    prompt: 'Derive key mathematical equations and technical definitions step by step.'
  },
  {
    index: '04',
    prompt: 'Outline actionable takeaways, architectural invariants, and next steps.'
  }
];

export const RESEARCH_STARTERS_SIMPLE = [
  {
    index: '01',
    prompt: 'What are the most important ideas and key takeaways in simple terms?'
  },
  {
    index: '02',
    prompt: 'Explain the main concepts and define any difficult terms step by step.'
  },
  {
    index: '03',
    prompt: 'Summarize the core story, arguments, and conclusions of these notes.'
  },
  {
    index: '04',
    prompt: 'What are practical questions or quizzes I should test myself on?'
  }
];

export const RESEARCH_STARTERS = RESEARCH_STARTERS_SCHOLAR;

export function ChatPanel() {
  const {
    sources,
    messages,
    isStreaming,
    streamingContent,
    streamingCitations,
    chatState,
    sendMessage,
    abortStream,
    createNote,
    loadSampleNotebook
  } = useNotebookStore();

  const { userMode } = useUiPrefsStore();
  const toast = useOptionalToast();
  const showToast = toast?.showToast;

  const scrollContainerRef = useRef<HTMLDivElement>(null);

  const activeSources = sources.filter((s) => s.is_active);
  const totalTokens = activeSources.reduce((acc, s) => acc + s.token_count, 0);

  // Surface chat streaming/history errors via toast notification
  useEffect(() => {
    if (chatState.status === 'error' && showToast) {
      showToast({
        message: chatState.error.message,
        durationMs: 5000
      });
    }
  }, [chatState, showToast]);

  // Auto-scroll on new tokens or messages
  useEffect(() => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollTop = scrollContainerRef.current.scrollHeight;
    }
  }, [messages, streamingContent, chatState]);

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        width: '100%',
        backgroundColor: 'var(--bg-0)',
        position: 'relative',
        overflow: 'hidden'
      }}
    >
      {/* Scrollable Reading Column Container */}
      <div
        ref={scrollContainerRef}
        style={{
          flex: 1,
          overflowY: 'auto',
          display: 'flex',
          flexDirection: 'column',
          position: 'relative'
        }}
      >
        {messages.length === 0 && !isStreaming ? (
          /* ================================================================
             Scholarly Empty State (Left-aligned, ~30% from top, ~720px column)
             ================================================================ */
          <div
            className="dot-grid-bg"
            style={{
              width: '100%',
              maxWidth: '720px',
              margin: '0 auto',
              padding: '12vh var(--space-4) var(--space-8) var(--space-4)',
              display: 'flex',
              flexDirection: 'column'
            }}
          >
            {/* Live State Driven Mono Eyebrow */}
            <span
              className="font-mono"
              style={{
                fontSize: '11px',
                color: 'var(--accent-text)',
                textTransform: 'uppercase',
                letterSpacing: '0.08em',
                marginBottom: 'var(--space-2)'
              }}
            >
              {activeSources.length === 0
                ? 'GET STARTED / EXPLORE'
                : userMode === 'simple'
                ? `GROUNDED • ${activeSources.length} ${activeSources.length === 1 ? 'SOURCE' : 'SOURCES'} ACTIVE`
                : `GROUNDED / ${activeSources.length} ${activeSources.length === 1 ? 'SOURCE' : 'SOURCES'} / ${formatTokens(totalTokens)} TOKENS`}
            </span>

            {/* Serif 56px Heading */}
            <h1
              style={{
                fontFamily: 'var(--font-display)',
                fontSize: 'clamp(36px, 5vw, 56px)',
                lineHeight: '1.08',
                fontWeight: 400,
                color: 'var(--text-1)',
                letterSpacing: '-0.02em',
                marginBottom: 'var(--space-3)'
              }}
            >
              {activeSources.length === 0 ? 'Start your research.' : 'Ask your sources.'}
            </h1>

            {/* Plain Subline */}
            <p
              style={{
                fontSize: 'var(--text-16)',
                color: 'var(--text-2)',
                lineHeight: 'var(--lh-normal)',
                marginBottom: 'var(--space-6)',
                maxWidth: '560px'
              }}
            >
              {activeSources.length === 0
                ? 'Upload notes or documents on the left dock, or launch one of our rich interactive sample notebooks to explore instantly.'
                : 'Synthesize insights, verify claims with inline citations, and generate study artifacts across your research notebook.'}
            </p>

            {activeSources.length === 0 ? (
              /* Starter Sample Notebook Cards */
              <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)', marginBottom: 'var(--space-6)' }}>
                <div className="font-mono" style={{ fontSize: '11px', color: 'var(--text-3)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Explore 1-Click Starter Notebooks
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 'var(--space-3)' }}>
                  <button
                    type="button"
                    onClick={() => loadSampleNotebook('biology-dna')}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '6px',
                      padding: '14px 16px',
                      borderRadius: 'var(--radius-1)',
                      backgroundColor: 'var(--bg-1)',
                      border: '1px solid var(--line)',
                      textAlign: 'left',
                      cursor: 'pointer',
                      transition: 'border-color var(--dur-1) var(--ease-out), transform var(--dur-1) var(--ease-out)'
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.borderColor = 'var(--accent)';
                      e.currentTarget.style.transform = 'translateY(-2px)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.borderColor = 'var(--line)';
                      e.currentTarget.style.transform = 'translateY(0)';
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Dna size={16} style={{ color: 'var(--accent)' }} />
                      <span className="font-mono" style={{ fontSize: '11px', color: 'var(--accent)', fontWeight: 600 }}>BIOLOGY</span>
                    </div>
                    <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-1)' }}>Cellular & DNA</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-2)', lineHeight: 1.4 }}>ATP synthesis, Glycolysis, and DNA base pairing with citations.</div>
                  </button>

                  <button
                    type="button"
                    onClick={() => loadSampleNotebook('ai-transformers')}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '6px',
                      padding: '14px 16px',
                      borderRadius: 'var(--radius-1)',
                      backgroundColor: 'var(--bg-1)',
                      border: '1px solid var(--line)',
                      textAlign: 'left',
                      cursor: 'pointer',
                      transition: 'border-color var(--dur-1) var(--ease-out), transform var(--dur-1) var(--ease-out)'
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.borderColor = 'var(--accent)';
                      e.currentTarget.style.transform = 'translateY(-2px)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.borderColor = 'var(--line)';
                      e.currentTarget.style.transform = 'translateY(0)';
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Cpu size={16} style={{ color: 'var(--accent)' }} />
                      <span className="font-mono" style={{ fontSize: '11px', color: 'var(--accent)', fontWeight: 600 }}>TECH & AI</span>
                    </div>
                    <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-1)' }}>Transformers</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-2)', lineHeight: 1.4 }}>Self-attention, Q-K-V equations, and LLM scaling laws.</div>
                  </button>

                  <button
                    type="button"
                    onClick={() => loadSampleNotebook('world-history')}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '6px',
                      padding: '14px 16px',
                      borderRadius: 'var(--radius-1)',
                      backgroundColor: 'var(--bg-1)',
                      border: '1px solid var(--line)',
                      textAlign: 'left',
                      cursor: 'pointer',
                      transition: 'border-color var(--dur-1) var(--ease-out), transform var(--dur-1) var(--ease-out)'
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.borderColor = 'var(--accent)';
                      e.currentTarget.style.transform = 'translateY(-2px)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.borderColor = 'var(--line)';
                      e.currentTarget.style.transform = 'translateY(0)';
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Landmark size={16} style={{ color: 'var(--accent)' }} />
                      <span className="font-mono" style={{ fontSize: '11px', color: 'var(--accent)', fontWeight: 600 }}>HISTORY</span>
                    </div>
                    <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-1)' }}>Industrial Era</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-2)', lineHeight: 1.4 }}>The steam revolution, mechanization, and labor movements.</div>
                  </button>
                </div>
              </div>
            ) : null}

            {/* Suggestion Rows */}
            <div
              style={{
                display: 'flex',
                flexDirection: 'column',
                borderTop: '1px solid var(--line)',
                borderBottom: '1px solid var(--line)'
              }}
            >
              {(userMode === 'simple' ? RESEARCH_STARTERS_SIMPLE : RESEARCH_STARTERS_SCHOLAR).map((item) => (
                <button
                  key={item.index}
                  type="button"
                  onClick={() => sendMessage(item.prompt)}
                  className="research-suggestion-row"
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 'var(--space-4)',
                    padding: 'var(--space-4) 0',
                    borderBottom: '1px solid var(--line)',
                    background: 'none',
                    borderLeft: 'none',
                    borderRight: 'none',
                    borderTop: 'none',
                    textAlign: 'left',
                    cursor: 'pointer',
                    transition: 'transform var(--dur-2) var(--ease-out)'
                  }}
                >
                  <span
                    className="font-mono suggestion-index"
                    style={{
                      fontSize: '12px',
                      color: 'var(--text-3)',
                      fontWeight: 600,
                      width: '24px',
                      transition: 'color var(--dur-1) var(--ease-out)'
                    }}
                  >
                    {item.index}
                  </span>

                  <span
                    className="suggestion-text"
                    style={{
                      flex: 1,
                      fontFamily: 'var(--font-ui)',
                      fontSize: 'var(--text-14)',
                      color: 'var(--text-1)',
                      lineHeight: '1.4',
                      transition: 'transform var(--dur-2) var(--ease-out)'
                    }}
                  >
                    {item.prompt}
                  </span>

                  <ArrowUpRight size={14} style={{ color: 'var(--text-3)' }} />
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* Active Message Stream History */
          <MessageList
            messages={messages}
            isStreaming={isStreaming}
            streamingContent={streamingContent}
            streamingCitations={streamingCitations}
            activeSourcesCount={activeSources.length}
            onSaveToNotes={(content) => createNote('Saved Research Note', content)}
          />
        )}

        {chatState.status === 'error' && (
          <div
            style={{
              width: '100%',
              maxWidth: '720px',
              margin: '0 auto',
              padding: '0 var(--space-4) var(--space-4) var(--space-4)'
            }}
          >
            <ErrorState
              title="Response interrupted"
              message={chatState.error.message}
            />
          </div>
        )}
      </div>

      {/* Raised Surface Composer at Bottom */}
      <Composer
        onSend={(q) => sendMessage(q)}
        onAbort={() => abortStream()}
        isStreaming={isStreaming}
        activeSourcesCount={activeSources.length}
        totalTokens={totalTokens}
      />
    </div>
  );
}

export default ChatPanel;
