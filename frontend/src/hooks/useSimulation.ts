import { useState, useCallback, useRef } from 'react';
import type {
  SimulationConfig,
  StreamMessage,
  StreamStepMessage,
  BookSnapshot,
  ExecutionMetrics,
  StepEvent,
  DecisionRationale,
  RunHealthStatus,
  SupervisorAlert,
} from '../types';
import { createSimulationStream, runSimulation } from '../api/client';

export interface SimulationState {
  status: 'idle' | 'running' | 'completed' | 'error';
  runId: string | null;
  step: number;
  totalSteps: number;
  benchmarkPrice: number;
  bookSnapshot: BookSnapshot | null;
  filledQuantity: number;
  remainingQuantity: number;
  avgExecutionPrice: number;
  metrics: ExecutionMetrics | null;
  events: StepEvent[];
  childFills: { step: number; price: number; quantity: number; cumulative: number }[];
  decisions: { step: number; action: string; reason: string; price?: number; quantity?: number }[];
  error: string | null;
  // New: rationale, health, alerts
  rationale: DecisionRationale | null;
  rationaleHistory: DecisionRationale[];
  health: RunHealthStatus | null;
  alerts: SupervisorAlert[];
  allAlerts: SupervisorAlert[];
}

const initialState: SimulationState = {
  status: 'idle',
  runId: null,
  step: 0,
  totalSteps: 0,
  benchmarkPrice: 0,
  bookSnapshot: null,
  filledQuantity: 0,
  remainingQuantity: 0,
  avgExecutionPrice: 0,
  metrics: null,
  events: [],
  childFills: [],
  decisions: [],
  error: null,
  rationale: null,
  rationaleHistory: [],
  health: null,
  alerts: [],
  allAlerts: [],
};

export function useSimulation() {
  const [state, setState] = useState<SimulationState>(initialState);
  const wsRef = useRef<WebSocket | null>(null);

  const startStreaming = useCallback((config: SimulationConfig) => {
    setState({ ...initialState, status: 'running', totalSteps: config.horizon_steps, remainingQuantity: config.parent_quantity });

    const ws = createSimulationStream(config);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      const msg: StreamMessage = JSON.parse(event.data);

      if (msg.type === 'init') {
        setState(prev => ({
          ...prev,
          runId: msg.run_id,
          benchmarkPrice: msg.benchmark_price,
          bookSnapshot: msg.book_snapshot,
        }));
      } else if (msg.type === 'step') {
        const stepMsg = msg as StreamStepMessage;
        const newFills: SimulationState['childFills'] = [];
        const newDecisions: SimulationState['decisions'] = [];

        for (const evt of stepMsg.events) {
          if (evt.event_type === 'child_order_filled') {
            newFills.push({
              step: stepMsg.step,
              price: evt.data.fill_price as number,
              quantity: evt.data.fill_quantity as number,
              cumulative: evt.data.cumulative_filled as number,
            });
          }
          if (evt.event_type === 'strategy_decision') {
            newDecisions.push({
              step: stepMsg.step,
              action: evt.data.action as string,
              reason: evt.data.reason as string,
              price: evt.data.price as number | undefined,
              quantity: evt.data.quantity as number | undefined,
            });
          }
        }

        setState(prev => ({
          ...prev,
          step: stepMsg.step,
          bookSnapshot: stepMsg.book_snapshot,
          filledQuantity: stepMsg.filled_quantity,
          remainingQuantity: stepMsg.remaining_quantity,
          avgExecutionPrice: stepMsg.avg_execution_price,
          events: [...prev.events, ...stepMsg.events].slice(-200),
          childFills: [...prev.childFills, ...newFills],
          decisions: [...prev.decisions, ...newDecisions],
          // New: rationale and health
          rationale: stepMsg.rationale || prev.rationale,
          rationaleHistory: stepMsg.rationale
            ? [...prev.rationaleHistory, stepMsg.rationale].slice(-50)
            : prev.rationaleHistory,
          health: stepMsg.health || prev.health,
          alerts: stepMsg.alerts || [],
          allAlerts: stepMsg.alerts
            ? [...prev.allAlerts, ...stepMsg.alerts]
            : prev.allAlerts,
        }));
      } else if (msg.type === 'completed') {
        setState(prev => ({
          ...prev,
          status: 'completed',
          runId: msg.run_id,
          metrics: msg.metrics,
        }));
        ws.close();
      } else if (msg.type === 'error') {
        setState(prev => ({
          ...prev,
          status: 'error',
          error: msg.message,
        }));
        ws.close();
      }
    };

    ws.onerror = () => {
      setState(prev => ({ ...prev, status: 'error', error: 'WebSocket connection failed' }));
    };

    ws.onclose = () => {
      wsRef.current = null;
    };
  }, []);

  const startSync = useCallback(async (config: SimulationConfig) => {
    setState({ ...initialState, status: 'running', totalSteps: config.horizon_steps, remainingQuantity: config.parent_quantity });
    try {
      const response = await runSimulation(config);
      setState(prev => ({
        ...prev,
        status: 'completed',
        runId: response.run.run_id,
        metrics: response.metrics,
        filledQuantity: response.metrics.filled_quantity,
        remainingQuantity: response.metrics.remaining_quantity,
        avgExecutionPrice: response.metrics.average_execution_price,
        benchmarkPrice: response.metrics.benchmark_price,
        step: config.horizon_steps,
      }));
      return response;
    } catch (err) {
      setState(prev => ({ ...prev, status: 'error', error: String(err) }));
      throw err;
    }
  }, []);

  const reset = useCallback(() => {
    if (wsRef.current) wsRef.current.close();
    setState(initialState);
  }, []);

  return { state, startStreaming, startSync, reset };
}
