// The series bible: who it is for, how it sounds, and the settings locked for every episode.
import {Save} from 'lucide-react';
import {useId, useState} from 'react';
import type {Options} from '../../lib/api';
import {updateSeries, type Series} from '../../lib/api-series';
import {styleInfo} from '../../lib/styles';
import {useStudio} from '../../lib/studio';
import type {SeriesBible} from '../../lib/types-shared';
import {Button, Check, Field, Input, Select, Switch, Textarea} from '../ui';
import {GlossaryTable} from './GlossaryTable';

const PLATFORMS = ['youtube', 'instagram', 'tiktok'] as const;
const LABEL: Record<string, string> = {youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok'};

export function BibleForm({series, options, onSaved}: {series: Series; options: Options | null; onSaved: (s: Series) => void}) {
  const {act, toast} = useStudio();
  const [name, setName] = useState(series.name);
  const [topic, setTopic] = useState(series.topic);
  const [b, setB] = useState<SeriesBible>(series.bible);
  const [busy, setBusy] = useState(false);
  const id = useId();
  const f = (k: string) => `${id}-${k}`;
  const set = <K extends keyof SeriesBible>(k: K, v: SeriesBible[K]) => setB((cur) => ({...cur, [k]: v}));
  const voices = options?.voices ?? [];
  const save = () =>
    act(async () => {
      setBusy(true);
      try {
        const glossary = b.glossary.filter((g) => g.term.trim());
        const s = await updateSeries(series.id, {name, topic, bible: {...b, glossary}});
        setB(s.bible);
        onSaved(s);
        toast('Bound to the Grimoire. New episodes follow this bible.');
      } finally {
        setBusy(false);
      }
    });
  return (
    <form className="flex flex-col gap-6" onSubmit={(e) => { e.preventDefault(); void save(); }}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Series name" htmlFor={f('name')}>
          <Input id={f('name')} value={name} maxLength={80} required onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Topic" htmlFor={f('topic')} optional>
          <Input id={f('topic')} value={topic} maxLength={300} onChange={(e) => setTopic(e.target.value)} placeholder="Game theory in everyday life" />
        </Field>
        <Field label="Audience" htmlFor={f('aud')} optional hint="Who watches, and what they already know.">
          <Textarea id={f('aud')} autoGrow rows={2} value={b.audience} maxLength={300} onChange={(e) => set('audience', e.target.value)} />
        </Field>
        <Field label="Tone" htmlFor={f('tone')} optional>
          <Textarea id={f('tone')} autoGrow rows={2} value={b.tone} maxLength={200} onChange={(e) => set('tone', e.target.value)} placeholder="Playful, quick, one joke per episode" />
        </Field>
        <Field label="Hook format" htmlFor={f('hook')} optional hint="Every episode opens with this in the first 3 seconds." className="sm:col-span-2">
          <Input id={f('hook')} value={b.hook_format} maxLength={300} onChange={(e) => set('hook_format', e.target.value)} placeholder="A question with a surprising number" />
        </Field>
      </div>

      <fieldset className="grid gap-4 rounded-md border border-lab-700 p-4 sm:grid-cols-3">
        <legend className="px-1 text-sm font-semibold text-bone">Locked for every episode</legend>
        <Field label="Style" htmlFor={f('style')}>
          <Select id={f('style')} value={b.style} onChange={(e) => set('style', e.target.value)}>
            {(options?.styles ?? [b.style]).map((s) => <option key={s} value={s}>{styleInfo(s).name}</option>)}
          </Select>
        </Field>
        <Field label="Aspect ratio" htmlFor={f('aspect')}>
          <Select id={f('aspect')} value={b.aspect_ratio} onChange={(e) => set('aspect_ratio', e.target.value as SeriesBible['aspect_ratio'])}>
            {['9:16', '16:9', '1:1'].map((a) => <option key={a} value={a}>{a}</option>)}
          </Select>
        </Field>
        <Field label="Length (seconds)" htmlFor={f('len')} hint="15 to 60, intro and outro included.">
          <Input id={f('len')} type="number" min={15} max={60} value={b.length_sec} onChange={(e) => set('length_sec', Number(e.target.value))} />
        </Field>
        <Field label="Language" htmlFor={f('lang')}>
          <Select id={f('lang')} value={b.language} onChange={(e) => set('language', e.target.value)}>
            {(options?.languages ?? [{id: b.language, label: b.language}]).map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </Select>
        </Field>
        <Field label="Voice" htmlFor={f('voice')}>
          <Select id={f('voice')} value={b.voice} onChange={(e) => set('voice', e.target.value)}>
            <option value="">The style’s narrator</option>
            {voices.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </Select>
        </Field>
        <Field label="Music mood" htmlFor={f('mood')}>
          <Select id={f('mood')} value={b.music_mood} onChange={(e) => set('music_mood', e.target.value as SeriesBible['music_mood'])}>
            {['chill', 'documentary', 'upbeat', 'dramatic'].map((m) => <option key={m} value={m}>{m[0].toUpperCase() + m.slice(1)}</option>)}
          </Select>
        </Field>
      </fieldset>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <Switch label="Spoken intro" hint="Opens every episode." checked={b.intro.enabled} onChange={(v) => set('intro', {...b.intro, enabled: v})} />
          {b.intro.enabled ? <Input aria-label="Intro text" value={b.intro.text} maxLength={80} onChange={(e) => set('intro', {...b.intro, text: e.target.value})} placeholder="Game Theory in 60" /> : null}
        </div>
        <div className="flex flex-col gap-2">
          <Switch label="Spoken outro" hint="Closes every episode." checked={b.outro.enabled} onChange={(v) => set('outro', {...b.outro, enabled: v})} />
          {b.outro.enabled ? <Input aria-label="Outro text" value={b.outro.text} maxLength={120} onChange={(e) => set('outro', {...b.outro, text: e.target.value})} placeholder="Follow for the next move." /> : null}
        </div>
        <Switch label="Episode number in the title" hint="Adds “#4” to each title." checked={b.number_in_title} onChange={(v) => set('number_in_title', v)} />
        <fieldset>
          <legend className="text-sm font-semibold text-bone">Platforms</legend>
          <div className="flex flex-wrap gap-x-4">
            {PLATFORMS.map((p) => (
              <Check key={p} label={LABEL[p]} checked={b.platforms.includes(p)} onChange={(on) => set('platforms', on ? [...b.platforms, p] : b.platforms.filter((x) => x !== p))} />
            ))}
          </div>
        </fieldset>
      </div>

      <section aria-labelledby={f('gl')}>
        <h3 id={f('gl')} className="mb-2 text-sm font-semibold text-bone">Glossary</h3>
        <GlossaryTable value={b.glossary} onChange={(g) => set('glossary', g)} />
      </section>
      <Field label="Notes" htmlFor={f('notes')} optional>
        <Textarea id={f('notes')} autoGrow rows={2} value={b.notes} maxLength={2000} onChange={(e) => set('notes', e.target.value)} />
      </Field>
      <div>
        <Button type="submit" variant="primary" icon={Save} loading={busy} disabled={!name.trim() || !b.platforms.length}>Bind to the Grimoire</Button>
      </div>
    </form>
  );
}
