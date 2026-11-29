// ============================================================================
// Root ErrorBoundary Component
// Prevents unhandled React render errors from producing a blank white screen.
// ============================================================================

import React, { Component, ErrorInfo, ReactNode } from 'react';

export interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  public state: ErrorBoundaryState = {
    hasError: false,
    errorMessage: ''
  };

  public static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error.message || 'An unexpected rendering error occurred.'
    };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error('[ErrorBoundary] Unhandled render error:', error, errorInfo);
  }

  private handleReset = (): void => {
    this.setState({ hasError: false, errorMessage: '' });
  };

  private handleReload = (): void => {
    window.location.reload();
  };

  public render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          style={{
            minHeight: '100vh',
            width: '100%',
            backgroundColor: 'var(--bg-0, #0C0C0B)',
            color: 'var(--text-1, #F2EEE2)',
            fontFamily: 'var(--font-ui, sans-serif)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 'var(--space-6, 24px)'
          }}
        >
          <div
            style={{
              maxWidth: '520px',
              width: '100%',
              backgroundColor: 'var(--bg-1, #131311)',
              border: '1px solid var(--danger-border, rgba(255, 120, 120, 0.35))',
              borderRadius: 'var(--radius-2, 14px)',
              padding: 'var(--space-6, 24px)',
              display: 'flex',
              flexDirection: 'column',
              gap: 'var(--space-4, 16px)'
            }}
          >
            <span
              style={{
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: 'var(--text-12, 12px)',
                color: 'var(--danger, #FF7878)',
                textTransform: 'uppercase',
                letterSpacing: '0.06em'
              }}
            >
              Application Recovery
            </span>

            <h1
              style={{
                fontFamily: 'var(--font-display, Georgia, serif)',
                fontSize: 'var(--text-32, 32px)',
                fontWeight: 400,
                lineHeight: 'var(--lh-tight, 1.15)',
                margin: 0
              }}
            >
              Something interrupted the workspace.
            </h1>

            <p
              style={{
                fontSize: 'var(--text-14, 14px)',
                color: 'var(--text-2, #B3AE9F)',
                lineHeight: 'var(--lh-normal, 1.45)',
                margin: 0
              }}
            >
              {this.state.errorMessage}
            </p>

            <div style={{ display: 'flex', gap: 'var(--space-3, 12px)', marginTop: 'var(--space-2, 8px)' }}>
              <button
                type="button"
                onClick={this.handleReload}
                aria-label="Reload application"
                style={{
                  backgroundColor: 'var(--accent, #D6FF3F)',
                  color: 'var(--accent-ink, #0C0C0B)',
                  border: 'none',
                  borderRadius: 'var(--radius-1, 6px)',
                  padding: '8px 16px',
                  fontFamily: 'var(--font-ui, sans-serif)',
                  fontSize: 'var(--text-13, 13px)',
                  fontWeight: 600,
                  cursor: 'pointer'
                }}
              >
                Reload application
              </button>

              <button
                type="button"
                onClick={this.handleReset}
                aria-label="Try rendering again"
                style={{
                  backgroundColor: 'transparent',
                  color: 'var(--text-1, #F2EEE2)',
                  border: '1px solid var(--line-strong, rgba(242, 238, 226, 0.22))',
                  borderRadius: 'var(--radius-1, 6px)',
                  padding: '8px 16px',
                  fontFamily: 'var(--font-ui, sans-serif)',
                  fontSize: 'var(--text-13, 13px)',
                  cursor: 'pointer'
                }}
              >
                Try again
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
