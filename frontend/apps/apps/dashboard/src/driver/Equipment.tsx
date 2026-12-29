import type { Raw } from '@raahi/shared';
import { useState } from 'react';
import { Card } from '../components/ui';
import type { Case } from '../hospital/care';
import { useWords } from '../language/driver';
import { useLabels } from './labels';

export function Equipment({ c, busy, onSave }: { c: Case; busy: boolean; onSave(items: Raw.EquipmentIn['items']): void }) {
  const { t } = useWords(), label = useLabels(), need = c.equipment_needed ?? [];
  const [on, setOn] = useState<Record<string, boolean>>(() => c.equipment_check?.items ?? {});
  if (!need.length) return null;
  return (
    <Card name={t.equipment} sub={c.equipment_check ? (c.equipment_check.missing.length ? t.missing : t.checked) : t.please} icon="list">
      <fieldset className="needs">
        <legend>{t.tick}</legend>
        {need.map(n => <label key={n.id}><input type="checkbox" checked={!!on[n.id]} onChange={e => setOn({ ...on, [n.id]: e.target.checked })} /><b>{label.kit(n.id, n.label.en)}</b></label>)}
      </fieldset>
      <button className="plain" disabled={busy} onClick={() => onSave(Object.fromEntries(need.map(n => [n.id, !!on[n.id]])))}>{t.save}</button>
    </Card>
  );
}
