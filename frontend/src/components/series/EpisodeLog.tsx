// The episode log: filled from each script (hook, key terms, topics), with status from the project's files,
// manual stats, linking an existing project and attaching a real-number chart from the vault's data sources.
import {BarChart3, ChartLine, CircleAlert, Link2, PencilLine, Scissors, Trash2} from 'lucide-react';
import {useId, useState} from 'react';
import type {ProjectRow} from '../../lib/api';
import {createEdit} from '../../lib/api-edit';
import {attachData, linkProject, updateEpisode, type Episode, type EpisodeStatus, type SeriesDetail} from '../../lib/api-series';
import {fmtNumber} from '../../lib/format';
import {href, navigate, useApi} from '../../lib/hooks';
import {useStudio} from '../../lib/studio';
import {Badge, Button, EmptyState, Field, IconButton, Input, Select, type Tone} from '../ui';
import {StatsEditor} from './StatsEditor';

export const EP_STATUS: Record<EpisodeStatus, {label: string; tone: Tone}> = {
  planned: {label: 'Planned', tone: 'ghost'},
  written: {label: 'Written', tone: 'candle'},
  rendered: {label: 'Rendered', tone: 'pumpkin'},
  published: {label: 'Published', tone: 'volt'},
};

function LinkForm({sid, ep, onDone}: {sid: string; ep: Episode; onDone: () => void}) {
  const {act, toast} = useStudio();
  const id = useId();
  const {data: rows} = useApi<ProjectRow[]>('/api/projects');
  const [slug, setSlug] = useState('');
  const link = () =>
    act(async () => {
      await linkProject(sid, ep.number, slug);
      toast(`Episode ${ep.number} is now linked to ${slug}.`);
      onDone();
    });
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
      <Field label="Project on the Operating Table" htmlFor={id} className="flex-1">
        <Select id={id} value={slug} onChange={(e) => setSlug(e.target.value)}>
          <option value="">{rows === null ? 'Loading…' : 'Choose a project'}</option>
          {(rows ?? []).map((r) => <option key={r.slug} value={r.slug}>{r.title || r.slug}</option>)}
        </Select>
      </Field>
      <Button icon={Link2} disabled={!slug} onClick={link}>Link Project</Button>
    </div>
  );
}

function ChartForm({sid, ep, onDone}: {sid: string; ep: Episode; onDone: () => void}) {
  const {act, toast} = useStudio();
  const id = useId();
  const [source, setSource] = useState('worldbank');
  const [indicator, setIndicator] = useState('');
  const [entity, setEntity] = useState('World');
  const charts = ep.assets.filter((a) => a.kind === 'data');
  const attach = () =>
    act(async () => {
      await attachData(sid, ep.number, {source, indicator_id: indicator.trim(), entity: entity.trim() || 'World'});
      toast('Chart attached. The script will use these numbers and cite them.');
      onDone();
    });
  const remove = (rid: string) =>
    act(async () => {
      await updateEpisode(sid, ep.number, {assets: ep.assets.filter((a) => a.id !== rid)});
      onDone();
    });
  return (
    <div className="flex flex-col gap-2">
      {charts.map((c) => (
        <div key={c.id} className="flex items-center gap-2 text-sm">
          <ChartLine aria-hidden className="size-4 shrink-0 text-volt" />
          <span className="min-w-0 flex-1 truncate text-bone" title={c.data?.citation || c.title}>{c.title}{c.data?.entity ? `, ${c.data.entity}` : ''}</span>
          <IconButton size="sm" label={`Remove chart ${c.title}`} icon={Trash2} onClick={() => remove(c.id)} />
        </div>
      ))}
      <div className="grid gap-2 sm:grid-cols-[140px_minmax(0,1fr)_140px_auto] sm:items-end">
        <Field label="Data source" htmlFor={`${id}-s`}>
          <Select id={`${id}-s`} value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="worldbank">World Bank</option>
            <option value="owid">Our World in Data</option>
          </Select>
        </Field>
        <Field label="Indicator" htmlFor={`${id}-i`}>
          <Input id={`${id}-i`} value={indicator} spellCheck={false} onChange={(e) => setIndicator(e.target.value)} placeholder={source === 'owid' ? 'life-expectancy' : 'SP.POP.TOTL'} />
        </Field>
        <Field label="Country or region" htmlFor={`${id}-e`}>
          <Input id={`${id}-e`} value={entity} onChange={(e) => setEntity(e.target.value)} />
        </Field>
        <Button icon={BarChart3} disabled={!indicator.trim()} onClick={attach}>Attach Chart</Button>
      </div>
    </div>
  );
}

function EpisodeCard({sid, ep, label, reload}: {sid: string; ep: Episode; label: (id: string) => string; reload: () => void}) {
  const {act} = useStudio();
  const [open, setOpen] = useState<'' | 'stats' | 'link' | 'chart'>('');
  const st = EP_STATUS[ep.status];
  const toggle = (k: typeof open) => setOpen((cur) => (cur === k ? '' : k));
  return (
    <li className="rounded-md border border-lab-700 bg-lab-850 p-3">
      <div className="flex flex-wrap items-start gap-2">
        <span className="font-display text-2xl leading-none text-pumpkin tabular" aria-label={`Episode ${ep.number}`}>#{ep.number}</span>
        <div className="min-w-0 flex-1 basis-56">
          <p className="font-semibold text-bone [overflow-wrap:anywhere]">{ep.title}</p>
          {ep.project_id ? <a className="text-xs font-semibold text-pumpkin underline underline-offset-4" href={href('render', {project: ep.project_id})}>{ep.project_id}</a> : null}
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Badge tone={st.tone}>{st.label}</Badge>
          {ep.status !== 'planned' ? <Badge tone="neutral" icon={ep.log_source === 'manual' ? PencilLine : null}>{ep.log_source === 'manual' ? 'Edited by hand' : ep.log_source === 'script' ? 'From the script' : 'From the plan'}</Badge> : null}
          {ep.missing ? <Badge tone="blood" icon={CircleAlert}>Script missing</Badge> : null}
        </div>
      </div>
      {ep.hook ? <p className="mt-2 text-sm text-bone/90">“{ep.hook}”</p> : null}
      {ep.concepts.length ? <p className="mt-1 text-xs text-moss">Teaches: {ep.concepts.map(label).join(', ')}</p> : null}
      {ep.key_terms.length ? (
        <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Key terms">
          {ep.key_terms.map((t) => <li key={t} className="rounded-sm border border-dashed border-lab-500 px-1.5 py-0.5 font-mono text-xs text-moss">{t}</li>)}
        </ul>
      ) : null}
      {ep.recap || ep.teaser ? <p className="mt-2 text-xs text-fog">{[ep.recap, ep.teaser].filter(Boolean).join(' · ')}</p> : null}
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-moss">
        <span className="tabular">{fmtNumber(ep.views)} views · {fmtNumber(ep.likes)} likes{ep.stats.avg_view_pct != null ? ` · ${ep.stats.avg_view_pct}% watched` : ''}</span>
        {ep.stats_source ? <Badge tone={ep.stats_source === 'synced' ? 'volt' : 'neutral'}>{ep.stats_source === 'synced' ? 'Synced' : 'Entered by hand'}</Badge> : null}
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button size="sm" variant="ghost" aria-expanded={open === 'stats'} onClick={() => toggle('stats')}>Stats</Button>
        {!ep.project_id ? <Button size="sm" variant="ghost" aria-expanded={open === 'link'} onClick={() => toggle('link')}>Link Project</Button> : null}
        {ep.project_id && !ep.missing ? <Button size="sm" variant="ghost" icon={Scissors} onClick={() => act(async () => navigate('edit', {project: (await createEdit('', `${sid}:${ep.number}`)).slug}))}>Stitch With My Files</Button> : null}
        {ep.status === 'planned' ? <Button size="sm" variant="ghost" aria-expanded={open === 'chart'} onClick={() => toggle('chart')}>Real-Number Chart</Button> : null}
      </div>
      {open === 'stats' ? <div className="mt-2"><StatsEditor sid={sid} ep={ep} onSaved={reload} /></div> : null}
      {open === 'link' ? <div className="mt-2"><LinkForm sid={sid} ep={ep} onDone={reload} /></div> : null}
      {open === 'chart' ? <div className="mt-2"><ChartForm sid={sid} ep={ep} onDone={reload} /></div> : null}
    </li>
  );
}

export function EpisodeLog({d, episodes, reload}: {d: SeriesDetail; episodes: Episode[] | null; reload: () => void}) {
  const label = (cid: string) => d.concepts.find((c) => c.id === cid)?.label ?? cid;
  if (episodes && !episodes.length)
    return <EmptyState title="No episodes yet">Plan the next episodes, or link a project you already made. Each script fills in its own log.</EmptyState>;
  return (
    <ul className="flex flex-col gap-2" aria-label="Episodes">
      {(episodes ?? []).map((ep) => <EpisodeCard key={ep.number} sid={d.id} ep={ep} label={label} reload={reload} />)}
    </ul>
  );
}
