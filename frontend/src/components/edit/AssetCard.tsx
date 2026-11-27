import {AudioLines, Film, ImageIcon, Mic} from 'lucide-react';
import {useId, useState} from 'react';
import {fileUrl} from '../../lib/api';
import type {EditAsset, Issue} from '../../lib/api-edit';
import {Badge, Input, Select, cx, type Tone} from '../ui';

const TONE: Record<Issue['severity'], Tone> = {info: 'neutral', warn: 'candle', drop: 'blood', block: 'blood'};
const ROLE = {visual: 'Visual', music: 'Music', voice: 'Voiceover'};

export function issueTone(issues: Issue[]): Tone {
  if (issues.some((i) => i.severity === 'drop' || i.severity === 'block')) return 'blood';
  if (issues.some((i) => i.severity === 'warn')) return 'candle';
  return 'volt';
}

/** One upload: preview, role, quality badges (volt ok, candle warn, blood drop/block), note and the keyboard pin. */
export function AssetCard({asset, thumb, lines, pinned, onNote, onPin, disabled}: {
  asset: EditAsset;
  thumb?: string;
  lines: string[];
  pinned: number | undefined;
  onNote: (note: string) => void;
  onPin: (line: number | null) => void;
  disabled?: boolean;
}) {
  const id = useId();
  const [note, setNote] = useState(asset.note);
  const Icon = asset.kind === 'video' ? Film : asset.role === 'voice' ? Mic : asset.kind === 'audio' ? AudioLines : ImageIcon;
  const issues = asset.quality?.issues ?? [];
  const visual = asset.role === 'visual' && !asset.excluded;
  return (
    <li
      className={cx('flex min-w-0 flex-col overflow-hidden rounded-md border bg-lab-950', asset.excluded ? 'border-lab-700 opacity-70' : 'border-lab-600')}
      draggable={visual && !disabled}
      onDragStart={(e) => e.dataTransfer.setData('text/x-vf-asset', asset.id)}
      aria-label={`${asset.title || 'Untitled'}, ${ROLE[asset.role]}`}
    >
      {thumb ? (
        <img src={fileUrl(thumb)} alt="" loading="lazy" className="aspect-video w-full bg-lab-900 object-cover" style={asset.quality?.focus ? {objectPosition: `${asset.quality.focus.x * 100}% ${asset.quality.focus.y * 100}%`} : undefined} />
      ) : (
        <div className="grid aspect-video place-items-center bg-lab-900 text-moss"><Icon aria-hidden className="size-8" /></div>
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-2 p-2.5">
        <p className="truncate text-sm font-semibold text-bone" title={asset.title}>{asset.title || 'Untitled'}</p>
        <div className="flex flex-wrap gap-1.5">
          <Badge tone="neutral" icon={Icon}>{ROLE[asset.role]}</Badge>
          {asset.excluded ? <Badge tone="ghost">Left out</Badge> : <Badge tone={issueTone(issues)}>{issues.some((i) => i.severity !== 'info') ? 'Check' : 'OK'}</Badge>}
          {asset.duration_sec ? <Badge tone="neutral" icon={null}>{asset.duration_sec.toFixed(1)} s</Badge> : null}
          {asset.width ? <Badge tone="neutral" icon={null}>{asset.width}×{asset.height}</Badge> : null}
        </div>
        {issues.length ? (
          <ul className="flex flex-col gap-1">
            {issues.map((i) => (
              <li key={i.code + i.text}><Badge tone={TONE[i.severity]} className="h-auto min-h-6 whitespace-normal py-0.5">{i.text}</Badge></li>
            ))}
          </ul>
        ) : null}
        {asset.described_by ? <p className="text-xs text-fog">Described by {asset.described_by === 'vision' ? 'the model’s vision' : asset.described_by === 'vault' ? 'its source' : `its ${asset.described_by}`}</p> : null}
        {asset.role === 'visual' ? (
          <>
            <label htmlFor={`${id}-note`} className="text-xs font-semibold text-moss">What it shows</label>
            <Input id={`${id}-note`} value={note} maxLength={200} disabled={disabled} placeholder="e.g. two chess players shaking hands" onChange={(e) => setNote(e.target.value)} onBlur={() => note !== asset.note && onNote(note)} />
          </>
        ) : null}
        {visual && lines.length ? (
          <>
            <label htmlFor={`${id}-pin`} className="text-xs font-semibold text-moss">Pin to line</label>
            <Select id={`${id}-pin`} value={pinned ?? ''} disabled={disabled} onChange={(e) => onPin(e.target.value === '' ? null : Number(e.target.value))}>
              <option value="">Let the lab choose</option>
              {lines.map((l, i) => <option key={i} value={i}>{i + 1}. {l.slice(0, 48)}{l.length > 48 ? '…' : ''}</option>)}
            </Select>
          </>
        ) : null}
      </div>
    </li>
  );
}
