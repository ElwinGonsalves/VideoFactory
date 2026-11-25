// WCAG 2.3.1: no more than 3 flashes in any second, so full-screen flashes are spaced at least 400 ms apart.
export const FLASH_GAP_MS = 400;
export const flashAllowed = (now: number, last: number) => now - last >= FLASH_GAP_MS;
