// Each vault source: terms summary, rate limit, key status, an on/off switch and a write-only key field.
import {KeyRound} from 'lucide-react';
import {useId, useState} from 'react';
import {api, ApiError} from '../../lib/api';
import {vaultSettings, type VaultSource} from '../../lib/api-vault';
import {useStudio} from '../../lib/studio';
import {Badge, Button, Field, Input, Switch} from '../ui';

export function SourcesPanel({sources, onChange}: {sources: VaultSource[]; onChange(): void}) {
  const {toast} = useStudio();
  const flip = async (s: VaultSource, on: boolean) => {
    try {
      await vaultSettings({sources: {[s.name]: on}});
      onChange();
    } catch (err) {
      toast((err as ApiError).message, 'err');
    }
  };
  return (
    <ul className="grid gap-3 @3xl:grid-cols-2">
      {sources.map((s) => (
        <li key={s.name} className="flex min-w-0 flex-col gap-2 rounded-md border border-lab-700 bg-lab-950 p-3">
          <Switch label={s.label} checked={s.enabled} onChange={(v) => flip(s, v)} hint={s.terms} />
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={!s.enabled ? 'neutral' : s.ready && !s.reason ? 'volt' : s.rate_limited ? 'blood' : 'candle'}>
              {!s.enabled ? 'off' : s.reason || 'ready'}
            </Badge>
            {!s.commercial_api ? <Badge tone="candle" icon={null}>non-commercial API</Badge> : null}
          </div>
          <p className="text-[0.8125rem] text-fog">Rate limit: {s.rate_limit}</p>
          {s.key_env ? <KeyField name={s.key_env} set={!s.reason.includes(s.key_env) && !s.reason.includes('DEMO_KEY')} onSaved={onChange} /> : null}
        </li>
      ))}
    </ul>
  );
}

function KeyField({name, set, onSaved}: {name: string; set: boolean; onSaved(): void}) {
  const id = useId();
  const {toast} = useStudio();
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await api('/api/settings/secrets', {method: 'PUT', body: {[name]: value.trim()}});
      setValue('');
      setOpen(false);
      toast(`${name} saved. It is never shown again.`, 'ok');
      onSaved();
    } catch (err) {
      toast((err as ApiError).message, 'err');
    } finally {
      setBusy(false);
    }
  };
  if (!open) return <Button size="sm" variant="ghost" icon={KeyRound} className="self-start" onClick={() => setOpen(true)}>{set ? `Replace ${name}` : `Add ${name}`}</Button>;
  return (
    <div className="flex flex-wrap items-end gap-2">
      <Field label={name} htmlFor={id} className="min-w-0 flex-1 basis-48" hint="Stored in .env on this machine only.">
        <Input id={id} type="password" value={value} onChange={(e) => setValue(e.target.value)} />
      </Field>
      <Button size="sm" variant="primary" loading={busy} disabled={!value.trim()} onClick={save}>Save key</Button>
      <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
    </div>
  );
}
