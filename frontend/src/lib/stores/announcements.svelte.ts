// Active announcements with per-browser dismissal.
import { api } from '$lib/api/client';
import type { Announcement } from '$lib/api/types';

const KEY = 'aui.dismissed';

class Announcements {
	items = $state<Announcement[]>([]);
	dismissed = $state<string[]>(JSON.parse(localStorage.getItem(KEY) ?? '[]'));

	get visible() {
		return this.items.filter((a) => !this.dismissed.includes(a.id));
	}

	async load() {
		this.items = await api.get<Announcement[]>('/api/announcements');
	}

	dismiss(id: string) {
		this.dismissed = [...this.dismissed, id];
		localStorage.setItem(KEY, JSON.stringify(this.dismissed));
	}
}

export const announcements = new Announcements();
