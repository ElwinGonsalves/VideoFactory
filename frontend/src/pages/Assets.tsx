// The Boneyard: licence-checked public media (lane C fills this in; the basic search already works).
import {VaultSearch} from '../components/vault/VaultSearch';
import {Notice, Panel} from '../components/ui';
import {useStudio} from '../lib/studio';

export default function Assets() {
  const {toast} = useStudio();
  return (
    <div className="flex flex-col gap-6">
      <Panel id="boneyard" title="Dig up public media" description="Photos and clips from Wikimedia Commons, Internet Archive and NASA. Unclear licences are hidden; every pick carries its credit.">
        <VaultSearch kinds={['image']} onPick={(r) => toast(`Picked "${r.title || r.id}". Using it in a video arrives with the Stitching Room.`, 'ok')} />
      </Panel>
      <Notice tone="ghost" title="More sources coming in this build">Openverse, Smithsonian, Library of Congress, Pixabay, Freesound and public datasets join the Boneyard next.</Notice>
    </div>
  );
}
