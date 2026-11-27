// The Stitching Room: your own clips, photos, music and voice cut to a Short (lane A fills this in).
import {Notice, Panel} from '../components/ui';

export default function Edit() {
  return (
    <Panel id="stitch" title="Stitch your own footage" description="Bring your clips, photos, music and voice with a script; the lab cuts them to 60 s or less.">
      <Notice tone="ghost" title="Coming in this build">The Stitching Room opens once the own-assets editor lands.</Notice>
    </Panel>
  );
}
