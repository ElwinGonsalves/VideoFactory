---
inclusion: always
---
# Product: VideoFactory

The full product brief, with users, purpose, positioning and the operating context, is in #[[file:PRODUCT.md]]. The design system is in `DESIGN.md`.

- **Who it is for:** a solo creator running a faceless explainer channel (Shorts, Reels, TikTok) from one Windows laptop, often late in the evening. The secondary audience is the Kiroween judges, who have about two minutes and possibly no API key. Judge Demo Mode and the no-key sample render exist for them.
- **The problem:**
  - a dozen tools to make one Short;
  - stock media with unclear licences;
  - your own clips that never fit 60 s;
  - a series whose earlier episodes nobody remembers.
- **The product:** one local studio, Frankenstein-stitched from open-source organs.
  - **Create:** an idea or your own exact script, in one of 32 styles, 12 of them Lemo-Opuscar films.
  - **Stitching Room:** your own clips, photos, music and voice, fitted to 60 s or less. It recommends drops and cuts, and applies them only on approval.
  - **Boneyard:** licence-gated public media and data. Openverse, Wikimedia, NASA, Smithsonian, LoC, Internet Archive, Pixabay, Freesound, Our World in Data and the World Bank.
  - **Grimoire:** series with a bible, a concept map and an episode log, which the planner and writer read.
  - **Ghost Critic:** pre-render cold spots, each with a one-click fix and undo.
- **Promises we keep:**
  - Shorts are 60 s or less.
  - Every third-party asset carries its licence and credit, and unclear licences are never used.
  - Nothing the user owns is deleted without approval.
  - Uploads default to unlisted.
  - The Halloween effects can always be turned off (see `haunt-safety.md`).
- **Words the UI uses** (from `NAV` in `components/Shell.tsx`), to be used in copy and docs:

  | UI name | What it is |
  | --- | --- |
  | The Laboratory | Create |
  | Operating Table | Render |
  | Dracula's Vault | Library |
  | The Séance | Ideas |
  | The Horde | Batch |
  | Witching Hour | Schedule |
  | The Apothecary | Settings |
  | The Stitching Room | Edit |
  | The Grimoire | Series |
  | The Boneyard | Assets |
  | Ghost Critic | Cold spots |
  | Studio Status Pill and Activity Drawer | Jobs |
