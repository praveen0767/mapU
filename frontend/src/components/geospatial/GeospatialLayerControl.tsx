'use client';

import { Layers, ShieldAlert } from 'lucide-react';
import type {
  ActiveMarkerMode,
  LayerVisibilityState,
  MapLayerConfigOut,
} from './types';

interface GeospatialLayerControlProps {
  layers: MapLayerConfigOut[];
  visibility: LayerVisibilityState;
  onToggleLayer: (layerId: keyof LayerVisibilityState) => void;
  markerMode: ActiveMarkerMode;
  onChangeMarkerMode: (mode: ActiveMarkerMode) => void;
  markerSectionTitle?: string;
  markerSectionHint?: string;
}

function getLayerRangeLabel(layers: MapLayerConfigOut[]): string | null {
  const codes = layers.map((layer) => layer.code).filter(Boolean);
  if (codes.length === 0) return null;
  if (codes.length === 1) return codes[0];
  return `${codes[0]}–${codes[codes.length - 1]}`;
}

const MODE_OPTIONS: Array<{ id: ActiveMarkerMode; label: string }> = [
  { id: 'operational', label: 'Operational' },
  { id: 'visit_1', label: 'Visit 1' },
  { id: 'visit_2', label: 'Visit 2' },
  { id: 'overall', label: 'Overall' },
  { id: 'quality', label: 'Data Quality' },
];

export function GeospatialLayerControl({
  layers,
  visibility,
  onToggleLayer,
  markerMode,
  onChangeMarkerMode,
  markerSectionTitle = 'Marker Analytical Mode',
  markerSectionHint,
}: GeospatialLayerControlProps) {
  const layerRangeLabel = getLayerRangeLabel(layers);

  return (
    <div className="space-y-3">
      <div className="space-y-1.5">
        <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
          <Layers className="w-3.5 h-3.5 text-mapu-navy" />
          <span>{markerSectionTitle}</span>
        </div>
        {markerSectionHint && (
          <p className="text-[10px] text-mapu-muted leading-snug">{markerSectionHint}</p>
        )}
        <div className="grid grid-cols-3 gap-1">
          {MODE_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onChangeMarkerMode(opt.id)}
              className={`px-2 py-1.5 rounded text-[11px] font-semibold border transition-colors ${
                markerMode === opt.id
                  ? 'bg-mapu-navy text-white border-mapu-navy'
                  : 'bg-white text-mapu-muted border-mapu-border hover:text-mapu-navy hover:bg-mapu-canvas'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-1.5">
        <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
          GIS Layers{layerRangeLabel ? ` (${layerRangeLabel})` : ''}
        </div>
        <div className="space-y-1.5">
          {layers.map((layer) => {
            const key = layer.layer_id as keyof LayerVisibilityState;
            const checked = Boolean(visibility[key]);
            return (
              <label
                key={layer.layer_id}
                className={`flex items-start gap-2 rounded-md border px-2.5 py-2 text-xs transition-colors cursor-pointer ${
                  checked
                    ? 'border-mapu-navy/30 bg-mapu-tint/40'
                    : 'border-mapu-border bg-white hover:bg-mapu-canvas/60'
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => onToggleLayer(key)}
                  className="mt-0.5 rounded border-mapu-border text-mapu-navy"
                />
                <div className="min-w-0 flex-1 space-y-0.5">
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="font-semibold text-mapu-navy truncate">
                      {layer.code}. {layer.title}
                    </span>
                    <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-white border border-mapu-border text-mapu-muted shrink-0">
                      {layer.feature_count}
                    </span>
                  </div>
                  <p className="text-[10px] text-mapu-muted leading-snug">{layer.description}</p>
                  {!layer.available && layer.unavailable_reason && (
                    <div className="flex items-start gap-1 text-[10px] text-amber-800 pt-0.5">
                      <ShieldAlert className="w-3 h-3 shrink-0 mt-0.5" />
                      <span>{layer.unavailable_reason}</span>
                    </div>
                  )}
                </div>
              </label>
            );
          })}
        </div>
      </div>
    </div>
  );
}
