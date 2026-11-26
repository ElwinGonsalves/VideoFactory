// Every style the router knows (pipeline/router.py), described in plain words.
// Card images are real frames from our own renders, each in its style's own look
// (scripts/render_style_cards.py renders them; --lemo renders the Lemo-Opuscar looks).
export type StyleFamily = 'explain' | 'document' | 'draw' | 'print' | 'screen' | 'tools';
export type StyleInfo = {name: string; blurb: string; bestFor: string; image: string; engine: string; family: StyleFamily; featured?: boolean; hidden?: boolean; credit?: boolean};

export const LEMO_CREDIT = {label: 'Lemo-Opuscar by Lemomo (LemoLab)', href: 'https://github.com/lemomo-ai/lemo-opuscar'};

export const FAMILIES: {id: StyleFamily; label: string; hint: string}[] = [
  {id: 'explain', label: 'Explainers', hint: 'Numbers, diagrams and bold type'},
  {id: 'document', label: 'Documentary', hint: 'Paper, maps, film and the newsroom'},
  {id: 'draw', label: 'Hand-drawn', hint: 'Markers, pens, chalk and paint'},
  {id: 'print', label: 'Print & Craft', hint: 'Inks, carved blocks and paper puppets, styles from Lemo-Opuscar by Lemomo (LemoLab)'},
  {id: 'screen', label: 'Screens & Light', hint: 'Glowing tubes, terminals and pixel games, styles from Lemo-Opuscar by Lemomo (LemoLab)'},
  {id: 'tools', label: 'Tools', hint: 'Cut a long video, copy a blueprint, or animate maths'},
];

const lemo = (id: string, name: string, blurb: string, bestFor: string, family: StyleFamily): [string, StyleInfo] =>
  [`lemo_${id}`, {name, blurb, bestFor, image: `lemo_${id}`, engine: 'Lemo-Opuscar', family, credit: true}];

export const STYLE_INFO: Record<string, StyleInfo> = {
  concept_explainer: {name: 'Concept explainer', blurb: 'Counters, charts and diagrams on a dark glass stage.', bestFor: 'One big idea, explained', image: 'concept', engine: 'Remotion', family: 'explain', featured: true},
  case_study: {name: 'Case study', blurb: 'A navy case file: dated timeline, the move, the results.', bestFor: 'A real company or event', image: 'case_study', engine: 'Remotion', family: 'explain', featured: true},
  kinetic_type: {name: 'Kinetic type', blurb: 'Huge words slam in on black. The text is the picture.', bestFor: 'Punchy hot takes', image: 'kinetic', engine: 'Remotion', family: 'explain', featured: true},
  long_form: {name: 'Long-form 16:9', blurb: 'Chaptered YouTube video, 3 to 5 chapters, cinematic.', bestFor: 'Deep dives over 3 min', image: 'long_form', engine: 'Remotion', family: 'explain', featured: true},
  ...Object.fromEntries([
    lemo('oscilloscope_math', 'Oscilloscope', 'Green phosphor traces draw live on a CRT graticule.', 'Maths, physics, signals', 'explain'),
    lemo('transit_map', 'Transit map', 'Each point is a station on a growing metro line.', 'Processes, networks, growth', 'explain'),
  ]),
  vox_documentary: {name: 'Vox documentary', blurb: 'Paper cut-outs, archive photos, editorial voice.', bestFor: 'History and turning points', image: 'vox', engine: 'Remotion', family: 'document', featured: true},
  editorial_map: {name: 'Editorial map', blurb: 'Sea-blue atlas; countries light up as the story moves.', bestFor: 'Anything about places', image: 'map', engine: 'Remotion + d3-geo', family: 'document', featured: true},
  news_breakdown: {name: 'News breakdown', blurb: 'Newsroom masthead, hard cuts, sourced figures.', bestFor: 'Today’s news, explained', image: 'news', engine: 'Remotion', family: 'document', featured: true},
  ...Object.fromEntries([
    lemo('newsreel', 'Newsreel', 'Black-and-white film with flicker, scratches and title cards.', 'History, eras, anniversaries', 'document'),
  ]),
  whiteboard: {name: 'Whiteboard', blurb: 'Marker sketches on a grid board, drawn as you speak.', bestFor: 'Step-by-step how-tos', image: 'whiteboard', engine: 'Remotion + Rough.js', family: 'draw', featured: true},
  hand_drawn: {name: 'Notebook', blurb: 'Blue pen on lined notebook paper with a red margin.', bestFor: 'Study notes, self-help', image: 'hand_drawn', engine: 'Remotion + Rough.js', family: 'draw', featured: true},
  sketch: {name: 'Graphite sketch', blurb: 'Pencil diagrams on warm grey graph paper.', bestFor: 'Science and processes', image: 'sketch', engine: 'Remotion + Rough.js', family: 'draw', featured: true},
  stickman: {name: 'Stickman', blurb: 'A stick figure reacts to every line. Comedy timing.', bestFor: 'Funny, relatable stories', image: 'stickman', engine: 'Remotion', family: 'draw', featured: true},
  ...Object.fromEntries([
    lemo('chalkboard', 'Chalkboard', 'Chalk writes on dark slate as the voice speaks.', 'Lessons, myth-busting', 'draw'),
    lemo('watercolor', 'Watercolor', 'Soft washes bloom and bleed at wet edges.', 'Nature, travel, science', 'draw'),
    lemo('risograph', 'Risograph', 'Two bold inks snap in off-register, with grain.', 'Punchy explainers, lifestyle', 'print'),
    lemo('woodcut', 'Woodcut', 'Black lines carved stroke by stroke on cream.', 'Folk tales, dark stories', 'print'),
    lemo('shadow_puppet', 'Shadow puppet', 'Cut-out silhouettes act behind a backlit screen.', 'Myths, folklore, spooky stories', 'print'),
    lemo('pop_art', 'Pop art', 'Ben-Day dots, thick outlines and comic bursts.', 'High-energy hooks', 'print'),
    lemo('neon_tubes', 'Neon tubes', 'Glowing tubes flicker on one by one over brick.', 'Tech, nightlife, cities', 'screen'),
    lemo('ascii_crt', 'ASCII terminal', 'An amber text-mode CRT boots and types the story.', 'Developer tools, sci-fi', 'screen'),
    lemo('pixel_rpg', 'Pixel RPG', 'Pixel sprites, a HUD, an XP bar and dialogue boxes.', 'Gaming, step-by-step wins', 'screen'),
  ]),
  clip_repurpose: {name: 'Clip repurpose', blurb: 'Cut a long video into Shorts.', bestFor: 'Turning a long video into Shorts', image: 'kinetic', engine: 'Clipper', family: 'tools'},
  reference_blueprint: {name: 'From a Style Blueprint', blurb: 'Beats copied from a reference video you studied.', bestFor: 'Matching a channel you like', image: 'kinetic', engine: 'Remotion', family: 'tools'},
  math_science: {name: 'Math & science', blurb: 'Manim scenes drawn from your script.', bestFor: 'Equations and proofs', image: 'long_form', engine: 'Manim', family: 'tools'},
  // Hidden: these routes still render old projects, but each one looks like a style above.
  ui_demo: {name: 'UI demo', blurb: 'Clean, flat product walkthrough look.', bestFor: 'Apps and tools', image: 'concept', engine: 'Remotion', family: 'tools', hidden: true},
  hybrid_or_custom: {name: 'Hybrid / custom', blurb: 'Mix visual types freely on the concept stage.', bestFor: 'Anything else', image: 'concept', engine: 'Remotion', family: 'tools', hidden: true},
  openmontage: {name: 'OpenMontage', blurb: 'Archive-image documentary montage.', bestFor: 'Photo-led history', image: 'vox', engine: 'OpenMontage', family: 'tools', hidden: true},
  explainroo: {name: 'Explainroo', blurb: 'Whiteboard engine by explainroo.', bestFor: 'Whiteboard, alternative engine', image: 'whiteboard', engine: 'Explainroo', family: 'tools', hidden: true},
  handanim: {name: 'handanim', blurb: 'Hand-animation engine (MCP).', bestFor: 'Hand-animated scenes', image: 'hand_drawn', engine: 'handanim', family: 'tools', hidden: true},
  algorithm: {name: 'Algorithm', blurb: 'Step-through visual of an algorithm.', bestFor: 'Code and CS concepts', image: 'sketch', engine: 'Manim', family: 'tools', hidden: true},
};
export const styleInfo = (id: string): StyleInfo =>
  STYLE_INFO[id] ?? {name: id.replace(/_/g, ' '), blurb: '', bestFor: '', image: 'concept', engine: 'Remotion', family: 'tools'};
/** Tooltip credit for Lemo-Opuscar styles wherever their name is shown outside the Laboratory card. */
export const styleCredit = (id: string): string | undefined =>
  styleInfo(id).credit ? `Style from ${LEMO_CREDIT.label}, ${LEMO_CREDIT.href}` : undefined;
export const styleImage = (id: string) => `/styles/${styleInfo(id).image}.webp`;
