// Live per-user event connection that keeps theme, announcements and chat list current.
import { t } from '$lib/i18n/i18n.svelte';
import { api } from '$lib/api/client';
import { SseStream } from '$lib/api/sse';
import { announcements } from './announcements.svelte';
import { appConfig } from './appconfig.svelte';
import { chats } from './chats.svelte';
import { models } from './models.svelte';
import { toasts } from './toasts.svelte';

import type { DocumentInfo } from '$lib/api/types';

interface LiveEvent {
	type: string;
	chat_id?: string;
	title?: string;
	auto_approve?: boolean;
	section?: string;
	text?: string;
	by?: string;
	document?: DocumentInfo;
	notes?: string[];
	explicit?: boolean;
}

class LiveEvents {
	private stream: SseStream<LiveEvent> | null = null;
	listeners = new Set<(event: LiveEvent) => void>();

	connect() {
		this.disconnect();
		this.stream = new SseStream<LiveEvent>({
			url: '/api/events',
			headers: () => api.headers(),
			onEvent: (event) => this.handle(event),
			reconnect: true
		});
	}

	disconnect() {
		this.stream?.close();
		this.stream = null;
	}

	private handle(event: LiveEvent) {
		this.listeners.forEach((listener) => listener(event));
		switch (event.type) {
			case 'settings_changed':
				if (event.section === 'agent') models.load();
				else appConfig.load();
				break;
			case 'announcements_changed':
				announcements.load();
				break;
			case 'chat_updated':
				if (event.chat_id) {
					const patch: Record<string, unknown> = {};
					if (event.title) patch.title = event.title;
					if (event.auto_approve !== undefined) patch.auto_approve = event.auto_approve;
					chats.patchLocal(event.chat_id, patch);
				}
				break;
			case 'chat_shared':
				chats.load();
				toasts.push(t('{by} added you to “{title}”', { by: event.by ?? '', title: event.title ?? '' }), 'info', `/c/${event.chat_id}`);
				break;
			case 'chat_removed':
				chats.load();
				break;
			case 'chat_activity':
				if (event.chat_id && event.chat_id !== chats.activeId) chats.markUnread(event.chat_id);
				break;
			case 'notes_added': {
				const notes = event.notes ?? [];
				if (!notes.length) break;
				const text = notes.length === 1 ? t('Remembered: {note}', { note: notes[0] }) : t('Remembered {n} notes: {notes}', { n: notes.length, notes: notes.join(' · ') });
				toasts.push(text, 'info', '/settings?tab=notes');
				break;
			}
			case 'notification':
				toasts.push(event.text ?? '', 'success', event.chat_id ? `/c/${event.chat_id}` : undefined);
				break;
			case 'run_finished':
			case 'approval_needed':
				if (event.chat_id && event.chat_id !== chats.activeId) {
					chats.markUnread(event.chat_id);
					const title = chats.items.find((c) => c.id === event.chat_id)?.title ?? t('a chat');
					const text = event.type === 'run_finished' ? t('Response ready in “{title}”', { title }) : t('Approval needed in “{title}”', { title });
					toasts.push(text, 'success', `/c/${event.chat_id}`);
				}
				break;
		}
	}
}

export const live = new LiveEvents();
