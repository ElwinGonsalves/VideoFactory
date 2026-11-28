// Public-asset search panel. The props are a fixed contract: the Stitching Room and the Grimoire embed it
// as is. Kind tabs, source chips with status, the commercial-safe switch, orientation, and open-data charts.
import {ChartLine, Image as ImageIcon, Music, Search, Video} from 'lucide-react';
import {useEffect, useId, useState, type FormEvent} from 'react';
import {ApiError} from '../../lib/api';
import {vaultDataFetch, vaultDataSearch, vaultSearch, vaultSources, type DataHit, type VaultSource} from '../../lib/api-vault';
import type {AssetKind, AssetRecord, VaultSearchResult} from '../../lib/types-shared';
import {Button, cx, Field, Input, Notice, Segmented, Select, Switch} from '../ui';
import {ResultCard, SOURCE_LABEL} from './ResultCard';

export type VaultSearchProps = {
  kinds: AssetKind[];
  // the second argument is optional for callers: pass opts.commercial on to vaultFetch so NC picks work with the switch off
  onPick(record: AssetRecord, opts?: {commercial: boolean}): void;
  commercialOnly?: boolean;
  compact?: boolean;
  initialQuery?: string;
};

const TAB = {image: {label: 'Images', icon: ImageIcon}, video: {label: 'Video', icon: Video}, audio: {label: 'Audio', icon: Music}, data: {label: 'Data', icon: ChartLine}};
type Orientation = '' | 'vertical' | 'horizontal' | 'square';

export function VaultSearch({kinds, onPick, commercialOnly, compact, initialQuery = ''}: VaultSearchProps) {
  const id = useId();
  const [kind, setKind] = useState<AssetKind>(kinds[0] ?? 'image');
  const [q, setQ] = useState(initialQuery);
  const [commercial, setCommercial] = useState(commercialOnly ?? true);
  const [orientation, setOrientation] = useState<Orientation>('');
  const [sources, setSources] = useState<VaultSource[]>([]);
  const [off, setOff] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<VaultSearchResult | null>(null);
  const [data, setData] = useState<{hits: DataHit[]; skipped: {source: string; reason: string}[]} | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    vaultSources()
      .then((s) => {
        setSources(s.sources);
        if (commercialOnly === undefined) setCommercial(s.commercial_only);
      })
      .catch(() => setSources([]));
  }, [commercialOnly]);

  const mine = sources.filter((s) => s.kinds.includes(kind));
  const run = async (e?: FormEvent) => {
    e?.preventDefault();
    if (q.trim().length < 2) return;
    setBusy(true);
    setError(null);
    try {
      if (kind === 'data') {
        const r = await vaultDataSearch(q.trim());
        setData({hits: r.results, skipped: r.skipped});
      } else {
        const picked = mine.filter((s) => !off.has(s.name)).map((s) => s.name);
        setOut(await vaultSearch({q: q.trim(), kinds: [kind], commercial, limit: compact ? 8 : 12, orientation: orientation || undefined, sources: picked.length && picked.length < mine.length ? picked : undefined}));
      }
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  };
  const toggle = (name: string) => setOff((cur) => {
    const next = new Set(cur);
    if (next.has(name)) next.delete(name);
    else next.add(name);
    return next;
  });

  return (
    <div className="flex min-w-0 flex-col gap-4">
      {kinds.length > 1 ? (
        <Segmented label="What to dig up" value={kind} onChange={(k) => { setKind(k); setOut(null); setData(null); }}
          options={kinds.map((k) => ({value: k, label: TAB[k].label, icon: TAB[k].icon}))} />
      ) : null}
      <form onSubmit={run} className="flex flex-col gap-3" role="search">
        <div className="flex flex-wrap items-end gap-2">
          <Field label={kind === 'data' ? 'Search open data' : 'Search public media'} htmlFor={id} className="min-w-0 flex-1 basis-56">
            <Input id={id} value={q} maxLength={100} onChange={(e) => setQ(e.target.value)} placeholder={kind === 'data' ? 'e.g. life expectancy' : 'e.g. chess board'} />
          </Field>
          {kind === 'image' || kind === 'video' ? (
            <Field label="Shape" htmlFor={`${id}-o`} className="w-40">
              <Select id={`${id}-o`} value={orientation} onChange={(e) => setOrientation(e.target.value as Orientation)}>
                <option value="">Any</option>
                <option value="vertical">Vertical</option>
                <option value="horizontal">Horizontal</option>
                <option value="square">Square</option>
              </Select>
            </Field>
          ) : null}
          <Button type="submit" variant="primary" icon={Search} loading={busy} disabled={q.trim().length < 2} aria-label="Search">Exhume</Button>
        </div>
        {kind === 'data' ? null : (
          <Switch label="Commercial-safe only" checked={commercial} onChange={setCommercial}
            hint={commercial ? 'Hides non-commercial licences and Freesound (its API is non-commercial).' : 'Non-commercial licences included: only for videos you do not monetise.'} />
        )}
        {kind !== 'data' && mine.length ? (
          <fieldset className="flex min-w-0 flex-wrap gap-1.5">
            <legend className="sr-only">Sources to search</legend>
            {mine.map((s) => <SourceChip key={s.name} s={s} on={!off.has(s.name)} commercial={commercial} onToggle={() => toggle(s.name)} />)}
          </fieldset>
        ) : null}
      </form>
      <div aria-live="polite" className="flex flex-col gap-3">
        {error ? <Notice tone="blood" title={error.message}>{error.hint}</Notice> : null}
        {out && kind !== 'data' ? <Summary out={out} /> : null}
        {data && kind === 'data' ? (
          <p className="text-sm text-moss">
            {data.hits.length} dataset{data.hits.length === 1 ? '' : 's'}
            {data.skipped.length ? `. Skipped: ${data.skipped.map((s) => `${SOURCE_LABEL[s.source] ?? s.source} (${s.reason})`).join('; ')}` : ''}
          </p>
        ) : null}
      </div>
      {kind !== 'data' && out?.results.length ? (
        <ul className={cx('grid gap-3', compact ? 'grid-cols-2 @lg:grid-cols-3' : 'grid-cols-2 @lg:grid-cols-3 @3xl:grid-cols-4')}>
          {out.results.map((r) => <ResultCard key={r.id} record={r} compact={compact} onUse={() => onPick(r, {commercial})} />)}
        </ul>
      ) : null}
      {kind === 'data' && data?.hits.length ? (
        <ul className="flex flex-col gap-2">
          {data.hits.map((h) => <DataRow key={`${h.source}:${h.id}`} hit={h} onPick={onPick} />)}
        </ul>
      ) : null}
    </div>
  );
}

function SourceChip({s, on, commercial, onToggle}: {s: VaultSource; on: boolean; commercial: boolean; onToggle(): void}) {
  const status = !s.enabled ? 'off' : !s.ready ? (s.rate_limited ? 'rate-limited' : 'key missing') : commercial && !s.commercial_api ? 'non-commercial' : s.reason ? 'limited' : 'ready';
  const dot = status === 'ready' ? 'bg-volt' : status === 'rate-limited' ? 'bg-blood' : status === 'off' || status === 'non-commercial' ? 'bg-moss' : 'bg-candle';
  return (
    <button type="button" aria-pressed={on} onClick={onToggle} title={s.reason || s.terms}
      className={cx('inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-[0.8125rem] font-semibold whitespace-nowrap transition-colors duration-150 pointer-coarse:h-10',
        on ? 'border-lab-400 bg-lab-800 text-bone' : 'border-lab-600 bg-lab-950 text-moss line-through')}>
      <span aria-hidden className={cx('size-2 shrink-0 rounded-full', dot)} />
      {s.label}
      <span className="font-normal text-fog">{status}</span>
    </button>
  );
}

function Summary({out}: {out: VaultSearchResult}) {
  const noisy = out.skipped.filter((s) => !s.reason.startsWith('has no'));
  return (
    <div className="flex flex-col gap-1 text-sm text-moss">
      <p>
        {out.results.length} result{out.results.length === 1 ? '' : 's'}
        {out.cached ? ' (cached)' : ''}
        {out.blocked ? (
          <span title="Unclear licences (no licence, no-derivatives, Sampling+, or no landing page) are never shown. With commercial-safe on, non-commercial licences are hidden too.">
            {` · ${out.blocked} hidden: unclear licence or non-commercial`}
          </span>
        ) : null}
      </p>
      {noisy.length ? <p className="text-fog">Skipped: {noisy.map((s) => `${SOURCE_LABEL[s.source] ?? s.source} (${s.reason.replace(`${s.source}: `, '')})`).join('; ')}</p> : null}
    </div>
  );
}

function DataRow({hit, onPick}: {hit: DataHit; onPick(r: AssetRecord): void}) {
  const id = useId();
  const [entity, setEntity] = useState('World');
  const [busy, setBusy] = useState(false);
  const [rec, setRec] = useState<AssetRecord | null>(null);
  const [error, setError] = useState('');
  const load = async () => {
    setBusy(true);
    setError('');
    try {
      setRec(await vaultDataFetch(hit.source, hit.id, entity.trim() || 'World'));
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-md border border-lab-700 bg-lab-950 p-3">
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1 basis-56">
          <p className="truncate text-sm font-semibold text-bone" title={hit.title}>{hit.title}</p>
          <p className="text-[0.8125rem] text-fog">{SOURCE_LABEL[hit.source]} · {hit.id}</p>
        </div>
        <Field label="Country (ISO3) or World" htmlFor={id} className="w-44">
          <Input id={id} value={entity} maxLength={5} onChange={(e) => setEntity(e.target.value.toUpperCase() === 'WORLD' ? 'World' : e.target.value.toUpperCase())} />
        </Field>
        <Button size="sm" onClick={load} loading={busy}>Get numbers</Button>
      </div>
      {error ? <p role="alert" className="text-sm text-blood">{error}</p> : null}
      {rec?.data ? (
        <div className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 flex-1 basis-60 text-[0.8125rem] text-moss">
            {rec.data.points.slice(-4).map((p) => `${p.label}: ${p.value.toLocaleString()}`).join(' · ')} {rec.data.unit}
            <span className="block text-fog">Source: {rec.data.citation}</span>
          </p>
          <Button size="sm" variant="primary" onClick={() => onPick(rec)} aria-label={`Use ${rec.title}`}>Use</Button>
        </div>
      ) : null}
    </li>
  );
}
