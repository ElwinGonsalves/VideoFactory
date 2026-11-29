// /api/edit wrappers (owned by lane A): the Stitching Room's plan file and its jobs.
import {api, type Job} from './api';
import type {AssetRecord} from './types-shared';

export type Severity = 'info' | 'warn' | 'drop' | 'block';
export type Issue = {code: string; severity: Severity; text: string};
export type Quality = {ok: boolean; issues: Issue[]; focus?: {x: number; y: number; by?: string}; crop_loss?: number; motion?: number; bpm?: number; beat_confidence?: number};
export type EditAsset = AssetRecord & {
  role: 'visual' | 'music' | 'voice';
  note: string;
  stored: string;
  quality: Quality;
  described_by: string;
  excluded: boolean;
  order: number;
  crop_ok?: boolean;
};
export type Match = {line: number; asset: string | null; source: 'pinned' | 'llm' | 'keyword' | 'order' | 'vault' | 'generated'; score: number; why: string; visual?: {type?: string; heading?: string}};
export type Recommendation = {id: string; asset: string | null; line: number | null; action: 'drop' | 'replace' | 'recrop' | 'cut_line'; code: string; reason: string; severity: 'info' | 'warn' | 'drop'; status: 'pending' | 'approved' | 'rejected'};
export type Fit = {estimated_sec?: number; narration_sec?: number; rate?: string; holds?: number[]; filler?: boolean; warnings?: string[]; measured?: boolean; beat_snapped?: number};
export type TtsVoice = {mode: 'tts'; engine: string; voice: string; rate: string};
export type UploadVoice = {mode: 'upload'; asset: string};
export type EditPlan = {
  slug: string;
  title: string;
  status: 'draft' | 'planned' | 'built';
  script_text: string;
  lines: string[];
  target_sec: number;
  aspect: '9:16' | '16:9' | '1:1';
  style: string;
  voice: TtsVoice | UploadVoice;
  music: {asset: string | null; mood: string; beat_sync: boolean; volume: number};
  order_lock: boolean;
  pins: Record<string, number>;
  directions?: Record<string, string>; // line number -> what the user wants that line to show
  assets: EditAsset[];
  matches: Match[];
  recommendations: Recommendation[];
  fit: Fit;
  plan_notes: string[];
  thumbs: Record<string, string>;
  script_edited: boolean;
};
export type EditRow = {slug: string; title: string; status: EditPlan['status']; assets: number; mtime: number};
export type EditUpdate = Partial<Pick<EditPlan, 'directions' | 'title' | 'script_text' | 'lines' | 'target_sec' | 'aspect' | 'style' | 'voice' | 'music' | 'order_lock' | 'pins'>> & {
  assets?: {id: string; note?: string; author?: string; role?: string}[];
};

export const editPing = () => api<{ok: boolean}>('/api/edit/ping');
export const listEdits = () => api<EditRow[]>('/api/edit');
export const createEdit = (title: string, series?: string) => api<EditPlan>('/api/edit', {method: 'POST', body: series ? {title, series} : {title}});
export const getEdit = (slug: string) => api<EditPlan>(`/api/edit/${slug}`);
export const updateEdit = (slug: string, body: EditUpdate) => api<EditPlan>(`/api/edit/${slug}`, {method: 'PUT', body});
export function uploadAssets(slug: string, files: File[], role: '' | 'music' | 'voice', author = '') {
  const form = new FormData();
  for (const f of files) form.append('files', f);
  form.append('owner_ok', 'true');
  form.append('role', role);
  form.append('author', author);
  return api<EditPlan>(`/api/edit/${slug}/assets`, {method: 'POST', body: form, timeout: 15 * 60_000});
}
export const planEdit = (slug: string, noLlm = false) => api<Job>(`/api/edit/${slug}/plan`, {method: 'POST', body: {no_llm: noLlm}});
export const decide = (slug: string, decisions: {id: string; status: Recommendation['status']}[]) =>
  api<EditPlan>(`/api/edit/${slug}/decisions`, {method: 'POST', body: {decisions}});
export const fillFromVault = (slug: string, line: number, record: AssetRecord, commercial?: boolean) =>
  api<EditPlan>(`/api/edit/${slug}/vault`, {method: 'POST', body: commercial === undefined ? {line, record} : {line, record, commercial}, timeout: 120_000});
export const buildEdit = (slug: string, force = false) => api<Job>(`/api/edit/${slug}/build`, {method: 'POST', body: {force}});
export const renderEdit = (slug: string) => api<Job>(`/api/projects/${slug}/render`, {method: 'POST', body: {}});
