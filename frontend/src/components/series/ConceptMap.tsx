// The concept map: prerequisites in layered columns (hand-drawn SVG, no graph library) plus an editable list
// with the same information. The list is the default on narrow screens and past 60 concepts. Nothing animates.
import {Lock, Map as MapIcon, List, Plus, Save, Sparkles, Trash2} from 'lucide-react';
import {useEffect, useId, useMemo, useState} from 'react';
import {saveConcepts, suggestConcepts, suggestedConcepts, type Concept, type ConceptStatus, type SeriesDetail} from '../../lib/api-series';
import {plural} from '../../lib/format';
import {useMedia} from '../../lib/hooks';
import {useStudio} from '../../lib/studio';
import {Badge, Button, Check, IconButton, Input, Notice, Segmented} from '../ui';

const kebab = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40).replace(/-+$/, '');
const STATUS: Record<ConceptStatus, {label: string; tone: 'volt' | 'candle' | 'neutral'; fill: string; stroke: string}> = {
  covered: {label: 'Covered', tone: 'volt', fill: 'var(--color-volt-deep)', stroke: 'var(--color-volt)'},
  ready: {label: 'Ready', tone: 'candle', fill: 'var(--color-candle-deep)', stroke: 'var(--color-candle)'},
  locked: {label: 'Locked', tone: 'neutral', fill: 'var(--color-lab-850)', stroke: 'var(--color-lab-500)'},
};
const COL = 210;
const NODE_W = 180;
const NODE_H = 44;
const ROW = 60;

function StatusBadge({s}: {s: ConceptStatus}) {
  return <Badge tone={STATUS[s].tone} icon={s === 'locked' ? Lock : undefined}>{STATUS[s].label}</Badge>;
}

function MapSvg({d}: {d: SeriesDetail}) {
  const pos = useMemo(() => {
    const out: Record<string, {x: number; y: number}> = {};
    d.layers.forEach((layer, i) => layer.forEach((cid, j) => (out[cid] = {x: 8 + i * COL, y: 8 + j * ROW})));
    return out;
  }, [d.layers]);
  const width = 16 + d.layers.length * COL - (COL - NODE_W);
  const height = 16 + Math.max(1, ...d.layers.map((l) => l.length)) * ROW - (ROW - NODE_H);
  const label = (c: Concept) => (c.label.length > 22 ? `${c.label.slice(0, 21)}…` : c.label);
  const summary = d.layers.map((l, i) => `step ${i + 1}: ${l.map((cid) => d.concepts.find((c) => c.id === cid)?.label ?? cid).join(', ')}`).join('; ');
  return (
    <div className="overflow-x-auto rounded-md border border-lab-700 bg-lab-950 p-2" tabIndex={0} aria-label="Concept map, scrolls sideways">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Learning path, ${summary}`}>
        <defs>
          <marker id="vf-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0 0 L10 5 L0 10 z" fill="var(--color-moss)" />
          </marker>
        </defs>
        {d.concepts.flatMap((c) =>
          c.prereqs.filter((p) => pos[p] && pos[c.id]).map((p) => {
            const a = {x: pos[p].x + NODE_W, y: pos[p].y + NODE_H / 2};
            const b = {x: pos[c.id].x, y: pos[c.id].y + NODE_H / 2};
            const mid = (a.x + b.x) / 2;
            return <path key={`${p}>${c.id}`} d={`M${a.x} ${a.y} C${mid} ${a.y} ${mid} ${b.y} ${b.x - 2} ${b.y}`} fill="none" stroke="var(--color-moss)" strokeWidth={1.5} markerEnd="url(#vf-arrow)" />;
          }),
        )}
        {d.concepts.filter((c) => pos[c.id]).map((c) => {
          const s = STATUS[d.status[c.id] ?? 'locked'];
          const {x, y} = pos[c.id];
          return (
            <g key={c.id}>
              <title>{`${c.label}: ${s.label}${c.summary ? `. ${c.summary}` : ''}`}</title>
              <rect x={x} y={y} width={NODE_W} height={NODE_H} rx={8} fill={s.fill} stroke={s.stroke} strokeWidth={1.5} strokeDasharray={d.status[c.id] === 'locked' ? '4 3' : undefined} />
              <text x={x + 12} y={y + 18} fill="var(--color-bone)" fontSize={13} fontWeight={600}>{label(c)}</text>
              <text x={x + 12} y={y + 34} fill={s.stroke === 'var(--color-lab-500)' ? 'var(--color-moss)' : s.stroke} fontSize={11}>{s.label}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function PrereqPicker({c, all, onChange}: {c: Concept; all: Concept[]; onChange: (p: string[]) => void}) {
  const others = all.filter((o) => o.id !== c.id);
  return (
    <details className="rounded-md border border-lab-700 px-2">
      <summary className="flex min-h-10 cursor-pointer items-center text-sm text-moss">Needs {c.prereqs.length ? plural(c.prereqs.length, 'concept') : 'nothing'}</summary>
      {others.length ? others.map((o) => (
        <Check key={o.id} label={o.label} checked={c.prereqs.includes(o.id)} onChange={(on) => onChange(on ? [...c.prereqs, o.id] : c.prereqs.filter((p) => p !== o.id))} />
      )) : <p className="py-2 text-sm text-fog">Add another concept first.</p>}
    </details>
  );
}

export function ConceptMap({d, onSaved}: {d: SeriesDetail; onSaved: () => void}) {
  const {act, watch, toast} = useStudio();
  const narrow = useMedia('(max-width: 767px)');
  const [view, setView] = useState<'map' | 'list'>(narrow || d.concepts.length > 60 ? 'list' : 'map');
  const [draft, setDraft] = useState<Concept[]>(d.concepts);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [suggested, setSuggested] = useState<Concept[] | null>(null);
  const [newLabel, setNewLabel] = useState('');
  const newId = useId();
  useEffect(() => {
    setDraft(d.concepts);
    setDirty(false);
  }, [d.concepts]);
  const edit = (next: Concept[]) => {
    setDraft(next);
    setDirty(true);
  };
  const patch = (cid: string, p: Partial<Concept>) => edit(draft.map((c) => (c.id === cid ? {...c, ...p} : c)));
  const add = () => {
    const base = kebab(newLabel) || 'concept';
    let cid = base;
    for (let k = 2; draft.some((c) => c.id === cid); k++) cid = `${base}-${k}`;
    edit([...draft, {id: cid, label: newLabel.trim(), summary: '', prereqs: []}]);
    setNewLabel('');
  };
  const save = (concepts: Concept[]) =>
    act(async () => {
      setBusy(true);
      try {
        await saveConcepts(d.id, concepts.map(({id, label, summary, prereqs}) => ({id, label, summary, prereqs})));
        setSuggested(null);
        onSaved();
        toast(`Concept map saved: ${plural(concepts.length, 'concept')}.`);
      } finally {
        setBusy(false);
      }
    });
  const suggest = () =>
    act(async () => {
      const job = await suggestConcepts(d.id);
      watch(job, 'Suggesting a concept map', (s) => {
        if (s !== 'done') return toast('The map suggestion failed. Studio Activity has the log.', 'err');
        void act(async () => {
          const got = await suggestedConcepts(d.id);
          if (!got.concepts.length) return toast(got.note || 'The language model suggested nothing. Add concepts by hand.', 'err');
          setSuggested(got.concepts);
        });
      });
    });
  const status = (cid: string): ConceptStatus => d.status[cid] ?? 'locked';
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-sm text-moss" aria-label="Legend">
          <StatusBadge s="covered" /> <StatusBadge s="ready" /> <StatusBadge s="locked" />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Segmented label="Concept map view" value={view} onChange={setView} className="w-56" options={[{value: 'map', label: 'Map', icon: MapIcon}, {value: 'list', label: 'List', icon: List}]} />
          <Button icon={Sparkles} onClick={suggest}>Suggest a Map</Button>
        </div>
      </div>

      {suggested ? (
        <Notice tone="ghost" title={`Suggested map: ${plural(suggested.length, 'concept')}`} action={<div className="flex gap-2"><Button size="sm" variant="primary" loading={busy} onClick={() => save(suggested)}>Replace My Map</Button><Button size="sm" variant="ghost" onClick={() => setSuggested(null)}>Dismiss</Button></div>}>
          <ol className="mt-1 list-decimal pl-5">
            {suggested.map((c) => <li key={c.id}><span className="font-semibold">{c.label}</span>{c.prereqs.length ? <span className="text-fog"> (needs {c.prereqs.join(', ')})</span> : null}</li>)}
          </ol>
        </Notice>
      ) : null}

      {view === 'map' && d.concepts.length && d.concepts.length <= 60 ? <MapSvg d={d} /> : null}
      {view === 'map' && !d.concepts.length ? <p className="text-sm text-fog">No concepts yet. Add them in the list, or let the lab suggest a map.</p> : null}

      {view === 'list' ? (
        <ul className="flex flex-col gap-2" aria-label="Concepts">
          {draft.map((c) => (
            <li key={c.id} className="grid gap-2 rounded-md border border-lab-700 bg-lab-850 p-3 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_200px_auto] md:items-start">
              <div className="flex min-w-0 flex-col gap-1">
                <Input aria-label={`Label of ${c.id}`} value={c.label} maxLength={80} onChange={(e) => patch(c.id, {label: e.target.value})} />
                <span className="flex flex-wrap items-center gap-2"><StatusBadge s={status(c.id)} /><code className="truncate text-xs text-fog" title={c.id}>{c.id}</code></span>
              </div>
              <Input aria-label={`Summary of ${c.label}`} value={c.summary} maxLength={400} onChange={(e) => patch(c.id, {summary: e.target.value})} placeholder="One sentence a viewer should leave with" />
              <PrereqPicker c={c} all={draft} onChange={(p) => patch(c.id, {prereqs: p})} />
              <IconButton label={`Remove ${c.label}`} icon={Trash2} onClick={() => edit(draft.filter((o) => o.id !== c.id).map((o) => ({...o, prereqs: o.prereqs.filter((p) => p !== c.id)})))} />
            </li>
          ))}
          <li className="flex flex-col gap-2 sm:flex-row">
            <label htmlFor={newId} className="sr-only">New concept</label>
            <Input id={newId} value={newLabel} maxLength={80} placeholder="New concept, e.g. Payoff matrix" onChange={(e) => setNewLabel(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && newLabel.trim()) { e.preventDefault(); add(); } }} />
            <Button icon={Plus} disabled={!newLabel.trim()} onClick={add}>Add Concept</Button>
          </li>
        </ul>
      ) : null}

      {dirty ? (
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="primary" icon={Save} loading={busy} onClick={() => save(draft)}>Save Concept Map</Button>
          <span className="text-sm text-moss">Unsaved changes. A loop of prerequisites is refused and named.</span>
        </div>
      ) : null}
      {d.next.frontier.length ? <p className="text-sm text-moss">Ready to teach next: {d.next.frontier.map((cid) => d.concepts.find((c) => c.id === cid)?.label ?? cid).join(', ')}</p> : null}
    </div>
  );
}
