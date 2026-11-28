// /api/vault wrappers (owned by lane C).
import {api} from './api';
import type {AssetKind, AssetRecord, VaultSearchResult} from './types-shared';

export type VaultQuery = {q: string; kinds?: AssetKind[]; sources?: string[]; commercial?: boolean; limit?: number; orientation?: 'vertical' | 'horizontal' | 'square'};

export function vaultSearch({q, kinds = ['image'], sources, commercial, limit, orientation}: VaultQuery) {
  const p = new URLSearchParams({q, kinds: kinds.join(',')});
  if (sources?.length) p.set('sources', sources.join(','));
  if (commercial !== undefined) p.set('commercial', String(commercial));
  if (limit) p.set('limit', String(limit));
  if (orientation) p.set('orientation', orientation);
  // sources search in parallel with a 20 s budget each, so allow a little more than that
  return api<VaultSearchResult>(`/api/vault/search?${p.toString()}`, {timeout: 45_000});
}

export const vaultPing = () => api<{ok: boolean}>('/api/vault/ping');

export type VaultSource = {
  name: string;
  label: string;
  kinds: AssetKind[];
  enabled: boolean;
  ready: boolean;
  reason: string;
  commercial_api: boolean;
  terms: string;
  rate_limit: string;
  key_env: string;
  rate_limited: boolean;
};
export const vaultSources = () => api<{sources: VaultSource[]; commercial_only: boolean}>('/api/vault/sources');
export const vaultSettings = (body: {commercial_only?: boolean; sources?: Record<string, boolean>}) =>
  api<{commercial_only: boolean; sources: Record<string, boolean>}>('/api/vault/settings', {method: 'PUT', body});

/** Download a search result into a project: `uploads` for the editor, `media` for render-time scenes.
 *  `commercial` is the search panel's switch (onPick's second argument); omitted = the saved setting. */
export const vaultFetch = (slug: string, record: AssetRecord, target: 'uploads' | 'media' = 'uploads', commercial?: boolean) =>
  api<AssetRecord>('/api/vault/fetch', {method: 'POST', body: {slug, record, target, commercial}, timeout: 120_000});

export type Credits = {card: string[]; description: string};
export const vaultPicks = (slug: string) => api<Credits & {records: AssetRecord[]}>(`/api/vault/picks/${encodeURIComponent(slug)}`);
export const vaultCredits = (records: AssetRecord[]) => api<Credits>('/api/vault/credits', {method: 'POST', body: {records}});

export type DataHit = {source: 'owid' | 'worldbank'; id: string; title: string; unit: string; url: string; subtitle?: string};
export const vaultDataSearch = (q: string) =>
  api<{query: string; results: DataHit[]; skipped: {source: string; reason: string}[]}>(`/api/vault/data/search?${new URLSearchParams({q})}`, {timeout: 45_000});
export const vaultDataFetch = (source: string, id: string, entity: string) =>
  api<AssetRecord>('/api/vault/data/fetch', {method: 'POST', body: {source, id, entity}, timeout: 45_000});
