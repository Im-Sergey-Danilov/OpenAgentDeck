// What the current user may do with the sandbox: workspace files and the terminal.
import { api } from '$lib/api/client';

interface SandboxInfo { allowed: boolean; installed: boolean; terminal: boolean; quota_mb: number; used_bytes: number; }

class SandboxAccess {
	info = $state<SandboxInfo | null>(null);

	async load() {
		this.info = await api.get<SandboxInfo>('/api/sandbox');
	}
}

export const sandboxAccess = new SandboxAccess();
