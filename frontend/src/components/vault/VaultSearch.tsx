// Basic public-asset search panel. The props are a fixed contract: the Stitching Room and the Grimoire embed it
// as is; the Boneyard build restyles and extends it without changing them.
import {Search} from 'lucide-react';
import {useId, useState, type FormEvent} from 'react';
import {ApiError} from '../../lib/api';
import {vaultSearch} from '../../lib/api-vault';
import type {AssetKind, AssetRecord, VaultSearchResult} from '../../lib/types-shared';
import {Badge, Button, cx, Field, Input, Notice} from '../ui';

export type VaultSearchProps = {
  kinds: AssetKind[];
  onPick(record: AssetRecord): void;
  commercialOnly?: boolean;
  compact?: boolean;
  initialQuery?: string;
};

export function VaultSearch({kinds, onPick, commercialOnly, compact, initialQuery = ''}: VaultSearchProps) {
  const id = useId();
  const [q, setQ] = useState(initialQuery);
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<VaultSearchResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const media = kinds.filter((k): k is Exclude<AssetKind, 'data'> => k !== 'data');

  const run = async (e: FormEvent) => {
    e.preventDefault();
    if (q.trim().length < 2 || !media.length) return;
    setBusy(true);
    setError(null);
    try {
      setOut(await vaultSearch({q: q.trim(), kinds: media, commercial: commercialOnly, limit: compact ? 8 : 12}));
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  };

  if (!media.length) return <Notice tone="ghost" title="Data search is not open yet">Charts from public datasets arrive with the Boneyard build.</Notice>;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <form onSubmit={run} className="flex flex-col gap-1.5" role="search">
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Search public media" htmlFor={id} className="min-w-0 flex-1 basis-56">
            <Input id={id} value={q} maxLength={100} onChange={(e) => setQ(e.target.value)} placeholder="e.g. chess board" aria-describedby={`${id}-lic`} />
          </Field>
          <Button type="submit" variant="primary" icon={Search} loading={busy} disabled={q.trim().length < 2}>Search</Button>
        </div>
        <p id={`${id}-lic`} className="text-sm text-moss">{commercialOnly === false ? 'Non-commercial licences included.' : 'Commercial-safe licences only.'}</p>
      </form>
      <div aria-live="polite" className="flex flex-col gap-3">
        {error ? <Notice tone="blood" title={error.message}>{error.hint}</Notice> : null}
        {out ? (
          <p className="text-sm text-moss">
            {out.results.length} result{out.results.length === 1 ? '' : 's'}
            {out.blocked ? `, ${out.blocked} hidden for unclear or unsuitable licences` : ''}
            {out.skipped.length ? `. Skipped: ${out.skipped.map((s) => `${s.source} (${s.reason})`).join('; ')}` : ''}
          </p>
        ) : null}
      </div>
      {out?.results.length ? (
        <ul className={cx('grid gap-3', compact ? 'grid-cols-2 @lg:grid-cols-3' : 'grid-cols-2 @lg:grid-cols-3 @3xl:grid-cols-4')}>
          {out.results.map((r) => (
            <li key={r.id} className="flex min-w-0 flex-col overflow-hidden rounded-md border border-lab-700 bg-lab-950">
              {r.kind === 'image' && (r.thumb_url || r.url) ? (
                <img src={r.thumb_url || r.url} alt={r.title} loading="lazy" referrerPolicy="no-referrer" className="aspect-video w-full object-cover" />
              ) : (
                <div className="grid aspect-video place-items-center text-sm text-moss">{r.kind}</div>
              )}
              <div className="flex min-w-0 flex-1 flex-col gap-2 p-2.5">
                <p className="truncate text-sm font-semibold text-bone" title={r.title}>{r.title || 'Untitled'}</p>
                <div className="flex flex-wrap gap-1.5">
                  <Badge tone={r.commercial_ok ? 'volt' : 'candle'}>{r.license_code.toUpperCase()}</Badge>
                  <Badge tone="neutral" icon={null}>{r.source}</Badge>
                </div>
                <Button size="sm" className="mt-auto" onClick={() => onPick(r)} aria-label={`Use ${r.title || 'this asset'}`}>Use</Button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
