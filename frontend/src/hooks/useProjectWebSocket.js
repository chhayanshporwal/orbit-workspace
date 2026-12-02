import { useEffect, useRef, useState, useCallback } from 'react';
import { getWsBase } from '../utils/api';
import { useAuth } from '../context/AuthContext';

export function useProjectWebSocket(projectId) {
  const { user } = useAuth();
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const [activeDrags, setActiveDrags] = useState({});
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    if (!user || !projectId) {
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
        wsRef.current = null;
      }
      clearTimeout(reconnectTimeoutRef.current);
      reconnectAttemptsRef.current = 0;
      setIsConnected(false);
      setActiveDrags({});
      return;
    }

    const token = localStorage.getItem('orbit_access_token') || sessionStorage.getItem('orbit_access_token');
    if (!token) {
      setIsConnected(false);
      return;
    }

    let isUnmounted = false;

    function connectWebSocket() {
      if (isUnmounted) return;
      const wsUrl = `${getWsBase()}/ws/projects/${projectId}?token=${token}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        reconnectAttemptsRef.current = 0;
        setIsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);

          if (message.event === 'drag_start') {
            setActiveDrags(prev => ({
              ...prev,
              [message.task_id]: { userId: message.user_id, userName: message.user_name }
            }));
          } else if (message.event === 'drag_end') {
            setActiveDrags(prev => {
              const next = { ...prev };
              delete next[message.task_id];
              return next;
            });
          } else if (message.event === 'user_left') {
            setActiveDrags(prev => {
              const next = { ...prev };
              Object.keys(next).forEach(taskId => {
                if (next[taskId].userId === message.user_id) {
                  delete next[taskId];
                }
              });
              return next;
            });
          }
        } catch (err) {
          console.error('Project WS parse error:', err);
        }
      };

      ws.onclose = () => {
        setIsConnected(false);
        if (isUnmounted) return;
        // Exponential backoff reconnect: 1s, 2s, 4s, 8s, max 30s
        const attempt = reconnectAttemptsRef.current;
        const delay = Math.min(1000 * Math.pow(2, attempt), 30000);
        reconnectAttemptsRef.current = attempt + 1;
        reconnectTimeoutRef.current = setTimeout(connectWebSocket, delay);
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connectWebSocket();

    return () => {
      isUnmounted = true;
      setIsConnected(false);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
        wsRef.current = null;
      }
      clearTimeout(reconnectTimeoutRef.current);
      reconnectAttemptsRef.current = 0;
    };
  }, [user, projectId]);

  const broadcastEvent = useCallback((eventData) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(eventData));
    }
  }, []);

  return { activeDrags, broadcastEvent, isConnected };
}
