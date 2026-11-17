// ============================================================================
// FlashcardDeck Component: Interactive 3D Spaced-Repetition Active Recall
// Follows: notebooklm-design-system, frontend-ui-dark-ts, emil-design-eng
// ============================================================================

import React, { useState, useEffect, useCallback } from 'react';
import { FlashcardItem } from '../types';
import { RotateCw, Shuffle, ArrowLeft, ArrowRight, CheckCircle2, Sparkles, BookOpen } from 'lucide-react';
import { Button } from './ui/Button';
import { IconButton } from './ui/IconButton';

export interface FlashcardDeckProps {
  cards: FlashcardItem[];
  title?: string;
}

export function FlashcardDeck({ cards: initialCards, title = 'Interactive Flashcards' }: FlashcardDeckProps) {
  const [deck, setDeck] = useState<FlashcardItem[]>(initialCards);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [ratedCount, setRatedCount] = useState<Record<string, 'hard' | 'good' | 'easy'>>({});
  const [isCompleted, setIsCompleted] = useState(false);

  useEffect(() => {
    setDeck(initialCards);
    setCurrentIndex(0);
    setIsFlipped(false);
    setRatedCount({});
    setIsCompleted(false);
  }, [initialCards]);

  const currentCard = deck[currentIndex];

  const handleFlip = useCallback(() => {
    setIsFlipped((prev) => !prev);
  }, []);

  const handleNext = useCallback(() => {
    setIsFlipped(false);
    setTimeout(() => {
      if (currentIndex < deck.length - 1) {
        setCurrentIndex((i) => i + 1);
      } else {
        setIsCompleted(true);
      }
    }, 150);
  }, [currentIndex, deck.length]);

  const handlePrev = useCallback(() => {
    if (currentIndex > 0) {
      setIsFlipped(false);
      setTimeout(() => {
        setCurrentIndex((i) => i - 1);
      }, 150);
    }
  }, [currentIndex]);

  const handleRate = useCallback(
    (rating: 'hard' | 'good' | 'easy') => {
      if (!currentCard) return;
      setRatedCount((prev) => ({ ...prev, [currentCard.id]: rating }));
      handleNext();
    },
    [currentCard, handleNext]
  );

  const handleShuffle = useCallback(() => {
    setIsFlipped(false);
    const shuffled = [...deck].sort(() => Math.random() - 0.5);
    setDeck(shuffled);
    setCurrentIndex(0);
    setIsCompleted(false);
  }, [deck]);

  const handleReset = useCallback(() => {
    setIsFlipped(false);
    setCurrentIndex(0);
    setRatedCount({});
    setIsCompleted(false);
  }, []);

  // Keyboard navigation
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;

      if (e.code === 'Space' || e.key === ' ') {
        e.preventDefault();
        handleFlip();
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handlePrev();
      } else if (isFlipped) {
        if (e.key === '1') handleRate('hard');
        if (e.key === '2') handleRate('good');
        if (e.key === '3') handleRate('easy');
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleFlip, handleNext, handlePrev, handleRate, isFlipped]);

  if (!deck || deck.length === 0) {
    return (
      <div style={{ padding: 'var(--space-6)', textAlign: 'center', color: 'var(--text-3)' }}>
        No flashcards available in this deck.
      </div>
    );
  }

  // Completion View
  if (isCompleted) {
    const easyCount = Object.values(ratedCount).filter((r) => r === 'easy').length;
    const goodCount = Object.values(ratedCount).filter((r) => r === 'good').length;
    const hardCount = Object.values(ratedCount).filter((r) => r === 'hard').length;

    return (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: 'var(--space-8) var(--space-4)',
          backgroundColor: 'var(--bg-1)',
          borderRadius: 'var(--radius-2)',
          border: '1px solid var(--line)',
          textAlign: 'center',
          gap: 'var(--space-4)',
          maxWidth: '560px',
          margin: '0 auto'
        }}
      >
        <div
          style={{
            width: '48px',
            height: '48px',
            borderRadius: '50%',
            backgroundColor: 'var(--accent-muted)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'var(--accent)'
          }}
        >
          <Sparkles size={24} />
        </div>

        <h2 style={{ fontFamily: 'var(--font-display)', fontSize: '28px', color: 'var(--text-1)' }}>
          Deck Complete!
        </h2>

        <p style={{ fontSize: 'var(--text-14)', color: 'var(--text-2)', maxWidth: '360px', lineHeight: 1.5 }}>
          You reviewed all {deck.length} flashcards in this session.
        </p>

        {/* Rating Breakdown */}
        <div style={{ display: 'flex', gap: 'var(--space-3)', margin: 'var(--space-2) 0' }}>
          <div style={{ padding: '8px 14px', borderRadius: 'var(--radius-1)', backgroundColor: 'var(--bg-2)', border: '1px solid var(--line)' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-3)', textTransform: 'uppercase' }} className="font-mono">Easy</div>
            <div style={{ fontSize: '18px', fontWeight: 600, color: 'var(--accent)' }}>{easyCount}</div>
          </div>
          <div style={{ padding: '8px 14px', borderRadius: 'var(--radius-1)', backgroundColor: 'var(--bg-2)', border: '1px solid var(--line)' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-3)', textTransform: 'uppercase' }} className="font-mono">Good</div>
            <div style={{ fontSize: '18px', fontWeight: 600, color: 'var(--text-1)' }}>{goodCount}</div>
          </div>
          <div style={{ padding: '8px 14px', borderRadius: 'var(--radius-1)', backgroundColor: 'var(--bg-2)', border: '1px solid var(--line)' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-3)', textTransform: 'uppercase' }} className="font-mono">Hard</div>
            <div style={{ fontSize: '18px', fontWeight: 600, color: '#E57373' }}>{hardCount}</div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 'var(--space-3)', marginTop: 'var(--space-2)' }}>
          <Button variant="secondary" onClick={handleReset} leftIcon={<RotateCw size={13} />}>
            Review Again
          </Button>
          <Button variant="primary" onClick={handleShuffle} leftIcon={<Shuffle size={13} />}>
            Shuffle & Practice
          </Button>
        </div>
      </div>
    );
  }

  const progressPercent = Math.round(((currentIndex + 1) / deck.length) * 100);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', width: '100%', maxWidth: '640px', margin: '0 auto' }}>
      {/* Deck Header & Controls */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
          <span className="font-mono" style={{ fontSize: '11px', color: 'var(--accent-text)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Card {currentIndex + 1} of {deck.length}
          </span>
          {currentCard.tag && (
            <span
              className="font-mono"
              style={{
                fontSize: '10px',
                padding: '2px 8px',
                borderRadius: 'var(--radius-full)',
                backgroundColor: 'var(--bg-hover)',
                border: '1px solid var(--line)',
                color: 'var(--text-2)'
              }}
            >
              {currentCard.tag}
            </span>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
          <IconButton size="sm" variant="ghost" aria-label="Shuffle deck" onClick={handleShuffle} title="Shuffle deck">
            <Shuffle size={13} />
          </IconButton>
          <IconButton size="sm" variant="ghost" aria-label="Restart deck" onClick={handleReset} title="Restart deck">
            <RotateCw size={13} />
          </IconButton>
        </div>
      </div>

      {/* Progress Bar */}
      <div style={{ width: '100%', height: '3px', backgroundColor: 'var(--line)', borderRadius: '2px', overflow: 'hidden' }}>
        <div
          style={{
            width: `${progressPercent}%`,
            height: '100%',
            backgroundColor: 'var(--accent)',
            transition: 'width var(--dur-2) var(--ease-out)'
          }}
        />
      </div>

      {/* 3D Perspective Card Container */}
      <div
        style={{
          perspective: '1000px',
          width: '100%',
          minHeight: '280px',
          cursor: 'pointer',
          userSelect: 'none'
        }}
        onClick={handleFlip}
        role="button"
        tabIndex={0}
        aria-label={`Flashcard: ${isFlipped ? 'Answer revealed' : 'Question'}. Click to flip.`}
      >
        <div
          style={{
            position: 'relative',
            width: '100%',
            minHeight: '280px',
            transformStyle: 'preserve-3d',
            transition: 'transform 0.5s cubic-bezier(0.2, 0.8, 0.2, 1)',
            transform: isFlipped ? 'rotateY(180deg)' : 'rotateY(0deg)'
          }}
        >
          {/* FRONT FACE */}
          <div
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              width: '100%',
              height: '100%',
              minHeight: '280px',
              backfaceVisibility: 'hidden',
              WebkitBackfaceVisibility: 'hidden',
              backgroundColor: 'var(--bg-1)',
              border: '1px solid var(--line-strong)',
              borderRadius: 'var(--radius-2)',
              boxShadow: 'var(--shadow-raised)',
              padding: 'var(--space-6)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              boxSizing: 'border-box'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span className="font-mono" style={{ fontSize: '11px', color: 'var(--text-3)', textTransform: 'uppercase' }}>
                Question
              </span>
              <BookOpen size={14} style={{ color: 'var(--text-3)' }} />
            </div>

            <div
              style={{
                fontFamily: 'var(--font-display)',
                fontSize: '22px',
                color: 'var(--text-1)',
                lineHeight: 1.35,
                textAlign: 'center',
                padding: 'var(--space-4) 0'
              }}
            >
              {currentCard.front}
            </div>

            <div style={{ textAlign: 'center', fontSize: '11px', color: 'var(--text-3)' }} className="font-mono">
              Click or press Space to reveal answer
            </div>
          </div>

          {/* BACK FACE */}
          <div
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              width: '100%',
              height: '100%',
              minHeight: '280px',
              backfaceVisibility: 'hidden',
              WebkitBackfaceVisibility: 'hidden',
              transform: 'rotateY(180deg)',
              backgroundColor: 'var(--bg-2)',
              border: '1px solid var(--accent)',
              borderRadius: 'var(--radius-2)',
              boxShadow: '0 0 16px var(--accent-muted), var(--shadow-raised)',
              padding: 'var(--space-6)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              boxSizing: 'border-box'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span className="font-mono" style={{ fontSize: '11px', color: 'var(--accent)', textTransform: 'uppercase', fontWeight: 600 }}>
                Answer & Evidence
              </span>
              {currentCard.source_citation && (
                <span className="font-mono" style={{ fontSize: '10px', color: 'var(--text-3)' }}>
                  {currentCard.source_citation}
                </span>
              )}
            </div>

            <div
              style={{
                fontFamily: 'var(--font-ui)',
                fontSize: '15px',
                color: 'var(--text-1)',
                lineHeight: 1.6,
                padding: 'var(--space-2) 0',
                maxHeight: '160px',
                overflowY: 'auto'
              }}
            >
              {currentCard.back}
            </div>

            <div style={{ textAlign: 'center', fontSize: '11px', color: 'var(--text-3)' }} className="font-mono">
              Rate your recall below to advance
            </div>
          </div>
        </div>
      </div>

      {/* Spaced-Repetition Feedback Buttons (shown when flipped) */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 'var(--space-2)' }}>
        <IconButton size="sm" variant="ghost" aria-label="Previous card" onClick={handlePrev} disabled={currentIndex === 0}>
          <ArrowLeft size={14} />
        </IconButton>

        {isFlipped ? (
          <div style={{ display: 'flex', gap: 'var(--space-2)', flex: 1, justifyContent: 'center' }}>
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleRate('hard');
              }}
              style={{
                padding: '6px 14px',
                borderRadius: 'var(--radius-1)',
                border: '1px solid #E57373',
                backgroundColor: 'rgba(229, 115, 115, 0.1)',
                color: '#E57373',
                fontSize: '12px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
              className="font-mono"
            >
              1 Hard
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleRate('good');
              }}
              style={{
                padding: '6px 14px',
                borderRadius: 'var(--radius-1)',
                border: '1px solid var(--line-strong)',
                backgroundColor: 'var(--bg-1)',
                color: 'var(--text-1)',
                fontSize: '12px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
              className="font-mono"
            >
              2 Good
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleRate('easy');
              }}
              style={{
                padding: '6px 14px',
                borderRadius: 'var(--radius-1)',
                border: '1px solid var(--accent)',
                backgroundColor: 'var(--accent)',
                color: 'var(--accent-ink)',
                fontSize: '12px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
              className="font-mono"
            >
              3 Easy
            </button>
          </div>
        ) : (
          <div style={{ fontSize: '12px', color: 'var(--text-3)' }} className="font-mono">
            Space to flip
          </div>
        )}

        <IconButton size="sm" variant="ghost" aria-label="Next card" onClick={handleNext}>
          <ArrowRight size={14} />
        </IconButton>
      </div>
    </div>
  );
}

export default FlashcardDeck;
