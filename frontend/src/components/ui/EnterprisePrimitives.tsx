'use client';

import React, { useEffect } from 'react';
import { AlertTriangle, ChevronLeft, ChevronRight, Loader2, Search, X } from 'lucide-react';

/* ============================================================================
   1. Buttons & Icon Buttons
   ============================================================================ */

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'gold';
export type ButtonSize = 'sm' | 'md' | 'lg';

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    'bg-mapu-navy text-white border border-mapu-navy hover:bg-mapu-secondary active:bg-mapu-deep shadow-xs',
  secondary:
    'bg-white text-mapu-navy border border-mapu-border hover:bg-mapu-canvas hover:border-mapu-border-strong active:bg-mapu-surface shadow-xs',
  ghost:
    'bg-transparent text-mapu-muted border border-transparent hover:bg-mapu-surface hover:text-mapu-navy',
  danger:
    'bg-mapu-red text-white border border-mapu-red hover:bg-mapu-red-deep shadow-xs',
  gold:
    'bg-mapu-gold text-mapu-deep border border-mapu-gold hover:bg-mapu-gold-light font-semibold shadow-xs',
};

const BUTTON_SIZES: Record<ButtonSize, string> = {
  sm: 'h-8 px-2.5 text-xs gap-1.5 rounded-md',
  md: 'h-9 px-3.5 text-xs gap-1.5 rounded-md',
  lg: 'h-11 px-4 text-sm gap-2 rounded-lg',
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  leftIcon,
  rightIcon,
  disabled,
  className = '',
  children,
  type = 'button',
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center font-semibold transition-colors whitespace-nowrap disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mapu-navy focus-visible:ring-offset-1 ${BUTTON_VARIANTS[variant]} ${BUTTON_SIZES[size]} ${className}`}
      {...rest}
    >
      {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" /> : leftIcon}
      <span>{children}</span>
      {!loading && rightIcon}
    </button>
  );
}

export interface IconButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  'aria-label': string;
  variant?: 'default' | 'ghost' | 'navy';
  size?: 'sm' | 'md';
}

export function IconButton({
  variant = 'default',
  size = 'md',
  className = '',
  type = 'button',
  children,
  ...rest
}: IconButtonProps) {
  const styles = {
    default: 'border border-mapu-border bg-white text-mapu-navy hover:bg-mapu-canvas',
    ghost: 'border border-transparent bg-transparent text-mapu-muted hover:bg-mapu-surface hover:text-mapu-navy',
    navy: 'border border-white/15 bg-white/10 text-slate-200 hover:bg-white/20 hover:text-white',
  }[variant];
  const dims = size === 'sm' ? 'w-8 h-8' : 'w-9 h-9';
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center rounded-md transition-colors shrink-0 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mapu-navy ${styles} ${dims} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}

/* ============================================================================
   2. Page Header & Section Surface
   ============================================================================ */

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  meta,
  actions,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  meta?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4 pb-5 border-b border-mapu-border">
      <div className="space-y-1.5 min-w-0">
        {eyebrow && (
          <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.11em] text-mapu-gold-text">
            <span className="w-1.5 h-1.5 rounded-full bg-mapu-gold shrink-0" aria-hidden="true" />
            <span className="truncate">{eyebrow}</span>
          </div>
        )}
        <h1 className="text-[22px] sm:text-[26px] font-bold text-mapu-navy tracking-[-0.02em] leading-tight">
          {title}
        </h1>
        {subtitle && (
          <p className="text-[13.5px] text-mapu-muted max-w-3xl leading-relaxed">{subtitle}</p>
        )}
        {meta && <div className="pt-0.5 flex flex-wrap items-center gap-2 text-xs text-mapu-muted">{meta}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

export function SectionCard({
  title,
  subtitle,
  action,
  noPadding = false,
  className = '',
  children,
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  noPadding?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section className={`mapu-panel overflow-hidden ${className}`}>
      {(title || action) && (
        <div className="px-4 sm:px-5 py-3.5 border-b border-mapu-border bg-white flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            {title && (
              <h2 className="text-[14px] font-semibold text-mapu-navy tracking-[-0.01em] truncate">
                {title}
              </h2>
            )}
            {subtitle && <p className="text-[12px] text-mapu-muted mt-0.5">{subtitle}</p>}
          </div>
          {action && <div className="flex items-center gap-2 shrink-0">{action}</div>}
        </div>
      )}
      <div className={noPadding ? '' : 'p-4 sm:p-5'}>{children}</div>
    </section>
  );
}

/* ============================================================================
   3. Status Pills, Badges, Rings & KPI Metrics
   ============================================================================ */

export type Tone = 'navy' | 'emerald' | 'gold' | 'red' | 'slate' | 'info';

const TONE_STYLES: Record<Tone, { badge: string; dot: string }> = {
  navy: {
    badge: 'bg-mapu-tint text-mapu-navy border-mapu-navy/15',
    dot: 'bg-mapu-navy',
  },
  emerald: {
    badge: 'bg-mapu-success-container text-mapu-success border-mapu-success/25',
    dot: 'bg-mapu-success',
  },
  gold: {
    badge: 'bg-mapu-gold-container text-mapu-gold-text border-mapu-gold/70',
    dot: 'bg-mapu-warning',
  },
  red: {
    badge: 'bg-red-50 text-mapu-red border-mapu-red/25',
    dot: 'bg-mapu-red',
  },
  info: {
    badge: 'bg-mapu-info-container text-mapu-info border-mapu-info/25',
    dot: 'bg-mapu-info',
  },
  slate: {
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-400',
  },
};

export function StatusPill({
  label,
  tone = 'slate',
  showDot = true,
}: {
  label: string;
  tone?: Tone;
  showDot?: boolean;
}) {
  const s = TONE_STYLES[tone] || TONE_STYLES.slate;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md border text-[11px] font-semibold whitespace-nowrap leading-4 ${s.badge}`}
    >
      {showDot && <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${s.dot}`} aria-hidden="true" />}
      <span>{label}</span>
    </span>
  );
}

export function CircularRing({
  percentage,
  size = 44,
  strokeWidth = 4,
  color = '#0B1F49',
  trackColor = '#E2E7EF',
  label,
}: {
  percentage: number | null;
  size?: number;
  strokeWidth?: number;
  color?: string;
  trackColor?: string;
  label?: string;
}) {
  const clamped = percentage === null ? 0 : Math.max(0, Math.min(100, percentage));
  const r = (size - strokeWidth) / 2;
  const c = 2 * Math.PI * r;
  const offset = c - (clamped / 100) * c;

  return (
    <div
      className="relative inline-flex items-center justify-center shrink-0"
      style={{ width: size, height: size }}
      role="img"
      aria-label={label || (percentage === null ? 'Unavailable' : `${clamped.toFixed(0)}%`)}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={trackColor}
          strokeWidth={strokeWidth}
        />
        {percentage !== null && (
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke={color}
            strokeWidth={strokeWidth}
            strokeDasharray={c}
            strokeDashoffset={offset}
            strokeLinecap="round"
            className="transition-all duration-300"
          />
        )}
      </svg>
      <span className="absolute font-mono text-[10px] font-bold text-mapu-navy tabular-nums">
        {percentage === null ? '—' : `${Math.round(clamped)}%`}
      </span>
    </div>
  );
}

export function KpiTile({
  label,
  value,
  subtext,
  badge,
  ringPct,
  ringColor,
  accent = 'navy',
  tooltip,
}: {
  label: string;
  value: React.ReactNode;
  subtext?: React.ReactNode;
  badge?: React.ReactNode;
  ringPct?: number | null;
  ringColor?: string;
  accent?: 'navy' | 'gold' | 'emerald' | 'slate';
  tooltip?: string;
}) {
  const accentDot = {
    navy: 'bg-mapu-navy',
    gold: 'bg-mapu-gold',
    emerald: 'bg-mapu-success',
    slate: 'bg-slate-400',
  }[accent];

  return (
    <div
      title={tooltip}
      className="bg-white rounded-lg border border-mapu-border p-4 shadow-xs flex items-center justify-between gap-3 transition-colors hover:border-mapu-border-strong"
    >
      <div className="min-w-0 space-y-1.5">
        <div className="flex items-center gap-1.5">
          <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${accentDot}`} aria-hidden="true" />
          <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-mapu-muted truncate">
            {label}
          </span>
          {badge}
        </div>
        <div className="text-[22px] font-bold font-mono text-mapu-navy tabular-nums tracking-tight leading-none">
          {value}
        </div>
        {subtext && <div className="text-[11.5px] text-mapu-muted truncate leading-snug">{subtext}</div>}
      </div>
      {ringPct !== undefined && (
        <CircularRing percentage={ringPct} color={ringColor || '#0B1F49'} size={46} />
      )}
    </div>
  );
}

/**
 * Restrained horizontal hairline-divided executive metric strip (avoids "wall of floating cards").
 */
export function MetricStrip({
  items,
}: {
  items: Array<{
    label: string;
    value: React.ReactNode;
    subtext?: React.ReactNode;
    tone?: 'navy' | 'emerald' | 'gold' | 'red' | 'slate';
    tooltip?: string;
  }>;
}) {
  const dotColor = {
    navy: 'bg-mapu-navy',
    emerald: 'bg-mapu-success',
    gold: 'bg-mapu-gold',
    red: 'bg-mapu-red',
    slate: 'bg-slate-400',
  };

  return (
    <div className="bg-white rounded-lg border border-mapu-border shadow-xs grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 overflow-hidden">
      {items.map((item, idx) => {
        const isOrphanMobile = items.length % 2 === 1 && idx === items.length - 1;
        return (
          <div
            key={`${item.label}-${idx}`}
            title={item.tooltip}
            className={`px-4 py-3.5 min-w-0 flex flex-col justify-between gap-1 border-b border-r border-mapu-border -mb-px -mr-px ${
              isOrphanMobile ? 'col-span-2 sm:col-span-1' : ''
            }`}
          >
            <div className="flex items-center gap-1.5">
              <span
                className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotColor[item.tone || 'navy']}`}
                aria-hidden="true"
              />
              <span className="text-[11px] font-semibold uppercase tracking-[0.05em] text-mapu-muted truncate">
                {item.label}
              </span>
            </div>
            <div className="text-[22px] font-bold font-mono text-mapu-navy tabular-nums tracking-tight leading-tight mt-0.5">
              {item.value}
            </div>
            {item.subtext && (
              <div className="text-[11.5px] text-mapu-muted truncate">{item.subtext}</div>
            )}
          </div>
        );
      })}
    </div>
  );
}

/* ============================================================================
   4. Navigation Tabs, Segmented Controls, Filter Bar & Pagination
   ============================================================================ */

export function TabBar<T extends string>({
  tabs,
  active,
  onChange,
  ariaLabel = 'Section tabs',
}: {
  tabs: Array<{ id: T; label: string; count?: number }>;
  active: T;
  onChange: (id: T) => void;
  ariaLabel?: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className="flex items-center gap-1 border-b border-mapu-border overflow-x-auto no-scrollbar"
    >
      {tabs.map((tab) => {
        const isActive = tab.id === active;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.id)}
            className={`relative px-3.5 py-2.5 text-xs font-semibold whitespace-nowrap transition-colors shrink-0 ${
              isActive
                ? 'text-mapu-navy'
                : 'text-mapu-muted hover:text-mapu-navy'
            }`}
          >
            <span className="inline-flex items-center gap-1.5">
              <span>{tab.label}</span>
              {tab.count !== undefined && (
                <span
                  className={`font-mono text-[10px] px-1.5 py-0.5 rounded-full ${
                    isActive
                      ? 'bg-mapu-navy text-white'
                      : 'bg-mapu-surface text-mapu-muted'
                  }`}
                >
                  {tab.count}
                </span>
              )}
            </span>
            {isActive && (
              <span className="absolute inset-x-2 bottom-0 h-[2px] rounded-t bg-mapu-navy" />
            )}
          </button>
        );
      })}
    </div>
  );
}

export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  ariaLabel,
}: {
  options: Array<{ value: T; label: string }>;
  value: T;
  onChange: (v: T) => void;
  ariaLabel?: string;
}) {
  return (
    <div
      role="radiogroup"
      aria-label={ariaLabel}
      className="inline-flex items-center rounded-md bg-mapu-surface p-0.5 border border-mapu-border"
    >
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(opt.value)}
            className={`px-2.5 py-1 rounded text-xs font-semibold transition-all whitespace-nowrap ${
              active
                ? 'bg-white text-mapu-navy shadow-xs'
                : 'text-mapu-muted hover:text-mapu-navy'
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

export function SearchField({
  value,
  onChange,
  placeholder = 'Search...',
  ariaLabel = 'Search',
  className = '',
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  className?: string;
}) {
  return (
    <div className={`relative ${className}`}>
      <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
      <input
        type="search"
        aria-label={ariaLabel}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="mapu-input pl-8 pr-7"
      />
      {value && (
        <button
          type="button"
          onClick={() => onChange('')}
          aria-label="Clear search"
          className="absolute right-2 top-1/2 -translate-y-1/2 p-0.5 rounded text-mapu-muted hover:text-mapu-navy"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      )}
    </div>
  );
}

export function PaginationBar({
  total,
  limit,
  offset,
  onChangeOffset,
  itemLabel = 'records',
}: {
  total: number;
  limit: number;
  offset: number;
  onChangeOffset: (nextOffset: number) => void;
  itemLabel?: string;
}) {
  const start = total === 0 ? 0 : offset + 1;
  const end = Math.min(total, offset + limit);
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="px-4 py-3 border-t border-mapu-border bg-mapu-canvas/50 flex flex-wrap items-center justify-between gap-3 text-xs text-mapu-muted">
      <div className="font-mono text-[11.5px] tabular-nums">
        Showing <strong className="text-mapu-navy">{start}–{end}</strong> of{' '}
        <strong className="text-mapu-navy">{total.toLocaleString()}</strong> {itemLabel}
      </div>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={offset <= 0}
          onClick={() => onChangeOffset(Math.max(0, offset - limit))}
          className="h-8 px-2.5 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas disabled:opacity-45 disabled:cursor-not-allowed inline-flex items-center gap-1"
        >
          <ChevronLeft className="w-3.5 h-3.5" />
          <span>Previous</span>
        </button>
        <span className="px-2 font-mono text-[11px] font-semibold text-mapu-navy tabular-nums">
          {currentPage} / {totalPages}
        </span>
        <button
          type="button"
          disabled={offset + limit >= total}
          onClick={() => onChangeOffset(offset + limit)}
          className="h-8 px-2.5 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas disabled:opacity-45 disabled:cursor-not-allowed inline-flex items-center gap-1"
        >
          <span>Next</span>
          <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}

/* ============================================================================
   5. Skeletons, Drawers, Confirm Dialogs & Quality States
   ============================================================================ */

export function SkeletonBlock({ className = 'h-4 w-full' }: { className?: string }) {
  return <div className={`animate-pulse rounded bg-mapu-surface ${className}`} />;
}

export function TableSkeleton({ rows = 6, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div className="bg-white rounded-lg border border-mapu-border overflow-hidden shadow-xs">
      <div className="px-4 py-3 border-b border-mapu-border flex items-center justify-between gap-3 bg-mapu-canvas/60">
        <SkeletonBlock className="h-4 w-40" />
        <SkeletonBlock className="h-7 w-48" />
      </div>
      <div className="divide-y divide-mapu-border">
        {Array.from({ length: rows }).map((_, r) => (
          <div
            key={r}
            className="px-4 py-3.5 grid gap-4"
            style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}
          >
            {Array.from({ length: cols }).map((__, c) => (
              <SkeletonBlock key={c} className={c === 0 ? 'h-4 w-3/4' : 'h-4 w-1/2'} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function SlideOverDrawer({
  open,
  onClose,
  title,
  subtitle,
  widthClass = 'max-w-lg',
  footer,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  widthClass?: string;
  footer?: React.ReactNode;
  children: React.ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div
        className="fixed inset-0 bg-mapu-deep/45 backdrop-blur-[2px] transition-opacity"
        onClick={onClose}
      />
      <div
        className={`relative z-10 w-full ${widthClass} bg-white h-full shadow-drawer border-l border-mapu-border flex flex-col max-w-[100vw]`}
      >
        <div className="px-5 py-4 border-b border-mapu-border flex items-start justify-between gap-3 bg-white">
          <div className="min-w-0">
            <h2 className="text-base font-bold text-mapu-navy truncate">{title}</h2>
            {subtitle && <p className="text-xs text-mapu-muted mt-0.5 truncate">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close panel"
            className="w-8 h-8 inline-flex items-center justify-center rounded-md text-mapu-muted hover:text-mapu-navy hover:bg-mapu-surface transition-colors shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
        {footer && (
          <div className="px-5 py-3.5 border-t border-mapu-border bg-mapu-canvas/60 flex items-center justify-end gap-2">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  cancelLabel = 'Cancel',
  destructive = false,
  busy = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  cancelLabel?: string;
  destructive?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !busy) onCancel();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, busy, onCancel]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center p-4"
      role="alertdialog"
      aria-modal="true"
    >
      <div
        className="fixed inset-0 bg-mapu-deep/50 backdrop-blur-[2px]"
        onClick={() => !busy && onCancel()}
      />
      <div className="relative z-10 w-full max-w-md max-h-[90vh] overflow-y-auto bg-white rounded-xl border border-mapu-border shadow-elevated p-5 space-y-4">
        <div className="flex items-start gap-3">
          <div
            className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${
              destructive ? 'bg-red-50 text-mapu-red' : 'bg-mapu-tint text-mapu-navy'
            }`}
          >
            <AlertTriangle className="w-4 h-4" />
          </div>
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-mapu-navy">{title}</h3>
            <p className="text-xs text-mapu-muted leading-relaxed">{description}</p>
          </div>
        </div>
        <div className="flex items-center justify-end gap-2 pt-3 border-t border-mapu-border">
          <Button variant="secondary" disabled={busy} onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button
            variant={destructive ? 'danger' : 'primary'}
            loading={busy}
            onClick={onConfirm}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

export type DataQualityState =
  | 'verified'
  | 'provisional'
  | 'unverified'
  | 'available'
  | 'unavailable'
  | 'missing'
  | 'no_records'
  | 'pending'
  | 'in_progress'
  | 'completed'
  | 'partial'
  | 'failed'
  | 'restricted'
  | 'stale'
  | 'needs_review'
  | 'source_referenced';

const QUALITY_TONE: Record<DataQualityState, Tone> = {
  verified: 'emerald',
  completed: 'emerald',
  available: 'emerald',
  provisional: 'gold',
  pending: 'gold',
  needs_review: 'gold',
  partial: 'gold',
  source_referenced: 'info',
  in_progress: 'navy',
  unverified: 'slate',
  unavailable: 'slate',
  missing: 'slate',
  no_records: 'slate',
  failed: 'red',
  restricted: 'red',
  stale: 'red',
};

export function DataQualityBadge({
  state,
  label,
}: {
  state: DataQualityState;
  label?: string;
}) {
  return (
    <StatusPill
      label={label || state.replace(/_/g, ' ')}
      tone={QUALITY_TONE[state] || 'slate'}
    />
  );
}

export function SourceProvenanceBar({
  authority,
  revision,
  sha256,
  verificationState = 'provisional',
}: {
  authority?: string | null;
  revision?: string | null;
  sha256?: string | null;
  verificationState?: DataQualityState;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-mapu-border bg-mapu-canvas/70 px-3 py-2 text-[11px]">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-mapu-muted">
        <span>
          Authority: <strong className="text-mapu-navy">{authority || 'Unspecified'}</strong>
        </span>
        {revision && (
          <span>
            Revision: <strong className="text-mapu-text">{revision}</strong>
          </span>
        )}
        {sha256 && (
          <code className="font-mono text-[10px] text-mapu-navy bg-white px-1.5 py-0.5 rounded border border-mapu-border">
            sha256:{sha256.slice(0, 12)}
          </code>
        )}
      </div>
      <DataQualityBadge state={verificationState} />
    </div>
  );
}

export function EmptyStatePanel({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-dashed border-mapu-border-strong bg-mapu-canvas/50 px-6 py-8 text-center space-y-2.5">
      {icon && <div className="flex justify-center text-mapu-muted">{icon}</div>}
      <div className="text-sm font-semibold text-mapu-navy">{title}</div>
      <p className="text-xs text-mapu-muted max-w-md mx-auto leading-relaxed">{description}</p>
      {action && <div className="pt-1.5">{action}</div>}
    </div>
  );
}

export function ErrorStatePanel({
  title = 'Unable to load data',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-mapu-red shrink-0 mt-0.5" />
        <div className="space-y-0.5">
          <div className="text-xs font-bold text-mapu-red">{title}</div>
          <p className="text-xs text-mapu-red/90 leading-relaxed">{message}</p>
        </div>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} className="border-mapu-red/30 text-mapu-red hover:bg-red-100 shrink-0">
          Retry
        </Button>
      )}
    </div>
  );
}
