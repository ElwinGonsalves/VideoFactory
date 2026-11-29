import {ImagePlus, Sparkles, Upload} from 'lucide-react';
import {useRef, useState} from 'react';
import {fileUrl} from '../../lib/api';
import type {EditPlan} from '../../lib/api-edit';
import {useReducedMotion} from '../../lib/hooks';
import {useStudio} from '../../lib/studio';
import type {AssetRecord} from '../../lib/types-shared';
import {VaultSearch} from '../vault/VaultSearch';
import {Badge, Button, Check, Input, cx} from '../ui';

const SOURCE: Record<string, string> = {pinned: 'Pinned', llm: 'Model match', keyword: 'Keyword match', order: 'Your order', vault: 'Boneyard', generated: 'Generated'};
const PICTURES = '.jpg,.jpeg,.png,.webp,.mp4,.mov,.webm,.m4v';

/** Each script line with its picture (or the generated visual). Any line can be changed: search free images, or upload your own. */
export function MatchBoard({plan, onPin, onVault, onUpload, onDirection, disabled}: {plan: EditPlan; onPin: (asset: string, line: number) => void; onVault: (line: number, rec: AssetRecord, commercial?: boolean) => void; onUpload: (line: number, files: File[]) => Promise<unknown>; onDirection: (line: number, text: string) => void; disabled?: boolean}) {
  const [over, setOver] = useState<number | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [owner, setOwner] = useState(false);
  const [dropping, setDropping] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const {toast} = useStudio();
  const reduce = useReducedMotion();
  const byLine = new Map(plan.matches.map((m) => [m.line, m]));
  const holds = plan.fit.holds ?? [];
  const send = (line: number, files: File[]) => {
    if (!files.length) return;
    if (!owner) return toast('Tick the box to confirm you own or may use this file.', 'err');
    void onUpload(line, files).then(() => { setOpen(null); if (input.current) input.current.value = ''; });
  };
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
                <Input key={`${i}-${plan.directions?.[i] ?? ''}`} aria-label={`Your direction for line ${i + 1}`} className="mt-2" maxLength={300} disabled={disabled} defaultValue={plan.directions?.[i] ?? ''} placeholder="Your direction: what should this line show? (used when you Plan again)"
                       onBlur={(e) => e.target.value.trim() !== (plan.directions?.[i] ?? '') && onDirection(i, e.target.value.trim())} />
              </div>
              <Button size="sm" variant="ghost" icon={ImagePlus} disabled={disabled} aria-expanded={open === i} onClick={() => setOpen(open === i ? null : i)}>
                {asset ? 'Change picture' : 'Add picture'}
              </Button>
            </div>
            {open === i ? (
              <div className="mt-3 flex flex-col gap-4 border-t border-lab-700 pt-3">
                <div
                  onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); e.stopPropagation(); setDropping(true); } }}
                  onDragLeave={() => setDropping(false)}
                  onDrop={(e) => { if (!e.dataTransfer.files.length) return; e.preventDefault(); e.stopPropagation(); setDropping(false); send(i, [...e.dataTransfer.files]); }}
                  className={cx('flex flex-col gap-2 rounded-md border-2 border-dashed p-3', dropping ? 'border-pumpkin bg-pumpkin/5' : 'border-lab-600')}
                >
                  <p className="text-sm text-moss">Use your own: drop a photo or clip here, or choose one. It replaces this line’s picture.</p>
                  <Check label="I own this or have the right to use it" checked={owner} onChange={setOwner} />
                  <div>
                    <input ref={input} type="file" accept={PICTURES} className="sr-only" aria-label={`Choose a picture for line ${i + 1}`} onChange={(e) => send(i, [...(e.target.files ?? [])])} />
                    <Button size="sm" icon={Upload} onClick={() => (owner ? input.current?.click() : toast('Tick the box to confirm you own or may use this file.', 'err'))}>Choose a file</Button>
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-sm text-moss">Or search free public images and clips:</p>
                  <VaultSearch kinds={['image', 'video']} compact initialQuery={(plan.directions?.[i] || line).split(' ').slice(0, 4).join(' ')} onPick={(r, o) => { setOpen(null); onVault(i, r, o?.commercial); }} />
                </div>
              </div>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
