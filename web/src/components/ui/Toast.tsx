import { CheckCircle2, Info, Loader2, X, XCircle } from "lucide-react";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/cn";

type ToastTone = "success" | "error" | "info" | "pending";

export interface ToastAction {
  label: string;
  onClick: () => void;
}

export interface ToastItem {
  id: number;
  tone: ToastTone;
  title: string;
  description?: string;
  action?: ToastAction;
}

export type ToastPatch = Partial<Omit<ToastItem, "id">>;

interface ToastApi {
  success: (title: string, description?: string, action?: ToastAction) => number;
  error: (title: string, description?: string) => number;
  info: (title: string, description?: string) => number;
  /** A notification that stays visible until it is updated or dismissed. Returns its id. */
  pending: (title: string, description?: string) => number;
  update: (id: number, patch: ToastPatch) => void;
  dismiss: (id: number) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

const ICONS = { success: CheckCircle2, error: XCircle, info: Info, pending: Loader2 };
const ACCENTS = { success: "text-tamarind", error: "text-danger", info: "text-sky", pending: "text-moss" };

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const timers = useRef(new Map<number, number>());

  const dismiss = useCallback((id: number) => {
    const timer = timers.current.get(id);
    if (timer) window.clearTimeout(timer);
    timers.current.delete(id);
    setItems((current) => current.filter((item) => item.id !== id));
  }, []);

  const schedule = useCallback(
    (id: number, ms: number) => {
      const existing = timers.current.get(id);
      if (existing) window.clearTimeout(existing);
      timers.current.set(id, window.setTimeout(() => dismiss(id), ms));
    },
    [dismiss],
  );

  const push = useCallback((item: Omit<ToastItem, "id">) => {
    const id = nextId.current++;
    setItems((current) => [...current.slice(-3), { ...item, id }]);
    // Pending notifications have no timer: they are replaced when the operation reports back.
    if (item.tone !== "pending") schedule(id, item.tone === "error" ? 8000 : 4500);
    return id;
  }, [schedule]);

  const api = useMemo<ToastApi>(
    () => ({
      success: (title, description, action) => push({ tone: "success", title, description, action }),
      error: (title, description) => push({ tone: "error", title, description }),
      info: (title, description) => push({ tone: "info", title, description }),
      pending: (title, description) => push({ tone: "pending", title, description }),
      update: (id, patch) => {
        setItems((current) => current.map((item) => (item.id === id ? { ...item, ...patch } : item)));
        if (patch.tone && patch.tone !== "pending") schedule(id, patch.tone === "error" ? 8000 : 4500);
      },
      dismiss,
    }),
    [dismiss, push, schedule],
  );

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div aria-live="polite" aria-atomic="false" className="pointer-events-none fixed inset-x-0 bottom-4 z-[60] flex flex-col items-center gap-2 px-4 sm:inset-x-auto sm:right-6 sm:items-end">
        {items.map((item) => {
          const Icon = ICONS[item.tone];
          return (
            <div
              key={item.id}
              role={item.tone === "error" ? "alert" : "status"}
              className="pointer-events-auto flex w-full max-w-sm animate-rise-in items-start gap-3 rounded-xl border border-line bg-surface px-4 py-3 shadow-raised"
            >
              <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", ACCENTS[item.tone], item.tone === "pending" && "animate-spin")} aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium">{item.title}</p>
                {item.description ? <p className="mt-0.5 text-[13px] text-ink-muted">{item.description}</p> : null}
                {item.action ? (
                  <button
                    type="button"
                    onClick={item.action.onClick}
                    className="mt-1.5 text-[13px] font-medium text-forest underline-offset-2 hover:underline"
                  >
                    {item.action.label}
                  </button>
                ) : null}
              </div>
              <button type="button" onClick={() => dismiss(item.id)} aria-label="Dismiss notification" className="rounded p-0.5 text-ink-faint hover:bg-sand hover:text-ink">
                <X className="h-4 w-4" aria-hidden />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const value = useContext(ToastContext);
  if (!value) throw new Error("useToast must be used inside <ToastProvider>.");
  return value;
}
