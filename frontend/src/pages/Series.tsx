// The Grimoire: a Shorts series' bible, concept map and episode log (lane B fills this in).
import {Notice, Panel} from '../components/ui';

export default function Series() {
  return (
    <Panel id="grimoire" title="Plan a series" description="Keep a series' audience, tone, concepts and every episode in one place, so the next one is easy to plan.">
      <Notice tone="ghost" title="Coming in this build">The Grimoire opens once the series workspace lands.</Notice>
    </Panel>
  );
}
