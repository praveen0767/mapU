import type {
  AnswerPayload,
  FamilyFeedback,
  FamilyMemberInput,
  SharedBoothIssues,
} from '../types';

export type PendingSyncStatus = 'pending_sync' | 'syncing' | 'failed';

export interface PendingSubmission {
  visitId: string;
  assignmentId: string;
  versionLock: number;
  idempotencyKey: string;
  answers: AnswerPayload[];
  respondentName?: string;
  respondentNameConsent?: boolean;
  status: PendingSyncStatus;
  lastError?: string;
  updatedAt: string;
}

export interface PendingFamilySubmission {
  visitId: string;
  versionLock: number;
  idempotencyKey: string;
  members: FamilyMemberInput[];
  answers?: Array<{ question_id: string; elector_id?: string | null; text_value?: string | null }>;
  sharedBoothIssues: SharedBoothIssues;
  familyFeedback: FamilyFeedback;
  submit: boolean;
  status: PendingSyncStatus;
  lastError?: string;
  updatedAt: string;
}

const DB_NAME = 'mapu_offline_queue';
const DB_VERSION = 2;
const STORE_NAME = 'pending_submissions';
const FAMILY_STORE_NAME = 'pending_family_submissions';

function openQueueDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'visitId' });
      }
      if (!db.objectStoreNames.contains(FAMILY_STORE_NAME)) {
        db.createObjectStore(FAMILY_STORE_NAME, { keyPath: 'visitId' });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error || new Error('Failed to open IndexedDB'));
  });
}

export async function savePendingSubmission(item: PendingSubmission): Promise<void> {
  try {
    const db = await openQueueDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      tx.objectStore(STORE_NAME).put(item);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Best-effort local durability; never crash form flow
  }
}

export async function removePendingSubmission(visitId: string): Promise<void> {
  try {
    const db = await openQueueDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      tx.objectStore(STORE_NAME).delete(visitId);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // ignore
  }
}

export async function getPendingSubmission(visitId: string): Promise<PendingSubmission | null> {
  try {
    const db = await openQueueDb();
    const res = await new Promise<PendingSubmission | null>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const req = tx.objectStore(STORE_NAME).get(visitId);
      req.onsuccess = () => resolve((req.result as PendingSubmission) || null);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return res;
  } catch {
    return null;
  }
}

export async function savePendingFamilySubmission(
  item: PendingFamilySubmission
): Promise<void> {
  try {
    const db = await openQueueDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(FAMILY_STORE_NAME, 'readwrite');
      tx.objectStore(FAMILY_STORE_NAME).put(item);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Best-effort local durability
  }
}

export async function getPendingFamilySubmission(
  visitId: string
): Promise<PendingFamilySubmission | null> {
  try {
    const db = await openQueueDb();
    const res = await new Promise<PendingFamilySubmission | null>((resolve, reject) => {
      const tx = db.transaction(FAMILY_STORE_NAME, 'readonly');
      const req = tx.objectStore(FAMILY_STORE_NAME).get(visitId);
      req.onsuccess = () => resolve((req.result as PendingFamilySubmission) || null);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return res;
  } catch {
    return null;
  }
}

export async function removePendingFamilySubmission(visitId: string): Promise<void> {
  try {
    const db = await openQueueDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(FAMILY_STORE_NAME, 'readwrite');
      tx.objectStore(FAMILY_STORE_NAME).delete(visitId);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // ignore
  }
}
