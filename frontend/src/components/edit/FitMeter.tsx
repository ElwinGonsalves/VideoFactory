import type {EditPlan} from '../../lib/api-edit';
import {Badge, Notice, cx} from '../ui';

/** Estimated length against the target: a bar that must stay inside the ceiling, plus what the fit did. */
export function FitMeter({plan}: {plan: EditPlan}) {
  const f = plan.fit;
  const est = f.estimated_sec ?? 0;
  const pct = Math.min(100, Math.round((est / Math.max(1, plan.target_sec)) * 100));
  const over = est > plan.target_sec;
  const holds = (f.holds ?? []).reduce((a, b) => a + b, 0);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-semibold text-bone">{f.measured ? 'Measured' : 'Estimated'} length: {est.toFixed(1)} s of {plan.target_sec} s</p>
        <div className="flex flex-wrap gap-1.5">
          {f.rate ? <Badge tone="neutral" icon={null}>Voice {f.rate}</Badge> : null}
          {holds ? <Badge tone="neutral" icon={null}>+{holds.toFixed(1)} s holds</Badge> : null}
          {f.filler ? <Badge tone="ghost">Filler card</Badge> : null}
          {f.beat_snapped ? <Badge tone="volt">{f.beat_snapped} cuts on the beat</Badge> : null}
        </div>
      </div>
      <div className="h-3 w-full overflow-hidden rounded-full bg-lab-800" role="meter" aria-valuemin={0} aria-valuemax={plan.target_sec} aria-valuenow={Math.round(est)} aria-label="Length against the target">
        <div className={cx('h-full rounded-full', over ? 'bg-blood' : 'bg-volt')} style={{width: `${pct}%`}} />
      </div>
      {(f.warnings ?? []).map((w) => <Notice key={w} tone="candle" title="Length">{w}</Notice>)}
    </div>
  );
}
