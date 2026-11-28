// The next incantation: plan N episodes along the learning path, accept or discard each proposal, then hand the
// planned episodes to Batch.
import {Check as CheckIcon, Minus, Plus, Route, Sparkles, Trash2, Wand2, X} from 'lucide-react';
import {useId, useState} from 'react';
import {acceptProposals, discardEpisodes, planEpisodes, type Episode, type Proposals, type SeriesDetail} from '../../lib/api-series';
import {plural} from '../../lib/format';
import {useApi} from '../../lib/hooks';
import {useStudio} from '../../lib/studio';
import {Badge, Button, Check, EmptyState, IconButton, Input, Notice, Switch} from '../ui';
import {HandoffBar} from './HandoffBar';

export function PlanBoard({d, episodes, reload}: {d: SeriesDetail; episodes: Episode[] | null; reload: () => void}) {
  const {act, watch, toast} = useStudio();
  const id = useId();
  const [count, setCount] = useState(3);
  const [llm, setLlm] = useState(true);
  const [planning, setPlanning] = useState(false);
  const [hidden, setHidden] = useState<string[]>([]);
  const [picked, setPicked] = useState<number[]>([]);
  const props = useApi<Proposals>(`/api/series/${encodeURIComponent(d.id)}/proposals`);
  const none = Boolean(props.data && !props.data.created_at);
  const label = (cid: string) => d.concepts.find((c) => c.id === cid)?.label ?? cid;
  const planned = (episodes ?? []).filter((e) => e.status === 'planned');
  const shown = (props.data?.proposals ?? []).filter((p) => !hidden.includes(p.id));

  const plan = () =>
    act(async () => {
      const job = await planEpisodes(d.id, count, llm);
      setPlanning(true);
      watch(job, `Planning ${plural(count, 'episode')}`, (s) => {
        setPlanning(false);
        setHidden([]);
        if (s !== 'done') return toast('Planning failed. Studio Activity has the log.', 'err');
        void props.reload();
      });
    });
  const accept = (pid: string) =>
    act(async () => {
      const made = await acceptProposals(d.id, [pid]);
      toast(`Episode ${made.map((e) => e.number).join(', ')} added to the plan.`);
      setPicked((cur) => [...cur, ...made.map((e) => e.number)]);
      await props.reload();
      reload();
    });
  const discard = () =>
    act(async () => {
      const r = await discardEpisodes(d.id, picked);
      toast(`${plural(r.discarded, 'planned episode')} discarded. Later episodes moved up.`);
      setPicked([]);
      reload();
    });

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end gap-4">
        <div className="flex flex-col gap-1.5">
          <label htmlFor={id} className="text-sm font-semibold text-bone">Episodes to plan</label>
          <div className="flex items-center gap-1">
            <IconButton label="One fewer" icon={Minus} disabled={count <= 1} onClick={() => setCount((c) => Math.max(1, c - 1))} />
            <Input id={id} type="number" min={1} max={10} value={count} className="w-16 text-center tabular" onChange={(e) => setCount(Math.min(10, Math.max(1, Number(e.target.value) || 1)))} />
            <IconButton label="One more" icon={Plus} disabled={count >= 10} onClick={() => setCount((c) => Math.min(10, c + 1))} />
          </div>
        </div>
        <div className="min-w-60 flex-1">
          <Switch label="Let the language model write titles and hooks" hint="Off: the planner writes plain titles from the learning path." checked={llm} onChange={setLlm} />
        </div>
        <Button variant="primary" icon={Wand2} loading={planning} onClick={plan}>Plan Next Episodes</Button>
      </div>

      {props.data?.stale ? <Notice tone="candle" title="The series changed since this plan">Plan again to accept proposals.</Notice> : null}
      {props.data?.notes.length ? <Notice tone="ghost" title="How this plan was made"><ul className="list-disc pl-5">{props.data.notes.map((n) => <li key={n}>{n}</li>)}</ul></Notice> : null}
      {shown.length ? (
        <ul className="grid gap-3 md:grid-cols-2" aria-label="Proposed episodes">
          {shown.map((p) => (
            <li key={p.id} className="flex flex-col gap-2 rounded-md border border-lab-700 bg-lab-850 p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="min-w-0 flex-1 basis-48 font-semibold text-bone [overflow-wrap:anywhere]">{p.title}</p>
                <Badge tone={p.source === 'llm' ? 'ghost' : 'neutral'} icon={p.source === 'llm' ? Sparkles : Route}>{p.source === 'llm' ? 'Language model' : 'Learning path'}</Badge>
              </div>
              {p.hook ? <p className="text-sm text-bone/90">“{p.hook}”</p> : null}
              <p className="text-sm text-moss">{p.why_now}</p>
              {p.concepts.length ? <p className="text-xs text-moss">Teaches: {p.concepts.map(label).join(', ')}</p> : null}
              {p.key_terms.length ? <p className="text-xs text-fog">Terms: {p.key_terms.join(', ')}</p> : null}
              <div className="mt-auto flex gap-2 pt-1">
                <Button size="sm" icon={CheckIcon} disabled={props.data?.stale} onClick={() => accept(p.id)}>Accept</Button>
                <Button size="sm" variant="ghost" icon={X} onClick={() => setHidden((h) => [...h, p.id])}>Discard</Button>
              </div>
            </li>
          ))}
        </ul>
      ) : props.data ? (
        <p className="text-sm text-fog">{none ? 'No plan yet. The planner follows the concept map, skips what the series already covered and fills gaps.' : 'Every proposal is accepted or discarded. Plan again for more.'}</p>
      ) : null}

      <section aria-labelledby={`${id}-pl`} className="flex flex-col gap-3">
        <h3 id={`${id}-pl`} className="text-sm font-semibold text-bone">Planned episodes</h3>
        {planned.length ? (
          <>
            <ul className="flex flex-col gap-1" aria-label="Planned episodes">
              {planned.map((e) => (
                <li key={e.number}>
                  <Check label={`#${e.number} ${e.title}`} hint={e.concepts.map(label).join(', ') || undefined} checked={picked.includes(e.number)} onChange={(on) => setPicked((cur) => (on ? [...cur, e.number] : cur.filter((x) => x !== e.number)))} />
                </li>
              ))}
            </ul>
            <div>
              <Button size="sm" variant="danger" icon={Trash2} disabled={!picked.length} onClick={discard}>Discard {plural(picked.filter((x) => planned.some((e) => e.number === x)).length, 'episode')}</Button>
            </div>
            <HandoffBar sid={d.id} numbers={picked.filter((x) => planned.some((e) => e.number === x))} bible={d.bible} onDone={() => { setPicked([]); reload(); }} />
          </>
        ) : (
          <EmptyState title="Nothing planned">Accept a proposal above and it lands here, ready to hand to Batch.</EmptyState>
        )}
      </section>
    </div>
  );
}
