// Shapes shared by the Stitching Room (edit), the Grimoire (series) and the Boneyard (assets).
// Mirrors common/assets.py AssetRecord and series/store.py validate_bible; lanes may add optional fields only.

export type AssetKind = 'image' | 'video' | 'audio' | 'data';
export type AssetOrigin = 'upload' | 'vault' | 'generated';
export type LicenseCode =
  | 'cc0' | 'pdm' | 'pd-us-gov' | 'cc-by' | 'cc-by-sa' | 'cc-by-nc' | 'cc-by-nc-sa' | 'cc-by-nd' | 'cc-by-nc-nd'
  | 'sampling+' | 'nc-sampling+' | 'pixabay' | 'owid-cc-by' | 'wb-cc-by' | 'user-owned' | 'unknown';

export type DataPoint = {label: string; value: number};
export type DataPayload = {indicator: string; title: string; unit: string; entity: string; points: DataPoint[]; citation: string; url: string};

export type AssetRecord = {
  id: string;
  kind: AssetKind;
  origin: AssetOrigin;
  source: string;
  source_id?: string;
  title: string;
  author: string;
  author_url?: string;
  license: string;
  license_code: LicenseCode;
  license_url?: string;
  commercial_ok: boolean;
  attribution_required: boolean;
  credit: string;
  url?: string;
  thumb_url?: string;
  page_url?: string;
  file?: string;
  mime?: string;
  width?: number;
  height?: number;
  duration_sec?: number;
  bytes?: number;
  description?: string;
  tags?: string[];
  query?: string;
  type?: string;
  fetched_at?: string;
  data?: DataPayload;
};

export type VaultSkip = {source: string; reason: string};
export type VaultSearchResult = {query: string; results: AssetRecord[]; blocked: number; skipped: VaultSkip[]; cached: boolean};

export type SeriesToggle = {enabled: boolean; text: string};
export type SeriesBible = {
  audience: string;
  tone: string;
  hook_format: string;
  style: string;
  aspect_ratio: '9:16' | '16:9' | '1:1';
  length_sec: number;
  voice: string;
  music_mood: 'chill' | 'documentary' | 'upbeat' | 'dramatic';
  language: string;
  intro: SeriesToggle;
  outro: SeriesToggle;
  glossary: {term: string; definition: string}[];
  platforms: ('youtube' | 'instagram' | 'tiktok')[];
  number_in_title: boolean;
  notes: string;
};
