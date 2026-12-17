// Available chat models and the server default.
import { api } from '$lib/api/client';
import type { ModelInfo } from '$lib/api/types';

class Models {
	items = $state<ModelInfo[]>([]);
	defaultId = $state<string | null>(null);
	orgDefault = $state<string | null>(null);
	personalDefault = $state<string | null>(null);
	locked = $state(false);

	async load() {
		const result = await api.get<{
			default: string | null; org_default: string | null; personal_default: string | null; locked: boolean; models: ModelInfo[];
		}>('/api/models');
		this.items = result.models;
		this.defaultId = result.default;
		this.orgDefault = result.org_default;
		this.personalDefault = result.personal_default;
		this.locked = result.locked;
	}

	async setPersonalDefault(id: string | null) {
		await api.patch('/api/auth/me', { default_model: id });
		await this.load();
	}

	nameOf(id: string | null | undefined) {
		return this.items.find((m) => m.id === id)?.name ?? id ?? '';
	}

	allowed(id: string | null | undefined) {
		return !!id && this.items.some((m) => m.id === id);
	}
}

export const models = new Models();
