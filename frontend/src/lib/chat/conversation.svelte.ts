// State of one open chat: messages, the active background run, approvals and user actions.
import { api } from '$lib/api/client';
import { SseStream } from '$lib/api/sse';
import type { ApprovalRequest, Chat, DocumentInfo, FileInfo, Member, Message, RunEvent, Task } from '$lib/api/types';
import { chats } from '$lib/stores/chats.svelte';
import { toasts } from '$lib/stores/toasts.svelte';

interface RunStarted {
	run_id: string;
	user_message: Message | null;
	assistant_message: Message;
}

export class Conversation {
	chat = $state<Chat | null>(null);
	messages = $state<Message[]>([]);
	approvals = $state<ApprovalRequest[]>([]);
	status = $state<string | null>(null);
	runId = $state<string | null>(null);
	loading = $state(false);
	documents = $state<DocumentInfo[]>([]);
	openDocumentId = $state<string | null>(null);
	members = $state<Member[]>([]);
	files = $state<FileInfo[]>([]);
	task = $state<Task | null>(null);
	statusSince = $state(0);
	startedCalls = $state<Record<string, string>>({});
	stopping = $state(false);
	sending = $state(false);
	private stream: SseStream<RunEvent> | null = null;
	private lastEventId = '0';

	get busy() {
		return this.runId !== null || this.sending;
	}

	get openDocument() {
		return this.documents.find((d) => d.id === this.openDocumentId) ?? null;
	}

	get isTeam() {
		return this.members.length > 1;
	}

	memberName(id: string | null) {
		return this.members.find((m) => m.id === id)?.name ?? '';
	}

	get tokens() {
		return this.messages.reduce((sum, m) => sum + m.prompt_tokens + m.completion_tokens, 0);
	}

	async open(chatId: string) {
		this.close();
		this.statusSince = Date.now();
		this.loading = true;
		try {
			this.chat = await api.get<Chat>(`/api/chats/${chatId}`);
			this.messages = await api.get<Message[]>(`/api/chats/${chatId}/messages`);
		} finally {
			this.loading = false;
		}
		const active = this.messages.find((m) => m.status === 'running' || m.status === 'waiting');
		if (active?.run_id) this.follow(active.run_id);
		await this.loadExtras();
	}

	async loadExtras() {
		if (!this.chat) return;
		const id = this.chat.id;
		const [documents, members, files, task] = await Promise.all([
			api.get<DocumentInfo[]>(`/api/chats/${id}/documents`),
			api.get<Member[]>(`/api/chats/${id}/members`),
			api.get<FileInfo[]>(`/api/chats/${id}/files`),
			this.chat.mode === 'creative' ? api.get<Task | null>(`/api/chats/${id}/task`) : Promise.resolve(null)
		]);
		if (this.chat?.id !== id) return;
		this.documents = documents;
		this.members = members;
		this.files = files;
		this.task = task;
	}

	async refresh() {
		if (!this.chat) return;
		this.messages = await api.get<Message[]>(`/api/chats/${this.chat.id}/messages`);
		const active = this.messages.find((m) => m.status === 'running' || m.status === 'waiting');
		if (active?.run_id && active.run_id !== this.runId) this.follow(active.run_id);
		await this.loadExtras();
	}

	upsertDocument(document: DocumentInfo, open = false) {
		const index = this.documents.findIndex((d) => d.id === document.id);
		if (index >= 0) this.documents[index] = { ...this.documents[index], ...document };
		else this.documents.push(document);
		if (open) this.openDocumentId = document.id;
	}

	close() {
		this.stream?.close();
		this.stream = null;
		this.runId = null;
		this.approvals = [];
		this.status = null;
		this.documents = [];
		this.openDocumentId = null;
		this.members = [];
		this.files = [];
		this.task = null;
	}

	static async create(model: string | null, mode: 'chat' | 'creative' = 'chat'): Promise<Chat> {
		const chat = await api.post<Chat>('/api/chats', { model, mode });
		chats.upsert(chat);
		return chat;
	}

	private placeholder(role: 'user' | 'assistant', content: string, model: string | null, attachments: string[]): Message {
		return {
			id: `local-${role}`, seq: 0, role, author_id: null, content, tool_calls: null, tool_call_id: null, name: null,
			model, status: role === 'user' ? 'done' : 'running', run_id: null, prompt_tokens: 0, completion_tokens: 0,
			attachments: attachments.length ? attachments : null, reasoning: null, created_at: new Date().toISOString()
		};
	}

	private dropPlaceholders() {
		this.messages = this.messages.filter((m) => !m.id.startsWith('local-'));
	}

	begin(content: string, model: string | null, regenerate = false, attachments: string[] = []) {
		this.sending = true;
		this.setStatus('Sending');
		if (regenerate) {
			const lastUser = this.messages.findLastIndex((m) => m.role === 'user');
			this.messages = this.messages.slice(0, lastUser + 1);
		} else {
			this.messages.push(this.placeholder('user', content, model, attachments));
		}
		this.messages.push(this.placeholder('assistant', '', model, []));
	}

	fail() {
		this.sending = false;
		this.dropPlaceholders();
		this.setStatus(null);
	}

	async send(content: string, model: string | null, regenerate = false, attachments: string[] = []) {
		if (!this.chat) return;
		if (!this.sending) this.begin(content, model, regenerate, attachments);
		try {
			const started = await api.post<RunStarted>(`/api/chats/${this.chat.id}/messages`, {
				content,
				model,
				regenerate,
				attachments
			});
			this.dropPlaceholders();
			if (started.user_message) this.messages.push(started.user_message);
			this.messages.push(started.assistant_message);
			this.chat.model = started.assistant_message.model;
			this.setStatus('Starting');
			this.follow(started.run_id);
		} catch (e) {
			this.fail();
			throw e;
		} finally {
			this.sending = false;
		}
	}

	follow(runId: string) {
		this.stream?.close();
		this.runId = runId;
		this.lastEventId = '0';
		this.stream = new SseStream<RunEvent>({
			url: () => `/api/runs/${runId}/events?last_id=${encodeURIComponent(this.lastEventId)}`,
			headers: () => api.headers(),
			onEvent: (event, id) => {
				if (id) this.lastEventId = id;
				this.apply(event);
			},
			reconnect: true
		});
	}

	private upsert(message: Message) {
		const index = this.messages.findIndex((m) => m.id === message.id);
		if (index >= 0) this.messages[index] = message;
		else this.messages.push(message);
	}

	setStatus(text: string | null) {
		if (text !== this.status) this.statusSince = Date.now();
		this.status = text;
	}

	private finish() {
		this.stream?.close();
		this.stream = null;
		this.runId = null;
		this.approvals = [];
		this.status = null;
		this.stopping = false;
		this.startedCalls = {};
	}

	private apply(event: RunEvent) {
		switch (event.type) {
			case 'message_start':
				if (event.message) this.upsert({ ...event.message, content: '', reasoning: null, status: 'running' });
				break;
			case 'delta': {
				const target = this.messages.find((m) => m.id === event.message_id);
				if (target) target.content += event.content ?? '';
				if (this.status) this.setStatus(null);
				break;
			}
			case 'reasoning': {
				const target = this.messages.find((m) => m.id === event.message_id);
				if (target) target.reasoning = (target.reasoning ?? '') + (event.content ?? '');
				break;
			}
			case 'tool_start':
				if (event.call_id) this.startedCalls[event.call_id] = event.label ?? '';
				this.setStatus(null);
				break;
			case 'message_end':
			case 'tool_result':
				if (event.message) this.upsert(event.message);
				break;
			case 'status':
				this.setStatus(event.text ?? null);
				break;
			case 'document':
				if (event.document) this.upsertDocument(event.document, true);
				break;
			case 'task':
				if (this.task && event.status) this.task.status = event.status as Task['status'];
				if (this.task && event.plan) this.task.plan = event.plan;
				break;
			case 'approval_request':
				if (!this.approvals.some((a) => a.call_id === event.call_id))
					this.approvals.push(event as unknown as ApprovalRequest);
				break;
			case 'approval_result':
				this.approvals = this.approvals.filter((a) => a.call_id !== event.call_id);
				break;
			case 'error':
				toasts.push(event.error ?? 'Run failed', 'error');
				this.markActive('error');
				this.finish();
				break;
			case 'cancelled':
				this.markActive('cancelled');
				this.finish();
				break;
			case 'done':
				this.markActive('done');
				this.finish();
				this.loadExtras();
				break;
			case 'gone':
				this.finish();
				if (this.chat) this.open(this.chat.id);
				break;
		}
	}

	private markActive(status: Message['status']) {
		for (const m of this.messages) if (m.status === 'running' || m.status === 'waiting') m.status = status;
	}

	async decide(approval: ApprovalRequest, decision: 'approve' | 'deny' | 'always') {
		if (!this.runId) return;
		await api.post(`/api/runs/${this.runId}/approval`, { call_id: approval.call_id, decision });
		if (decision === 'always' && this.chat) this.chat.auto_approve = true;
	}

	async cancel() {
		if (!this.runId) return;
		this.stopping = true;
		this.setStatus('Stopping');
		await api.post(`/api/runs/${this.runId}/cancel`);
	}

	async startTaskNow() {
		if (!this.chat) return;
		this.setStatus('Writing the task brief');
		try {
			this.task = await api.post<Task>(`/api/chats/${this.chat.id}/task/start`);
			await this.refresh();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
			this.setStatus(null);
		}
	}

	async setAutoApprove(value: boolean) {
		if (!this.chat) return;
		await chats.update(this.chat.id, { auto_approve: value });
		this.chat.auto_approve = value;
	}

	async compress() {
		if (!this.chat) return;
		try {
			this.chat = await api.post<Chat>(`/api/chats/${this.chat.id}/compress`);
			toasts.push('Context compressed', 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}
}
