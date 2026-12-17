// The user's chat list shown in the sidebar, with unread markers for finished background runs.
import { api } from '$lib/api/client';
import type { Chat } from '$lib/api/types';

class ChatList {
	items = $state<Chat[]>([]);
	unread = $state<Record<string, boolean>>({});
	activeId = $state<string | null>(null);

	async load() {
		this.items = await api.get<Chat[]>('/api/chats');
	}

	upsert(chat: Chat) {
		const index = this.items.findIndex((c) => c.id === chat.id);
		if (index >= 0) this.items[index] = chat;
		else this.items = [chat, ...this.items];
	}

	patchLocal(id: string, patch: Partial<Chat>) {
		const chat = this.items.find((c) => c.id === id);
		if (chat) Object.assign(chat, patch);
	}

	async update(id: string, patch: Partial<Chat>) {
		this.upsert(await api.patch<Chat>(`/api/chats/${id}`, patch));
	}

	async remove(id: string) {
		await api.delete(`/api/chats/${id}`);
		this.items = this.items.filter((c) => c.id !== id);
	}

	markUnread(id: string) {
		if (id !== this.activeId) this.unread[id] = true;
	}

	markRead(id: string) {
		delete this.unread[id];
	}
}

export const chats = new ChatList();
