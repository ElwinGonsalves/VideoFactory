// /api/vault wrappers (owned by lane C).
import {api} from './api';
import type {AssetKind, VaultSearchResult} from './types-shared';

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
