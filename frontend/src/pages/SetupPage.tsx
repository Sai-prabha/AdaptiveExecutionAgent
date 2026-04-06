import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { SimulationConfig } from '../types';
import { scenarioLabel, strategyLabel } from '../utils/format';

export function SetupPage() {
  const navigate = useNavigate();
  const [config, setConfig] = useState<SimulationConfig>({
    side: 'buy',
    parent_quantity: 1000,
    horizon_steps: 200,
    strategy: 'adaptive',
    scenario_name: 'calm',
    seed: 42,
  });
  const [mode, setMode] = useState<'stream' | 'sync'>('stream');

  const update = <K extends keyof SimulationConfig>(key: K, value: SimulationConfig[K]) => {
    setConfig(prev => ({ ...prev, [key]: value }));
  };

  const handleStart = () => {
    const params = new URLSearchParams(
      Object.fromEntries(Object.entries(config).map(([k, v]) => [k, String(v)]))
    );
    params.set('mode', mode);
    navigate(`/simulation?${params.toString()}`);
  };

  const scenarioDescriptions: Record<string, string> = {
    calm: 'Tight spreads, deep book, low volatility. Tests patience and passive execution.',
    volatile: 'Wide spreads, high volatility. Tests adaptive aggression under price uncertainty.',
    thin: 'Sparse liquidity, moderate spread. Tests execution in low-depth environments.',
  };

  const strategyDescriptions: Record<string, string> = {
    twap: 'Time-Weighted Average Price. Splits the order into equal-sized slices distributed evenly across the execution horizon.',
    vwap: 'Volume-Weighted Average Price. Targets a fill schedule proportional to the expected market volume profile.',
    adaptive: 'Multi-signal rule-based agent. Dynamically adjusts aggression based on urgency, spread, depth, imbalance, and fill quality.',
  };

  return (
    <div className="max-w-2xl mx-auto py-12 px-4">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-white tracking-tight">Configure Execution Run</h1>
        <p className="text-sm text-gray-500 mt-1">
          Set up a parent order and simulate execution against a synthetic limit order book.
        </p>
      </div>

      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6 space-y-6">
        {/* Side */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Order Side</label>
          <div className="flex gap-2">
            {(['buy', 'sell'] as const).map(s => (
              <button
                key={s}
                onClick={() => update('side', s)}
                className={`flex-1 py-2 rounded text-sm font-medium transition-colors ${
                  config.side === s
                    ? s === 'buy'
                      ? 'bg-emerald-900/40 text-emerald-400 border border-emerald-700'
                      : 'bg-red-900/40 text-red-400 border border-red-700'
                    : 'bg-[#1a1f2e] text-gray-500 border border-[#1e2430] hover:border-gray-600'
                }`}
              >
                {s.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        {/* Quantity */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Parent Order Quantity</label>
          <input
            type="number"
            value={config.parent_quantity}
            onChange={e => update('parent_quantity', parseInt(e.target.value) || 0)}
            className="w-full bg-[#1a1f2e] border border-[#1e2430] rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500 transition-colors"
          />
        </div>

        {/* Horizon */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">
            Horizon (steps): <span className="text-white">{config.horizon_steps}</span>
          </label>
          <input
            type="range"
            min={50}
            max={500}
            step={10}
            value={config.horizon_steps}
            onChange={e => update('horizon_steps', parseInt(e.target.value))}
            className="w-full accent-blue-500"
          />
          <div className="flex justify-between text-[10px] text-gray-600 mt-1">
            <span>50</span><span>500</span>
          </div>
        </div>

        {/* Strategy */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Execution Strategy</label>
          <div className="grid grid-cols-3 gap-2">
            {(['twap', 'vwap', 'adaptive'] as const).map(s => (
              <button
                key={s}
                onClick={() => update('strategy', s)}
                className={`py-3 rounded text-sm font-medium transition-colors border ${
                  config.strategy === s
                    ? 'bg-blue-900/30 text-blue-400 border-blue-700'
                    : 'bg-[#1a1f2e] text-gray-500 border-[#1e2430] hover:border-gray-600'
                }`}
              >
                {strategyLabel(s)}
                {s === 'adaptive' && (
                  <div className="text-[10px] text-gray-500 mt-0.5">Multi-signal</div>
                )}
              </button>
            ))}
          </div>
          <p className="text-[11px] text-gray-500 mt-2 leading-relaxed">
            {strategyDescriptions[config.strategy]}
          </p>
        </div>

        {/* Scenario */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Market Scenario</label>
          <div className="grid grid-cols-3 gap-2">
            {(['calm', 'volatile', 'thin'] as const).map(s => (
              <button
                key={s}
                onClick={() => update('scenario_name', s)}
                className={`py-3 rounded text-sm transition-colors border ${
                  config.scenario_name === s
                    ? 'bg-[#1e2430] text-white border-gray-600'
                    : 'bg-[#1a1f2e] text-gray-500 border-[#1e2430] hover:border-gray-600'
                }`}
              >
                {scenarioLabel(s)}
              </button>
            ))}
          </div>
          <p className="text-[11px] text-gray-500 mt-2 leading-relaxed">
            {scenarioDescriptions[config.scenario_name]}
          </p>
        </div>

        {/* Seed */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Random Seed</label>
          <div className="flex gap-2">
            <input
              type="number"
              value={config.seed}
              onChange={e => update('seed', parseInt(e.target.value) || 0)}
              className="flex-1 bg-[#1a1f2e] border border-[#1e2430] rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
            />
            <button
              onClick={() => update('seed', Math.floor(Math.random() * 100000))}
              className="px-3 py-2 bg-[#1a1f2e] border border-[#1e2430] rounded text-gray-400 text-sm hover:border-gray-600 transition-colors"
            >
              Random
            </button>
          </div>
        </div>

        {/* Mode */}
        <div>
          <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Execution Mode</label>
          <div className="flex gap-2">
            {([['stream', 'Live Stream'], ['sync', 'Run & View Results']] as const).map(([m, label]) => (
              <button
                key={m}
                onClick={() => setMode(m as 'stream' | 'sync')}
                className={`flex-1 py-2 rounded text-sm transition-colors border ${
                  mode === m
                    ? 'bg-[#1e2430] text-white border-gray-600'
                    : 'bg-[#1a1f2e] text-gray-500 border-[#1e2430]'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <button
          onClick={handleStart}
          className="w-full py-3 bg-blue-600 hover:bg-blue-500 text-white font-medium rounded transition-colors text-sm"
        >
          Start Simulation
        </button>
      </div>

      {/* Quick actions */}
      <div className="mt-6 flex gap-3">
        <button
          onClick={() => navigate('/experiment')}
          className="flex-1 py-3 bg-[#141820] border border-[#1e2430] rounded-lg text-sm text-gray-400 hover:text-white hover:border-gray-600 transition-colors"
        >
          Batch Experiment
        </button>
        <button
          onClick={() => navigate('/compare')}
          className="flex-1 py-3 bg-[#141820] border border-[#1e2430] rounded-lg text-sm text-gray-400 hover:text-white hover:border-gray-600 transition-colors"
        >
          Compare Strategies
        </button>
        <button
          onClick={() => navigate('/history')}
          className="flex-1 py-3 bg-[#141820] border border-[#1e2430] rounded-lg text-sm text-gray-400 hover:text-white hover:border-gray-600 transition-colors"
        >
          Run History
        </button>
      </div>
    </div>
  );
}
