'use client';

import React, { useId } from 'react';

export type GappaCharacterState =
  | 'idle'
  | 'listening'
  | 'thinking'
  | 'retrieving'
  | 'analysing'
  | 'responding'
  | 'completed'
  | 'error';

export interface GappaStateMeta {
  id: GappaCharacterState;
  label: string;
  shortLabel: string;
  description: string;
  accentHex: string;
  dotClass: string;
  badgeClass: string;
}

export const GAPPA_STATES: Record<GappaCharacterState, GappaStateMeta> = {
  idle: {
    id: 'idle',
    label: 'Ready',
    shortLabel: 'Idle',
    description: 'Calm standby glow awaiting an authorised query.',
    accentHex: '#D4B875',
    dotClass: 'bg-emerald-500',
    badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  listening: {
    id: 'listening',
    label: 'Listening',
    shortLabel: 'Listening',
    description: 'Focused optical aperture attuned to active prompt composition.',
    accentHex: '#E6D6AE',
    dotClass: 'bg-mapu-info',
    badgeClass: 'bg-mapu-info-container text-mapu-info border-mapu-info/25',
  },
  thinking: {
    id: 'thinking',
    label: 'Planning query',
    shortLabel: 'Thinking',
    description: 'Intelligence core assessing scope, permissions and required tools.',
    accentHex: '#D4B875',
    dotClass: 'bg-mapu-gold',
    badgeClass: 'bg-mapu-gold-container text-mapu-gold-text border-mapu-gold/60',
  },
  retrieving: {
    id: 'retrieving',
    label: 'Retrieving evidence',
    shortLabel: 'Retrieving',
    description: 'Orbital compass active while querying PostgreSQL & Qdrant sources.',
    accentHex: '#315FB8',
    dotClass: 'bg-mapu-info',
    badgeClass: 'bg-mapu-info-container text-mapu-info border-mapu-info/25',
  },
  analysing: {
    id: 'analysing',
    label: 'Analysing metrics',
    shortLabel: 'Analysing',
    description: 'Synthesising verified aggregate counts and document citations.',
    accentHex: '#D4B875',
    dotClass: 'bg-mapu-navy',
    badgeClass: 'bg-mapu-tint text-mapu-navy border-mapu-navy/20',
  },
  responding: {
    id: 'responding',
    label: 'Composing response',
    shortLabel: 'Responding',
    description: 'Settled conversational posture delivering grounded intelligence.',
    accentHex: '#16845B',
    dotClass: 'bg-mapu-success',
    badgeClass: 'bg-mapu-success-container text-mapu-success border-mapu-success/25',
  },
  completed: {
    id: 'completed',
    label: 'Verified complete',
    shortLabel: 'Completed',
    description: 'Answer grounded with provenance and ready for follow-up.',
    accentHex: '#16845B',
    dotClass: 'bg-mapu-success',
    badgeClass: 'bg-mapu-success-container text-mapu-success border-mapu-success/25',
  },
  error: {
    id: 'error',
    label: 'Unavailable / Notice',
    shortLabel: 'Error',
    description: 'Neutral non-alarming posture indicating provider or scope limitation.',
    accentHex: '#C24141',
    dotClass: 'bg-mapu-red',
    badgeClass: 'bg-red-50 text-mapu-red border-mapu-red/25',
  },
};

export const GAPPA_STATE_LIST: GappaCharacterState[] = [
  'idle',
  'listening',
  'thinking',
  'retrieving',
  'analysing',
  'responding',
  'completed',
  'error',
];

export interface GappaCharacterProps {
  state?: GappaCharacterState;
  size?: number;
  className?: string;
  decorative?: boolean;
  label?: string;
}

/**
 * GAPPA — Original mapU Enterprise Geospatial & Analytics AI Companion.
 * Faceted deep-navy orbital sentinel housing a warm metallic-gold intelligence compass core
 * and restrained precision optical lenses. Crisp from 20px compact avatars to 128px hero panels.
 */
export function GappaCharacter({
  state = 'idle',
  size = 48,
  className = '',
  decorative = false,
  label,
}: GappaCharacterProps) {
  const uid = useId().replace(/:/g, '');
  const compact = size <= 28;
  const meta = GAPPA_STATES[state];

  const coreColor =
    state === 'error'
      ? '#C24141'
      : state === 'completed' || state === 'responding'
        ? '#16845B'
        : state === 'retrieving'
          ? '#6EA2F5'
          : '#E8CE8E';

  const ringStroke =
    state === 'error'
      ? '#C24141'
      : state === 'completed'
        ? '#16845B'
        : state === 'retrieving'
          ? '#4D80DB'
          : '#D4B875';

  const visorGlow =
    state === 'error'
      ? '#C24141'
      : state === 'completed'
        ? '#26A97A'
        : state === 'listening'
          ? '#F3DFAA'
          : '#D4B875';

  return (
    <span
      className={`inline-flex items-center justify-center shrink-0 select-none ${className}`}
      style={{ width: size, height: size }}
      role={decorative ? undefined : 'img'}
      aria-hidden={decorative ? true : undefined}
      aria-label={decorative ? undefined : label || `GAPPA Intelligence Assistant — ${meta.label}`}
    >
      <svg
        width={size}
        height={size}
        viewBox="0 0 120 120"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-full overflow-visible"
      >
        <defs>
          {/* Deep institutional navy shell gradient */}
          <linearGradient id={`shell-${uid}`} x1="18" y1="12" x2="102" y2="108" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#16356E" />
            <stop offset="48%" stopColor="#0B1F49" />
            <stop offset="100%" stopColor="#05122D" />
          </linearGradient>

          {/* Subtle top chamfer highlight */}
          <linearGradient id={`rim-${uid}`} x1="20" y1="12" x2="100" y2="108" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#D4B875" stopOpacity="0.85" />
            <stop offset="50%" stopColor="#8AA0C8" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#D4B875" stopOpacity="0.65" />
          </linearGradient>

          {/* Recessed dark obsidian visor */}
          <linearGradient id={`visor-${uid}`} x1="60" y1="42" x2="60" y2="86" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#040E24" />
            <stop offset="100%" stopColor="#091A3C" />
          </linearGradient>

          {/* Warm gold intelligence core glow */}
          <radialGradient id={`core-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFF7DE" />
            <stop offset="45%" stopColor={coreColor} />
            <stop offset="100%" stopColor={coreColor} stopOpacity="0" />
          </radialGradient>

          {/* Subtle outer halo */}
          <radialGradient id={`halo-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="55%" stopColor={ringStroke} stopOpacity="0.16" />
            <stop offset="100%" stopColor={ringStroke} stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Outer Ambient Telemetry Aura (restrained, state-driven) */}
        {!compact && (
          <circle
            cx="60"
            cy="60"
            r="56"
            fill={`url(#halo-${uid})`}
            className={
              state === 'idle'
                ? 'gappa-anim-breathe'
                : state === 'thinking' || state === 'responding'
                  ? 'gappa-anim-respond'
                  : ''
            }
          />
        )}

        {/* Orbital Retrieval / Telemetry Ring */}
        {!compact && (
          <g
            className={
              state === 'retrieving'
                ? 'gappa-anim-orbit'
                : state === 'thinking'
                  ? 'gappa-anim-orbit-slow'
                  : ''
            }
          >
            <circle
              cx="60"
              cy="60"
              r="51.5"
              stroke={ringStroke}
              strokeWidth={state === 'retrieving' ? '2.2' : '1.25'}
              strokeOpacity={state === 'idle' ? '0.32' : '0.72'}
              strokeDasharray={
                state === 'retrieving'
                  ? '18 10 6 10'
                  : state === 'thinking'
                    ? '10 8'
                    : state === 'error'
                      ? '4 6'
                      : 'none'
              }
            />
            {(state === 'retrieving' || state === 'thinking') && (
              <>
                <circle cx="60" cy="8.5" r="3.2" fill={coreColor} />
                <circle cx="60" cy="111.5" r="2.2" fill={ringStroke} fillOpacity="0.7" />
              </>
            )}
          </g>
        )}

        {/* Primary Faceted Rounded Silhouette (Unique mapU Sentinel Chassis) */}
        <g className={state === 'idle' ? 'gappa-anim-breathe' : state === 'completed' ? 'gappa-anim-complete' : ''}>
          {/* Sculpted Outer Navy Shell */}
          <path
            d="M60 15C79.5 15 95.5 23.8 101.2 40.2C105.6 52.8 105.6 69.2 101.2 81.8C95.5 98.2 79.5 106 60 106C40.5 106 24.5 98.2 18.8 81.8C14.4 69.2 14.4 52.8 18.8 40.2C24.5 23.8 40.5 15 60 15Z"
            fill={`url(#shell-${uid})`}
            stroke={`url(#rim-${uid})`}
            strokeWidth={compact ? '3.5' : '2.2'}
          />

          {/* Subtle Acoustic / Side Fin Accents (Architectural Enterprise Form) */}
          <path
            d="M14.5 52C11.8 52.8 10.5 56 10.5 60.5C10.5 65 11.8 68.2 14.5 69"
            stroke="#D4B875"
            strokeWidth={compact ? '3.2' : '2.4'}
            strokeLinecap="round"
            strokeOpacity={state === 'listening' ? '1' : '0.65'}
          />
          <path
            d="M105.5 52C108.2 52.8 109.5 56 109.5 60.5C109.5 65 108.2 68.2 105.5 69"
            stroke="#D4B875"
            strokeWidth={compact ? '3.2' : '2.4'}
            strokeLinecap="round"
            strokeOpacity={state === 'listening' ? '1' : '0.65'}
          />

          {/* Listening soundwave micro-arcs */}
          {!compact && state === 'listening' && (
            <>
              <path
                d="M6 54C3.8 57.5 3.8 63.5 6 67"
                stroke="#D4B875"
                strokeWidth="1.8"
                strokeLinecap="round"
                className="gappa-anim-respond"
              />
              <path
                d="M114 54C116.2 57.5 116.2 63.5 114 67"
                stroke="#D4B875"
                strokeWidth="1.8"
                strokeLinecap="round"
                className="gappa-anim-respond"
              />
            </>
          )}

          {/* Top Specular Brow Arc */}
          {!compact && (
            <path
              d="M36 25.5C43.2 21.8 51.3 20 60 20C68.7 20 76.8 21.8 84 25.5"
              stroke="#FFFFFF"
              strokeOpacity="0.16"
              strokeWidth="2"
              strokeLinecap="round"
            />
          )}

          {/* Crest Gold Intelligence Core (4-Point Geospatial Compass Star) */}
          <g
            className={
              state === 'thinking' || state === 'retrieving' || state === 'analysing'
                ? 'gappa-anim-core-pulse'
                : ''
            }
          >
            <circle cx="60" cy="31" r={compact ? '8' : '9.5'} fill={`url(#core-${uid})`} />
            <path
              d="M60 22.8L62.3 28.7L68.2 31L62.3 33.3L60 39.2L57.7 33.3L51.8 31L57.7 28.7L60 22.8Z"
              fill={state === 'error' ? '#F87171' : state === 'completed' ? '#34D399' : '#F3DFAA'}
              stroke="#061637"
              strokeWidth="0.8"
            />
          </g>

          {/* Recessed Optical Visor */}
          <rect
            x="24"
            y="45"
            width="72"
            height="40"
            rx="18"
            fill={`url(#visor-${uid})`}
            stroke={visorGlow}
            strokeOpacity={state === 'listening' || state === 'responding' ? '0.7' : '0.35'}
            strokeWidth={compact ? '2.5' : '1.6'}
          />

          {/* Expressive Optical Eyes / State Indicators inside Visor */}
          {state === 'idle' && (
            <g>
              <rect x="38" y="57" width="12" height="15" rx="6" fill="#F5E6BE" />
              <rect x="70" y="57" width="12" height="15" rx="6" fill="#F5E6BE" />
              {!compact && (
                <>
                  <circle cx="42.5" cy="61.5" r="2.2" fill="#FFFFFF" />
                  <circle cx="74.5" cy="61.5" r="2.2" fill="#FFFFFF" />
                </>
              )}
            </g>
          )}

          {state === 'listening' && (
            <g>
              {/* Attentive widened lenses angled slightly forward */}
              <rect x="36.5" y="55" width="14" height="18" rx="7" fill="#FFF7DE" />
              <rect x="69.5" y="55" width="14" height="18" rx="7" fill="#FFF7DE" />
              <circle cx="44" cy="62" r="3" fill="#0B1F49" />
              <circle cx="77" cy="62" r="3" fill="#0B1F49" />
              <circle cx="45.2" cy="60.6" r="1.4" fill="#FFFFFF" />
              <circle cx="78.2" cy="60.6" r="1.4" fill="#FFFFFF" />
            </g>
          )}

          {state === 'thinking' && (
            <g>
              {/* Focused narrowed contemplation lenses + central pulsing node */}
              <rect x="37" y="61" width="13" height="8" rx="4" fill="#E8CE8E" />
              <rect x="70" y="61" width="13" height="8" rx="4" fill="#E8CE8E" />
              <circle cx="60" cy="65" r="3" fill="#D4B875" className="gappa-anim-core-pulse" />
            </g>
          )}

          {state === 'retrieving' && (
            <g>
              {/* Dual optical search apertures with horizontal scan */}
              <circle cx="44" cy="65" r="6.5" stroke="#6EA2F5" strokeWidth="2.4" fill="#0E295E" />
              <circle cx="76" cy="65" r="6.5" stroke="#6EA2F5" strokeWidth="2.4" fill="#0E295E" />
              <circle cx="44" cy="65" r="2.6" fill="#EBF4FF" className="gappa-anim-core-pulse" />
              <circle cx="76" cy="65" r="2.6" fill="#EBF4FF" className="gappa-anim-core-pulse" />
              <line x1="53" y1="65" x2="67" y2="65" stroke="#D4B875" strokeWidth="1.8" strokeDasharray="2 3" />
            </g>
          )}

          {state === 'analysing' && (
            <g>
              {/* Precision structured signal bars inside visor */}
              <rect x="36" y="58" width="5" height="14" rx="2.5" fill="#D4B875" className="gappa-anim-signal" />
              <rect
                x="45"
                y="54"
                width="5"
                height="22"
                rx="2.5"
                fill="#F5E6BE"
                className="gappa-anim-signal"
                style={{ animationDelay: '160ms' }}
              />
              <rect
                x="57.5"
                y="56"
                width="5"
                height="18"
                rx="2.5"
                fill="#6EA2F5"
                className="gappa-anim-signal"
                style={{ animationDelay: '320ms' }}
              />
              <rect
                x="70"
                y="53"
                width="5"
                height="24"
                rx="2.5"
                fill="#F5E6BE"
                className="gappa-anim-signal"
                style={{ animationDelay: '480ms' }}
              />
              <rect
                x="79"
                y="59"
                width="5"
                height="12"
                rx="2.5"
                fill="#D4B875"
                className="gappa-anim-signal"
                style={{ animationDelay: '640ms' }}
              />
            </g>
          )}

          {state === 'responding' && (
            <g>
              {/* Warm conversational lenses + subtle voice bar */}
              <rect x="38" y="56.5" width="11.5" height="13" rx="5.75" fill="#FFF7DE" />
              <rect x="70.5" y="56.5" width="11.5" height="13" rx="5.75" fill="#FFF7DE" />
              <path
                d="M52 74C54.6 76.4 65.4 76.4 68 74"
                stroke="#34D399"
                strokeWidth="2.4"
                strokeLinecap="round"
                className="gappa-anim-respond"
              />
            </g>
          )}

          {state === 'completed' && (
            <g>
              {/* Gentle confident upturned optical arcs + emerald verification dot */}
              <path
                d="M37 64C39.2 59.5 47.8 59.5 50 64"
                stroke="#6EE7B7"
                strokeWidth="3.4"
                strokeLinecap="round"
              />
              <path
                d="M70 64C72.2 59.5 80.8 59.5 83 64"
                stroke="#6EE7B7"
                strokeWidth="3.4"
                strokeLinecap="round"
              />
              <path
                d="M54 73.5L58.2 77.2L66.5 70"
                stroke="#34D399"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </g>
          )}

          {state === 'error' && (
            <g>
              {/* Neutral non-alarming horizontal status dashes */}
              <rect x="37" y="62.5" width="13" height="4.5" rx="2.25" fill="#FCA5A5" />
              <rect x="70" y="62.5" width="13" height="4.5" rx="2.25" fill="#FCA5A5" />
              <circle cx="60" cy="74" r="2.2" fill="#F87171" />
            </g>
          )}

          {/* Bottom Chin Anchor Line */}
          {!compact && (
            <path
              d="M48 95.5H72"
              stroke="#D4B875"
              strokeOpacity="0.45"
              strokeWidth="2"
              strokeLinecap="round"
            />
          )}
        </g>
      </svg>
    </span>
  );
}
