// /api/coldspots wrappers (owned by lane D). Shapes mirror pipeline/coldspots.py and ui/routes_coldspots.py.
import {api, type Script} from './api';

export type FixKind = 'drop_filler' | 'set_cover' | 'split_scene' | 'trim_hold' | 'cut_text' | 'make_concrete' | 'add_motion';
export type SpotKind = 'slow_hook' | 'long_scene' | 'text_heavy' | 'low_motion' | 'pacing_dip';
export type Fix = {kind: FixKind; label: string; changes_narration: boolean};
export type Spot = {id: string; kind: SpotKind; severity: 'chilly' | 'frozen'; scene: number; start: number; end: number; message: string; fixes: Fix[]};
export type ColdReport = {
  slug: string;
  timing: 'measured' | 'estimated';
  timing_note?: string;
  duration_sec: number;
  warmth: number;
  disclaimer: string;
  can_undo: boolean;
  scenes: {index: number; start: number; end: number; type: string; beat: string}[];
  spots: Spot[];
};
export type FixResult = {report: ColdReport; script: Script; warning?: string};

const base = (slug: string) => `/api/coldspots/${encodeURIComponent(slug)}`;
export const checkColdSpots = (slug: string) => api<ColdReport>(base(slug));
export const fixColdSpot = (slug: string, spot_id: string, fix: FixKind) => api<FixResult>(`${base(slug)}/fix`, {method: 'POST', body: {spot_id, fix}});
export const undoColdSpot = (slug: string) => api<FixResult>(`${base(slug)}/undo`, {method: 'POST'});
