// The series glossary: terms the writer must use exactly and define the first time the series uses them.
import {Plus, Trash2} from 'lucide-react';
import {Button, IconButton, Input} from '../ui';

export type Term = {term: string; definition: string};

export function GlossaryTable({value, onChange}: {value: Term[]; onChange: (v: Term[]) => void}) {
  const set = (i: number, patch: Partial<Term>) => onChange(value.map((t, k) => (k === i ? {...t, ...patch} : t)));
  return (
    <div className="flex flex-col gap-2">
      {value.length ? (
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Glossary terms</caption>
          <thead className="text-xs font-semibold text-moss">
            <tr>
              <th scope="col" className="w-[34%] pb-1 font-semibold">Term</th>
              <th scope="col" className="pb-1 font-semibold">Definition</th>
              <th scope="col"><span className="sr-only">Remove</span></th>
            </tr>
          </thead>
          <tbody>
            {value.map((t, i) => (
              <tr key={i} className="align-top">
                <td className="py-1 pr-2">
                  <Input aria-label={`Term ${i + 1}`} value={t.term} maxLength={60} onChange={(e) => set(i, {term: e.target.value})} placeholder="Nash equilibrium" />
                </td>
                <td className="py-1 pr-2">
                  <Input aria-label={`Definition of ${t.term || `term ${i + 1}`}`} value={t.definition} maxLength={240} onChange={(e) => set(i, {definition: e.target.value})} placeholder="Nobody gains by switching alone" />
                </td>
                <td className="py-1">
                  <IconButton label={`Remove ${t.term || `term ${i + 1}`}`} icon={Trash2} onClick={() => onChange(value.filter((_, k) => k !== i))} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-sm text-fog">No terms yet. Add the words every episode should use the same way.</p>
      )}
      <div>
        <Button size="sm" icon={Plus} disabled={value.length >= 100} onClick={() => onChange([...value, {term: '', definition: ''}])}>Add Term</Button>
      </div>
    </div>
  );
}
