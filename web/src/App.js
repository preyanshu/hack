import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  BarChart3,
  CircleX,
  Minus,
  Network,
  Plus,
  RotateCcw,
  ShieldCheck,
  Workflow,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

const tabs = [
  { id: 'graph', label: 'Knowledge Graph', icon: Network },
  { id: 'metrics', label: 'Metrics', icon: BarChart3 },
  { id: 'flow', label: 'Flow', icon: Workflow },
];

const GRAPH_VIEWBOX = { width: 1500, height: 900 };

function buildGraphModel(explanations, decisionTrace, policyReport) {
  const assignments = explanations?.assignments ?? [];
  const channels = explanations?.channels ?? [];
  const qmToApps = assignments.reduce((accumulator, assignment) => {
    const next = { ...accumulator };
    next[assignment.assigned_qm] = [...(next[assignment.assigned_qm] ?? []), assignment];
    return next;
  }, {});

  const qms = Object.keys(qmToApps).sort();
  const nodeMap = new Map();
  const clusterRects = [];
  const ownershipEdges = [];
  const messageEdges = [];

  const leftMargin = 170;
  const rightMargin = 1290;
  const step = qms.length > 1 ? (rightMargin - leftMargin) / (qms.length - 1) : 0;

  qms.forEach((qm, qmIndex) => {
    const groupApps = qmToApps[qm] ?? [];
    const x = leftMargin + qmIndex * step;
    const qmY = 460; // Pushed QM down slightly for more vertical space
    const appBaseY = 120;
    const appHorizontalSpacing = 180; // INCREASED: Was 152, gives apps more breathing room

    nodeMap.set(qm, {
      id: qm,
      label: qm,
      type: 'qm',
      x,
      y: qmY,
      detail: [`Queue manager`, `Owns ${groupApps.length} application(s)`],
    });

    const appXs = groupApps.map((_, appIndex) => x - ((groupApps.length - 1) * appHorizontalSpacing) / 2 + appIndex * appHorizontalSpacing);
    
    // INCREASED padding around the cluster box
    const minX = Math.min(x - 110, ...appXs.map((appX) => appX - 80)); 
    const maxX = Math.max(x + 110, ...appXs.map((appX) => appX + 80));
    
    clusterRects.push({
      id: `cluster-${qm}`,
      x: minX,
      y: 50,
      width: maxX - minX,
      height: 500, // Increased height to accommodate spacing
      label: qm,
    });

    groupApps.forEach((assignment, appIndex) => {
      // Stagger apps vertically to prevent edge overlapping
      const y = appBaseY + (appIndex % 2) * 150; 
      const scoreBreakdown = decisionTrace?.assignments?.find((item) => item.app_id === assignment.app_id)?.score_breakdown ?? {};
      nodeMap.set(assignment.app_id, {
        id: assignment.app_id,
        label: assignment.app_id,
        type: 'app',
        x: appXs[appIndex],
        y,
        detail: [
          assignment.app_name,
          `Assigned QM: ${assignment.assigned_qm}`,
          `Score: ${assignment.score.toFixed(2)}`,
          `Signals: ${Object.keys(scoreBreakdown[assignment.assigned_qm] ?? {}).slice(0, 3).join(', ') || 'n/a'}`,
        ],
      });
      ownershipEdges.push({
        id: `${assignment.app_id}-${assignment.assigned_qm}`,
        from: assignment.app_id,
        to: assignment.assigned_qm,
        kind: 'ownership',
        label: 'owns',
      });
    });
  });

  channels.forEach((channel) => {
    messageEdges.push({
      id: `${channel.source_qm}-${channel.target_qm}`,
      from: channel.source_qm,
      to: channel.target_qm,
      kind: 'message',
      label: `demand ${channel.demand}`,
    });
  });

  const violations = policyReport?.violations ?? [];
  violations.forEach((violation, index) => {
    const policyId = `policy-${index + 1}`;
    const relatedQm = violation.qm;
    const qmNode = nodeMap.get(relatedQm);
    if (!qmNode) {
      return;
    }
    nodeMap.set(policyId, {
      id: policyId,
      label: 'policy',
      type: 'policy',
      x: qmNode.x,
      y: 640, // Pushed policy nodes down further to avoid overlap
      detail: [
        violation.issue,
        `QM: ${violation.qm}`,
        `Severity: ${violation.severity}`,
        `Apps: ${(violation.apps ?? []).join(', ')}`,
      ],
    });
    messageEdges.push({
      id: `${policyId}-${relatedQm}`,
      from: policyId,
      to: relatedQm,
      kind: 'policy',
      label: violation.severity,
    });
  });

  return {
    nodes: Array.from(nodeMap.values()),
    edges: [...ownershipEdges, ...messageEdges],
    clusters: clusterRects,
  };
}

function buildComplexityData(report) {
  if (!report?.as_is || !report?.target) {
    return [];
  }
  return [
    { name: 'Complexity', asIs: report.as_is.composite_score, target: report.target.composite_score },
    { name: 'Crossings', asIs: report.as_is.security_crossings, target: report.target.security_crossings },
    { name: 'Channels', asIs: report.as_is.channel_edges, target: report.target.channel_edges },
  ];
}

function formatDelta(current, previous) {
  if (typeof current !== 'number' || typeof previous !== 'number' || previous === 0) {
    return 'n/a';
  }
  return `${(((previous - current) / previous) * 100).toFixed(1)}%`;
}

function summarizeSignals(assignments) {
  const counts = assignments.reduce((accumulator, assignment) => {
    const signals = assignment.score_breakdown?.[assignment.assigned_qm] ?? {};
    Object.entries(signals).forEach(([signal, value]) => {
      if (Math.abs(value) < 0.01) {
        return;
      }
      accumulator[signal] = (accumulator[signal] ?? 0) + 1;
    });
    return accumulator;
  }, {});

  return Object.entries(counts)
    .sort((left, right) => right[1] - left[1])
    .slice(0, 5);
}

function buildFlowSummary(explanations) {
  const channels = explanations?.channels ?? [];
  const totalDemand = channels.reduce((sum, channel) => sum + (channel.demand ?? 0), 0);
  return {
    totalChannels: channels.length,
    totalDemand,
    routingMode: explanations?.routing_mode ?? 'n/a',
    busiestChannel: [...channels].sort((left, right) => (right.demand ?? 0) - (left.demand ?? 0))[0] ?? null,
  };
}

function wrapTextLines(value, maxCharsPerLine = 16, maxLines = 2) {
  const normalized = String(value ?? '')
    .replaceAll('.', '. ')
    .replaceAll('_', '_ ')
    .trim();
  const words = normalized.split(/\s+/).filter(Boolean);
  const lines = [];
  let currentLine = '';

  words.forEach((word) => {
    const nextLine = currentLine ? `${currentLine} ${word}` : word;
    if (nextLine.length <= maxCharsPerLine) {
      currentLine = nextLine;
      return;
    }
    if (currentLine) {
      lines.push(currentLine);
    }
    currentLine = word;
  });

  if (currentLine) {
    lines.push(currentLine);
  }

  const clipped = lines.slice(0, maxLines);
  if (lines.length > maxLines) {
    clipped[maxLines - 1] = `${clipped[maxLines - 1].slice(0, Math.max(0, maxCharsPerLine - 2)).trim()}…`;
  }
  return clipped;
}

function ExecutionPathSvg({ sourceQm, targetQm, senderChannel, receiverChannel }) {
  const cardWidth = 136;
  const stepGap = 24;
  const laneInset = 46;
  const firstCenterX = laneInset + cardWidth / 2;
  const laneSpan = cardWidth * 6 + stepGap * 5;
  const centers = Array.from({ length: 6 }, (_, index) => firstCenterX + index * (cardWidth + stepGap));
  const infraLane = [
    { x: centers[0], kind: 'qm', eyebrow: 'Source boundary', title: sourceQm, detail: 'Producer-owned QM' },
    { x: centers[1], kind: 'queue', eyebrow: 'Staging object', title: 'remoteQ', detail: 'Local outbound handoff' },
    { x: centers[2], kind: 'channel', eyebrow: 'Transport', title: senderChannel, detail: 'Sender channel' },
    { x: centers[3], kind: 'channel', eyebrow: 'Transport', title: receiverChannel, detail: 'Receiver channel' },
    { x: centers[4], kind: 'qm', eyebrow: 'Target boundary', title: targetQm, detail: 'Consumer-owned QM' },
    { x: centers[5], kind: 'queue', eyebrow: 'Delivery object', title: 'localQ', detail: 'Final local queue' },
  ];

  const messageLane = [
    { x: centers[0], eyebrow: '1. Produce', title: 'Write message', detail: 'App emits into source QM' },
    { x: centers[1], eyebrow: '2. Stage', title: 'Resolve route', detail: 'Message mapped to remoteQ' },
    { x: centers[2], eyebrow: '3. Dispatch', title: 'Send across', detail: 'Payload leaves source boundary' },
    { x: centers[3], eyebrow: '4. Receive', title: 'Accept transport', detail: 'Target side receives payload' },
    { x: centers[4], eyebrow: '5. Land', title: 'Resolve target QM', detail: 'Message reaches consumer boundary' },
    { x: centers[5], eyebrow: '6. Consume', title: 'Read locally', detail: 'Consumer reads localQ' },
  ];

  const renderStep = (step, laneY, isMessage = false) => {
    const width = cardWidth;
    const height = 104;
    const x = step.x - width / 2;
    const y = laneY - height / 2;
    const titleLines = wrapTextLines(step.title, step.kind === 'channel' ? 14 : 16, 2);
    const detailLines = wrapTextLines(step.detail, 20, 2);
    return (
      <g key={`${laneY}-${step.title}`}>
        <rect
          x={x}
          y={y}
          width={width}
          height={height}
          rx="18"
          className={isMessage ? 'exec-card exec-card--message' : `exec-card exec-card--${step.kind}`}
        />
        <text x={step.x} y={y + 22} textAnchor="middle" className="exec-eyebrow">
          {step.eyebrow}
        </text>
        <text x={step.x} y={y + 44} textAnchor="middle" className="exec-title">
          {titleLines.map((line, index) => (
            <tspan key={`${step.title}-${line}`} x={step.x} dy={index === 0 ? 0 : 14}>
              {line}
            </tspan>
          ))}
        </text>
        <text x={step.x} y={y + 78} textAnchor="middle" className="exec-detail">
          {detailLines.map((line, index) => (
            <tspan key={`${step.detail}-${line}`} x={step.x} dy={index === 0 ? 0 : 13}>
              {line}
            </tspan>
          ))}
        </text>
      </g>
    );
  };

  return (
    <div className="execution-svg-wrap">
      <svg viewBox="0 0 1040 420" className="execution-svg" role="img" aria-label="Two lane execution path diagram">
        <defs>
          <marker id="exec-arrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto">
            <path d="M 0 0 L 10 5 L 0 10 z" className="exec-arrow-head" />
          </marker>
        </defs>

        <rect x="22" y="28" width="996" height="156" rx="20" className="exec-lane-band" />
        <rect x="22" y="210" width="996" height="156" rx="20" className="exec-lane-band exec-lane-band--message" />
        <text x="46" y="50" className="exec-lane-label">MQ OBJECTS</text>
        <text x="46" y="232" className="exec-lane-label">MESSAGE MOVEMENT</text>

        <line x1={laneInset + cardWidth / 2} y1="116" x2={laneInset + laneSpan - cardWidth / 2} y2="116" className="exec-spine" />
        <line x1={laneInset + cardWidth / 2} y1="298" x2={laneInset + laneSpan - cardWidth / 2} y2="298" className="exec-spine exec-spine--message" />

        {infraLane.slice(0, -1).map((step) => (
          <line
            key={`infra-line-${step.x}`}
            x1={step.x + 68}
            y1="116"
            x2={step.x + 102}
            y2="116"
            className="exec-connector"
            markerEnd="url(#exec-arrow)"
          />
        ))}

        {messageLane.slice(0, -1).map((step) => (
          <line
            key={`message-line-${step.x}`}
            x1={step.x + 68}
            y1="298"
            x2={step.x + 102}
            y2="298"
            className="exec-connector exec-connector--message"
            markerEnd="url(#exec-arrow)"
          />
        ))}

        {infraLane.map((step) => renderStep(step, 116))}
        {messageLane.map((step) => renderStep(step, 298, true))}
      </svg>
    </div>
  );
}

function computeCenteredViewport(graph) {
  if (!graph?.nodes?.length) {
    return { scale: 0.72, x: 210, y: 120 };
  }

  const nodeBounds = graph.nodes.reduce((accumulator, node) => {
    const halfWidth = node.type === 'qm' ? 76 : 56;
    const halfHeight = node.type === 'qm' ? 32 : 24;
    return {
      minX: Math.min(accumulator.minX, node.x - halfWidth),
      maxX: Math.max(accumulator.maxX, node.x + halfWidth),
      minY: Math.min(accumulator.minY, node.y - halfHeight),
      maxY: Math.max(accumulator.maxY, node.y + halfHeight),
    };
  }, { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity });

  const clusterBounds = (graph.clusters ?? []).reduce((accumulator, cluster) => ({
    minX: Math.min(accumulator.minX, cluster.x),
    maxX: Math.max(accumulator.maxX, cluster.x + cluster.width),
    minY: Math.min(accumulator.minY, cluster.y),
    maxY: Math.max(accumulator.maxY, cluster.y + cluster.height),
  }), nodeBounds);

  const bounds = {
    minX: Math.min(nodeBounds.minX, clusterBounds.minX),
    maxX: Math.max(nodeBounds.maxX, clusterBounds.maxX),
    minY: Math.min(nodeBounds.minY, clusterBounds.minY),
    maxY: Math.max(nodeBounds.maxY, clusterBounds.maxY),
  };

  const contentWidth = Math.max(bounds.maxX - bounds.minX, 1);
  const contentHeight = Math.max(bounds.maxY - bounds.minY, 1);
  const paddingX = 120;
  const paddingY = 110;
  const scaleX = (GRAPH_VIEWBOX.width - paddingX * 2) / contentWidth;
  const scaleY = (GRAPH_VIEWBOX.height - paddingY * 2) / contentHeight;
  const scale = Math.max(0.8, Math.min(1.2, Math.min(scaleX, scaleY) * 1.02));
  const contentCenterX = (bounds.minX + bounds.maxX) / 2;
  const contentCenterY = (bounds.minY + bounds.maxY) / 2;

  return {
    scale,
    x: GRAPH_VIEWBOX.width / 2 - contentCenterX * scale,
    y: GRAPH_VIEWBOX.height / 2 - contentCenterY * scale,
  };
}

function GraphCanvas({ graph, onSelect }) {
  const centeredViewport = useMemo(() => computeCenteredViewport(graph), [graph]);
  const [viewport, setViewport] = useState(centeredViewport);
  const dragRef = useRef(null);

  useEffect(() => {
    setViewport(centeredViewport);
  }, [centeredViewport]);

  const startDrag = (event) => {
    dragRef.current = {
      x: event.clientX,
      y: event.clientY,
      startX: viewport.x,
      startY: viewport.y,
    };
  };

  const onMove = (event) => {
    const dragState = dragRef.current;
    if (!dragState) {
      return;
    }
    setViewport((current) => ({
      ...current,
      x: dragState.startX + (event.clientX - dragState.x),
      y: dragState.startY + (event.clientY - dragState.y),
    }));
  };

  const endDrag = () => {
    dragRef.current = null;
  };

  const onWheel = (event) => {
    event.preventDefault();
    setViewport((current) => {
      const nextScale = Math.max(0.65, Math.min(1.8, current.scale + (event.deltaY > 0 ? -0.08 : 0.08)));
      return { ...current, scale: nextScale };
    });
  };

  const changeScale = (delta) => {
    setViewport((current) => ({
      ...current,
      scale: Math.max(0.65, Math.min(1.8, current.scale + delta)),
    }));
  };

  const getNodeShape = (node) => {
    // Slightly wider and taller rectangles for better text fit
    if (node.type === 'qm') {
      return (
        <>
          <rect x={node.x - 76} y={node.y - 32} width="152" height="64" rx="20" className="node-rect" />
          <text x={node.x} y={node.y + 5} textAnchor="middle">
            {node.label}
          </text>
        </>
      );
    }
    return (
      <>
        <rect x={node.x - 56} y={node.y - 24} width="112" height="48" rx="16" className="node-rect" />
        <text x={node.x} y={node.y + 4} textAnchor="middle">
          {node.label}
        </text>
      </>
    );
  };

  return (
    <div className="graph-frame-wrap">
      <div className="zoom-controls zoom-controls--overlay">
        <button type="button" onClick={() => changeScale(0.12)} aria-label="Zoom in"><Plus size={14} /></button>
        <button type="button" onClick={() => changeScale(-0.12)} aria-label="Zoom out"><Minus size={14} /></button>
        <button type="button" onClick={() => setViewport(centeredViewport)} aria-label="Reset view"><RotateCcw size={14} /></button>
      </div>
      <div
        className="graph-frame"
        onMouseDown={startDrag}
        onMouseMove={onMove}
        onMouseUp={endDrag}
        onMouseLeave={endDrag}
        onWheel={onWheel}
        role="presentation"
      >
        <svg viewBox={`0 0 ${GRAPH_VIEWBOX.width} ${GRAPH_VIEWBOX.height}`} role="img" aria-label="Full MQ knowledge graph">
          <defs>
            <marker id="graph-arrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto">
              <path d="M 0 0 L 10 5 L 0 10 z" />
            </marker>
          </defs>
          <g transform={`translate(${viewport.x} ${viewport.y}) scale(${viewport.scale})`}>
            {graph.clusters.map((cluster) => (
              <g key={cluster.id}>
                <rect
                  x={cluster.x}
                  y={cluster.y}
                  width={cluster.width}
                  height={cluster.height}
                  rx="24"
                  className="cluster-box"
                />
                <text x={cluster.x + 24} y={cluster.y + 32} className="cluster-label">
                  {cluster.label}
                </text>
              </g>
            ))}

            {graph.edges.map((edge) => {
              const start = graph.nodes.find((node) => node.id === edge.from);
              const end = graph.nodes.find((node) => node.id === edge.to);
              const isCurved = edge.kind !== 'ownership';
              const d = isCurved
                ? `M ${start.x} ${start.y} C ${start.x + 52} ${start.y + 78}, ${end.x - 52} ${end.y - 78}, ${end.x} ${end.y}`
                : `M ${start.x} ${start.y + 18} L ${end.x} ${end.y - 22}`;
              const midX = (start.x + end.x) / 2;
              const midY = isCurved ? (start.y + end.y) / 2 - 18 : (start.y + end.y) / 2 - 8;
              return (
                <g key={edge.id}>
                  <path d={d} className={`graph-edge graph-edge--${edge.kind}`} markerEnd="url(#graph-arrow)" />
                  <g transform={`translate(${midX} ${midY})`}>
                    <rect x="-42" y="-14" width="84" height="24" rx="12" className="edge-label-box" />
                    <text x="0" y="3" className="edge-label" textAnchor="middle">
                      {edge.label}
                    </text>
                  </g>
                </g>
              );
            })}

            {graph.nodes.map((node) => (
              <g
                key={node.id}
                className={`graph-node graph-node--${node.type}`}
                onClick={() => onSelect(node)}
                role="button"
                tabIndex={0}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    onSelect(node);
                  }
                }}
              >
                {getNodeShape(node)}
              </g>
            ))}
          </g>
        </svg>
      </div>
    </div>
  );
}

function GraphTab({ graph, graphMode, onGraphModeChange, complexityReport, policyReport, selectedNode, onSelect }) {
  return (
    <section className="graph-layout">
      <div className="toolbar-row">
        <div className="pill-toggle" role="tablist" aria-label="Graph modes">
          <button
            type="button"
            className={graphMode === 'full' ? 'pill-toggle__button is-active' : 'pill-toggle__button'}
            onClick={() => onGraphModeChange('full')}
          >
            Full graph
          </button>
          <button
            type="button"
            className={graphMode === 'target' ? 'pill-toggle__button is-active' : 'pill-toggle__button'}
            onClick={() => onGraphModeChange('target')}
          >
            Target only
          </button>
          <button
            type="button"
            className={graphMode === 'policy' ? 'pill-toggle__button is-active' : 'pill-toggle__button'}
            onClick={() => onGraphModeChange('policy')}
          >
            Policy links
          </button>
        </div>
      </div>

      <div className="graph-content">
        <div className="graph-main">
          <GraphCanvas graph={graph} onSelect={onSelect} />
        </div>
      </div>
      <div className="bottom-strip">
        <article className="metric-tile">
          <strong>{complexityReport?.target?.composite_score ?? 'n/a'}</strong>
          <span>target complexity</span>
        </article>
        <article className="metric-tile">
          <strong>{complexityReport?.target?.channel_edges ?? 'n/a'}</strong>
          <span>target channels</span>
        </article>
        <article className="metric-tile">
          <strong>{(policyReport?.violations ?? []).length}</strong>
          <span>policy findings</span>
        </article>
        <article className="metric-tile">
          <strong>{graph.nodes.filter((node) => node.type === 'app').length}</strong>
          <span>application nodes</span>
        </article>
      </div>
    </section>
  );
}

function NodeInspector({ node, onClose }) {
  return (
    <aside className={node ? 'inspector-drawer is-open' : 'inspector-drawer'} aria-hidden={node ? 'false' : 'true'}>
      <div className="inspector panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">Inspector</p>
            <h2>{node ? node.label : 'Select a node'}</h2>
          </div>
          <button type="button" className="drawer-close" onClick={onClose} aria-label="Close inspector">
            <CircleX size={18} />
          </button>
        </div>
        {node ? (
          <div className="quiet-list">
            {node.detail.map((line) => (
              <div key={line}>
                <span>{line}</span>
              </div>
            ))}
          </div>
        ) : (
          <div className="quiet-list">
            <div><span>Click any app, queue manager, queue, or policy node.</span></div>
            <div><span>The inspector appears here as a folding side window.</span></div>
          </div>
        )}
      </div>
    </aside>
  );
}

function MetricsTab({ complexityReport, decisionTrace, policyReport, dataQualityReport, explanations }) {
  const complexityData = buildComplexityData(complexityReport);
  const assignments = decisionTrace?.assignments ?? [];
  const target = complexityReport?.target;
  const asIs = complexityReport?.as_is;
  const policyViolations = policyReport?.violations ?? [];
  const strongestAssignments = [...assignments].sort((left, right) => left.score - right.score).slice(0, 4);
  const signalSummary = summarizeSignals(assignments);
  const metricCards = [
    {
      label: 'Complexity reduction',
      value: formatDelta(target?.composite_score, asIs?.composite_score),
      meta: `${target?.composite_score ?? 'n/a'} target score`,
    },
    {
      label: 'Security crossings',
      value: `${target?.security_crossings ?? 'n/a'}`,
      meta: `from ${asIs?.security_crossings ?? 'n/a'} as-is`,
    },
    {
      label: 'Backbone channels',
      value: `${target?.channel_edges ?? 'n/a'}`,
      meta: explanations?.routing_mode ? `${explanations.routing_mode} routing` : 'target channel count',
    },
    {
      label: 'Input quality',
      value: dataQualityReport?.input_quality_score?.toFixed(2) ?? 'n/a',
      meta: `${dataQualityReport?.record_count ?? 'n/a'} records inspected`,
    },
  ];

  return (
    <section className="metrics-layout">
      <div className="metrics-summary">
        {metricCards.map((card) => (
          <article key={card.label} className="metric-summary-card">
            <span>{card.label}</span>
            <strong>{card.value}</strong>
            <small>{card.meta}</small>
          </article>
        ))}
      </div>

      <div className="metrics-main-grid">
        <article className="panel panel--chart">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Measured simplification</p>
              <h2>As-is versus target</h2>
            </div>
          </div>
          <div className="chart-wrap">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={complexityData} barGap={10}>
                <CartesianGrid vertical={false} stroke="#f1e8e6" />
                <XAxis dataKey="name" tickLine={false} axisLine={false} tick={{ fill: '#746360', fontSize: 12 }} />
                <YAxis tickLine={false} axisLine={false} tick={{ fill: '#746360', fontSize: 12 }} />
                <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #ece0dd', boxShadow: 'none' }} />
                <Bar dataKey="asIs" radius={[8, 8, 0, 0]}>
                  {complexityData.map((row) => (
                    <Cell key={`${row.name}-as`} fill="#d9c0bc" />
                  ))}
                </Bar>
                <Bar dataKey="target" radius={[8, 8, 0, 0]}>
                  {complexityData.map((row) => (
                    <Cell key={`${row.name}-target`} fill="#b54b4b" />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="metrics-inline-grid">
            <div>
              <span>Average hops</span>
              <strong>{asIs?.avg_hops ?? 'n/a'} to {target?.avg_hops ?? 'n/a'}</strong>
            </div>
            <div>
              <span>Graph density</span>
              <strong>{asIs?.graph_density ?? 'n/a'} to {target?.graph_density ?? 'n/a'}</strong>
            </div>
            <div>
              <span>Queue managers</span>
              <strong>{target?.qm_count ?? 'n/a'} retained</strong>
            </div>
          </div>
        </article>

        <article className="panel panel--narrative">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Solution logic</p>
              <h2>What the optimizer is optimizing for</h2>
            </div>
          </div>
          <div className="statement-stack">
            <div className="statement-card">
              <span>Hard constraint</span>
              <strong>Each application gets exactly one queue manager.</strong>
            </div>
            <div className="statement-card">
              <span>Primary objective</span>
              <strong>Reduce channels, hops, density, and security crossings.</strong>
            </div>
            <div className="statement-card">
              <span>Decision signals</span>
              <strong>Reuse bonus, communication penalty, domain fit, capacity, and LLM soft hints.</strong>
            </div>
            <div className="statement-card">
              <span>Routing mode</span>
              <strong>{explanations?.routing_mode ? `${explanations.routing_mode} sparse backbone` : 'Sparse backbone synthesis'}</strong>
            </div>
          </div>
        </article>
      </div>

      <div className="metrics-detail-grid">
        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Signal footprint</p>
              <h2>What actually moved assignments</h2>
            </div>
          </div>
          <div className="signal-list">
            {signalSummary.map(([signal, count]) => (
              <div key={signal} className="signal-row">
                <span>{signal.replaceAll('_', ' ')}</span>
                <strong>{count} apps</strong>
              </div>
            ))}
          </div>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Placement evidence</p>
              <h2>Strong optimizer decisions</h2>
            </div>
          </div>
          <div className="decision-list">
            {strongestAssignments.map((assignment) => (
              <div key={assignment.app_id} className="decision-row">
                <div>
                  <span>{assignment.app_id}</span>
                  <strong>{assignment.assigned_qm}</strong>
                </div>
                <small>{assignment.score.toFixed(1)}</small>
              </div>
            ))}
          </div>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Governance</p>
              <h2>Readiness and blockers</h2>
            </div>
          </div>
          <div className="governance-stack">
            <div className={policyViolations.length ? 'governance-card is-warn' : 'governance-card'}>
              <span>Provisioning status</span>
              <strong>{policyReport?.safe_to_provision ? 'Safe to provision' : 'Blocked by policy'}</strong>
              <small>{policyViolations.length ? policyViolations[0].issue : 'No high severity blocker in sample'}</small>
            </div>
            <div className="governance-card">
              <span>Data quality</span>
              <strong>{dataQualityReport?.safe_to_optimize ? 'Safe to optimize' : 'Needs remediation'}</strong>
              <small>{dataQualityReport?.warnings?.[0] ?? 'No contradictions detected in sample input'}</small>
            </div>
          </div>
        </article>
      </div>
    </section>
  );
}

function FlowTab({ explanations }) {
  const channels = explanations?.channels ?? [];
  const assignments = explanations?.assignments ?? [];
  const flowSummary = buildFlowSummary(explanations);
  const firstChannel = channels[0];
  const producerConsumerMix = assignments.reduce(
    (accumulator, assignment) => {
      const roleLine = assignment.rationale?.find((line) => line.includes('role=')) ?? '';
      if (roleLine.includes('producer_consumer')) {
        accumulator.producerConsumer += 1;
      } else if (roleLine.includes('producer')) {
        accumulator.producer += 1;
      } else if (roleLine.includes('consumer')) {
        accumulator.consumer += 1;
      }
      return accumulator;
    },
    { producer: 0, consumer: 0, producerConsumer: 0 }
  );

  return (
    <section className="flow-layout flow-layout--rich">
      <div className="flow-summary">
        <article className="metric-summary-card">
          <span>Decision variable</span>
          <strong>x[a,q]</strong>
          <small>Binary assignment of application `a` to queue manager `q`</small>
        </article>
        <article className="metric-summary-card">
          <span>Routing variable</span>
          <strong>r[q₁,q₂]</strong>
          <small>Cross-QM channel pair activated only when demand survives</small>
        </article>
        <article className="metric-summary-card">
          <span>Demand tensor</span>
          <strong>d(i,j)</strong>
          <small>Observed producer-consumer demand aggregated before synthesis</small>
        </article>
        <article className="metric-summary-card">
          <span>Routing mode</span>
          <strong>{flowSummary.routingMode}</strong>
          <small>Current output is synthesized with sparse backbone routing</small>
        </article>
      </div>

      <div className="flow-model-grid">
        <article className="panel panel--formula">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Mathematical model</p>
              <h2>Optimization objective</h2>
            </div>
          </div>
          <div className="formula-block">
            <code>
              minimize J = λ1 Σ d(i,j) h(i,j) + λ2 Σ r(q1,q2) + λ3 C + λ4 S + λ5 L
            </code>
          </div>
          <div className="statement-stack">
            <div className="statement-card">
              <span>Traffic term</span>
              <strong>`Σ d(i,j) h(i,j)` penalizes communication distance and multi-hop burden.</strong>
            </div>
            <div className="statement-card">
              <span>Sparsity term</span>
              <strong>`Σ r(q1,q2)` penalizes every inter-QM link so the backbone stays minimal.</strong>
            </div>
            <div className="statement-card">
              <span>Complexity term</span>
              <strong>`C` captures density, fan-out, channel count, and structural clutter in one composite penalty.</strong>
            </div>
            <div className="statement-card">
              <span>Risk terms</span>
              <strong>`S` and `L` penalize security crossings and load imbalance before a route is accepted.</strong>
            </div>
          </div>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Constraints</p>
              <h2>What the solution must satisfy</h2>
            </div>
          </div>
          <div className="constraint-list">
            <div className="constraint-row">
              <span>One-QM rule</span>
              <strong>Σq x[a,q] = 1 for every application `a`.</strong>
            </div>
            <div className="constraint-row">
              <span>Reachability</span>
              <strong>Every demanded producer-consumer pair must remain reachable in the target state.</strong>
            </div>
            <div className="constraint-row">
              <span>Locality</span>
              <strong>Same-QM traffic stays local. No remoteQ or channel pair is emitted unless QMs differ.</strong>
            </div>
            <div className="constraint-row">
              <span>Determinism</span>
              <strong>Cross-QM flows emit deterministic sender and receiver channel names from `(source, target)`.</strong>
            </div>
            <div className="constraint-row">
              <span>Policy compliance</span>
              <strong>PCI and other governance boundaries are modeled as hard blocks or explicit penalties.</strong>
            </div>
          </div>
        </article>
      </div>

      <div className="flow-main-grid">
        <article className="panel panel--wide-flow">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Model to artifacts</p>
              <h2>How one optimized cross-QM route is materialized</h2>
            </div>
          </div>
          <ExecutionPathSvg
            sourceQm={firstChannel?.source_qm ?? 'source qm'}
            targetQm={firstChannel?.target_qm ?? 'target qm'}
            senderChannel={firstChannel?.sender_channel ?? 'sender channel'}
            receiverChannel={firstChannel?.receiver_channel ?? 'receiver channel'}
          />
          <div className="flow-legend">
            <div>
              <span>Same QM rule</span>
              <strong>Local queue only. No remoteQ, xmitq, or channel pair.</strong>
            </div>
            <div>
              <span>Cross-QM rule</span>
              <strong>Producer writes local remoteQ, then sender and receiver channels move demand to the target QM.</strong>
            </div>
          </div>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Solver stages</p>
              <h2>How the algorithm is applied</h2>
            </div>
          </div>
          <div className="statement-stack">
            <div className="statement-card">
              <span>1. Canonicalize</span>
              <strong>Clean entities and recover a typed demand graph from raw MQ inventory.</strong>
            </div>
            <div className="statement-card">
              <span>2. Assign</span>
              <strong>Solve app-to-QM placement with one-QM-per-app and penalties for distance, risk, and dispersion.</strong>
            </div>
            <div className="statement-card">
              <span>3. Synthesize</span>
              <strong>Collapse surviving demand into a sparse QM backbone and emit deterministic MQ artifacts.</strong>
            </div>
          </div>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Observed sample</p>
              <h2>What this run produced</h2>
            </div>
          </div>
          <div className="signal-list">
            <div className="signal-row">
              <span>Cross-QM channels</span>
              <strong>{flowSummary.totalChannels}</strong>
            </div>
            <div className="signal-row">
              <span>Total routed demand</span>
              <strong>{flowSummary.totalDemand.toFixed(1)}</strong>
            </div>
            <div className="signal-row">
              <span>Example busiest link</span>
              <strong>{flowSummary.busiestChannel ? `${flowSummary.busiestChannel.source_qm} to ${flowSummary.busiestChannel.target_qm}` : 'n/a'}</strong>
            </div>
            <div className="signal-row">
              <span>Producer / consumer / bi-dir</span>
              <strong>{producerConsumerMix.producer} / {producerConsumerMix.consumer} / {producerConsumerMix.producerConsumer}</strong>
            </div>
          </div>
        </article>

      </div>

      <article className="panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">Provisioned channel pairs</p>
            <h2>Deterministic artifacts generated by the optimizer</h2>
          </div>
        </div>
        <div className="channel-grid">
          {channels.map((channel) => (
            <div key={`${channel.source_qm}-${channel.target_qm}`} className="channel-card">
              <div className="channel-card__topline">
                <span>{channel.source_qm}</span>
                <strong>{channel.target_qm}</strong>
              </div>
              <div className="channel-card__meta">
                <div>
                  <span>Sender</span>
                  <strong>{channel.sender_channel}</strong>
                </div>
                <div>
                  <span>Receiver</span>
                  <strong>{channel.receiver_channel}</strong>
                </div>
                <div>
                  <span>Demand</span>
                  <strong>{channel.demand}</strong>
                </div>
              </div>
            </div>
          ))}
        </div>
      </article>
    </section>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState('graph');
  const [selectedNode, setSelectedNode] = useState(null);
  const [graphMode, setGraphMode] = useState('full');
  const [data, setData] = useState({
    complexityReport: null,
    explanations: null,
    decisionTrace: null,
    policyReport: null,
    dataQualityReport: null,
  });

  useEffect(() => {
    let isActive = true;
    Promise.all([
      fetch('/data/complexity_report.json').then((response) => response.json()),
      fetch('/data/explanations.json').then((response) => response.json()),
      fetch('/data/decision_trace.json').then((response) => response.json()),
      fetch('/data/policy_violations.json').then((response) => response.json()),
      fetch('/data/data_quality_report.json').then((response) => response.json()),
    ]).then(([complexityReport, explanations, decisionTrace, policyReport, dataQualityReport]) => {
      if (isActive) {
        setData({ complexityReport, explanations, decisionTrace, policyReport, dataQualityReport });
      }
    });
    return () => {
      isActive = false;
    };
  }, []);

  const graph = useMemo(() => {
    const fullGraph = buildGraphModel(data.explanations, data.decisionTrace, data.policyReport);
    if (graphMode === 'target') {
      return {
        ...fullGraph,
        nodes: fullGraph.nodes.filter((node) => node.type !== 'policy'),
        edges: fullGraph.edges.filter((edge) => edge.kind !== 'policy'),
        clusters: fullGraph.clusters,
      };
    }
    if (graphMode === 'policy') {
      const policyEdges = fullGraph.edges.filter((edge) => edge.kind === 'policy');
      const policyNodeIds = new Set(policyEdges.flatMap((edge) => [edge.from, edge.to]));
      return {
        ...fullGraph,
        nodes: fullGraph.nodes.filter((node) => node.type === 'policy' || policyNodeIds.has(node.id)),
        edges: policyEdges,
        clusters: fullGraph.clusters.filter((cluster) =>
          policyEdges.some((edge) => edge.to === cluster.label || edge.from === cluster.label)
        ),
      };
    }
    return fullGraph;
  }, [data.explanations, data.decisionTrace, data.policyReport, graphMode]);

  const ActiveIcon = tabs.find((tab) => tab.id === activeTab)?.icon ?? Network;

  return (
    <main className="app-shell">
      <header className="app-header">
        <div className="title-block">
          <p className="eyebrow">Enterprise MQ simplification</p>
          <h1>Topology visualizer</h1>
        </div>
        <div className="tab-switcher" role="tablist" aria-label="Primary views">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                className={tab.id === activeTab ? 'tab-switcher__button is-active' : 'tab-switcher__button'}
                onClick={() => setActiveTab(tab.id)}
              >
                <Icon size={16} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </header>

      <section className="topline">
        <div className="topline-label">
          <ActiveIcon size={16} />
          <span>{tabs.find((tab) => tab.id === activeTab)?.label}</span>
        </div>
        <div className="topline-meta">
          <ShieldCheck size={16} />
          <span>{(data.policyReport?.violations ?? []).length} policy blocker(s) visible</span>
        </div>
      </section>

      {activeTab === 'graph' && (
        <GraphTab
          graph={graph}
          graphMode={graphMode}
          onGraphModeChange={setGraphMode}
          complexityReport={data.complexityReport}
          policyReport={data.policyReport}
          selectedNode={selectedNode}
          onSelect={setSelectedNode}
        />
      )}
      {activeTab === 'metrics' && (
        <MetricsTab
          complexityReport={data.complexityReport}
          decisionTrace={data.decisionTrace}
          policyReport={data.policyReport}
          dataQualityReport={data.dataQualityReport}
          explanations={data.explanations}
        />
      )}
      {activeTab === 'flow' && <FlowTab explanations={data.explanations} />}

      {activeTab === 'graph' && (
        <NodeInspector node={selectedNode} onClose={() => setSelectedNode(null)} />
      )}
    </main>
  );
}

export default App;
