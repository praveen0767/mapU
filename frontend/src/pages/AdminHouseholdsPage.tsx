import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search, Upload, UserPlus, X } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import type { Area, CoordinatorSummary, HouseholdSummary } from '../types';
import { VisitStatusBadge } from '../components/StatusBadge';

export function AdminHouseholdsPage() {
  const [households, setHouseholds] = useState<HouseholdSummary[]>([]);
  const [areas, setAreas] = useState<Area[]>([]);
  const [coordinators, setCoordinators] = useState<CoordinatorSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);

  const [search, setSearch] = useState('');
  const [areaId, setAreaId] = useState('');
  const [visitStatus, setVisitStatus] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Create Modal
  const [showCreate, setShowCreate] = useState(false);
  const [newCode, setNewCode] = useState('');
  const [newName, setNewName] = useState('');
  const [newAddress, setNewAddress] = useState('');
  const [newContact, setNewContact] = useState('');
  const [newAreaId, setNewAreaId] = useState('');
  const [newCoordId, setNewCoordId] = useState('');

  // CSV Import Modal
  const [showImport, setShowImport] = useState(false);
  const [csvText, setCsvText] = useState(
    'household_code,household_name,address,area_name,contact_number,coordinator_email\nHH-2001,Sample Family,45 Pine Street,Northgate Sector,555-0199,coordinator1@mapu.local'
  );

  // Reassign Modal
  const [assignTarget, setAssignTarget] = useState<HouseholdSummary | null>(null);
  const [assignCoordId, setAssignCoordId] = useState('');

  const loadData = async (targetPage = page) => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(targetPage), limit: '20' });
      if (search.trim()) params.set('search', search.trim());
      if (areaId) params.set('areaId', areaId);
      if (visitStatus) params.set('visitStatus', visitStatus);

      const res = await apiRequest<{
        households: HouseholdSummary[];
        pagination: { total: number; totalPages: number; page: number };
      }>(`/households?${params.toString()}`);

      setHouseholds(res.households);
      setTotal(res.pagination.total);
      setTotalPages(res.pagination.totalPages);
      setPage(res.pagination.page);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load households.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    Promise.all([
      apiRequest<{ areas: Area[] }>('/areas'),
      apiRequest<{ coordinators: CoordinatorSummary[] }>('/coordinators'),
    ]).then(([aRes, cRes]) => {
      setAreas(aRes.areas);
      setCoordinators(cRes.coordinators.filter((c) => c.is_active));
      if (aRes.areas[0]) setNewAreaId(String(aRes.areas[0].id));
    });
  }, []);

  useEffect(() => {
    loadData(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, areaId, visitStatus]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      await apiRequest('/households', {
        method: 'POST',
        body: JSON.stringify({
          householdCode: newCode,
          householdName: newName,
          address: newAddress,
          contactNumber: newContact || null,
          areaId: Number(newAreaId),
          coordinatorId: newCoordId ? Number(newCoordId) : null,
        }),
      });
      setShowCreate(false);
      setNewCode('');
      setNewName('');
      setNewAddress('');
      setNewContact('');
      setNewCoordId('');
      setSuccess('Household registered successfully.');
      loadData(1);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to register household.');
    }
  };

  const handleImportCsv = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await apiRequest<{ importedCount: number; skippedCount: number }>('/households/import', {
        method: 'POST',
        body: JSON.stringify({ csvText }),
      });
      setShowImport(false);
      setSuccess(`Imported ${res.importedCount} households (${res.skippedCount} skipped).`);
      loadData(1);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'CSV import failed.');
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTarget || !assignCoordId) return;
    setError('');
    setSuccess('');
    try {
      await apiRequest('/assignments', {
        method: 'POST',
        body: JSON.stringify({
          householdId: assignTarget.id,
          coordinatorId: Number(assignCoordId),
        }),
      });
      setAssignTarget(null);
      setAssignCoordId('');
      setSuccess('Coordinator assignment updated.');
      loadData(page);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to assign coordinator.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Households Management</h1>
          <p className="text-sm text-slate-600">
            Register households, import CSV records, and assign field coordinators.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowImport(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
          >
            <Upload className="w-4 h-4" /> Import CSV
          </button>
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
          >
            <Plus className="w-4 h-4" /> Register Household
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700">{error}</div>
      )}
      {success && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-700">
          {success}
        </div>
      )}

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search code, name, address..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
        </div>
        <select
          value={areaId}
          onChange={(e) => setAreaId(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Areas</option>
          {areas.map((a) => (
            <option key={a.id} value={a.id}>
              {a.area_name}
            </option>
          ))}
        </select>
        <select
          value={visitStatus}
          onChange={(e) => setVisitStatus(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Visit Statuses</option>
          <option value="pending_visit1">Pending Visit 1</option>
          <option value="visit1_draft">Visit 1 Draft</option>
          <option value="pending_visit2">Awaiting Visit 2</option>
          <option value="visit2_draft">Visit 2 Draft</option>
          <option value="completed">Completed</option>
        </select>
      </div>

      {/* Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">Household</th>
                <th className="px-4 py-3 font-medium">Area</th>
                <th className="px-4 py-3 font-medium">Coordinator</th>
                <th className="px-4 py-3 font-medium">Visit 1</th>
                <th className="px-4 py-3 font-medium">Visit 2</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    Loading...
                  </td>
                </tr>
              ) : households.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No households found.
                  </td>
                </tr>
              ) : (
                households.map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <Link
                        to={`/households/${h.id}`}
                        className="font-medium text-slate-900 hover:text-blue-600"
                      >
                        {h.household_name}
                      </Link>
                      <div className="text-xs text-slate-500">
                        <span className="font-mono">{h.household_code}</span> • {h.address}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{h.area_name}</td>
                    <td className="px-4 py-3 text-slate-700">
                      {h.coordinator_name || <span className="text-slate-400">Unassigned</span>}
                    </td>
                    <td className="px-4 py-3">
                      <VisitStatusBadge status={h.visit1_status} />
                    </td>
                    <td className="px-4 py-3">
                      <VisitStatusBadge status={h.visit2_status} />
                    </td>
                    <td className="px-4 py-3 text-right space-x-2 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => {
                          setAssignTarget(h);
                          setAssignCoordId(h.coordinator_id ? String(h.coordinator_id) : '');
                        }}
                        className="inline-flex items-center gap-1 text-xs font-medium text-slate-700 hover:text-blue-600"
                      >
                        <UserPlus className="w-3.5 h-3.5" /> Assign
                      </button>
                      <Link
                        to={`/households/${h.id}`}
                        className="text-xs font-medium text-blue-600 hover:text-blue-700"
                      >
                        Profile
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div className="px-4 py-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {page} of {totalPages} ({total} total)
            </span>
            <div className="flex gap-2">
              <button
                disabled={page <= 1}
                onClick={() => loadData(page - 1)}
                className="px-3 py-1 border border-slate-300 rounded disabled:opacity-50"
              >
                Previous
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => loadData(page + 1)}
                className="px-3 py-1 border border-slate-300 rounded disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Register Household Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-5 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-slate-900">Register Household</h2>
              <button onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Household Code *</label>
                <input
                  required
                  value={newCode}
                  onChange={(e) => setNewCode(e.target.value)}
                  placeholder="e.g. HH-1021"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Household / Head Name *</label>
                <input
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Verma Residence"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Area *</label>
                <select
                  required
                  value={newAreaId}
                  onChange={(e) => setNewAreaId(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                >
                  {areas.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.area_name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Address (Optional)</label>
                <input
                  value={newAddress}
                  onChange={(e) => setNewAddress(e.target.value)}
                  placeholder="Street, block, or landmark"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Contact Number (Optional)
                </label>
                <input
                  value={newContact}
                  onChange={(e) => setNewContact(e.target.value)}
                  placeholder="Optional phone number"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Assign Coordinator (Optional)
                </label>
                <select
                  value={newCoordId}
                  onChange={(e) => setNewCoordId(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Unassigned</option>
                  {coordinators.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 text-xs font-medium border border-slate-300 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Save Household
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CSV Import Modal */}
      {showImport && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-5 shadow-lg">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">Import Households via CSV</h2>
              <button onClick={() => setShowImport(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-slate-500 mb-3">
              Required columns: <code>household_code,household_name,address,area_name</code>. Optional:{' '}
              <code>contact_number,coordinator_email</code>.
            </p>
            <form onSubmit={handleImportCsv} className="space-y-3">
              <textarea
                rows={7}
                value={csvText}
                onChange={(e) => setCsvText(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono border border-slate-300 rounded-lg"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowImport(false)}
                  className="px-4 py-2 text-xs font-medium border border-slate-300 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Run Import
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Assign Coordinator Modal */}
      {assignTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-sm w-full p-5 shadow-lg">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">Assign Coordinator</h2>
              <button onClick={() => setAssignTarget(null)} className="text-slate-400 hover:text-slate-700">
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-slate-600 mb-3">
              Household: <strong>{assignTarget.household_name}</strong> ({assignTarget.household_code})
            </p>
            <form onSubmit={handleAssign} className="space-y-3">
              <select
                required
                value={assignCoordId}
                onChange={(e) => setAssignCoordId(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="">Select coordinator...</option>
                {coordinators.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.full_name} ({c.email})
                  </option>
                ))}
              </select>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setAssignTarget(null)}
                  className="px-4 py-2 text-xs font-medium border border-slate-300 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Save Assignment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
