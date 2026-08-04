import type { ReactNode } from "react";

export function Badge({
  label,
  tone,
}: {
  label: string;
  tone: "ok" | "warn" | "err" | "info" | "dim";
}) {
  return <span className={`badge badge-${tone}`}>{label}</span>;
}

export function Loading({ text = "加载中…" }: { text?: string }) {
  return (
    <div className="loading" role="status">
      <span className="spinner" aria-hidden />
      <span>{text}</span>
    </div>
  );
}

export function EmptyState({
  icon = "•",
  title,
  children,
}: {
  icon?: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon">{icon}</div>
      <p>{title}</p>
      {children}
    </div>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return <div className="error-banner">{message}</div>;
}

export function InfoBanner({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`info-banner ${className}`.trim()}>{children}</div>;
}

export function Dialog({
  title,
  children,
  onCancel,
  onConfirm,
  confirmLabel = "确认",
  danger = false,
  busy = false,
}: {
  title: string;
  children: ReactNode;
  onCancel: () => void;
  onConfirm: () => void;
  confirmLabel?: string;
  danger?: boolean;
  busy?: boolean;
}) {
  return (
    <div className="dialog-backdrop" onClick={onCancel}>
      <div
        className="dialog"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(event) => event.stopPropagation()}
      >
        <h3>{title}</h3>
        <div>{children}</div>
        <div className="dialog-actions">
          <button className="btn btn-secondary" onClick={onCancel} disabled={busy}>
            取消
          </button>
          <button
            className={danger ? "btn btn-danger" : "btn btn-primary"}
            onClick={onConfirm}
            disabled={busy}
          >
            {busy ? "处理中…" : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export function ToastStack({
  items,
  onRemove,
}: {
  items: Array<{ id: number; kind: "ok" | "err"; message: string }>;
  onRemove: (id: number) => void;
}) {
  return (
    <div className="toast-stack">
      {items.map((item) => (
        <div
          key={item.id}
          className={`toast toast-${item.kind}`}
          role="status"
          onClick={() => onRemove(item.id)}
        >
          {item.message}
        </div>
      ))}
    </div>
  );
}

export function Card({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`.trim()}>
      {title && <h3>{title}</h3>}
      {children}
    </section>
  );
}
