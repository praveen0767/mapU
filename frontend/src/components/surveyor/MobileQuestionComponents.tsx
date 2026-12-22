'use client';

import React, { useMemo, useState } from 'react';
import { AlertCircle, Check, Search } from 'lucide-react';
import { useLocale } from '@/i18n';
import type { AnswerPayload, Question } from '@/types';

export function InlineValidation({ message }: { message: string | null | undefined }) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="mt-3 flex items-start gap-2 rounded-lg border border-mapu-red/35 bg-red-50 px-3 py-2.5 text-sm font-medium text-mapu-red"
    >
      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
      <span>{message}</span>
    </div>
  );
}

export function SurveyProgress({
  currentStep,
  totalSteps,
  sectionLabel,
  showPercentage = true,
}: {
  currentStep: number;
  totalSteps: number;
  sectionLabel: string;
  showPercentage?: boolean;
}) {
  const safeTotal = Math.max(1, totalSteps);
  const clampedStep = Math.min(safeTotal, Math.max(1, currentStep));
  const pct = Math.round((clampedStep / safeTotal) * 100);

  return (
    <div className="space-y-2" aria-label={sectionLabel}>
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-semibold text-mapu-navy truncate">{sectionLabel}</span>
        <span className="font-mono font-semibold text-mapu-muted shrink-0">
          {showPercentage ? `${pct}%` : `${clampedStep}/${safeTotal}`}
        </span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={clampedStep}
        aria-valuemin={1}
        aria-valuemax={safeTotal}
        className="h-2 w-full rounded-full bg-mapu-border overflow-hidden"
      >
        <div
          className="h-full rounded-full bg-mapu-navy transition-all duration-200"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function SurveySection({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="bg-white rounded-xl border border-mapu-border p-4 sm:p-5 shadow-xs space-y-4">
      <div className="space-y-1">
        {eyebrow && (
          <div className="text-[11px] font-mono font-semibold uppercase tracking-wider text-mapu-gold-text">
            {eyebrow}
          </div>
        )}
        <h2 className="text-lg font-bold text-mapu-navy leading-snug">{title}</h2>
        {description && <p className="text-sm text-mapu-muted leading-relaxed">{description}</p>}
      </div>
      <div>{children}</div>
    </section>
  );
}

export function MobileSingleChoice({
  question,
  selectedOptionId,
  blockedOptionCode,
  onSelect,
}: {
  question: Question;
  selectedOptionId: string | null;
  blockedOptionCode?: string | null;
  onSelect: (optionId: string) => void;
}) {
  const { t } = useLocale();
  const [filter, setFilter] = useState('');
  const showSearch = question.options.length > 10;

  const visibleOptions = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return question.options;
    return question.options.filter((o) => o.option_label.toLowerCase().includes(q));
  }, [question.options, filter]);

  return (
    <div className="space-y-2.5" role="radiogroup" aria-label={question.prompt_text}>
      {showSearch && (
        <div className="relative">
          <Search className="w-4 h-4 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={t('mobileSurvey.filterOptions')}
            className="w-full min-h-[48px] pl-10 pr-3 rounded-xl border border-mapu-border bg-mapu-canvas/50 text-[16px] text-mapu-text focus:border-mapu-navy focus:bg-white focus:outline-none"
          />
        </div>
      )}

      {visibleOptions.map((opt) => {
        const oid = opt.id || opt.option_code;
        const selected = Boolean(opt.id && selectedOptionId === opt.id);
        const blocked = Boolean(blockedOptionCode && opt.option_code === blockedOptionCode);

        return (
          <button
            key={oid}
            type="button"
            role="radio"
            aria-checked={selected}
            disabled={blocked}
            onClick={() => opt.id && !blocked && onSelect(opt.id)}
            className={`survey-touch-target w-full text-left flex items-center gap-3.5 px-4 py-3.5 rounded-xl border-2 transition-colors ${
              blocked
                ? 'border-mapu-border bg-slate-50 text-mapu-muted opacity-55 cursor-not-allowed'
                : selected
                  ? 'border-mapu-navy bg-mapu-tint/70 text-mapu-navy shadow-xs'
                  : 'border-mapu-border bg-white text-mapu-text active:bg-mapu-canvas'
            }`}
          >
            <span
              className={`w-6 h-6 rounded-full border-2 flex items-center justify-center shrink-0 transition-colors ${
                selected
                  ? 'border-mapu-navy bg-mapu-navy'
                  : 'border-slate-300 bg-white'
              }`}
            >
              {selected && <span className="w-2.5 h-2.5 rounded-full bg-white" />}
            </span>
            <span className="text-[15px] font-medium leading-snug flex-1 min-w-0 break-words">
              {opt.option_label}
              {blocked && (
                <span className="block text-xs text-mapu-muted font-normal mt-0.5">
                  {t('mobileSurvey.alreadyFirstPriority')}
                </span>
              )}
            </span>
          </button>
        );
      })}
    </div>
  );
}

export function MobileMultiChoice({
  question,
  selectedOptionIds,
  onToggle,
}: {
  question: Question;
  selectedOptionIds: string[];
  onToggle: (optionId: string) => void;
}) {
  const { t } = useLocale();
  const [filter, setFilter] = useState('');
  const maxSel =
    typeof question.validation_rules?.max_selections === 'number'
      ? question.validation_rules.max_selections
      : null;
  const showSearch = question.options.length > 10;

  const visibleOptions = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return question.options;
    return question.options.filter((o) => o.option_label.toLowerCase().includes(q));
  }, [question.options, filter]);

  return (
    <div className="space-y-2.5" role="group" aria-label={question.prompt_text}>
      <div className="flex items-center justify-between text-xs text-mapu-muted">
        <span>{t('mobileSurvey.selectAllThatApply')}</span>
        <span className="font-mono font-semibold text-mapu-navy">
          {selectedOptionIds.length}
          {maxSel ? `/${maxSel}` : ''} {t('mobileSurvey.selected')}
        </span>
      </div>

      {showSearch && (
        <div className="relative">
          <Search className="w-4 h-4 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={t('mobileSurvey.filterOptions')}
            className="w-full min-h-[48px] pl-10 pr-3 rounded-xl border border-mapu-border bg-mapu-canvas/50 text-[16px] text-mapu-text focus:border-mapu-navy focus:bg-white focus:outline-none"
          />
        </div>
      )}

      {visibleOptions.map((opt) => {
        const oid = opt.id || opt.option_code;
        const checked = Boolean(opt.id && selectedOptionIds.includes(opt.id));
        const limitReached = Boolean(maxSel && !checked && selectedOptionIds.length >= maxSel);

        return (
          <button
            key={oid}
            type="button"
            role="checkbox"
            aria-checked={checked}
            disabled={limitReached}
            onClick={() => opt.id && onToggle(opt.id)}
            className={`survey-touch-target w-full text-left flex items-center gap-3.5 px-4 py-3.5 rounded-xl border-2 transition-colors ${
              limitReached
                ? 'border-mapu-border bg-slate-50 text-mapu-muted opacity-55 cursor-not-allowed'
                : checked
                  ? 'border-mapu-navy bg-mapu-tint/70 text-mapu-navy shadow-xs'
                  : 'border-mapu-border bg-white text-mapu-text active:bg-mapu-canvas'
            }`}
          >
            <span
              className={`w-6 h-6 rounded-md border-2 flex items-center justify-center shrink-0 transition-colors ${
                checked ? 'border-mapu-navy bg-mapu-navy text-white' : 'border-slate-300 bg-white'
              }`}
            >
              {checked && <Check className="w-4 h-4 stroke-[3]" />}
            </span>
            <span className="text-[15px] font-medium leading-snug flex-1 min-w-0 break-words">
              {opt.option_label}
            </span>
          </button>
        );
      })}
    </div>
  );
}

export function MobileYesNo({
  question,
  value,
  onChange,
}: {
  question: Question;
  value: boolean | null;
  onChange: (val: boolean) => void;
}) {
  const { t } = useLocale();
  return (
    <div className="grid grid-cols-2 gap-3" role="radiogroup" aria-label={question.prompt_text}>
      {[
        { label: t('mobileSurvey.yes'), val: true },
        { label: t('mobileSurvey.no'), val: false },
      ].map((opt) => {
        const selected = value === opt.val;
        return (
          <button
            key={String(opt.val)}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(opt.val)}
            className={`survey-touch-target min-h-[60px] rounded-xl border-2 text-base font-bold transition-colors flex items-center justify-center gap-2 ${
              selected
                ? 'border-mapu-navy bg-mapu-navy text-white shadow-xs'
                : 'border-mapu-border bg-white text-mapu-navy active:bg-mapu-canvas'
            }`}
          >
            {selected && <Check className="w-4 h-4 stroke-[3]" />}
            <span>{opt.label}</span>
          </button>
        );
      })}
    </div>
  );
}

export function MobileNumericInput({
  question,
  value,
  onChange,
}: {
  question: Question;
  value: number | null;
  onChange: (val: number | null) => void;
}) {
  const { t } = useLocale();
  const minVal =
    typeof question.validation_rules?.min === 'number' ? question.validation_rules.min : undefined;
  const maxVal =
    typeof question.validation_rules?.max === 'number' ? question.validation_rules.max : undefined;
  const inputId = `q-num-${question.id || question.question_key}`;

  return (
    <div className="space-y-2">
      <label htmlFor={inputId} className="block text-xs font-semibold text-mapu-muted">
        {t('mobileSurvey.enterNumber')}
        {minVal !== undefined || maxVal !== undefined
          ? ` (${minVal ?? '—'} – ${maxVal ?? '—'})`
          : ''}
      </label>
      <input
        id={inputId}
        type="number"
        inputMode="decimal"
        min={minVal}
        max={maxVal}
        value={value === null || value === undefined ? '' : value}
        onChange={(e) => {
          const raw = e.target.value;
          if (raw === '') {
            onChange(null);
            return;
          }
          const parsed = Number(raw);
          if (!Number.isNaN(parsed)) {
            onChange(parsed);
          }
        }}
        placeholder="0"
        className="w-full min-h-[52px] rounded-xl border-2 border-mapu-border bg-white px-4 py-3 text-[16px] font-mono text-mapu-text focus:border-mapu-navy focus:outline-none"
      />
    </div>
  );
}

export function MobileTextInput({
  question,
  value,
  onChange,
}: {
  question: Question;
  value: string;
  onChange: (val: string) => void;
}) {
  const { t } = useLocale();
  const maxLen =
    typeof question.validation_rules?.max_length === 'number'
      ? question.validation_rules.max_length
      : 200;
  const isMultiline = question.validation_rules?.multiline === true || maxLen > 200;
  const inputId = `q-txt-${question.id || question.question_key}`;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-mapu-muted">
        <label htmlFor={inputId} className="font-semibold">
          {t('mobileSurvey.enterResponse')}
        </label>
        <span className="font-mono">
          {value.length}/{maxLen}
        </span>
      </div>
      <textarea
        id={inputId}
        rows={isMultiline ? 5 : 4}
        maxLength={maxLen}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={t('mobileSurvey.textPlaceholder')}
        className={`w-full rounded-xl border-2 border-mapu-border bg-white px-4 py-3 text-[16px] leading-relaxed text-mapu-text focus:border-mapu-navy focus:outline-none resize-y ${
          isMultiline ? 'min-h-[140px]' : 'min-h-[112px]'
        }`}
      />
    </div>
  );
}

export function QuestionRenderer({
  question,
  answer,
  blockedOptionCode,
  validationError,
  onPatchAnswer,
}: {
  question: Question;
  answer: AnswerPayload | undefined;
  blockedOptionCode?: string | null;
  validationError?: string | null;
  onPatchAnswer: (patch: Partial<AnswerPayload>) => void;
}) {
  const { t } = useLocale();

  return (
    <div className="bg-white rounded-xl border border-mapu-border p-4 sm:p-5 shadow-xs space-y-4">
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-mapu-gold-text">
            {t('mobileSurvey.questionLabel')} {question.display_order}
          </span>
          {question.is_required && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-red-50 text-mapu-red text-[11px] font-semibold">
              {t('mobileSurvey.required')}
            </span>
          )}
        </div>
        <h2 className="text-[17px] font-bold text-mapu-navy leading-snug break-words">
          {question.prompt_text}
        </h2>
      </div>

      {question.question_type === 'single_choice' && (
        <MobileSingleChoice
          question={question}
          selectedOptionId={answer?.option_ids?.[0] ?? null}
          blockedOptionCode={blockedOptionCode}
          onSelect={(oid) => onPatchAnswer({ option_ids: [oid] })}
        />
      )}

      {question.question_type === 'multiple_choice' && (
        <MobileMultiChoice
          question={question}
          selectedOptionIds={answer?.option_ids || []}
          onToggle={(oid) => {
            const existing = answer?.option_ids || [];
            const next = existing.includes(oid)
              ? existing.filter((x) => x !== oid)
              : [...existing, oid];
            onPatchAnswer({ option_ids: next });
          }}
        />
      )}

      {question.question_type === 'yes_no' && (
        <MobileYesNo
          question={question}
          value={answer?.yes_no_value ?? null}
          onChange={(val) => onPatchAnswer({ yes_no_value: val })}
        />
      )}

      {question.question_type === 'numeric' && (
        <MobileNumericInput
          question={question}
          value={answer?.numeric_value ?? null}
          onChange={(val) => onPatchAnswer({ numeric_value: val })}
        />
      )}

      {question.question_type === 'short_structured' && (
        <MobileTextInput
          question={question}
          value={answer?.text_value ?? ''}
          onChange={(val) => onPatchAnswer({ text_value: val })}
        />
      )}

      <InlineValidation message={validationError} />
    </div>
  );
}
