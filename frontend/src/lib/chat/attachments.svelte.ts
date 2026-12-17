// Files the user is attaching to the next message: uploads them and tracks progress.
import { api } from '$lib/api/client';
import type { FileInfo } from '$lib/api/types';
import { toasts } from '$lib/stores/toasts.svelte';

export interface PendingFile {
	key: number;
	name: string;
	file: FileInfo | null;
	error: string | null;
}

export class AttachmentQueue {
	items = $state<PendingFile[]>([]);
	private counter = 0;

	get uploading() {
		return this.items.some((i) => !i.file && !i.error);
	}

	get ids() {
		return this.items.filter((i) => i.file).map((i) => i.file!.id);
	}

	async add(files: FileList | File[], chatId: string | null) {
		for (const file of Array.from(files)) {
			const entry: PendingFile = { key: ++this.counter, name: file.name, file: null, error: null };
			this.items.push(entry);
			const form = new FormData();
			form.append('file', file);
			if (chatId) form.append('chat_id', chatId);
			try {
				const uploaded = await api.upload<FileInfo>('/api/files', form);
				this.update(entry.key, { file: uploaded });
			} catch (e) {
				this.update(entry.key, { error: (e as Error).message });
				toasts.push(`${file.name}: ${(e as Error).message}`, 'error');
			}
		}
	}

	private update(key: number, patch: Partial<PendingFile>) {
		const index = this.items.findIndex((i) => i.key === key);
		if (index >= 0) this.items[index] = { ...this.items[index], ...patch };
	}

	remove(key: number) {
		this.items = this.items.filter((i) => i.key !== key);
	}

	clear() {
		this.items = [];
	}
}
