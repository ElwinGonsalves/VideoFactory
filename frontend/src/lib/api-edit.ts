// /api/edit wrappers (owned by lane A).
import {api} from './api';

export const editPing = () => api<{ok: boolean}>('/api/edit/ping');
