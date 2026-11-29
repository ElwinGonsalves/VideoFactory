// The Stitching Room: your own clips, photos, music and voice cut to a Short of 60 s or less.
import {Clapperboard, FilePlus2, Library, ScanSearch, Scissors, Upload} from 'lucide-react';
import {useEffect, useId, useRef, useState, type FormEvent} from 'react';
import {ColdSpots} from '../components/ColdSpots';
import {AssetCard} from '../components/edit/AssetCard';
import {FitMeter} from '../components/edit/FitMeter';
import {MatchBoard} from '../components/edit/MatchBoard';
import {Recommendations} from '../components/edit/Recommendations';
import {AUTO_VOICE, GhostVoice, VoicePicker, autoVoice} from '../components/Narrator';
import {Badge, Button, Check, EmptyState, Field, Input, LinkButton, Notice, Panel, Segmented, Select, Skeleton, Switch, Textarea} from '../components/ui';
import type {Options} from '../lib/api';
import {buildEdit, createEdit, decide, fillFromVault, getEdit, planEdit, renderEdit, updateEdit, uploadAssets, type EditPlan, type EditRow, type EditUpdate} from '../lib/api-edit';
import {titleCase} from '../lib/format';
import {href, navigate, useApi, useRoute} from '../lib/hooks';
import {useStudio} from '../lib/studio';

const ACCEPT = '.jpg,.jpeg,.png,.webp,.mp4,.mov,.webm,.m4v,.mp3,.wav,.m4a,.ogg,.flac';
const WPS = 2.6;

export default function Edit() {
  const route = useRoute();
  const slug = route.params.get('project');
  const rows = useApi<EditRow[]>('/api/edit');
  return (
    <div className="flex flex-col gap-6">
      <Panel id="stitch" title="Stitch your own footage" description="Bring your clips, photos, music and voice with a script; the lab cuts them to a Short of 60 s or less.">
        <Picker rows={rows.data} current={slug} onCreated={() => void rows.reload()} />
      </Panel>
      {slug ? <Project key={slug} slug={slug} /> : null}
    </div>
  );
}

function Picker({rows, current, onCreated}: {rows: EditRow[] | null; current: string | null; onCreated: () => void}) {
  const {act} = useStudio();
  const id = useId();
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);
  const start = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setBusy(true);
    void act(async () => {
      const p = await createEdit(title.trim());
      setTitle('');
      onCreated();
      navigate('edit', {project: p.slug});
    }).finally(() => setBusy(false));
  };
  return (
    <div className="flex flex-col gap-4">
      <form onSubmit={start} className="flex flex-wrap items-end gap-2">
        <Field label="New edit" htmlFor={`${id}-t`} className="min-w-0 flex-1 basis-64" hint="A working title; you can change it later.">
          <Input id={`${id}-t`} value={title} maxLength={100} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Nash equilibrium in 45 seconds" />
        </Field>
        <Button type="submit" variant="primary" icon={FilePlus2} loading={busy} disabled={!title.trim()}>Start an edit</Button>
      </form>
      {rows?.length ? (
        <Field label="Or open one" htmlFor={`${id}-o`}>
          <Select id={`${id}-o`} value={current ?? ''} onChange={(e) => e.target.value && navigate('edit', {project: e.target.value})}>
            <option value="">Choose an edit…</option>
            {rows.map((r) => <option key={r.slug} value={r.slug}>{r.title} · {r.assets} file{r.assets === 1 ? '' : 's'} · {r.status}</option>)}
          </Select>
        </Field>
      ) : null}
    </div>
  );
}

function Project({slug}: {slug: string}) {
  const {act, watch, toast} = useStudio();
  const opts = useApi<Options>('/api/options');
  const [plan, setPlan] = useState<EditPlan | null>(null);
  const [job, setJob] = useState<'plan' | 'build' | 'render' | null>(null);
  const [builds, setBuilds] = useState(0); // the Ghost Critic re-checks each new stitch
  const load = () => act(async () => setPlan(await getEdit(slug)));
  useEffect(() => { void load(); }, [slug]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!plan || !opts.data) return <Skeleton className="h-96" />;

  const save = (body: EditUpdate) => act(async () => setPlan(await updateEdit(slug, body)));
  const runJob = (kind: 'plan' | 'build' | 'render', start: () => Promise<{id: string} & Record<string, unknown>>, label: string, done: string) =>
    act(async () => {
      setJob(kind);
      const j = await start();
      watch(j as never, label, (s) => {
        setJob(null);
        if (kind === 'build') setBuilds((n) => n + 1);
        void load();
        if (s === 'done') toast(done, 'ok');
        else toast(`${label} failed. Open Studio Activity for the log.`, 'err');
      });
    }).then((r) => { if (r === undefined) setJob(null); });
  const locked = job !== null;
  const pins = plan.pins ?? {};
  return (
    <>
      <NextStep plan={plan} />
      <PartsStep plan={plan} setPlan={setPlan} locked={locked}
                 onNote={(id, note) => save({assets: [{id, note}]})}
                 onPin={(id, line) => { const next = {...pins}; if (line == null) delete next[id]; else { for (const k of Object.keys(next)) if (next[k] === line) delete next[k]; next[id] = line; } void save({pins: next}); }} />
      <WordsStep plan={plan} opts={opts.data} locked={locked} save={save}
                 onPlan={(noLlm) => runJob('plan', () => planEdit(slug, noLlm), 'Planning the edit', 'The plan is ready: check the match board and the notes.')} planning={job === 'plan'} />
      <Panel id="edit-board" title="3 · The match board" description="Each line of your script and its picture. Not happy with one? Press Change picture on that line to upload your own or search free images, or drag one of your cards onto a line."
             action={<Switch label="Keep my order" hint="Unpinned visuals follow your upload order" checked={plan.order_lock} disabled={locked} onChange={(v) => void save({order_lock: v})} />}>
        {plan.status === 'draft' || !plan.matches.length ? (
          <EmptyState title="Nothing matched yet">Upload your parts, add the script, then press Plan it.</EmptyState>
        ) : (
          <>
            {plan.plan_notes.map((n) => <div key={n} className="mb-2"><Notice tone="ghost" title="How this plan was made">{n}</Notice></div>)}
            <MatchBoard plan={plan} disabled={locked}
                        onPin={(asset, line) => { const next = {...pins}; for (const k of Object.keys(next)) if (next[k] === line) delete next[k]; next[asset] = line; void save({pins: next}); }}
                        onDirection={(line, text) => { const next = {...(plan.directions ?? {})}; if (text) next[String(line)] = text; else delete next[String(line)]; void save({directions: next}); }}
                        onUpload={(line, files) => act(async () => {
                          const before = new Set(plan.assets.map((a) => a.id));
                          const up = await uploadAssets(slug, files, '');
                          const fresh = up.assets.find((a) => !before.has(a.id) && a.role === 'visual');
                          if (!fresh) { setPlan(up); return toast('That file is not a usable photo or clip.', 'err'); }
                          const next = {...up.pins};
                          for (const k of Object.keys(next)) if (next[k] === line) delete next[k];
                          next[fresh.id] = line;
                          setPlan(await updateEdit(slug, {pins: next}));
                          toast(`Line ${line + 1} now uses your file.`, 'ok');
                        })}
                        onVault={(line, rec, commercial) => void act(async () => { setPlan(await fillFromVault(slug, line, rec, commercial)); toast(`Line ${line + 1} now uses “${rec.title || 'the Boneyard find'}”.`, 'ok'); })} />
          </>
        )}
      </Panel>
      <Panel id="edit-notes" title="4 · The surgeon’s notes" description="What the lab would drop, cut or re-crop, and why. Nothing changes until you approve it.">
        {plan.status === 'draft' ? <EmptyState title="No notes yet">The notes appear after planning.</EmptyState> : (
          <div className="flex flex-col gap-5">
            <FitMeter plan={plan} />
            <Recommendations plan={plan} disabled={locked} onDecide={(id, status) => void act(async () => setPlan(await decide(slug, [{id, status}])))} />
            <Credits plan={plan} />
          </div>
        )}
      </Panel>
      <Panel id="edit-stitch" title="5 · Stitch it" description="Measures the voice, fits holds and beats under your target, cuts proxies and writes the script. Then render it like any project.">
        <div className="flex flex-col gap-3">
          {plan.script_edited ? <Notice tone="candle" title="The stitched script was edited">Stitching again overwrites those edits.</Notice> : null}
          <div className="flex flex-wrap items-center gap-2">
            <Button variant={plan.status === 'built' ? 'secondary' : 'primary'} icon={Scissors} loading={job === 'build'} disabled={locked || plan.status === 'draft'}
                    onClick={() => runJob('build', () => buildEdit(slug, plan.script_edited), 'Stitching your Short', 'Stitched. Render it when you are ready.')}>
              {plan.status === 'built' ? 'Stitch again' : 'Stitch it'}
            </Button>
          </div>
          {plan.status === 'built' ? <ColdSpots slug={slug} version={builds} disabled={locked} onScript={() => void load()} /> : null}
          <div className="flex flex-wrap items-center gap-2">
            {plan.status === 'built' ? (
              <>
                <Button variant="primary" icon={Clapperboard} loading={job === 'render'} disabled={locked}
                        onClick={() => runJob('render', () => renderEdit(slug), 'Rendering your Short', 'It’s alive! Your Short is in the Library.')}>
                  Render the Short
                </Button>
                <LinkButton href={href('render', {project: slug})} icon={ScanSearch} variant="ghost">Open on the slab</LinkButton>
                <LinkButton href={href('library')} icon={Library} variant="ghost">Library</LinkButton>
              </>
            ) : null}
          </div>
          {plan.status === 'built' ? <Badge tone="volt">script.json written · {plan.fit.estimated_sec?.toFixed(1)} s</Badge> : null}
        </div>
      </Panel>
    </>
  );
}

/** One plain sentence about what to do now, so the five steps never feel like a maze. */
function NextStep({plan}: {plan: EditPlan}) {
  const hasWords = plan.script_text.trim().length > 0 || plan.assets.some((a) => a.role === 'voice');
  const [title, body] = plan.status === 'built'
    ? ['Ready to render', 'Check the Ghost Critic under step 5, then press Render the Short. Changed your mind about a picture? Edit it in step 3 and Stitch again.']
    : plan.status === 'planned'
      ? ['Check the plan, then stitch', 'Step 3: change any picture, or write your own direction for a line. If you added directions, press Plan again so they count. Step 4 lists what the lab would drop or cut; you approve each one. Then press Stitch it.']
      : !hasWords
        ? ['Start with the words', 'Paste your script in step 2 (or upload a voiceover in step 1). Photos, clips and music are optional; lines without a picture get a generated visual.']
        : ['Press Plan it', 'Step 1 takes your files, step 2 your script and look. Plan it matches pictures to lines and shows you the result in step 3, where everything can be changed.'];
  return <Notice tone="ghost" title={`What to do next: ${title}`}>{body}</Notice>;
}

function PartsStep({plan, setPlan, locked, onNote, onPin}: {plan: EditPlan; setPlan: (p: EditPlan) => void; locked: boolean; onNote: (id: string, note: string) => void; onPin: (id: string, line: number | null) => void}) {
  const {act, toast} = useStudio();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [owner, setOwner] = useState(false);
  const [role, setRole] = useState<'' | 'music' | 'voice'>('');
  const [author, setAuthor] = useState('');
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const send = (files: File[]) => {
    if (!files.length) return;
    if (!owner) return toast('Tick the box to confirm you own or may use these files.', 'err');
    setBusy(true);
    void act(async () => {
      setPlan(await uploadAssets(plan.slug, files, role, author.trim()));
      toast(`${files.length} file${files.length === 1 ? '' : 's'} added.`, 'ok');
    }).finally(() => { setBusy(false); if (input.current) input.current.value = ''; });
  };
  return (
    <Panel id="edit-parts" title="1 · Bring the parts" description="Photos, clips, music and an optional voiceover. Files stay on this computer and are never deleted by the lab.">
      <div className="flex flex-col gap-4">
        <div
          onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setDrag(true); } }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { if (!e.dataTransfer.files.length) return; e.preventDefault(); setDrag(false); send([...e.dataTransfer.files]); }}
          className={`flex flex-col gap-3 rounded-lg border-2 border-dashed p-4 ${drag ? 'border-pumpkin bg-pumpkin/5' : 'border-lab-600'}`}
        >
          <p className="text-sm text-moss">Drop files here, or choose them. Photos: jpg, png, webp up to 25 MB. Clips: mp4, mov, webm up to 400 MB. Audio: mp3, wav, m4a, ogg, flac up to 60 MB.</p>
          <div className="grid gap-3 @lg:grid-cols-2">
            <Field label="Audio files are" htmlFor={`${id}-role`}>
              <Select id={`${id}-role`} value={role} onChange={(e) => setRole(e.target.value as typeof role)}>
                <option value="">Music (the default)</option>
                <option value="music">Music</option>
                <option value="voice">My voiceover</option>
              </Select>
            </Field>
            <Field label="Credit as" htmlFor={`${id}-author`} optional hint="Your name, if the credits should mention it">
              <Input id={`${id}-author`} value={author} maxLength={200} onChange={(e) => setAuthor(e.target.value)} />
            </Field>
          </div>
          <Check label="I own these files or have the right to use them" checked={owner} onChange={setOwner} />
          <div>
            <input ref={input} id={`${id}-files`} type="file" multiple accept={ACCEPT} className="sr-only" onChange={(e) => send([...(e.target.files ?? [])])} aria-label="Choose files to upload" />
            <Button variant="primary" icon={Upload} loading={busy} disabled={locked} onClick={() => (owner ? input.current?.click() : toast('Tick the box to confirm you own or may use these files.', 'err'))}>Choose files</Button>
          </div>
        </div>
        {plan.assets.length ? (
          <ul className="grid grid-cols-1 gap-3 @md:grid-cols-2 @3xl:grid-cols-3" aria-label="Your files">
            {plan.assets.map((a) => (
              <AssetCard key={a.id} asset={a} thumb={plan.thumbs[a.id]} lines={plan.lines} pinned={plan.pins[a.id]} disabled={locked} onNote={(n) => onNote(a.id, n)} onPin={(l) => onPin(a.id, l)} />
            ))}
          </ul>
        ) : (
          <EmptyState title="No parts yet">Add at least a script; photos, clips and music are optional. Lines without an asset get a generated visual.</EmptyState>
        )}
      </div>
    </Panel>
  );
}

function WordsStep({plan, opts, locked, save, onPlan, planning}: {plan: EditPlan; opts: Options; locked: boolean; save: (b: EditUpdate) => Promise<unknown>; onPlan: (noLlm: boolean) => void; planning: boolean}) {
  const id = useId();
  const [text, setText] = useState(plan.script_text);
  const [noLlm, setNoLlm] = useState(false);
  const voiceUploads = plan.assets.filter((a) => a.role === 'voice' && !a.excluded && a.quality.ok);
  const music = plan.assets.filter((a) => a.role === 'music' && !a.excluded);
  const styles = Object.entries(opts.routes).filter(([, r]) => r.engine === 'remotion').map(([s]) => s);
  const tts = plan.voice.mode === 'tts' ? plan.voice : null;
  const rate = tts ? parseInt(tts.rate, 10) || 0 : 0;
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  const est = words / (WPS * (1 + rate / 100));
  const setVoice = (v: string) => {
    const voice = v === AUTO_VOICE ? autoVoice(opts, plan.style, 'english') : v;
    const engine = opts.voices.find((x) => x.id === voice)?.engine ?? 'edge-tts';
    void save({voice: {mode: 'tts', engine, voice, rate: tts?.rate ?? '+0%'}});
  };
  const plan_ = async () => {
    if (text !== plan.script_text) await save({script_text: text});
    onPlan(noLlm);
  };
  return (
    <Panel id="edit-words" title="2 · The words" description="Your script is spoken word for word. Pick the voice, the length ceiling, the frame and the look.">
      <div className="flex flex-col gap-5">
        <Field label="Script" htmlFor={`${id}-s`} hint={`${words} words · about ${est.toFixed(0)} s spoken, target ${plan.target_sec} s${voiceUploads.length && !words ? ' · empty is fine: your voiceover’s words become the script' : ''}`}>
          <Textarea id={`${id}-s`} autoGrow rows={6} value={text} maxLength={8000} disabled={locked} onChange={(e) => setText(e.target.value)} onBlur={() => text !== plan.script_text && void save({script_text: text})} placeholder="Paste the script. Blank lines start a new scene." />
        </Field>
        <Segmented label="Voice" value={plan.voice.mode}
                   onChange={(m) => m === 'upload' ? voiceUploads[0] && void save({voice: {mode: 'upload', asset: voiceUploads[0].id}}) : setVoice(AUTO_VOICE)}
                   options={[{value: 'tts', label: 'A narrator voice', hint: 'Edge-TTS or Kokoro'}, {value: 'upload', label: 'My voiceover', hint: voiceUploads.length ? 'Uploaded' : 'Upload one in step 1'}]} />
        {tts ? (
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Narrator" htmlFor={`${id}-v`} className="min-w-0 flex-1 basis-64">
              <VoicePicker id={`${id}-v`} opts={opts} language="english" style={plan.style} value={tts.voice} onChange={setVoice} />
            </Field>
            <GhostVoice style={plan.style} language="english" voice={tts.voice} line={(plan.lines[0] ?? opts.default_line).slice(0, 160)} />
          </div>
        ) : voiceUploads.length > 1 ? (
          <Field label="Voiceover" htmlFor={`${id}-vo`}>
            <Select id={`${id}-vo`} value={plan.voice.mode === 'upload' ? plan.voice.asset : ''} onChange={(e) => void save({voice: {mode: 'upload', asset: e.target.value}})}>
              {voiceUploads.map((a) => <option key={a.id} value={a.id}>{a.title} · {a.duration_sec?.toFixed(1)} s</option>)}
            </Select>
          </Field>
        ) : null}
        <div className="grid gap-4 @2xl:grid-cols-2">
          <Field label={`Target length: ${plan.target_sec} s`} htmlFor={`${id}-len`} hint="A ceiling: the Short ends at or before it.">
            <input id={`${id}-len`} type="range" min={15} max={60} step={5} value={plan.target_sec} disabled={locked} onChange={(e) => void save({target_sec: Number(e.target.value)})} className="h-10 w-full accent-[var(--color-pumpkin)]" />
          </Field>
          <Field label="Look" htmlFor={`${id}-style`} hint="Generated visuals for lines without an asset are drawn in this style.">
            <Select id={`${id}-style`} value={plan.style} disabled={locked} onChange={(e) => void save({style: e.target.value})}>
              {styles.map((s) => <option key={s} value={s}>{titleCase(s.replace(/_/g, ' '))}</option>)}
            </Select>
          </Field>
        </div>
        <Segmented label="Aspect ratio" value={plan.aspect} onChange={(v) => void save({aspect: v})}
                   options={[{value: '9:16', label: '9:16', hint: 'Shorts, Reels'}, {value: '1:1', label: '1:1', hint: 'Square'}, {value: '16:9', label: '16:9', hint: 'Wide'}]} />
        <div className="grid gap-4 @2xl:grid-cols-2">
          <Field label="Music" htmlFor={`${id}-m`} hint={music.length ? 'Looped or trimmed to length, ducked under the voice.' : 'Upload a track in step 1, or use the mood library.'}>
            <Select id={`${id}-m`} value={plan.music.asset ?? ''} disabled={locked} onChange={(e) => void save({music: {...plan.music, asset: e.target.value || null}})}>
              <option value="">Mood library ({plan.music.mood})</option>
              {music.map((a) => <option key={a.id} value={a.id}>{a.title} · {a.duration_sec?.toFixed(0)} s{a.quality.bpm ? ` · ${Math.round(a.quality.bpm)} BPM` : ''}</option>)}
            </Select>
          </Field>
          {plan.music.asset ? (
            <Switch label="Cut on the beat" hint="Moves cuts up to 0.35 s later to land on a beat" checked={plan.music.beat_sync} disabled={locked} onChange={(v) => void save({music: {...plan.music, beat_sync: v}})} />
          ) : (
            <Field label="Mood" htmlFor={`${id}-mood`}>
              <Select id={`${id}-mood`} value={plan.music.mood} disabled={locked} onChange={(e) => void save({music: {...plan.music, mood: e.target.value}})}>
                {opts.moods.map((m) => <option key={m} value={m}>{titleCase(m)}</option>)}
              </Select>
            </Field>
          )}
        </div>
        <Check label="Plan without the language model" hint="File-name descriptions and keyword matching only (fast, no key needed)" checked={noLlm} onChange={setNoLlm} />
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="primary" icon={ScanSearch} loading={planning} disabled={locked || (!words && !voiceUploads.length)} onClick={() => void plan_()}>
            {plan.status === 'draft' ? 'Plan it' : 'Plan again'}
          </Button>
          <span className="text-[0.8125rem] text-fog">Checks quality, describes and matches your assets, fits the length.</span>
        </div>
      </div>
    </Panel>
  );
}

function Credits({plan}: {plan: EditPlan}) {
  const used = new Set(plan.matches.map((m) => m.asset).filter(Boolean));
  if (plan.music.asset) used.add(plan.music.asset);
  const lines = plan.assets.filter((a) => used.has(a.id) && a.credit).map((a) => a.credit);
  return (
    <div>
      <h3 className="text-sm font-semibold text-bone">Credits preview</h3>
      {lines.length ? (
        <ul className="mt-1 list-disc pl-5 text-sm text-moss">{lines.map((l) => <li key={l}>{l}</li>)}</ul>
      ) : (
        <p className="mt-1 text-sm text-moss">No credits needed: every asset in the plan is yours.</p>
      )}
    </div>
  );
}
