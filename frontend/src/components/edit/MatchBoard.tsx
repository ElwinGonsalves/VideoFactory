import {Bone, Sparkles} from 'lucide-react';
import {useState} from 'react';
import {fileUrl} from '../../lib/api';
import type {EditPlan} from '../../lib/api-edit';
import {useReducedMotion} from '../../lib/hooks';
import type {AssetRecord} from '../../lib/types-shared';
import {VaultSearch} from '../vault/VaultSearch';
import {Badge, Button, cx} from '../ui';

const SOURCE: Record<string, string> = {pinned: 'Pinned', llm: 'Model match', keyword: 'Keyword match', order: 'Your order', vault: 'Boneyard', generated: 'Generated'};

/** Each script line with its asset (or the generated visual). Drop an asset card on a line to pin it there. */
export function MatchBoard({plan, onPin, onVault, disabled}: {plan: EditPlan; onPin: (asset: string, line: number) => void; onVault: (line: number, rec: AssetRecord, commercial?: boolean) => void; disabled?: boolean}) {
  const [over, setOver] = useState<number | null>(null);
  const [vaultLine, setVaultLine] = useState<number | null>(null);
  const reduce = useReducedMotion();
  const byLine = new Map(plan.matches.map((m) => [m.line, m]));
  const holds = plan.fit.holds ?? [];
  return (
    <ol className="flex flex-col gap-2" aria-label="Script lines and their visuals">
      {plan.lines.map((line, i) => {
        const m = byLine.get(i);
        const asset = plan.assets.find((a) => a.id === m?.asset);
        const thumb = asset ? plan.thumbs[asset.id] : undefined;
        return (
          <li
            key={i}
            onDragOver={(e) => { if (!disabled) { e.preventDefault(); setOver(i); } }}
            onDragLeave={() => setOver(null)}
            onDrop={(e) => { e.preventDefault(); setOver(null); const id = e.dataTransfer.getData('text/x-vf-asset'); if (id) onPin(id, i); }}
            className={cx('rounded-md border bg-lab-950 p-3', over === i ? 'border-pumpkin' : 'border-lab-700', !reduce && 'transition-colors duration-150')}
          >
            <div className="flex min-w-0 flex-wrap items-start gap-3">
              <div className="grid size-16 shrink-0 place-items-center overflow-hidden rounded bg-lab-900 text-moss">
                {thumb ? <img src={fileUrl(thumb)} alt="" className="size-full object-cover" /> : <Sparkles aria-hidden className="size-6" />}
              </div>
              <div className="min-w-0 flex-1 basis-56">
                <p className="text-sm text-bone"><span className="mr-1.5 font-semibold text-moss">{i + 1}.</span>{line}</p>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  {asset ? <Badge tone="volt">{asset.title || 'Your asset'}</Badge> : <Badge tone="ghost" icon={Sparkles}>Generated {m?.visual?.type ?? 'visual'}</Badge>}
                  <Badge tone="neutral" icon={null}>{SOURCE[m?.source ?? 'generated']}</Badge>
                  {holds[i] ? <Badge tone="neutral" icon={null}>+{holds[i].toFixed(1)} s hold</Badge> : null}
                </div>
                {m?.why && m.source !== 'generated' ? <p className="mt-1 text-xs text-fog">{m.why}</p> : null}
              </div>
              {!asset ? (
                <Button size="sm" variant="ghost" icon={Bone} disabled={disabled} aria-expanded={vaultLine === i} onClick={() => setVaultLine(vaultLine === i ? null : i)}>
                  Find in Boneyard
                </Button>
              ) : null}
            </div>
            {vaultLine === i ? (
              <div className="mt-3 border-t border-lab-700 pt-3">
                <VaultSearch kinds={['image', 'video']} compact initialQuery={line.split(' ').slice(0, 4).join(' ')} onPick={(r, o) => { setVaultLine(null); onVault(i, r, o?.commercial); }} />
              </div>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
