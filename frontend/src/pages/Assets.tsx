// The Boneyard: one licence-checked search over public collections and open data, with credits built as you pick.
import {useCallback, useEffect, useId, useState} from 'react';
import {ApiError, type ProjectRow} from '../lib/api';
import {vaultCredits, vaultFetch, vaultPicks, vaultSources, type Credits, type VaultSource} from '../lib/api-vault';
import {useApi} from '../lib/hooks';
import {useStudio} from '../lib/studio';
import type {AssetRecord} from '../lib/types-shared';
import {CreditsPreview} from '../components/vault/CreditsPreview';
import {SourcesPanel} from '../components/vault/SourcesPanel';
import {VaultSearch} from '../components/vault/VaultSearch';
import {Field, Notice, Panel, Select} from '../components/ui';

export default function Assets() {
  const id = useId();
  const {toast} = useStudio();
  const projects = useApi<ProjectRow[]>('/api/projects');
  const [slug, setSlug] = useState('');
  const [picked, setPicked] = useState<AssetRecord[]>([]);
  const [charts, setCharts] = useState<AssetRecord[]>([]);
  const [credits, setCredits] = useState<Credits | null>(null);
  const [sources, setSources] = useState<VaultSource[]>([]);

  const loadSources = useCallback(() => {
    vaultSources().then((s) => setSources(s.sources)).catch(() => setSources([]));
  }, []);
  useEffect(loadSources, [loadSources]);
  useEffect(() => {
    if (!slug && projects.data?.length) setSlug(projects.data[0].slug);
  }, [projects.data, slug]);
  useEffect(() => {
    if (!slug) return setPicked([]);
    vaultPicks(slug).then((p) => setPicked(p.records)).catch(() => setPicked([]));
  }, [slug]);
  useEffect(() => {
    const all = [...picked, ...charts];
    if (!all.length) return setCredits(null);
    vaultCredits(all).then(setCredits).catch(() => setCredits(null));
  }, [picked, charts]);

  const pick = async (r: AssetRecord, opts?: {commercial: boolean}) => {
    if (r.kind === 'data') {
      setCharts((c) => [...c.filter((x) => x.id !== r.id), r]);
      toast(`Chart numbers ready: ${r.title}`, 'ok', 'Its citation is in the credits below.');
      return;
    }
    if (!slug) return toast('Choose a project to bury it in first', 'err');
    try {
      const rec = await vaultFetch(slug, r, 'uploads', opts?.commercial);
      setPicked((p) => [...p.filter((x) => x.id !== rec.id), rec]);
      toast(`Buried “${rec.title || rec.id}” in ${slug}`, 'ok', 'The Stitching Room lists it with your uploads.');
    } catch (err) {
      toast((err as ApiError).message, 'err', (err as ApiError).hint);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <Panel id="boneyard" title="Dig up public media"
        description="Openverse, Wikimedia Commons, NASA, Smithsonian, Library of Congress, Internet Archive, Pixabay and Freesound, plus Our World in Data and World Bank numbers. Unclear licences never surface; every pick carries its credit."
        action={
          <Field label="Pick into project" htmlFor={id} className="w-64 max-w-full">
            <Select id={id} value={slug} onChange={(e) => setSlug(e.target.value)} disabled={!projects.data?.length}>
              {projects.data?.length ? projects.data.map((p) => <option key={p.slug} value={p.slug}>{p.title || p.slug}</option>) : <option value="">No projects yet</option>}
            </Select>
          </Field>
        }>
        {projects.error ? <Notice tone="blood" title={projects.error.message}>{projects.error.hint}</Notice> : null}
        <VaultSearch kinds={['image', 'video', 'audio', 'data']} onPick={pick} />
      </Panel>
      <Panel id="credits" title="Credits preview" description={slug ? `What ${slug} will credit: the end card and the description block.` : 'Choose a project to see its credits.'}>
        <CreditsPreview credits={credits} />
      </Panel>
      <Panel id="sources" title="Sources" description="Each source's terms, rate limit and key. Turning one off hides it from every search, including render-time photos.">
        <SourcesPanel sources={sources} onChange={loadSources} />
      </Panel>
    </div>
  );
}
