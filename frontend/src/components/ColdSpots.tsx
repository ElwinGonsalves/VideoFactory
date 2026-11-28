// The Ghost Critic: a pre-render forecast of where viewers may drop off, with one-click fixes and Undo.
// A heuristic from the script and its timing, never real viewer data, and it never blocks the render.
import {RefreshCw, Snowflake, Undo2, WandSparkles} from 'lucide-react';
import {useCallback, useEffect, useState} from 'react';
import type {Script} from '../lib/api';
import {checkColdSpots, fixColdSpot, undoColdSpot, type ColdReport, type Fix, type FixResult, type Spot} from '../lib/api-coldspots';
import {useStudio} from '../lib/studio';
import {GhostShape, useHaunted} from './Haunt';
import {Badge, Button, cx, Notice, Skeleton} from './ui';

export const COLD_DISCLAIMER = 'Heuristic forecast from your script and timing. Not real viewer data.';
const KIND_LABEL: Record<Spot['kind'], string> = {
  slow_hook: 'Slow hook',
  long_scene: 'Scene runs long',
  text_heavy: 'Too much text',
  low_motion: 'Low motion',
  pacing_dip: 'Pacing dip',
};

/**
 * `version` changes when script.json was saved elsewhere (re-check). `dirty`: the editor holds unsaved edits, so
 * fixes wait (they would be overwritten). `onScript` gets script.json after a fix or Undo.
 */
export function ColdSpots({slug, version = 0, dirty = false, disabled = false, onScript, onCount}: {
  slug: string; version?: number; dirty?: boolean; disabled?: boolean; onScript?: (s: Script) => void; onCount?: (n: number | null) => void;
}) {
  const {act, toast} = useStudio();
  const {on, motion} = useHaunted();
  const [report, setReport] = useState<ColdReport | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [checks, setChecks] = useState(0); // restarts the ghost's shiver on each new result

  const show = useCallback((r: ColdReport) => {
    setReport(r);
    setChecks((n) => n + 1);
    onCount?.(r.spots.length);
  }, [onCount]);
  const check = useCallback(() => act(async () => show(await checkColdSpots(slug))), [act, show, slug]);
  useEffect(() => { void check(); }, [check, version]);

  const run = (key: string, call: () => Promise<FixResult>, done: (r: FixResult) => string) =>
    act(async () => {
      setBusy(key);
      try {
        const r = await call();
        show(r.report);
        onScript?.(r.script);
        toast(done(r), 'ok', r.warning);
      } catch (e) {
        void check(); // a 409 means the spot changed: show the fresh result
        throw e;
      } finally {
        setBusy(null);
      }
    });
  const fix = (spot: Spot, f: Fix) =>
    run(`${spot.id}:${f.kind}`, () => fixColdSpot(slug, spot.id, f.kind), () => `${f.label}: done.${f.changes_narration ? ' The narration changed; read it before you render.' : ''} Checked again.`);
  const undo = () => run('undo', () => undoColdSpot(slug), () => 'Undone: script.json is back to how it was before the last fix.');
  const locked = dirty || disabled || busy !== null;
  const frozen = report?.spots.filter((s) => s.severity === 'frozen').length ?? 0;

  return (
    <section aria-labelledby={`cold-${slug}-h`} className="rounded-lg border border-ghost/30 bg-lab-900/60 p-3" data-testid="ghost-critic">
      <header className="mb-3 flex flex-wrap items-center gap-2">
        <GhostShape key={checks} kind={1} className={cx('ghost size-8 shrink-0', motion && report?.spots.length ? 'ghost-shiver' : '')} />
        <h3 id={`cold-${slug}-h`} className="font-display text-xl leading-none text-bone">Ghost Critic</h3>
        {report ? (
          <>
            <Badge tone={report.spots.length ? (frozen ? 'blood' : 'candle') : 'volt'} icon={Snowflake}>
              {report.spots.length ? `${report.spots.length} cold spot${report.spots.length === 1 ? '' : 's'}` : 'No cold spots'}
            </Badge>
            <Badge tone="neutral" icon={null}>warmth {report.warmth}/100</Badge>
            <span title={report.timing_note || (report.timing === 'measured' ? 'Scene times from the last voice run' : 'Scene times estimated from word counts')}>
              <Badge tone="ghost" icon={null}>{report.timing} timing</Badge>
            </span>
          </>
        ) : null}
        <span className="ml-auto flex gap-1">
          {report?.can_undo ? <Button size="sm" variant="ghost" icon={Undo2} loading={busy === 'undo'} disabled={locked} onClick={() => void undo()}>Undo last fix</Button> : null}
          <Button size="sm" variant="ghost" icon={RefreshCw} disabled={busy !== null} onClick={() => void check()}>Check again</Button>
        </span>
      </header>
      <Notice tone="ghost" title={report?.disclaimer ?? COLD_DISCLAIMER}>
        Fixed thresholds read from script.json (hook, scene length, on-screen text, motion, pace). Warmth is a summary of those rules, not a retention number. It never blocks the render.
      </Notice>
      {dirty ? <p className="mt-2 text-sm text-candle">You have unsaved edits: save them to check them and to use the fixes.</p> : null}
      {!report ? <Skeleton className="mt-3 h-16" /> : (
        <>
          <Timeline report={report} effects={on} motion={motion} />
          {report.spots.length ? (
            <ol className="mt-3 flex flex-col gap-2" aria-label="Cold spots">
              {report.spots.map((s) => (
                <li key={s.id} id={`cs-${slug}-${s.id}`} tabIndex={-1} className="rounded-md border border-lab-700 bg-lab-850 p-3 focus:outline-2 focus:outline-ghost">
                  <div className="mb-1 flex flex-wrap items-center gap-2">
                    <Badge tone={s.severity === 'frozen' ? 'blood' : 'candle'} icon={Snowflake}>{s.severity}</Badge>
                    <span className="text-sm font-semibold text-bone">{KIND_LABEL[s.kind]} · scene {s.scene + 1}</span>
                    <span className="text-xs text-fog tabular">{s.start.toFixed(1)}–{s.end.toFixed(1)} s</span>
                  </div>
                  <p className="text-sm text-moss">{s.message}</p>
                  {s.fixes.length ? (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {s.fixes.map((f) => (
                        <Button key={f.kind} size="sm" icon={WandSparkles} loading={busy === `${s.id}:${f.kind}`} disabled={locked} onClick={() => void fix(s, f)}
                                aria-label={`${f.label} (scene ${s.scene + 1}${f.changes_narration ? ', changes narration' : ''})`}>
                          {f.label}{f.changes_narration ? <span className="ml-1 text-xs font-normal text-candle">changes narration</span> : null}
                        </Button>
                      ))}
                    </div>
                  ) : <p className="mt-1 text-xs text-fog">No one-click fix: this one needs your words.</p>}
                </li>
              ))}
            </ol>
          ) : <p className="mt-3 text-sm text-volt">No cold spots found. The Ghost Critic has nothing to haunt you with.</p>}
        </>
      )}
    </section>
  );
}

/** Scenes as blocks sized by time; cold spots as frost overlays (a solid hatch with a text label when calm). */
function Timeline({report, effects, motion}: {report: ColdReport; effects: boolean; motion: boolean}) {
  const total = Math.max(0.1, report.duration_sec);
  const pct = (t: number) => `${(Math.max(0, t) / total) * 100}%`;
  const focus = (s: Spot) => document.getElementById(`cs-${report.slug}-${s.id}`)?.focus();
  return (
    <div className="mt-3 overflow-x-auto pb-1">
      <div role="group" aria-label={`Timeline: ${report.scenes.length} scenes, ${total.toFixed(1)} s`} className="relative h-16 min-w-[36rem] rounded-md bg-lab-950">
        {report.scenes.map((sc) => (
          <div key={sc.index} className="absolute inset-y-0 overflow-hidden border-r border-lab-600 px-1 pt-1 text-[0.6875rem] leading-tight text-fog" style={{left: pct(sc.start), width: pct(sc.end - sc.start)}} title={`Scene ${sc.index + 1}: ${sc.type}, ${(sc.end - sc.start).toFixed(1)} s`}>
            <span className="font-semibold text-bone tabular">{sc.index + 1}</span> {sc.type}
          </div>
        ))}
        {report.spots.map((s) => (
          <button key={s.id} type="button" onClick={() => focus(s)} aria-label={`Cold spot, ${s.severity}: ${KIND_LABEL[s.kind]} in scene ${s.scene + 1}`}
                  className={cx('frost absolute bottom-0 h-8 rounded-sm border text-left text-[0.625rem] font-semibold', s.severity === 'frozen' ? 'frost-frozen' : 'frost-chilly',
                                effects ? 'frost-fx' : 'frost-calm', motion && effects ? 'frost-shimmer' : '')}
                  style={{left: pct(s.start), width: `max(1.5rem, ${pct(s.end - s.start)})`}}>
            <span className="block truncate px-1">{s.severity === 'frozen' ? 'FROZEN' : 'chilly'}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
