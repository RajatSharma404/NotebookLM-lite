// ============================================================================
// QuizViewer Component: Interactive Practice Assessment with Grounded Feedback
// Follows: notebooklm-design-system, frontend-ui-dark-ts, emil-design-eng
// ============================================================================

import React, { useState } from 'react';
import { QuizQuestion } from '../types';
import { CheckCircle2, XCircle, HelpCircle, RotateCw, Award, ChevronRight } from 'lucide-react';
import { Button } from './ui/Button';

export interface QuizViewerProps {
  questions: QuizQuestion[];
  title?: string;
}

export function QuizViewer({ questions, title = 'Interactive Practice Quiz' }: QuizViewerProps) {
  const [userAnswers, setUserAnswers] = useState<Record<number, number>>({});

  const handleSelectOption = (questionIndex: number, optionIndex: number) => {
    if (userAnswers[questionIndex] !== undefined) return; // locked once answered
    setUserAnswers((prev) => ({ ...prev, [questionIndex]: optionIndex }));
  };

  const handleReset = () => {
    setUserAnswers({});
  };

  const answeredCount = Object.keys(userAnswers).length;
  const correctCount = Object.entries(userAnswers).filter(
    ([qIdx, optIdx]) => questions[Number(qIdx)]?.correct_index === optIdx
  ).length;

  const scorePercent = answeredCount > 0 ? Math.round((correctCount / answeredCount) * 100) : 0;

  if (!questions || questions.length === 0) {
    return (
      <div style={{ padding: 'var(--space-6)', textAlign: 'center', color: 'var(--text-3)' }}>
        No quiz questions available.
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)', width: '100%', maxWidth: '680px', margin: '0 auto' }}>
      {/* Quiz Header & Live Score Tally */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: 'var(--space-3) var(--space-4)',
          backgroundColor: 'var(--bg-1)',
          borderRadius: 'var(--radius-1)',
          border: '1px solid var(--line)'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
          <Award size={16} style={{ color: 'var(--accent)' }} />
          <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-1)' }}>
            Score: {correctCount} / {questions.length} ({scorePercent}%)
          </span>
          <span className="font-mono" style={{ fontSize: '11px', color: 'var(--text-3)' }}>
            • {answeredCount} of {questions.length} answered
          </span>
        </div>

        {answeredCount > 0 && (
          <Button size="sm" variant="ghost" onClick={handleReset} leftIcon={<RotateCw size={12} />}>
            Reset
          </Button>
        )}
      </div>

      {/* Question List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
        {questions.map((q, qIdx) => {
          const selectedOption = userAnswers[qIdx];
          const isAnswered = selectedOption !== undefined;
          const isCorrect = isAnswered && selectedOption === q.correct_index;

          return (
            <div
              key={q.id || qIdx}
              style={{
                backgroundColor: 'var(--bg-1)',
                border: `1px solid ${
                  isAnswered ? (isCorrect ? 'rgba(76, 175, 80, 0.4)' : 'rgba(229, 115, 115, 0.4)') : 'var(--line)'
                }`,
                borderRadius: 'var(--radius-2)',
                padding: 'var(--space-5)',
                display: 'flex',
                flexDirection: 'column',
                gap: 'var(--space-3)',
                transition: 'border-color var(--dur-2) var(--ease-out)'
              }}
            >
              {/* Question Header */}
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 'var(--space-3)' }}>
                <span
                  className="font-mono"
                  style={{
                    fontSize: '11px',
                    fontWeight: 700,
                    color: 'var(--accent-text)',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    backgroundColor: 'var(--bg-2)',
                    border: '1px solid var(--line)'
                  }}
                >
                  Q{qIdx + 1}
                </span>

                <h3
                  style={{
                    fontFamily: 'var(--font-ui)',
                    fontSize: '15px',
                    fontWeight: 600,
                    color: 'var(--text-1)',
                    lineHeight: 1.45,
                    flex: 1
                  }}
                >
                  {q.question}
                </h3>
              </div>

              {/* Options */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)', marginTop: 'var(--space-1)' }}>
                {q.options.map((opt, optIdx) => {
                  const isSelected = selectedOption === optIdx;
                  const isThisCorrect = optIdx === q.correct_index;

                  let borderColor = 'var(--line)';
                  let bgColor = 'var(--bg-0)';
                  let textColor = 'var(--text-1)';

                  if (isAnswered) {
                    if (isThisCorrect) {
                      borderColor = '#4CAF50';
                      bgColor = 'rgba(76, 175, 80, 0.1)';
                      textColor = '#81C784';
                    } else if (isSelected && !isThisCorrect) {
                      borderColor = '#E57373';
                      bgColor = 'rgba(229, 115, 115, 0.1)';
                      textColor = '#E57373';
                    } else {
                      textColor = 'var(--text-3)';
                    }
                  }

                  return (
                    <button
                      key={optIdx}
                      type="button"
                      disabled={isAnswered}
                      onClick={() => handleSelectOption(qIdx, optIdx)}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '10px 14px',
                        borderRadius: 'var(--radius-1)',
                        border: `1px solid ${borderColor}`,
                        backgroundColor: bgColor,
                        color: textColor,
                        textAlign: 'left',
                        cursor: isAnswered ? 'default' : 'pointer',
                        fontSize: '13px',
                        transition: 'all var(--dur-1) var(--ease-out)'
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                        <span
                          className="font-mono"
                          style={{
                            fontSize: '11px',
                            fontWeight: 600,
                            color: 'var(--text-3)',
                            width: '18px'
                          }}
                        >
                          {String.fromCharCode(65 + optIdx)}.
                        </span>
                        <span>{opt}</span>
                      </div>

                      {isAnswered && (
                        <span>
                          {isThisCorrect ? (
                            <CheckCircle2 size={16} style={{ color: '#4CAF50' }} />
                          ) : isSelected ? (
                            <XCircle size={16} style={{ color: '#E57373' }} />
                          ) : null}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>

              {/* Grounded Explanation Box (revealed upon selection) */}
              {isAnswered && (
                <div
                  style={{
                    marginTop: 'var(--space-2)',
                    padding: 'var(--space-3) var(--space-4)',
                    borderRadius: 'var(--radius-1)',
                    backgroundColor: 'var(--bg-2)',
                    border: '1px solid var(--line)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '6px'
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <HelpCircle size={13} style={{ color: isCorrect ? '#4CAF50' : 'var(--accent)' }} />
                    <span className="font-mono" style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-1)', textTransform: 'uppercase' }}>
                      {isCorrect ? 'Correct Explanation' : 'Explanation & Evidence'}
                    </span>
                  </div>

                  <p style={{ fontSize: '13px', color: 'var(--text-2)', lineHeight: 1.5 }}>
                    {q.explanation}
                  </p>

                  {q.source_quote && (
                    <blockquote
                      style={{
                        margin: '4px 0 0 0',
                        paddingLeft: '10px',
                        borderLeft: '2px solid var(--accent)',
                        fontSize: '12px',
                        fontStyle: 'italic',
                        color: 'var(--text-3)'
                      }}
                    >
                      "{q.source_quote}"
                    </blockquote>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default QuizViewer;
