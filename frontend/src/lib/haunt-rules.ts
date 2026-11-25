// WCAG 2.3.1: no more than 3 flashes in any second, so full-screen flashes are spaced at least 400 ms apart.
export const FLASH_GAP_MS = 400;
export const flashAllowed = (now: number, last: number) => now - last >= FLASH_GAP_MS;

// Spells that banish every ghost at once (spoken or typed in wand mode).
export const SPELLS = ['Begone, restless phantoms', 'Spirits, return to the dark', 'By candle and bone, leave this lab', 'Out of the light, you shadows'];
const letters = (s: string) => s.toLowerCase().replace(/[^a-z]/g, '');
/** Every word of 4+ letters in the spell must appear in what was heard; spacing, case and punctuation don't matter. */
export function matchesSpell(spell: string, heard: string) {
  const h = letters(heard);
  const words = spell.split(/\s+/).map(letters).filter((w) => w.length >= 4);
  return words.length > 0 && words.every((w) => h.includes(w));
}
export const rank = (n: number) => (n >= 20 ? 'Grand Exorcist' : n >= 5 ? 'Ghost Hunter' : 'Apprentice Exorcist');

// Jump scares: rare by design. None in the first 45 s, 3 min apart, at most 3 a session.
export const SCARE = {warmupMs: 45_000, cooldownMs: 180_000, perSession: 3, awayMs: 180_000, roomChance: 1 / 8};
export function scareAllowed({now, loadedAt, last, count}: {now: number; loadedAt: number; last: number; count: number}) {
  return now - loadedAt >= SCARE.warmupMs && now - last >= SCARE.cooldownMs && count < SCARE.perSession;
}
