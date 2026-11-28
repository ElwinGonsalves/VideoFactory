// Manual stats for one episode. Views and likes go to the shared analytics table (the weekly sync may overwrite
// them, and then they show as "synced"); average view % and notes stay on the episode.
import {Save} from 'lucide-react';
import {useId, useState} from 'react';
import {updateEpisode, type Episode} from '../../lib/api-series';
import {useStudio} from '../../lib/studio';
import {Button, Field, Input, Textarea} from '../ui';

const num = (s: string) => (s.trim() === '' ? null : Number(s));

export function StatsEditor({sid, ep, onSaved}: {sid: string; ep: Episode; onSaved: () => void}) {
  const {act, toast} = useStudio();
  const id = useId();
  const [views, setViews] = useState(ep.views == null ? '' : String(ep.views));
  const [likes, setLikes] = useState(ep.likes == null ? '' : String(ep.likes));
  const [pct, setPct] = useState(ep.stats.avg_view_pct == null ? '' : String(ep.stats.avg_view_pct));
  const [notes, setNotes] = useState(ep.stats.notes ?? '');
  const [busy, setBusy] = useState(false);
  const linked = Boolean(ep.project_id);
  const save = () =>
    act(async () => {
      setBusy(true);
      try {
        const stats = {avg_view_pct: num(pct), notes, ...(linked ? {views: num(views), likes: num(likes)} : {})};
        await updateEpisode(sid, ep.number, {stats});
        toast(`Stats saved for episode ${ep.number}.`);
        onSaved();
      } finally {
        setBusy(false);
      }
    });
  return (
    <form className="grid gap-3 rounded-md border border-lab-700 bg-lab-950 p-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); void save(); }}>
      <Field label="Views" htmlFor={`${id}-v`} hint={linked ? undefined : 'Link a project first.'}>
        <Input id={`${id}-v`} type="number" min={0} inputMode="numeric" disabled={!linked} value={views} onChange={(e) => setViews(e.target.value)} />
      </Field>
      <Field label="Likes" htmlFor={`${id}-l`}>
        <Input id={`${id}-l`} type="number" min={0} inputMode="numeric" disabled={!linked} value={likes} onChange={(e) => setLikes(e.target.value)} />
      </Field>
      <Field label="Average view %" htmlFor={`${id}-p`} optional>
        <Input id={`${id}-p`} type="number" min={0} max={100} step="0.1" value={pct} onChange={(e) => setPct(e.target.value)} />
      </Field>
      <Field label="Notes" htmlFor={`${id}-n`} optional className="sm:col-span-3">
        <Textarea id={`${id}-n`} rows={2} autoGrow maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="What worked, what to try next time" />
      </Field>
      <div className="sm:col-span-3">
        <Button type="submit" size="sm" icon={Save} loading={busy}>Save Stats</Button>
      </div>
    </form>
  );
}
