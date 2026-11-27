// /api/series wrappers (owned by lane B).
import {api} from './api';

export const seriesPing = () => api<{ok: boolean}>('/api/series/ping');
