import { useEffect, useState, useRef, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  AreaChart, Area, ReferenceLine,
} from 'recharts';
import type { ReplayData, BookSnapshot, ReplayAnnotation, DecisionRationale } from '../types';
import { getReplay, getSimulation, getRunAnnotations, getRunRationale } from '../api/client';
import { OrderBookView } from '../components/common/OrderBookView';
import { RationalePanel } from '../components/common/RationalePanel';
import { PageSkeleton } from '../components/common/Skeleton';
import { ErrorState } from '../components/common/EmptyState';
import { strategyLabel, scenarioLabel, severityColor, severityBgColor } from '../utils/format';

export function ReplayPage() {
  const { runId } = useParams<{ runId: string }>();
  const navigate = useNavigate();
  const [replay, setReplay] = useState<ReplayData | null>(null);
  const [currentStep, setCurrentStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(50);
  const [error, setError] = useState<string | null>(null);
  const [runInfo, setRunInfo] = useState('');
  const [annotations, setAnnotations] = useState<ReplayAnnotation[]>([]);
  const [rationales, setRationales] = useState<DecisionRationale[]>([]);
  const [strategy, setStrategy] = useState('');
  const intervalRef = useRef<number | null>(null);

  useEffect(() => {
    if (!runId) return;
    getReplay(runId).then(setReplay).catch(e => setError(String(e)));
    getSimulation(runId).then(r => {
      setRunInfo(`${strategyLabel(r.config.strategy)} · ${scenarioLabel(r.config.scenario_name)} · Seed ${r.config.seed}`);
      setStrategy(r.config.strategy);
    }).catch(() => {});
    getRunAnnotations(runId).then(r => setAnnotations(r.annotations)).catch(() => {});
    getRunRationale(runId).then(r => setRationales(r.rationales)).catch(() => {});
  }, [runId]);

  useEffect(() => {
    if (playing && replay) {
      intervalRef.current = window.setInterval(() => {
        setCurrentStep(prev => {
          if (prev >= replay.steps.length - 1) { setPlaying(false); return prev; }
          return prev + 1;
        });
      }, speed);
    }
    return () => { if (intervalRef.current) clearInterval(intervalRef.current); };
  }, [playing, speed, replay]);

  // Find current rationale
  const currentRationale = useMemo(() => {
    if (!replay || !rationales.length) return null;
    const stepNum = replay.steps[currentStep]?.step || 0;
    // Find the latest rationale at or before this step
    let best: DecisionRationale | null = null;
    for (const r of rationales) {
      if (r.step <= stepNum) best = r;
      else break;
    }
    return best;
  }, [currentStep, replay, rationales]);

  if (error) return <div className="max-w-7xl mx-auto py-8 px-4"><ErrorState message={error} /></div>;
  if (!replay) return <PageSkeleton />;

  let bookSnapshot: BookSnapshot | null = null;
  for (let i = currentStep; i >= 0; i--) {
    const step = replay.steps[i];
    if (!step) continue;
    for (const evt of step.events) {
      if (evt.event_type === 'book_snapshot') {
        bookSnapshot = evt.data as unknown as BookSnapshot;
        break;
      }
    }
    if (bookSnapshot) break;
  }

  const priceSeries: { step: number; mid_price: number }[] = [];
  const fillSeries: { step: number; cumulative: number }[] = [];
  let cumFilled = 0;

  for (let i = 0; i <= currentStep && i < replay.steps.length; i++) {
    const s = replay.steps[i];
    for (const evt of s.events) {
      if (evt.event_type === 'market_tick' && evt.data.mid_price) {
        priceSeries.push({ step: s.step, mid_price: evt.data.mid_price as number });
      }
      if (evt.event_type === 'child_order_filled') {
        cumFilled += evt.data.fill_quantity as number;
        fillSeries.push({ step: s.step, cumulative: cumFilled });
      }
    }
  }

  const currentStepEvents = replay.steps[currentStep]?.events || [];
  const currentStepNum = replay.steps[currentStep]?.step || 0;

  // Annotations at or near current step
  const visibleAnnotations = annotations.filter(a =>
    Math.abs(a.step - currentStepNum) < 3
  );

  return (
    <div className="max-w-[1440px] mx-auto py-6 px-4 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Replay — Run {runId}</h1>
          <p className="text-xs text-gray-500 mt-1">{runInfo}</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => navigate(`/metrics/${runId}`)} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">Report</button>
          <button onClick={() => navigate('/')} className="px-3 py-1.5 text-xs bg-[#1a1f2e] text-gray-400 rounded hover:text-white transition-colors">New Run</button>
        </div>
      </div>

      {/* ── Controls ────────────────────────────────────────── */}
      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
        <div className="flex items-center gap-4">
          <button onClick={() => setPlaying(!playing)} className="px-4 py-1.5 bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium rounded transition-colors min-w-[60px]">
            {playing ? 'Pause' : 'Play'}
          </button>
          <button onClick={() => { setPlaying(false); setCurrentStep(0); }} className="px-3 py-1.5 text-xs bg-[#1a1f2e] text-gray-400 rounded hover:text-white transition-colors">Reset</button>
          <div className="flex-1 relative">
            <input type="range" min={0} max={replay.steps.length - 1} value={currentStep}
              onChange={e => { setPlaying(false); setCurrentStep(parseInt(e.target.value)); }}
              className="w-full accent-blue-500" />
            {/* Annotation markers on timeline */}
            <div className="absolute top-0 left-0 right-0 h-full pointer-events-none">
              {annotations.map((ann, i) => {
                const stepIdx = replay.steps.findIndex(s => s.step === ann.step);
                if (stepIdx < 0) return null;
                const pct = (stepIdx / Math.max(replay.steps.length - 1, 1)) * 100;
                return (
                  <div
                    key={i}
                    className={`absolute top-0 w-0.5 h-3 pointer-events-auto cursor-pointer ${
                      ann.severity === 'critical' ? 'bg-red-400' :
                      ann.severity === 'warning' ? 'bg-amber-400' :
                      ann.severity === 'positive' ? 'bg-emerald-400' : 'bg-blue-400'
                    }`}
                    style={{ left: `${pct}%` }}
                    title={ann.label}
                    onClick={(e) => { e.stopPropagation(); setPlaying(false); setCurrentStep(stepIdx); }}
                  />
                );
              })}
            </div>
          </div>
          <span className="text-xs text-gray-500 w-28 text-right shrink-0">
            Step {currentStepNum} / {replay.total_steps}
          </span>
        </div>
        <div className="flex items-center gap-2 mt-2">
          <span className="text-xs text-gray-500">Speed:</span>
          {[{ ms: 100, label: '1x' }, { ms: 50, label: '2x' }, { ms: 20, label: '5x' }, { ms: 5, label: '20x' }].map(s => (
            <button key={s.ms} onClick={() => setSpeed(s.ms)}
              className={`px-2 py-0.5 text-xs rounded transition-colors ${speed === s.ms ? 'bg-blue-600 text-white' : 'bg-[#1a1f2e] text-gray-500 hover:text-gray-300'}`}>
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {/* ── Annotations at current step ─────────────────────── */}
      {visibleAnnotations.length > 0 && (
        <div className="space-y-1">
          {visibleAnnotations.map((ann, i) => (
            <div key={i} className={`flex items-start gap-2 px-3 py-2 rounded border text-xs ${severityBgColor(ann.severity)}`}>
              <span className={`shrink-0 font-medium uppercase text-[10px] tracking-wider ${severityColor(ann.severity)}`}>
                {ann.type}
              </span>
              <span className="text-gray-300">{ann.description || ann.label}</span>
              <span className="ml-auto shrink-0 text-gray-500">#{ann.step}</span>
            </div>
          ))}
        </div>
      )}

      {/* ── Charts & Book ───────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-[#141820] border border-[#1e2430] rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Mid Price</h3>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={priceSeries}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
              <XAxis dataKey="step" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis domain={['auto', 'auto']} tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 12 }} />
              {/* Annotation reference lines */}
              {annotations.filter(a => a.severity === 'critical').map((a, i) => (
                <ReferenceLine key={i} x={a.step} stroke="#ef4444" strokeDasharray="3 3" strokeOpacity={0.5} />
              ))}
              <Line type="monotone" dataKey="mid_price" stroke="#8b5cf6" dot={false} strokeWidth={1.5} name="Mid Price" />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <OrderBookView snapshot={bookSnapshot} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Cumulative Fill</h3>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={fillSeries}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
              <XAxis dataKey="step" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 12 }} />
              <Area type="stepAfter" dataKey="cumulative" stroke="#3b82f6" fill="#3b82f640" strokeWidth={1.5} name="Filled" />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Rationale or events panel */}
        {strategy === 'adaptive' && currentRationale ? (
          <RationalePanel rationale={currentRationale} compact />
        ) : (
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
            <h3 className="text-sm font-medium text-gray-300 mb-3">Events at Step {currentStepNum}</h3>
            <div className="max-h-52 overflow-y-auto space-y-0.5 font-mono text-[11px]">
              {currentStepEvents.filter(e => e.event_type !== 'book_snapshot' && e.event_type !== 'health_status').map((evt, i) => (
                <div key={i} className="flex gap-2 text-gray-500">
                  <span className={
                    evt.event_type === 'child_order_filled' ? 'text-emerald-400' :
                    evt.event_type === 'strategy_decision' ? 'text-blue-400' :
                    evt.event_type === 'supervisor_alert' ? 'text-amber-400' :
                    evt.event_type === 'trade' ? 'text-amber-400/70' : 'text-gray-500'
                  }>
                    {evt.event_type.replace(/_/g, ' ')}
                  </span>
                  <span className="text-gray-600 truncate">{JSON.stringify(evt.data).slice(0, 100)}</span>
                </div>
              ))}
              {currentStepEvents.length === 0 && (
                <div className="text-gray-500 py-4 text-center">No events at this step</div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* ── Annotation timeline ─────────────────────────────── */}
      {annotations.length > 0 && (
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Key Events Timeline</h3>
          <div className="max-h-48 overflow-y-auto space-y-1">
            {annotations.map((ann, i) => {
              const stepIdx = replay.steps.findIndex(s => s.step === ann.step);
              return (
                <button
                  key={i}
                  onClick={() => { setPlaying(false); if (stepIdx >= 0) setCurrentStep(stepIdx); }}
                  className={`w-full flex items-start gap-3 px-3 py-2 rounded text-left text-xs transition-colors hover:bg-[#1a1f2e] ${
                    ann.step === currentStepNum ? 'bg-[#1a1f2e] border border-blue-800/30' : ''
                  }`}
                >
                  <span className="text-gray-600 w-8 shrink-0">#{ann.step}</span>
                  <span className={`shrink-0 w-14 font-medium ${severityColor(ann.severity)}`}>
                    {ann.type}
                  </span>
                  <span className="text-gray-400 truncate">{ann.description || ann.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
