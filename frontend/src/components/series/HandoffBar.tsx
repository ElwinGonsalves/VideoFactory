// Hands the chosen planned episodes to the existing Batch job: write scripts, write and render, or write, render
// and schedule. The run is stored the way the Batch page stores its own, so its progress shows there.
import {CalendarClock, Clapperboard, ScrollText, Send} from 'lucide-react';
import {useId, useState} from 'react';
import {handoff, type HandoffMode} from '../../lib/api-series';
import {plural} from '../../lib/format';
import {href} from '../../lib/hooks';
import {useStudio} from '../../lib/studio';
import type {SeriesBible} from '../../lib/types-shared';
import {Button, Check, Field, Input, LinkButton, Segmented, Select} from '../ui';

const INTERVALS = [['30m', '30 min'], ['45m', '45 min'], ['1h', '1 hour'], ['2h', '2 hours'], ['4h', '4 hours']] as const;
const PLATFORMS = [['youtube', 'YouTube'], ['instagram', 'Instagram'], ['tiktok', 'TikTok']] as const;
const RUN_KEY = 'vf-horde-run'; // the Batch page's saved run (pages/Batch.tsx)

export function HandoffBar({sid, numbers, bible, onDone}: {sid: string; numbers: number[]; bible: SeriesBible; onDone: () => void}) {
  const {act, watch, toast} = useStudio();
  const id = useId();
  const [mode, setMode] = useState<HandoffMode>('scripts');
  const [start, setStart] = useState('');
  const [gap, setGap] = useState('1h');
  const [platforms, setPlatforms] = useState<string[]>(bible.platforms);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const n = numbers.length;
  const go = () =>
    act(async () => {
      setBusy(true);
      try {
        const h = await handoff(sid, {numbers, mode, interval: gap, start: start ? `${start}:00` : '', platforms: mode === 'schedule' ? platforms : undefined});
        const rows = h.results.map((r) => r.row);
        localStorage.setItem(RUN_KEY, JSON.stringify({
          run: {job: h.id, mode: h.mode, rows, status: 'queued', offset: 0, states: Object.fromEntries(rows.map((r) => [String(r), {state: 'waiting'}]))},
          preview: {raw: h.raw, results: h.results, columns: []},
        }));
        localStorage.setItem('vf-horde-mode', h.mode);
        if (h.skipped) toast(h.skipped, 'info');
        watch(h, mode === 'scripts' ? `The Grimoire: ${plural(rows.length, 'script')} to write` : `The Grimoire: ${plural(rows.length, 'episode')} to write and render`, (s) =>
          toast(s === 'done' ? 'Every episode is written. The log fills in from each script.' : 'The batch finished with some failures. The Batch page says why.', s === 'done' ? 'ok' : 'err'));
        setSent(true);
        onDone();
      } finally {
        setBusy(false);
      }
    });
  return (
    <div className="flex flex-col gap-4 rounded-md border border-pumpkin/40 bg-lab-950 p-4" aria-label="Hand off to Batch">
      <Segmented<HandoffMode>
        label="What should happen to the chosen episodes?"
        value={mode}
        onChange={setMode}
        options={[
          {value: 'scripts', label: 'Write scripts', icon: ScrollText},
          {value: 'render', label: 'Write and render', icon: Clapperboard},
          {value: 'schedule', label: 'Write, render and schedule', icon: CalendarClock},
        ]}
      />
      {mode === 'schedule' ? (
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="First upload" htmlFor={`${id}-s`} optional hint="Empty = as soon as the first render is done.">
            <Input id={`${id}-s`} type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} />
          </Field>
          <Field label="Gap between uploads" htmlFor={`${id}-g`}>
            <Select id={`${id}-g`} value={gap} onChange={(e) => setGap(e.target.value)}>
              {INTERVALS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </Field>
          <fieldset>
            <legend className="text-sm font-semibold text-bone">Platforms</legend>
            {PLATFORMS.map(([v, l]) => <Check key={v} label={l} checked={platforms.includes(v)} onChange={(on) => setPlatforms(on ? [...platforms, v] : platforms.filter((p) => p !== v))} />)}
          </fieldset>
        </div>
      ) : null}
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="primary" icon={Send} loading={busy} disabled={!n || (mode === 'schedule' && !platforms.length)} onClick={go}>
          {mode === 'scripts' ? `Write ${plural(n, 'script')}` : mode === 'render' ? `Write and render ${plural(n, 'episode')}` : `Schedule ${plural(n, 'episode')}`}
        </Button>
        {sent ? <LinkButton href={href('batch')} variant="ghost">Follow it on the Batch page</LinkButton> : <span className="text-sm text-moss">{n ? 'One batch job, one video at a time.' : 'Choose planned episodes above.'}</span>}
      </div>
    </div>
  );
}
