import {Check, Undo2, X} from 'lucide-react';
import type {EditPlan, Recommendation} from '../../lib/api-edit';
import {Badge, Button, EmptyState, type Tone} from '../ui';

const TONE: Record<Recommendation['severity'], Tone> = {info: 'neutral', warn: 'candle', drop: 'blood'};
const VERB: Record<Recommendation['action'], string> = {drop: 'Drop it', cut_line: 'Cut the line', recrop: 'Keep this crop', replace: 'Replace'};

/** The surgeon's notes: nothing is dropped or cut until you approve it. Pending notes count as "keep". */
export function Recommendations({plan, onDecide, disabled}: {plan: EditPlan; onDecide: (id: string, status: Recommendation['status']) => void; disabled?: boolean}) {
  const recs = plan.recommendations;
  if (!recs.length) return <EmptyState title="No notes">Every asset passed its checks and the length fits.</EmptyState>;
  return (
    <ul className="flex flex-col gap-2" aria-label="Recommendations">
      {recs.map((r) => {
        const asset = plan.assets.find((a) => a.id === r.asset);
        const subject = asset ? asset.title || 'Untitled' : r.line != null ? `Line ${r.line + 1}` : 'The plan';
        return (
          <li key={r.id} className="flex min-w-0 flex-wrap items-start gap-3 rounded-md border border-lab-700 bg-lab-950 p-3">
            <div className="min-w-0 flex-1 basis-60">
              <p className="text-sm font-semibold text-bone">{VERB[r.action]}: {subject}</p>
              <p className="mt-0.5 text-sm text-moss">{r.reason}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                <Badge tone={TONE[r.severity]}>{r.severity === 'drop' ? 'Recommended' : r.severity === 'warn' ? 'Worth a look' : 'Note'}</Badge>
                {r.status !== 'pending' ? <Badge tone={r.status === 'approved' ? 'volt' : 'ghost'}>{r.status === 'approved' ? 'Approved' : 'Kept'}</Badge> : null}
              </div>
            </div>
            {r.status === 'pending' ? (
              <div className="flex shrink-0 flex-wrap gap-2">
                <Button size="sm" variant="primary" icon={Check} disabled={disabled} onClick={() => onDecide(r.id, 'approved')} aria-label={`Approve: ${VERB[r.action]} ${subject}`}>Approve</Button>
                <Button size="sm" icon={X} disabled={disabled} onClick={() => onDecide(r.id, 'rejected')} aria-label={`Keep ${subject}`}>Keep</Button>
              </div>
            ) : r.status === 'rejected' || r.action !== 'cut_line' ? (
              <Button size="sm" variant="ghost" icon={Undo2} disabled={disabled} onClick={() => onDecide(r.id, 'pending')} aria-label={`Undo the decision on ${subject}`}>Undo</Button>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
