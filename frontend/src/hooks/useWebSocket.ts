import { useEffect, useRef, useState } from 'react';
import { WsEventMessage } from '../types';

export type WsConnectionState = 'connected' | 'connecting' | 'disconnected';

export function useWebSocket(
  token: string | null,
  onMessage: (msg: WsEventMessage) => void
): WsConnectionState {
  const [state, setState] = useState<WsConnectionState>('disconnected');
  const handlerRef = useRef(onMessage);
  handlerRef.current = onMessage;

  useEffect(() => {
    if (!token) {
      setState('disconnected');
      return;
    }

    let ws: WebSocket | null = null;
    let closedByUser = false;
    let retryAttempt = 0;
    let reconnectTimer: number | null = null;
    let heartbeatTimer: number | null = null;

    const connect = () => {
      if (closedByUser) return;
      setState('connecting');

      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const url = `${proto}//${window.location.host}/api/v1/ws?token=${encodeURIComponent(token)}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        retryAttempt = 0;
        setState('connected');
        heartbeatTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data) as WsEventMessage;
          if (parsed.event !== 'pong') {
            handlerRef.current(parsed);
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        if (heartbeatTimer) {
          clearInterval(heartbeatTimer);
          heartbeatTimer = null;
        }
        if (closedByUser) {
          setState('disconnected');
          return;
        }
        setState('connecting');
        const delayMs = Math.min(15000, 1000 * 2 ** retryAttempt);
        retryAttempt += 1;
        reconnectTimer = window.setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      closedByUser = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (heartbeatTimer) clearInterval(heartbeatTimer);
      ws?.close();
      setState('disconnected');
    };
  }, [token]);

  return state;
}
