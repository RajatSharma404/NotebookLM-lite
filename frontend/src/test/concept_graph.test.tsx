import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { ConceptGraph } from '../components/ConceptGraph';
import { Source, Note, asSourceId, asNoteId, asNotebookId } from '../types';

describe('ConceptGraph Component', () => {
  const mockSources: Source[] = [
    {
      id: asSourceId('src_1'),
      notebook_id: asNotebookId('nb_1'),
      filename: 'biology_cell.pdf',
      file_type: '.pdf',
      file_size: 1024,
      token_count: 500,
      is_active: true,
      created_at: new Date().toISOString()
    },
    {
      id: asSourceId('src_2'),
      notebook_id: asNotebookId('nb_1'),
      filename: 'wikipedia_photosynthesis.web',
      file_type: 'web',
      file_size: 2048,
      token_count: 800,
      is_active: true,
      created_at: new Date().toISOString()
    }
  ];

  const mockNotes: Note[] = [
    {
      id: asNoteId('note_1'),
      notebook_id: asNotebookId('nb_1'),
      title: 'Exam Key Points',
      content: 'Remember the Calvin cycle steps.',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    }
  ];

  it('renders canvas element and floating control buttons', () => {
    const { container } = render(
      <ConceptGraph
        sources={mockSources}
        notes={mockNotes}
        notebookTitle="Biology 101"
      />
    );

    const canvas = container.querySelector('canvas');
    expect(canvas).toBeInTheDocument();

    expect(screen.getByRole('button', { name: 'Zoom in' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Zoom out' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reset view' })).toBeInTheDocument();
    const pauseBtn = screen.getByRole('button', { name: 'Pause layout' });
    expect(pauseBtn).toBeInTheDocument();
    fireEvent.click(pauseBtn);
    expect(screen.getByRole('button', { name: 'Resume layout' })).toBeInTheDocument();
  });

  it('renders the color legend for documents and notes', () => {
    render(
      <ConceptGraph
        sources={mockSources}
        notes={mockNotes}
        notebookTitle="Biology 101"
      />
    );

    expect(screen.getByText('Notebook')).toBeInTheDocument();
    expect(screen.getByText('Web')).toBeInTheDocument();
    expect(screen.getByText('YouTube')).toBeInTheDocument();
    expect(screen.getByText('PDF')).toBeInTheDocument();
    expect(screen.getByText('Notes')).toBeInTheDocument();
  });
});
