// ============================================================================
// ConceptGraph Component: Interactive Knowledge Mind-Map
// Follows: 3d-web-experience, frontend-ui-dark-ts, emil-design-eng
// 60fps Canvas-based Physics Simulation for Research Documents & Notes
// ============================================================================

import React, { useRef, useEffect, useState, useCallback } from 'react';
import { Source, Note } from '../types';
import { middleEllipsis, formatTokens } from '../utils/text';
import { ZoomIn, ZoomOut, RotateCcw, Pause, Play, Sparkles } from 'lucide-react';

interface GraphNodeBase {
  id: string;
  label: string;
  sublabel?: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  color: string;
}

interface RootGraphNode extends GraphNodeBase {
  type: 'root';
  data: { title: string };
}

interface SourceGraphNode extends GraphNodeBase {
  type: 'source';
  data: Source;
}

interface NoteGraphNode extends GraphNodeBase {
  type: 'note';
  data: Note;
}

type GraphNode = RootGraphNode | SourceGraphNode | NoteGraphNode;

interface GraphLink {
  sourceId: string;
  targetId: string;
  length: number;
}

export interface ConceptGraphProps {
  sources: Source[];
  notes: Note[];
  notebookTitle?: string;
  onSelectSource?: (source: Source) => void;
  onSelectNote?: (note: Note) => void;
}

export function ConceptGraph({
  sources,
  notes,
  notebookTitle = 'Research Notebook',
  onSelectSource,
  onSelectNote
}: ConceptGraphProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  // Viewport Transformation (Pan & Zoom)
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPaused, setIsPaused] = useState(false);
  const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  // Dragging states
  const isDraggingCanvas = useRef(false);
  const draggedNode = useRef<GraphNode | null>(null);
  const dragStart = useRef({ x: 0, y: 0 });

  // Graph state refs for animation loop
  const nodesRef = useRef<GraphNode[]>([]);
  const linksRef = useRef<GraphLink[]>([]);
  const animFrameId = useRef<number | null>(null);

  // Color mapping helper
  const getSourceColor = (fileType: string) => {
    const ft = fileType.toLowerCase();
    if (ft.includes('web')) return '#4ADE80';       // Green for Web
    if (ft.includes('youtube')) return '#FF4D4D';   // Red for YouTube
    if (ft.includes('pdf')) return '#F87171';       // Light red for PDF
    if (ft.includes('doc')) return '#60A5FA';       // Blue for DOCX
    return '#A78BFA';                               // Purple for Markdown/Text
  };

  // Initialize or update graph nodes and links when data changes
  useEffect(() => {
    const nodes: GraphNode[] = [];
    const links: GraphLink[] = [];

    // 1. Root Notebook Node
    const rootNode: GraphNode = {
      id: 'root',
      type: 'root',
      label: notebookTitle,
      sublabel: `${sources.length} sources · ${notes.length} notes`,
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      radius: 28,
      color: '#D6FF3F', // Chartreuse accent
      data: { title: notebookTitle }
    };
    nodes.push(rootNode);

    // 2. Source Nodes radiating out
    const totalSources = sources.length;
    sources.forEach((s, idx) => {
      const angle = (idx / Math.max(1, totalSources)) * Math.PI * 2;
      const dist = 140 + (idx % 3) * 35;
      const sNode: GraphNode = {
        id: `src_${s.id}`,
        type: 'source',
        label: s.filename,
        sublabel: `${formatTokens(s.token_count)} · ${s.file_type.replace('.', '').toUpperCase()}`,
        x: Math.cos(angle) * dist,
        y: Math.sin(angle) * dist,
        vx: (Math.random() - 0.5) * 2,
        vy: (Math.random() - 0.5) * 2,
        radius: Math.max(14, Math.min(24, 12 + Math.sqrt(s.token_count || 100) / 4)),
        color: getSourceColor(s.file_type),
        data: s
      };
      nodes.push(sNode);

      links.push({
        sourceId: 'root',
        targetId: sNode.id,
        length: dist
      });
    });

    // 3. Note Nodes
    notes.forEach((n, idx) => {
      const angle = ((idx + 0.5) / Math.max(1, notes.length)) * Math.PI * 2;
      const dist = 180 + (idx % 2) * 40;
      const nNode: GraphNode = {
        id: `note_${n.id}`,
        type: 'note',
        label: n.title,
        sublabel: `${n.content.slice(0, 40)}...`,
        x: Math.cos(angle) * dist,
        y: Math.sin(angle) * dist,
        vx: (Math.random() - 0.5) * 2,
        vy: (Math.random() - 0.5) * 2,
        radius: 16,
        color: '#FBBF24', // Amber for Notes
        data: n
      };
      nodes.push(nNode);

      links.push({
        sourceId: 'root',
        targetId: nNode.id,
        length: dist
      });
    });

    nodesRef.current = nodes;
    linksRef.current = links;
  }, [sources, notes, notebookTitle]);

  // Main Canvas Rendering & Physics Simulation Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let frameCount = 0;

    const render = () => {
      frameCount++;
      const width = canvas.width;
      const height = canvas.height;

      // Handle High-DPI screens
      const dpr = window.devicePixelRatio || 1;
      if (canvas.width !== canvas.clientWidth * dpr || canvas.height !== canvas.clientHeight * dpr) {
        canvas.width = canvas.clientWidth * dpr;
        canvas.height = canvas.clientHeight * dpr;
      }

      ctx.save();
      ctx.clearRect(0, 0, width, height);

      // Translate to canvas center + pan offset and apply zoom
      ctx.translate(width / 2 + pan.x, height / 2 + pan.y);
      ctx.scale(zoom, zoom);

      const nodes = nodesRef.current;
      const links = linksRef.current;
      const nodeMap = new Map(nodes.map((n) => [n.id, n]));

      // Physics update if not paused
      if (!isPaused) {
        // 1. Repulsion between all nodes (Coulomb)
        for (let i = 0; i < nodes.length; i++) {
          for (let j = i + 1; j < nodes.length; j++) {
            const a = nodes[i];
            const b = nodes[j];
            const dx = b.x - a.x;
            const dy = b.y - a.y;
            const distSq = dx * dx + dy * dy || 1;
            const dist = Math.sqrt(distSq);
            if (dist < 320) {
              const force = (300 / distSq) * 12;
              const fx = (dx / dist) * force;
              const fy = (dy / dist) * force;
              if (a !== draggedNode.current && a.type !== 'root') {
                a.vx -= fx;
                a.vy -= fy;
              }
              if (b !== draggedNode.current && b.type !== 'root') {
                b.vx += fx;
                b.vy += fy;
              }
            }
          }
        }

        // 2. Spring link forces (Hooke)
        links.forEach((l) => {
          const s = nodeMap.get(l.sourceId);
          const t = nodeMap.get(l.targetId);
          if (!s || !t) return;
          const dx = t.x - s.x;
          const dy = t.y - s.y;
          const dist = Math.sqrt(dx * dx + dy * dy) || 1;
          const displacement = dist - l.length;
          const k = 0.04;
          const fx = (dx / dist) * displacement * k;
          const fy = (dy / dist) * displacement * k;

          if (t !== draggedNode.current && t.type !== 'root') {
            t.vx -= fx;
            t.vy -= fy;
          }
          if (s !== draggedNode.current && s.type !== 'root') {
            s.vx += fx;
            s.vy += fy;
          }
        });

        // 3. Velocity dampening and position update
        nodes.forEach((n) => {
          if (n === draggedNode.current) return;
          if (n.type === 'root') {
            // Keep root firmly centered
            n.x *= 0.9;
            n.y *= 0.9;
            return;
          }
          n.vx *= 0.88;
          n.vy *= 0.88;
          n.x += n.vx;
          n.y += n.vy;
        });
      }

      // Draw subtle background grid dots
      ctx.fillStyle = 'rgba(255, 255, 255, 0.04)';
      const gridSize = 40;
      const startX = Math.floor((-width / 2 - pan.x) / (gridSize * zoom)) * gridSize;
      const endX = Math.ceil((width / 2 - pan.x) / (gridSize * zoom)) * gridSize;
      const startY = Math.floor((-height / 2 - pan.y) / (gridSize * zoom)) * gridSize;
      const endY = Math.ceil((height / 2 - pan.y) / (gridSize * zoom)) * gridSize;
      for (let x = startX; x <= endX; x += gridSize) {
        for (let y = startY; y <= endY; y += gridSize) {
          ctx.fillRect(x - 0.5, y - 0.5, 1, 1);
        }
      }

      // Draw Links (hairlines with subtle pulse)
      links.forEach((l) => {
        const s = nodeMap.get(l.sourceId);
        const t = nodeMap.get(l.targetId);
        if (!s || !t) return;

        const isHighlighted =
          hoveredNode && (hoveredNode.id === s.id || hoveredNode.id === t.id);

        ctx.beginPath();
        ctx.moveTo(s.x, s.y);
        ctx.lineTo(t.x, t.y);
        ctx.strokeStyle = isHighlighted ? 'rgba(214, 255, 63, 0.6)' : 'rgba(255, 255, 255, 0.12)';
        ctx.lineWidth = isHighlighted ? 1.5 : 1;
        ctx.stroke();
      });

      // Draw Nodes
      nodes.forEach((n) => {
        const isHovered = hoveredNode?.id === n.id;
        const isSelected = selectedNode?.id === n.id;

        // Outer glow on hover or select
        if (isHovered || isSelected) {
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius + 6, 0, Math.PI * 2);
          ctx.fillStyle = isSelected ? 'rgba(214, 255, 63, 0.25)' : 'rgba(255, 255, 255, 0.12)';
          ctx.fill();
        }

        // Node Circle Body
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
        ctx.fillStyle = n.type === 'root' ? '#0C0C0B' : '#161614';
        ctx.fill();
        ctx.strokeStyle = n.color;
        ctx.lineWidth = n.type === 'root' ? 3 : 2;
        ctx.stroke();

        // Inner Glyph / Dot
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.type === 'root' ? 4 : 3, 0, Math.PI * 2);
        ctx.fillStyle = n.color;
        ctx.fill();

        // Node Label
        ctx.font = n.type === 'root' ? '600 13px system-ui' : '11px monospace';
        ctx.fillStyle = isHovered || isSelected ? '#F4F0E4' : '#C5C1B4';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        const displayLabel = n.type === 'root' ? n.label : middleEllipsis(n.label, 18);
        ctx.fillText(displayLabel, n.x, n.y + n.radius + 5);
      });

      ctx.restore();
      animFrameId.current = requestAnimationFrame(render);
    };

    animFrameId.current = requestAnimationFrame(render);
    return () => {
      if (animFrameId.current) cancelAnimationFrame(animFrameId.current);
    };
  }, [zoom, pan, isPaused, hoveredNode, selectedNode]);

  // Coordinate conversion helpers
  const getCanvasMousePos = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };
    const rect = canvas.getBoundingClientRect();
    const mouseX = e.clientX - rect.left;
    const mouseY = e.clientY - rect.top;

    // Convert screen coordinates to world coordinates
    const worldX = (mouseX - rect.width / 2 - pan.x) / zoom;
    const worldY = (mouseY - rect.height / 2 - pan.y) / zoom;
    return { x: worldX, y: worldY };
  };

  const findNodeAt = (pos: { x: number; y: number }): GraphNode | null => {
    const nodes = nodesRef.current;
    for (let i = nodes.length - 1; i >= 0; i--) {
      const n = nodes[i];
      const dx = n.x - pos.x;
      const dy = n.y - pos.y;
      if (dx * dx + dy * dy <= (n.radius + 5) * (n.radius + 5)) {
        return n;
      }
    }
    return null;
  };

  // Mouse Handlers
  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pos = getCanvasMousePos(e);
    const node = findNodeAt(pos);

    if (node) {
      draggedNode.current = node;
      setSelectedNode(node);
      if (node.type === 'source' && onSelectSource) onSelectSource(node.data);
      if (node.type === 'note' && onSelectNote) onSelectNote(node.data);
    } else {
      isDraggingCanvas.current = true;
      dragStart.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pos = getCanvasMousePos(e);

    if (draggedNode.current) {
      draggedNode.current.x = pos.x;
      draggedNode.current.y = pos.y;
      draggedNode.current.vx = 0;
      draggedNode.current.vy = 0;
    } else if (isDraggingCanvas.current) {
      setPan({
        x: e.clientX - dragStart.current.x,
        y: e.clientY - dragStart.current.y
      });
    } else {
      const node = findNodeAt(pos);
      setHoveredNode(node);
    }
  };

  const handleMouseUp = () => {
    draggedNode.current = null;
    isDraggingCanvas.current = false;
  };

  const handleWheel = (e: React.WheelEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    setZoom((z) => Math.max(0.35, Math.min(2.8, z * factor)));
  };

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        height: '100%',
        overflow: 'hidden',
        backgroundColor: 'var(--bg-0)',
        userSelect: 'none'
      }}
    >
      <canvas
        ref={canvasRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
        style={{
          width: '100%',
          height: '100%',
          display: 'block',
          cursor: draggedNode.current
            ? 'grabbing'
            : isDraggingCanvas.current
            ? 'grabbing'
            : hoveredNode
            ? 'pointer'
            : 'grab'
        }}
      />

      {/* Floating View Controls (Top Right) */}
      <div
        style={{
          position: 'absolute',
          top: '16px',
          right: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '6px',
          backgroundColor: 'rgba(22, 22, 20, 0.85)',
          backdropFilter: 'blur(8px)',
          padding: '6px',
          borderRadius: 'var(--radius-1)',
          border: '1px solid var(--line)',
          zIndex: 10
        }}
      >
        <button
          type="button"
          onClick={() => setZoom((z) => Math.min(2.8, z * 1.2))}
          title="Zoom In"
          aria-label="Zoom in"
          style={{
            background: 'transparent',
            border: 'none',
            color: 'var(--text-2)',
            padding: '6px',
            cursor: 'pointer',
            borderRadius: '4px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}
        >
          <ZoomIn size={15} />
        </button>

        <button
          type="button"
          onClick={() => setZoom((z) => Math.max(0.35, z * 0.8))}
          title="Zoom Out"
          aria-label="Zoom out"
          style={{
            background: 'transparent',
            border: 'none',
            color: 'var(--text-2)',
            padding: '6px',
            cursor: 'pointer',
            borderRadius: '4px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}
        >
          <ZoomOut size={15} />
        </button>

        <button
          type="button"
          onClick={resetView}
          title="Reset View"
          aria-label="Reset view"
          style={{
            background: 'transparent',
            border: 'none',
            color: 'var(--text-2)',
            padding: '6px',
            cursor: 'pointer',
            borderRadius: '4px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}
        >
          <RotateCcw size={15} />
        </button>

        <button
          type="button"
          onClick={() => setIsPaused((p) => !p)}
          title={isPaused ? 'Resume Physics' : 'Pause Physics'}
          aria-label={isPaused ? 'Resume layout' : 'Pause layout'}
          style={{
            background: 'transparent',
            border: 'none',
            color: isPaused ? 'var(--accent)' : 'var(--text-2)',
            padding: '6px',
            cursor: 'pointer',
            borderRadius: '4px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}
        >
          {isPaused ? <Play size={15} /> : <Pause size={15} />}
        </button>
      </div>

      {/* Floating Hover Tooltip */}
      {hoveredNode && (
        <div
          style={{
            position: 'absolute',
            bottom: '48px',
            left: '16px',
            backgroundColor: 'rgba(22, 22, 20, 0.95)',
            backdropFilter: 'blur(12px)',
            border: '1px solid var(--line-strong)',
            borderRadius: 'var(--radius-1)',
            padding: '10px 14px',
            maxWidth: '320px',
            boxShadow: '0 8px 24px rgba(0, 0, 0, 0.5)',
            pointerEvents: 'none',
            zIndex: 10
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '4px' }}>
            <span
              style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                backgroundColor: hoveredNode.color,
                display: 'inline-block'
              }}
            />
            <span
              className="font-mono"
              style={{ fontSize: '11px', color: 'var(--text-3)', textTransform: 'uppercase' }}
            >
              {hoveredNode.type}
            </span>
          </div>
          <div style={{ fontWeight: 600, fontSize: '13px', color: 'var(--text-1)', marginBottom: '2px' }}>
            {hoveredNode.label}
          </div>
          {hoveredNode.sublabel && (
            <div className="font-mono" style={{ fontSize: '11px', color: 'var(--text-2)' }}>
              {hoveredNode.sublabel}
            </div>
          )}
        </div>
      )}

      {/* Legend Footer (Bottom Left) */}
      <div
        style={{
          position: 'absolute',
          bottom: '14px',
          left: '16px',
          display: 'flex',
          alignItems: 'center',
          gap: '14px',
          backgroundColor: 'rgba(12, 12, 11, 0.85)',
          backdropFilter: 'blur(8px)',
          padding: '6px 12px',
          borderRadius: 'var(--radius-1)',
          border: '1px solid var(--line)',
          fontSize: '11px',
          fontFamily: 'var(--font-mono)',
          color: 'var(--text-3)',
          zIndex: 5
        }}
      >
        <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#D6FF3F' }} />
          Notebook
        </span>
        <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#4ADE80' }} />
          Web
        </span>
        <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#FF4D4D' }} />
          YouTube
        </span>
        <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#F87171' }} />
          PDF
        </span>
        <span style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#FBBF24' }} />
          Notes
        </span>
      </div>
    </div>
  );
}

export default ConceptGraph;
