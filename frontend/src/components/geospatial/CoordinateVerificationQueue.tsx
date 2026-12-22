'use client';

import { useEffect, useMemo, useState } from 'react';
import {
  CheckCircle2,
  MapPin,
  MousePointerClick,
  Search,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { StatusPill } from '../ui/EnterprisePrimitives';
import type { BoothGeospatialOut, CoordinateStatus } from './types';

interface CoordinateVerificationQueueProps {
  booths: BoothGeospatialOut[];
  selectedBoothId: string | null;
  onSelectBooth: (boothId: string) => void;
  mapPickMode: boolean;
  onToggleMapPickMode: (enabled: boolean) => void;
  pickedCoordinate: { longitude: number; latitude: number } | null;
  onPreviewPinChange: (
    pin: { boothId: string; boothCode: string; longitude: number; latitude: number } | null
  ) => void;
  onCoordinateUpdated: () => Promise<void>;
}

export function CoordinateVerificationQueue({
  booths,
  selectedBoothId,
  onSelectBooth,
  mapPickMode,
  onToggleMapPickMode,
  pickedCoordinate,
  onPreviewPinChange,
  onCoordinateUpdated,
}: CoordinateVerificationQueueProps) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | CoordinateStatus>('all');

  const [longitude, setLongitude] = useState('');
  const [latitude, setLatitude] = useState('');
  const [source, setSource] = useState('');
  const [sourceRef, setSourceRef] = useState('');
  const [reviewNotes, setReviewNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null);

  const selectedBooth = useMemo(
    () => booths.find((b) => b.booth_id === selectedBoothId) || booths[0] || null,
    [booths, selectedBoothId]
  );

  // Sync form inputs whenever the selected booth changes
  useEffect(() => {
    if (!selectedBooth) return;
    if (selectedBooth.candidate) {
      setLongitude(String(selectedBooth.candidate.longitude));
      setLatitude(String(selectedBooth.candidate.latitude));
      setSource(selectedBooth.candidate.source || '');
      setSourceRef(selectedBooth.candidate.source_reference || '');
    } else if (selectedBooth.longitude !== null && selectedBooth.latitude !== null) {
      setLongitude(String(selectedBooth.longitude));
      setLatitude(String(selectedBooth.latitude));
      setSource(selectedBooth.coordinate_source || '');
      setSourceRef(selectedBooth.source_reference || '');
    } else {
      setLongitude('');
      setLatitude('');
      setSource('');
      setSourceRef('');
    }
    setReviewNotes(selectedBooth.review_notes || '');
    setFeedback(null);
  }, [selectedBooth]);

  // Apply coordinate picked directly on the MapLibre canvas
  useEffect(() => {
    if (pickedCoordinate) {
      setLongitude(String(pickedCoordinate.longitude));
      setLatitude(String(pickedCoordinate.latitude));
      onToggleMapPickMode(false);
    }
  }, [pickedCoordinate, onToggleMapPickMode]);

  // Show live candidate preview pin on map while Admin edits valid coordinates
  useEffect(() => {
    if (!selectedBooth) {
      onPreviewPinChange(null);
      return;
    }
    const lon = Number(longitude);
    const lat = Number(latitude);
    if (
      longitude.trim() !== '' &&
      latitude.trim() !== '' &&
      Number.isFinite(lon) &&
      Number.isFinite(lat) &&
      lon >= -180 &&
      lon <= 180 &&
      lat >= -90 &&
      lat <= 90
    ) {
      onPreviewPinChange({
        boothId: selectedBooth.booth_id,
        boothCode: selectedBooth.booth_code,
        longitude: lon,
        latitude: lat,
      });
    } else {
      onPreviewPinChange(null);
    }
  }, [selectedBooth, longitude, latitude, onPreviewPinChange]);

  const filteredBooths = useMemo(() => {
    const q = search.trim().toLowerCase();
    return booths.filter((b) => {
      if (statusFilter !== 'all' && b.coordinate_status !== statusFilter) return false;
      if (!q) return true;
      return (
        b.booth_code.toLowerCase().includes(q) ||
        b.polling_station_name.toLowerCase().includes(q)
      );
    });
  }, [booths, search, statusFilter]);

  const handleSubmitCandidate = async () => {
    if (!selectedBooth) return;
    const lon = Number(longitude);
    const lat = Number(latitude);
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) {
      setFeedback({ type: 'err', msg: 'Enter valid numeric WGS84 longitude and latitude.' });
      return;
    }
    if (source.trim().length < 3 || sourceRef.trim().length < 3) {
      setFeedback({
        type: 'err',
        msg: 'Coordinate source and source URL/reference are required.',
      });
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    try {
      await apiRequest(`/geospatial/booths/${selectedBooth.booth_id}/candidate`, {
        method: 'POST',
        body: JSON.stringify({
          longitude: lon,
          latitude: lat,
          coordinate_source: source.trim(),
          source_reference: sourceRef.trim(),
          review_notes: reviewNotes.trim() || null,
        }),
      });
      await onCoordinateUpdated();
      setFeedback({
        type: 'ok',
        msg: `Candidate coordinate staged for ${selectedBooth.booth_code} (audit logged).`,
      });
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiError ? err.message : 'Failed to stage candidate coordinate.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerify = async () => {
    if (!selectedBooth) return;
    const lon = longitude.trim() ? Number(longitude) : null;
    const lat = latitude.trim() ? Number(latitude) : null;
    if (lon === null || lat === null || !Number.isFinite(lon) || !Number.isFinite(lat)) {
      setFeedback({
        type: 'err',
        msg: 'Provide valid longitude & latitude (or stage a candidate) before verifying.',
      });
      return;
    }
    if (source.trim().length < 3 || sourceRef.trim().length < 3) {
      setFeedback({
        type: 'err',
        msg: 'Source name and verifiable source reference are mandatory for approval.',
      });
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    try {
      await apiRequest(`/geospatial/booths/${selectedBooth.booth_id}/verify`, {
        method: 'POST',
        body: JSON.stringify({
          longitude: lon,
          latitude: lat,
          coordinate_source: source.trim(),
          source_reference: sourceRef.trim(),
          review_notes: reviewNotes.trim() || null,
        }),
      });
      onPreviewPinChange(null);
      await onCoordinateUpdated();
      setFeedback({
        type: 'ok',
        msg: `${selectedBooth.booth_code} verified and published to map (audit logged).`,
      });
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiError ? err.message : 'Failed to verify booth coordinate.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = async (resetToUnavailable: boolean) => {
    if (!selectedBooth) return;
    const reason =
      reviewNotes.trim().length >= 3
        ? reviewNotes.trim()
        : resetToUnavailable
          ? 'Reset to unavailable awaiting official polling-station location confirmation.'
          : 'Candidate coordinate rejected during Admin verification.';
    setSubmitting(true);
    setFeedback(null);
    try {
      await apiRequest(`/geospatial/booths/${selectedBooth.booth_id}/reject`, {
        method: 'POST',
        body: JSON.stringify({
          review_notes: reason,
          reset_to_unavailable: resetToUnavailable,
        }),
      });
      onPreviewPinChange(null);
      await onCoordinateUpdated();
      setFeedback({
        type: 'ok',
        msg: `${selectedBooth.booth_code} marked ${resetToUnavailable ? 'unavailable' : 'rejected'} (audit logged).`,
      });
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiError ? err.message : 'Failed to reject coordinate.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-3 text-xs">
      <div className="rounded-md border border-mapu-navy/20 bg-mapu-tint/50 p-2.5 space-y-1">
        <div className="flex items-center gap-1.5 font-bold text-mapu-navy text-[11px]">
          <ShieldCheck className="w-3.5 h-3.5" />
          <span>Admin Coordinate Verification Queue</span>
        </div>
        <p className="text-[10px] text-mapu-muted leading-snug">
          Verify official polling-station GPS locations with source provenance. Every action is
          audit-logged in PostgreSQL.
        </p>
      </div>

      {/* Queue Search + Status Filter */}
      <div className="flex items-center gap-1.5">
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search 48 booths..."
            className="w-full h-8 rounded border border-mapu-border bg-white pl-7 pr-2 text-xs"
          />
        </div>
        <select
          aria-label="Filter verification status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as 'all' | CoordinateStatus)}
          className="h-8 rounded border border-mapu-border bg-white px-2 text-[11px] font-semibold text-mapu-navy"
        >
          <option value="all">All ({booths.length})</option>
          <option value="unavailable">Unavailable</option>
          <option value="candidate">Candidate</option>
          <option value="verified">Verified</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {/* Compact Scrollable Booth Queue */}
      <div className="max-h-40 overflow-y-auto rounded-md border border-mapu-border divide-y divide-mapu-border bg-white">
        {filteredBooths.map((b) => {
          const active = selectedBooth?.booth_id === b.booth_id;
          return (
            <button
              key={b.booth_id}
              type="button"
              onClick={() => onSelectBooth(b.booth_id)}
              className={`w-full text-left px-2.5 py-2 flex items-center justify-between gap-2 transition-colors ${
                active ? 'bg-mapu-tint/70' : 'hover:bg-mapu-canvas'
              }`}
            >
              <div className="min-w-0">
                <div className="font-mono font-bold text-mapu-navy text-[11px]">{b.booth_code}</div>
                <div className="text-[11px] text-mapu-text truncate">{b.polling_station_name}</div>
              </div>
              <StatusPill
                label={b.coordinate_status}
                tone={
                  b.coordinate_status === 'verified'
                    ? 'emerald'
                    : b.coordinate_status === 'candidate'
                      ? 'gold'
                      : 'slate'
                }
              />
            </button>
          );
        })}
      </div>

      {/* Active Booth Verification Form */}
      {selectedBooth && (
        <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2.5">
          <div>
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono font-bold text-mapu-navy">{selectedBooth.booth_code}</span>
              <StatusPill
                label={selectedBooth.coordinate_status}
                tone={
                  selectedBooth.coordinate_status === 'verified'
                    ? 'emerald'
                    : selectedBooth.coordinate_status === 'candidate'
                      ? 'gold'
                      : 'slate'
                }
              />
            </div>
            <div className="text-[11px] font-medium text-mapu-text mt-0.5 leading-snug">
              {selectedBooth.polling_station_name}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onToggleMapPickMode(!mapPickMode)}
            className={`w-full inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded border text-[11px] font-semibold transition-colors ${
              mapPickMode
                ? 'bg-amber-600 text-white border-amber-700'
                : 'bg-mapu-canvas text-mapu-navy border-mapu-border hover:bg-mapu-tint'
            }`}
          >
            <MousePointerClick className="w-3.5 h-3.5" />
            <span>
              {mapPickMode ? 'Cancel Map Pick (Click Map Now)' : 'Pick Candidate Point on Map'}
            </span>
          </button>

          <div className="grid grid-cols-2 gap-2">
            <label className="space-y-0.5">
              <span className="text-[10px] font-bold uppercase text-mapu-muted">Latitude (°N)</span>
              <input
                type="number"
                step="0.000001"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                placeholder="15.676300"
                className="w-full h-8 rounded border border-mapu-border px-2 font-mono text-xs"
              />
            </label>
            <label className="space-y-0.5">
              <span className="text-[10px] font-bold uppercase text-mapu-muted">
                Longitude (°E)
              </span>
              <input
                type="number"
                step="0.000001"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                placeholder="73.749500"
                className="w-full h-8 rounded border border-mapu-border px-2 font-mono text-xs"
              />
            </label>
          </div>

          <label className="block space-y-0.5">
            <span className="text-[10px] font-bold uppercase text-mapu-muted">
              Coordinate Source
            </span>
            <input
              type="text"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder="e.g., CEO Goa Nazri Naksha / Field GPS Survey"
              className="w-full h-8 rounded border border-mapu-border px-2 text-xs"
            />
          </label>

          <label className="block space-y-0.5">
            <span className="text-[10px] font-bold uppercase text-mapu-muted">
              Source URL or Document Reference
            </span>
            <input
              type="text"
              value={sourceRef}
              onChange={(e) => setSourceRef(e.target.value)}
              placeholder="https://ceo.goa.gov.in/... or official document ref"
              className="w-full h-8 rounded border border-mapu-border px-2 font-mono text-[11px]"
            />
          </label>

          <label className="block space-y-0.5">
            <span className="text-[10px] font-bold uppercase text-mapu-muted">Review Notes</span>
            <textarea
              rows={2}
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              placeholder="Verification evidence or rejection reason..."
              className="w-full rounded border border-mapu-border px-2 py-1 text-xs"
            />
          </label>

          {selectedBooth.candidate?.within_constituency_boundary === false && (
            <div className="rounded border border-red-200 bg-red-50 px-2.5 py-1.5 text-[11px] text-red-800 flex items-center gap-1.5">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
              <span>Warning: candidate coordinate falls outside the constituency polygon.</span>
            </div>
          )}

          {feedback && (
            <div
              className={`rounded px-2.5 py-1.5 text-[11px] border ${
                feedback.type === 'ok'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                  : 'bg-red-50 border-red-200 text-red-800'
              }`}
            >
              {feedback.msg}
            </div>
          )}

          <div className="grid grid-cols-2 gap-1.5 pt-1">
            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmitCandidate}
              className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded border border-amber-300 bg-amber-50 text-amber-900 font-semibold hover:bg-amber-100 disabled:opacity-50"
            >
              <MapPin className="w-3.5 h-3.5" />
              <span>Stage Candidate</span>
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={handleVerify}
              className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded bg-emerald-700 text-white font-semibold hover:bg-emerald-800 disabled:opacity-50"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Approve &amp; Verify</span>
            </button>
          </div>

          {(selectedBooth.coordinate_status === 'candidate' ||
            selectedBooth.coordinate_status === 'verified') && (
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleReject(false)}
                className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded border border-red-200 bg-red-50 text-red-800 font-semibold hover:bg-red-100 disabled:opacity-50"
              >
                <XCircle className="w-3.5 h-3.5" />
                <span>Reject</span>
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleReject(true)}
                className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded border border-mapu-border bg-white text-mapu-muted font-semibold hover:text-mapu-navy disabled:opacity-50"
              >
                <span>Reset Unavailable</span>
              </button>
            </div>
          )}

          {selectedBooth.verified_by_name && selectedBooth.verified_at && (
            <div className="text-[10px] text-mapu-muted pt-1 border-t border-mapu-border">
              Last reviewer: <span className="font-semibold">{selectedBooth.verified_by_name}</span>{' '}
              · {new Date(selectedBooth.verified_at).toLocaleString()}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
