// The Grimoire: a Shorts series' bible, concept map, episode log and planner. #/series lists the series;
// #/series/<id>?tab=bible|map|episodes|plan opens one.
import {ArrowLeft, BookOpen, Plus} from 'lucide-react';
import {useId, useRef, useState, type KeyboardEvent} from 'react';
import type {Options} from '../lib/api';
import {createSeries, type Episode, type SeriesCard, type SeriesDetail} from '../lib/api-series';
import {plural} from '../lib/format';
import {href, navigate, useApi, useRoute} from '../lib/hooks';
import {useStudio} from '../lib/studio';
import {styleInfo} from '../lib/styles';
import {BibleForm} from '../components/series/BibleForm';
import {ConceptMap} from '../components/series/ConceptMap';
import {EpisodeLog} from '../components/series/EpisodeLog';
import {PlanBoard} from '../components/series/PlanBoard';
import {Button, EmptyState, Field, Input, LinkButton, Notice, Panel, Skeleton, SpecimenTag, cx} from '../components/ui';

const TABS = [
  {id: 'bible', label: 'Bible'},
  {id: 'map', label: 'Concept Map'},
  {id: 'episodes', label: 'Episodes'},
  {id: 'plan', label: 'Plan Next'},
] as const;
type Tab = (typeof TABS)[number]['id'];

function Index() {
  const {act} = useStudio();
  const list = useApi<SeriesCard[]>('/api/series');
  const [name, setName] = useState('');
  const [topic, setTopic] = useState('');
  const [busy, setBusy] = useState(false);
  const id = useId();
  const start = () =>
    act(async () => {
      setBusy(true);
      try {
        const s = await createSeries(name.trim(), topic.trim());
        navigate('series', {tab: 'bible'}, s.id);
      } finally {
        setBusy(false);
      }
    });
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
      <Panel id="grimoire" title="Your series" description="Keep a series’ audience, tone, concepts and every episode in one place, so the next one is easy to plan.">
        {list.loading && !list.data ? <Skeleton className="h-32" /> : null}
        {list.error ? <Notice tone="blood" title={list.error.message}>{list.error.hint}</Notice> : null}
        {list.data && !list.data.length ? (
          <EmptyState art={<BookOpen aria-hidden className="size-10 text-moss" />} title="The Grimoire is empty">Start a series on the right: a bible, a learning path and an episode log, all in one book.</EmptyState>
        ) : null}
        <ul className="grid gap-3 sm:grid-cols-2" aria-label="Series">
          {(list.data ?? []).map((s) => (
            <li key={s.id}>
              <a href={`#/series/${s.id}`} className="flex h-full flex-col gap-2 rounded-md border border-lab-700 bg-lab-850 p-4 transition-colors hover:border-lab-500">
                <span className="font-display text-2xl tracking-wide text-bone [overflow-wrap:anywhere]">{s.name}</span>
                {s.topic ? <span className="text-sm text-moss">{s.topic}</span> : null}
                <span className="mt-auto flex flex-wrap items-center gap-2 text-sm text-moss">
                  <span>{plural(s.episodes, 'episode')}{s.last_episode ? ` · last #${s.last_episode}` : ''}</span>
                  <SpecimenTag title={s.bible.style}>{styleInfo(s.bible.style).name}</SpecimenTag>
                </span>
              </a>
            </li>
          ))}
        </ul>
      </Panel>
      <Panel id="grimoire-new" title="Start a series" description="Name it now; the bible, glossary and concept map come next.">
        <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); if (name.trim()) void start(); }}>
          <Field label="Series name" htmlFor={`${id}-n`}>
            <Input id={`${id}-n`} value={name} maxLength={80} required onChange={(e) => setName(e.target.value)} placeholder="Game Theory in 60" />
          </Field>
          <Field label="Topic" htmlFor={`${id}-t`} optional>
            <Input id={`${id}-t`} value={topic} maxLength={300} onChange={(e) => setTopic(e.target.value)} placeholder="Game theory for curious beginners" />
          </Field>
          <div>
            <Button type="submit" variant="primary" icon={Plus} loading={busy} disabled={!name.trim()}>Start a Series</Button>
          </div>
        </form>
      </Panel>
    </div>
  );
}

function Tabs({tab, onTab}: {tab: Tab; onTab: (t: Tab) => void}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const key = (e: KeyboardEvent, i: number) => {
    const next = e.key === 'ArrowRight' ? (i + 1) % TABS.length : e.key === 'ArrowLeft' ? (i - 1 + TABS.length) % TABS.length : -1;
    if (next < 0) return;
    e.preventDefault();
    onTab(TABS[next].id);
    refs.current[next]?.focus();
  };
  return (
    <div role="tablist" aria-label="Series sections" className="flex gap-1 overflow-x-auto border-b border-lab-700">
      {TABS.map((t, i) => (
        <button
          key={t.id}
          ref={(el) => { refs.current[i] = el; }}
          id={`tab-${t.id}`}
          type="button"
          role="tab"
          aria-selected={tab === t.id}
          aria-controls={`panel-${t.id}`}
          tabIndex={tab === t.id ? 0 : -1}
          onKeyDown={(e) => key(e, i)}
          onClick={() => onTab(t.id)}
          className={cx('-mb-px h-10 shrink-0 border-b-2 px-4 text-sm font-semibold whitespace-nowrap transition-colors pointer-coarse:h-11', tab === t.id ? 'border-pumpkin text-bone' : 'border-transparent text-moss hover:text-bone')}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
}

function SeriesView({sid, tab}: {sid: string; tab: Tab}) {
  const detail = useApi<SeriesDetail>(`/api/series/${encodeURIComponent(sid)}`);
  const episodes = useApi<Episode[]>(`/api/series/${encodeURIComponent(sid)}/episodes`);
  const options = useApi<Options>('/api/options');
  const d = detail.data;
  const reloadAll = () => {
    void detail.reload();
    void episodes.reload();
  };
  if (detail.error)
    return (
      <Panel>
        <Notice tone="blood" title={detail.error.message} action={<LinkButton href={href('series')} icon={ArrowLeft} size="sm">All Series</LinkButton>}>{detail.error.hint}</Notice>
      </Panel>
    );
  if (!d) return <Skeleton className="h-96" />;
  const eps = episodes.data ?? [];
  return (
    <Panel
      id="grimoire-series"
      title={d.name}
      description={`${d.topic ? `${d.topic} · ` : ''}${plural(eps.length, 'episode')} · ${styleInfo(d.bible.style).name}, ${d.bible.aspect_ratio}, ${d.bible.length_sec} s`}
      action={<LinkButton href={href('series')} variant="ghost" size="sm" icon={ArrowLeft}>All Series</LinkButton>}
    >
      <Tabs tab={tab} onTab={(t) => navigate('series', {tab: t}, sid, {replace: true})} />
      <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`} className="pt-5">
        {tab === 'bible' ? <BibleForm key={d.updated_at} series={d} options={options.data} onSaved={() => void detail.reload()} /> : null}
        {tab === 'map' ? <ConceptMap d={d} onSaved={reloadAll} /> : null}
        {tab === 'episodes' ? <EpisodeLog d={d} episodes={episodes.data} reload={reloadAll} /> : null}
        {tab === 'plan' ? <PlanBoard d={d} episodes={episodes.data} reload={reloadAll} /> : null}
      </div>
    </Panel>
  );
}

export default function Series() {
  const route = useRoute();
  const raw = route.params.get('tab');
  const tab: Tab = TABS.some((t) => t.id === raw) ? (raw as Tab) : 'bible';
  return route.sub ? <SeriesView key={route.sub} sid={route.sub} tab={tab} /> : <Index />;
}
