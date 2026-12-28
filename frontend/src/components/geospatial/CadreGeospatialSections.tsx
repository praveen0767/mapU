'use client';

import { MapPin, Users } from 'lucide-react';
import { CadreWhatsAppLink } from '../cadres/CadreWhatsAppLink';
import { cadreDensityColor } from './mapLayers';
import type { ConstituencyCadreGeospatialOut } from './types';

interface CadreConstituencyCardProps {
  cadreData: ConstituencyCadreGeospatialOut | null;
  onSelectBooth?: (boothId: string) => void;
}

export function CadreConstituencyCard({
  cadreData,
  onSelectBooth,
}: CadreConstituencyCardProps) {
  if (!cadreData) return null;

  const boothsByCadreCount = [...cadreData.booths].sort(
    (a, b) => b.cadre_count - a.cadre_count || a.booth_number - b.booth_number
  );

  return (
    <div className="rounded-lg border border-violet-200 bg-violet-50/40 p-3 space-y-2.5 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-violet-900">
          <Users className="w-3.5 h-3.5" />
          <span>Party Cadre Presence</span>
        </span>
        <span className="px-1.5 py-0.5 rounded bg-violet-100 border border-violet-200 text-[10px] font-mono font-bold text-violet-900">
          {cadreData.total_cadres.toLocaleString()} cadres
        </span>
      </div>

      <div className="grid grid-cols-3 gap-1.5">
        <div className="rounded bg-white border border-violet-100 px-2 py-1.5">
          <div className="text-[9.5px] text-mapu-muted leading-tight">Cadre booths</div>
          <div className="font-mono text-sm font-bold text-violet-900">
            {cadreData.booths_with_cadres.toLocaleString()}
          </div>
        </div>
        <div className="rounded bg-white border border-violet-100 px-2 py-1.5">
          <div className="text-[9.5px] text-mapu-muted leading-tight">Mapped pins</div>
          <div className="font-mono text-sm font-bold text-violet-900">
            {cadreData.mapped_booths.toLocaleString()}
          </div>
        </div>
        <div className="rounded bg-white border border-violet-100 px-2 py-1.5">
          <div className="text-[9.5px] text-mapu-muted leading-tight">Unmapped</div>
          <div className="font-mono text-sm font-bold text-violet-900">
            {cadreData.unmapped_booths.toLocaleString()}
          </div>
        </div>
      </div>

      {cadreData.villages.length > 0 && (
        <div className="text-[10px] text-mapu-muted leading-snug">
          <span className="font-semibold text-violet-900">Villages:</span>{' '}
          {cadreData.villages.join(', ')}
        </div>
      )}

      {boothsByCadreCount.length > 0 ? (
        <div className="space-y-1">
          <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
            Cadre booths · plotted at verified polling-station coordinates
          </div>
          <div className="max-h-44 overflow-y-auto rounded border border-violet-100 divide-y divide-violet-100 bg-white">
            {boothsByCadreCount.map((b) => {
              const mapped = b.longitude !== null && b.latitude !== null;
              const color = cadreDensityColor(b.cadre_count);
              const body = (
                <>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0 ring-2 ring-white"
                        style={{ backgroundColor: color }}
                        aria-hidden="true"
                      />
                      <span className="font-mono text-[11px] font-bold text-violet-900">
                        {b.booth_code}
                      </span>
                      {!mapped && (
                        <span className="px-1 py-0.5 rounded bg-slate-100 border border-slate-200 text-[9px] font-semibold text-slate-600">
                          No GPS
                        </span>
                      )}
                    </div>
                    <div className="text-[10px] text-mapu-muted truncate">
                      {b.villages.join(', ')}
                    </div>
                  </div>
                  <span className="shrink-0 px-1.5 py-0.5 rounded bg-violet-50 border border-violet-200 text-[10px] font-mono font-bold text-violet-900">
                    {b.cadre_count}
                  </span>
                </>
              );
              return onSelectBooth ? (
                <button
                  key={b.booth_id}
                  type="button"
                  onClick={() => onSelectBooth(b.booth_id)}
                  title={b.polling_station_name}
                  className="w-full text-left px-2.5 py-1.5 hover:bg-violet-50 transition-colors flex items-center justify-between gap-2"
                >
                  {body}
                </button>
              ) : (
                <div
                  key={b.booth_id}
                  title={b.polling_station_name}
                  className="px-2.5 py-1.5 flex items-center justify-between gap-2"
                >
                  {body}
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <p className="text-[11px] text-mapu-muted">
          No party cadre members are mapped to polling booths in this constituency.
        </p>
      )}

      <p className="text-[10px] text-mapu-muted leading-snug">
        Cadre records carry no separate GPS coordinates; each count badge is plotted at its mapped
        polling station coordinate. Booths without verified coordinates remain in the list but are
        not placed on the map.
      </p>
    </div>
  );
}

interface BoothCadreCardProps {
  boothId: string;
  cadreData: ConstituencyCadreGeospatialOut | null;
}

export function BoothCadreCard({ boothId, cadreData }: BoothCadreCardProps) {
  const boothCadre = cadreData?.booths.find((b) => b.booth_id === boothId) || null;
  const count = boothCadre?.cadre_count ?? 0;
  const mapped =
    boothCadre !== null && boothCadre.longitude !== null && boothCadre.latitude !== null;

  return (
    <div className="rounded-lg border border-violet-200 bg-white p-3 space-y-2.5 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-violet-900">
          <Users className="w-3.5 h-3.5" />
          <span>Party Cadres ({count})</span>
        </span>
        {count > 0 && (
          <span
            className={`px-1.5 py-0.5 rounded text-[10px] font-semibold border ${
              mapped
                ? 'bg-violet-50 border-violet-200 text-violet-900'
                : 'bg-slate-50 border-slate-200 text-slate-700'
            }`}
          >
            {mapped ? 'Plotted at booth' : 'Unmapped coordinate'}
          </span>
        )}
      </div>

      {!boothCadre || count === 0 ? (
        <p className="text-[11px] text-mapu-muted">
          No party cadre members are mapped to this polling station.
        </p>
      ) : (
        <>
          {boothCadre.villages.length > 0 && (
            <div className="text-[10px] text-mapu-muted leading-snug">
              <span className="font-semibold text-violet-900">Villages:</span>{' '}
              {boothCadre.villages.join(', ')}
            </div>
          )}
          <div className="max-h-48 overflow-y-auto rounded border border-violet-100 divide-y divide-violet-100 bg-violet-50/20">
            {boothCadre.cadres.map((cm) => (
              <div
                key={cm.id}
                className="px-2.5 py-1.5 bg-white flex items-start justify-between gap-2"
              >
                <div className="min-w-0">
                  <div className="font-medium text-mapu-text truncate">
                    <span className="font-mono text-[10px] text-violet-700 mr-1.5">
                      #{cm.serial_number}
                    </span>
                    {cm.full_name}
                  </div>
                  <div className="text-[10px] text-mapu-muted truncate flex items-center gap-1">
                    <MapPin className="w-2.5 h-2.5 shrink-0" />
                    <span>{cm.village}</span>
                  </div>
                </div>
                {cm.phone_number && (
                  <CadreWhatsAppLink
                    cadre={{
                      ...cm,
                      booth_code: boothCadre.booth_code,
                      booth_name: boothCadre.polling_station_name,
                      booth_short: boothCadre.booth_short,
                      booth_number: boothCadre.booth_number,
                      constituency_code: cadreData?.constituency_code,
                    }}
                    className="shrink-0 inline-flex items-center gap-1 text-[10px] font-mono font-semibold text-emerald-700 hover:text-emerald-900 hover:underline"
                    iconClassName="w-2.5 h-2.5"
                  />
                )}
              </div>
            ))}
          </div>
          <p className="text-[10px] text-mapu-muted leading-snug">
            Mapped to this polling station for cadre coordination. Individual cadre coordinates are
            not collected. Click a phone number to open WhatsApp with a pre-filled message.
          </p>
        </>
      )}
    </div>
  );
}
