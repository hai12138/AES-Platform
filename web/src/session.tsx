/* Unified session initialization state (RC2). */

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api, type BootstrapResult } from "./api/client";

export type SessionState =
  | "UNKNOWN"
  | "BOOTSTRAPPING"
  | "AUTHENTICATED"
  | "SETUP_REQUIRED"
  | "READY"
  | "SESSION_EXPIRED"
  | "BLOCKED"
  | "ERROR";

interface SessionContextValue {
  state: SessionState;
  traceId: string;
  retry: () => void;
}

const SessionContext = createContext<SessionContextValue>({
  state: "UNKNOWN",
  traceId: "",
  retry: () => undefined,
});

export function useSession(): SessionContextValue {
  return useContext(SessionContext);
}

let inFlight: Promise<BootstrapResult> | null = null;

function bootstrapOnce(): Promise<BootstrapResult> {
  if (!inFlight) {
    inFlight = api
      .bootstrap()
      .catch((error: Error) => {
        throw error;
      })
      .finally(() => {
        inFlight = null;
      });
  }
  return inFlight;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>("UNKNOWN");
  const [traceId, setTraceId] = useState("");
  const attempts = useRef(0);

  useEffect(() => {
    let cancelled = false;

    async function initialize() {
      setState("BOOTSTRAPPING");
      try {
        await bootstrapOnce();
        if (cancelled) return;
        attempts.current += 1;
        setState("AUTHENTICATED");
        const setup = await api.setupStatus();
        if (cancelled) return;
        setState(setup.initialized ? "READY" : "SETUP_REQUIRED");
        setTraceId(`TRC-${Date.now().toString(16)}`);
      } catch (error) {
        if (cancelled) return;
        if (attempts.current >= 2) {
          setState("BLOCKED");
          setTraceId(`TRC-${Date.now().toString(16)}`);
          return;
        }
        attempts.current += 1;
        setState("SESSION_EXPIRED");
        setTimeout(() => {
          if (!cancelled) void initialize();
        }, 500);
      }
    }

    void initialize();
    return () => {
      cancelled = true;
    };
  }, []);

  function retry() {
    attempts.current = 0;
    setState("UNKNOWN");
    setTraceId("");
    window.location.reload();
  }

  return (
    <SessionContext.Provider value={{ state, traceId, retry }}>
      {children}
    </SessionContext.Provider>
  );
}
