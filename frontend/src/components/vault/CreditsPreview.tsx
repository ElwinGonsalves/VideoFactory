// The credits card lines and the video-description block for the records picked so far.
import {Copy} from 'lucide-react';
import {useId} from 'react';
import type {Credits} from '../../lib/api-vault';
import {useStudio} from '../../lib/studio';
import {Button, EmptyState, Field, Textarea} from '../ui';

export function CreditsPreview({credits}: {credits: Credits | null}) {
  const id = useId();
  const {toast} = useStudio();
  if (!credits || (!credits.card.length && !credits.description))
    return <EmptyState title="No bones yet">Pick a result and its credit lands here, ready for the end card and the description.</EmptyState>;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(credits.description);
      toast('Credits copied', 'ok');
    } catch {
      toast('Copy failed: select the text and copy it by hand', 'err');
    }
  };
  return (
    <div className="flex flex-col gap-4" data-testid="credits-preview">
      {credits.card.length ? (
        <div className="rounded-md border border-lab-600 bg-lab-950 p-4">
          <p className="mb-2 font-display text-xl tracking-wide text-bone">Credits</p>
          <ul className="flex flex-col gap-1 text-sm text-moss">
            {credits.card.map((line) => <li key={line}>{line}</li>)}
          </ul>
        </div>
      ) : (
        <p className="text-sm text-moss">No end card needed: nothing picked requires attribution.</p>
      )}
      <Field label="Video description" htmlFor={id} hint="Added to meta.json automatically when the video renders.">
        <Textarea id={id} readOnly value={credits.description} autoGrow />
      </Field>
      <Button size="sm" icon={Copy} className="self-start" onClick={copy} disabled={!credits.description}>Copy credits</Button>
    </div>
  );
}
