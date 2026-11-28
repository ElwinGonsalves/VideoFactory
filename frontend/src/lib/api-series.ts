// /api/series wrappers (owned by lane B). Shapes mirror series/store.py and ui/routes_series.py.
import {api, type Job} from './api';
import type {AssetRecord, SeriesBible} from './types-shared';

export type Concept = {id: string; label: string; summary: string; prereqs: string[]; position?: number};
export type ConceptStatus = 'covered' | 'ready' | 'locked';
export type Series = {id: string; name: string; topic: string; bible: SeriesBible; created_at: string; updated_at: string};
export type SeriesCard = Series & {episodes: number; last_episode: number | null};
export type SeriesDetail = Series & {concepts: Concept[]; layers: string[][]; status: Record<string, ConceptStatus>; next: {frontier: string[]; gaps: string[]}};
export type EpisodeStatus = 'planned' | 'written' | 'rendered' | 'published';
export type Episode = {
  series_id: string;
  number: number;
  title: string;
  status: EpisodeStatus;
  project_id: string | null;
  brief: string;
  hook: string;
  concepts: string[];
  topics: string[];
  key_terms: string[];
  recap: string;
  teaser: string;
  stats: {avg_view_pct?: number | null; notes?: string; entered_at?: string};
  assets: AssetRecord[];
  log_source: 'plan' | 'script' | 'manual';
  updated_at: string;
  missing: boolean;
  views: number | null;
  likes: number | null;
  stats_source: 'manual' | 'synced' | null;
};
export type Proposal = {id: string; title: string; hook: string; brief: string; concepts: string[]; key_terms: string[]; why_now: string; source: 'llm' | 'path'};
export type Proposals = {created_at: string | null; basis: string; proposals: Proposal[]; notes: string[]; stale: boolean};
export type Suggested = {created_at: string; concepts: Concept[]; note: string};
export type HandoffMode = 'scripts' | 'render' | 'schedule';
export type BatchRow = {row: number; ok: boolean; errors: string[]; data: Record<string, string | boolean | string[] | number>};
export type Handoff = Job & {rows: string[]; skipped: string; raw: Record<string, string>[]; results: BatchRow[]; mode: 'scripts' | 'render'};
export type Stats = {views?: number | null; likes?: number | null; avg_view_pct?: number | null; notes?: string};

const base = (id: string) => `/api/series/${encodeURIComponent(id)}`;
export const seriesPing = () => api<{ok: boolean}>('/api/series/ping');
export const listSeries = () => api<SeriesCard[]>('/api/series');
export const createSeries = (name: string, topic: string) => api<Series>('/api/series', {method: 'POST', body: {name, topic}});
export const getSeries = (id: string) => api<SeriesDetail>(base(id));
export const updateSeries = (id: string, body: {name?: string; topic?: string; bible?: SeriesBible}) => api<Series>(base(id), {method: 'PUT', body});
export const saveConcepts = (id: string, concepts: Concept[]) => api<Concept[]>(`${base(id)}/concepts`, {method: 'PUT', body: {concepts}});
export const suggestConcepts = (id: string) => api<Job>(`${base(id)}/concepts/suggest`, {method: 'POST'});
export const suggestedConcepts = (id: string) => api<Suggested>(`${base(id)}/concepts/suggested`);
export const listEpisodes = (id: string) => api<Episode[]>(`${base(id)}/episodes`);
export const updateEpisode = (id: string, n: number, body: Partial<Pick<Episode, 'title' | 'brief' | 'hook' | 'concepts' | 'key_terms' | 'topics' | 'assets'>> & {stats?: Stats}) =>
  api<Episode>(`${base(id)}/episodes/${n}`, {method: 'PUT', body});
export const linkProject = (id: string, n: number, slug: string) => api<Episode>(`${base(id)}/episodes/${n}/link`, {method: 'POST', body: {slug}});
export const discardEpisodes = (id: string, numbers: number[]) => api<{discarded: number}>(`${base(id)}/episodes/discard`, {method: 'POST', body: {numbers}});
export const attachData = (id: string, n: number, body: {source: string; indicator_id: string; entity: string}) =>
  api<Episode>(`${base(id)}/episodes/${n}/data`, {method: 'POST', body});
export const planEpisodes = (id: string, count: number, use_llm: boolean) => api<Job>(`${base(id)}/plan`, {method: 'POST', body: {count, use_llm}});
export const getProposals = (id: string) => api<Proposals>(`${base(id)}/proposals`);
export const acceptProposals = (id: string, ids: string[]) => api<Episode[]>(`${base(id)}/proposals/accept`, {method: 'POST', body: {ids}});
export const handoff = (id: string, body: {numbers: number[]; mode: HandoffMode; start?: string; interval?: string; platforms?: string[]}) =>
  api<Handoff>(`${base(id)}/handoff`, {method: 'POST', body});
