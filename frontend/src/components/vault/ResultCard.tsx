// One vault result: preview, title, author, licence badge with a plain-language reason, source label, Use.
import {AudioLines, ChartLine, Film, ImageOff} from 'lucide-react';
import {useState} from 'react';
import type {AssetRecord, LicenseCode} from '../../lib/types-shared';
import {Badge, Button, cx} from '../ui';

const LICENSE: Partial<Record<LicenseCode, {short: string; why: string}>> = {
  cc0: {short: 'CC0', why: 'No rights reserved: commercial OK, no credit needed'},
  pdm: {short: 'Public domain', why: 'Public domain: commercial OK, no credit needed'},
  'pd-us-gov': {short: 'US public domain', why: 'US government work: commercial OK; no NASA logos, no endorsement implied'},
  'cc-by': {short: 'CC BY', why: 'CC BY: credit required, commercial OK'},
  'cc-by-sa': {short: 'CC BY-SA', why: 'CC BY-SA: credit required, commercial OK, the video shares alike'},
  'cc-by-nc': {short: 'Non-commercial', why: 'CC BY-NC: credit required, non-commercial videos only'},
  'cc-by-nc-sa': {short: 'Non-commercial', why: 'CC BY-NC-SA: credit required, non-commercial only, shares alike'},
  pixabay: {short: 'Pixabay licence', why: 'Pixabay Content License: commercial OK, no credit needed (we credit anyway)'},
  'owid-cc-by': {short: 'CC BY data', why: 'Our World in Data, CC BY 4.0: cite the chart'},
  'wb-cc-by': {short: 'CC BY data', why: 'World Bank, CC BY 4.0: cite the indicator'},
};
export const SOURCE_LABEL: Record<string, string> = {
  openverse: 'Openverse', wikimedia: 'Wikimedia Commons', nasa: 'NASA', smithsonian: 'Smithsonian', loc: 'Library of Congress',
  internetarchive: 'Internet Archive', pixabay: 'Pixabay', freesound: 'Freesound', owid: 'Our World in Data', worldbank: 'World Bank',
};

export const licenseInfo = (r: AssetRecord) => LICENSE[r.license_code] ?? {short: r.license_code, why: r.license};

export function ResultCard({record: r, onUse, busy, compact}: {record: AssetRecord; onUse(): void; busy?: boolean; compact?: boolean}) {
  const lic = licenseInfo(r);
  const label = SOURCE_LABEL[r.source] ?? r.source;
  const title = r.title || 'Untitled';
  return (
    <li className="flex min-w-0 flex-col overflow-hidden rounded-md border border-lab-700 bg-lab-950" data-testid="vault-result">
      <Preview r={r} title={title} />
      <div className="flex min-w-0 flex-1 flex-col gap-2 p-2.5">
        <p className="truncate text-sm font-semibold text-bone" title={title}>{title}</p>
        <p className="truncate text-[0.8125rem] text-moss" title={r.author || 'unknown author'}>{r.author || 'unknown author'}</p>
        <div className="flex flex-wrap gap-1.5">
          <span title={lic.why}>
            <Badge tone={r.commercial_ok ? 'volt' : 'candle'}>{lic.short}</Badge>
          </span>
          {/* Pixabay asks that search results always show where they come from */}
          <Badge tone="neutral" icon={null}>{label}</Badge>
        </div>
        {compact ? null : <p className="text-[0.8125rem] text-fog">{lic.why}</p>}
        <Button size="sm" className="mt-auto" loading={busy} onClick={onUse} aria-label={`Use ${title}`}>Use</Button>
      </div>
    </li>
  );
}

function Preview({r, title}: {r: AssetRecord; title: string}) {
  const [broken, setBroken] = useState(false);
  const box = 'grid aspect-video w-full place-items-center bg-lab-900 text-sm text-moss';
  if (r.kind === 'audio')
    return (
      <div className={cx(box, 'gap-2 p-3')}>
        <AudioLines aria-hidden className="size-6 text-ghost" />
        {r.url ? <audio controls preload="none" src={r.url} className="w-full" aria-label={`Preview ${title}`} /> : null}
      </div>
    );
  if (r.kind === 'data') {
    const pts = r.data?.points ?? [];
    return (
      <div className={cx(box, 'p-3')}>
        <ChartLine aria-hidden className="size-6 text-volt" />
        <span>{pts.length ? `${pts[0].label}–${pts[pts.length - 1].label}` : 'chart data'}</span>
      </div>
    );
  }
  const src = broken ? '' : r.thumb_url || (r.kind === 'image' ? r.url : '');
  if (!src)
    return (
      <div className={box}>
        {r.kind === 'image' ? <ImageOff aria-hidden className="size-6" /> : <Film aria-hidden className="size-6" />}
        <span className="sr-only">No preview</span>
      </div>
    );
  // some collections refuse hotlinked previews (ids.si.edu rejects headless browsers): show a placeholder instead
  return <img src={src} alt={title} loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(true)} className="aspect-video w-full bg-lab-900 object-cover" />;
}
