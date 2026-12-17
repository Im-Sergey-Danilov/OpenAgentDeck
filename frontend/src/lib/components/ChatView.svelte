<!-- Main chat screen: header controls, turns with live progress, approvals, composer and the side-by-side editor. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { goto } from '$app/navigation';
	import { FileText, FilePlus, Minimize2, PanelLeftOpen, Presentation, Sheet, SquarePen, Users, Ellipsis, Zap } from '@lucide/svelte';
	import { onDestroy, tick, untrack } from 'svelte';
	import { api } from '$lib/api/client';
	import type { DocumentInfo } from '$lib/api/types';
	import { Conversation } from '$lib/chat/conversation.svelte';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { chats } from '$lib/stores/chats.svelte';
	import { live } from '$lib/stores/live.svelte';
	import { models } from '$lib/stores/models.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import { ui } from '$lib/stores/ui.svelte';
	import { renderPlaceholders } from '$lib/utils/placeholders';
	import ApprovalCard from './ApprovalCard.svelte';
	import MessageList from './chat/MessageList.svelte';
	import StatusLine from './chat/StatusLine.svelte';
	import TaskPanel from './chat/TaskPanel.svelte';
	import Welcome from './chat/Welcome.svelte';
	import Composer from './Composer.svelte';
	import DocumentPanel from './documents/DocumentPanel.svelte';
	import MembersDialog from './MembersDialog.svelte';
	import ModelPicker from './ModelPicker.svelte';
	import Popover from './ui/Popover.svelte';
	import Switch from './ui/Switch.svelte';

	let { chatId }: { chatId: string | null } = $props();

	const conversation = new Conversation();
	let model = $state<string | null>(null);
	let picked = $state(false);
	let creative = $state(false);
	let draft = $state('');
	let showMembers = $state(false);
	let split = $state(50);
	let scroller = $state<HTMLDivElement>();
	let layout = $state<HTMLDivElement>();
	let stickToBottom = true;

	$effect(() => {
		const id = chatId;
		chats.activeId = id;
		if (id && id === untrack(() => conversation.chat?.id)) {
			chats.markRead(id);
			return;
		}
		picked = false;
		if (id) {
			chats.markRead(id);
			conversation.open(id).then(() => {
				const chatModel = conversation.chat?.model;
				model = models.allowed(chatModel) ? chatModel! : models.defaultId;
				scrollDown(true);
			}).catch(() => goto('/'));
		} else {
			conversation.close();
			conversation.chat = null;
			conversation.messages = [];
			model = models.defaultId;
		}
	});
	onDestroy(() => conversation.close());

	$effect(() => {
		const fallback = models.defaultId;
		if (!fallback) return;
		if (!conversation.chat && !picked) model = fallback;
		else if (!model || (models.items.length && !models.allowed(model))) model = fallback;
	});

	const onLive = (event: { type: string; chat_id?: string; document?: DocumentInfo }) => {
		if (!conversation.chat || event.chat_id !== conversation.chat.id) return;
		if (event.type === 'chat_activity') conversation.refresh();
		if (event.type === 'document_updated' && event.document) conversation.upsertDocument(event.document);
		if (event.type === 'run_finished') conversation.loadExtras();
		if (event.type === 'chat_removed') goto('/');
	};
	live.listeners.add(onLive);
	onDestroy(() => live.listeners.delete(onLive));

	$effect(() => {
		void conversation.messages.length;
		void conversation.messages.at(-1)?.content;
		void conversation.messages.at(-1)?.reasoning;
		void conversation.approvals.length;
		void conversation.status;
		scrollDown();
	});

	async function scrollDown(force = false) {
		await tick();
		if (scroller && (force || stickToBottom)) scroller.scrollTop = scroller.scrollHeight;
	}

	function onScroll() {
		if (scroller) stickToBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80;
	}

	async function send(text: string, attachments: string[]) {
		try {
			stickToBottom = true;
			if (!conversation.chat) {
				conversation.begin(text, model, false, attachments);
				try {
					conversation.chat = await Conversation.create(model, creative ? 'creative' : 'chat');
				} catch (e) {
					conversation.fail();
					throw e;
				}
				await conversation.send(text, model, false, attachments);
				goto(`/c/${conversation.chat.id}`, { replaceState: true });
				return;
			}
			await conversation.send(text, model, false, attachments);
		} catch (e) {
			conversation.setStatus(null);
			toasts.push((e as Error).message, 'error');
		}
	}

	async function regenerate() {
		try {
			await conversation.send('', model, true);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function newDocument(kind: 'text' | 'sheet' | 'slides') {
		if (!conversation.chat) return;
		const doc = await api.post<DocumentInfo>(`/api/chats/${conversation.chat.id}/documents`, { title: 'Untitled', kind });
		conversation.upsertDocument(doc, true);
	}

	function startResize(event: PointerEvent) {
		const target = event.currentTarget as HTMLElement;
		target.setPointerCapture(event.pointerId);
		const move = (e: PointerEvent) => {
			if (!layout) return;
			const rect = layout.getBoundingClientRect();
			split = Math.min(75, Math.max(25, ((e.clientX - rect.left) / rect.width) * 100));
		};
		const stop = () => {
			target.removeEventListener('pointermove', move);
			target.removeEventListener('pointerup', stop);
		};
		target.addEventListener('pointermove', move);
		target.addEventListener('pointerup', stop);
	}

	const empty = $derived(!conversation.chat && !conversation.loading && !conversation.messages.length);
	const canRegenerate = $derived(!conversation.busy && conversation.chat?.mode !== 'creative' && conversation.messages.some((m) => m.role === 'user'));
	const isCreative = $derived(conversation.chat ? conversation.chat.mode === 'creative' : creative);
	const placeholder = $derived(!isCreative ? t('Message {name}', { name: appConfig.assistantName })
		: !conversation.chat ? t('Describe the task, e.g. “Prepare a competitor overview for our Q3 offsite”')
		: conversation.task?.status === 'interview' ? t('Answer the questions…') : t('Message {name}', { name: appConfig.assistantName }));
	const disclaimer = $derived(renderPlaceholders(appConfig.config?.branding.composer_disclaimer ? t(appConfig.config.branding.composer_disclaimer) : undefined, session.user, appConfig.appName, appConfig.assistantName));
	const pendingSend = $derived(conversation.busy && conversation.messages.at(-1)?.role === 'user');
</script>

<div class="layout" bind:this={layout} style:--split="{conversation.openDocument ? split : 100}%">
	<section class="chat">
		<header>
			{#if !ui.sidebarOpen}
				<button class="icon" title={t('Open sidebar')} onclick={() => ui.toggleSidebar()}><PanelLeftOpen size={19} /></button>
				<button class="icon" title={t('New chat')} onclick={() => goto('/')}><SquarePen size={18} /></button>
			{/if}
			<ModelPicker bind:value={model} onpick={() => (picked = true)} />
			<span class="grow"></span>
			{#if conversation.chat}
				<label class="auto" title={t('Run tools without asking for approval in this chat')}>
					<Zap size={15} /><span class="hide-sm">{t('Auto-approve')}</span>
					<Switch checked={conversation.chat.auto_approve} label={t('Auto-approve')} onchange={(v) => conversation.setAutoApprove(v)} />
				</label>
				<Popover align="right" width="260px">
					{#snippet trigger(toggle)}
						<button class="icon" title={t('Documents')} onclick={toggle}>
							<FileText size={18} />{#if conversation.documents.length}<span class="count">{conversation.documents.length}</span>{/if}
						</button>
					{/snippet}
					{#snippet children(close)}
						{#if conversation.documents.length}<div class="menu-label">{t('Documents')}</div>{/if}
						{#each conversation.documents as doc (doc.id)}
							<button class="menu-item" onclick={() => { conversation.openDocumentId = doc.id; close(); }}>
								{#if doc.kind === 'sheet'}<Sheet size={16} />{:else if doc.kind === 'slides'}<Presentation size={16} />{:else}<FileText size={16} />{/if}
								<span class="grow">{doc.title}</span><span class="small muted">.{doc.format}</span>
							</button>
						{/each}
						{#if conversation.documents.length}<div class="menu-sep"></div>{/if}
						<div class="menu-label">{t('New')}</div>
						<button class="menu-item" onclick={() => { newDocument('text'); close(); }}><FilePlus size={16} /> {t('Text document')}</button>
						<button class="menu-item" onclick={() => { newDocument('sheet'); close(); }}><Sheet size={16} /> {t('Spreadsheet')}</button>
						<button class="menu-item" onclick={() => { newDocument('slides'); close(); }}><Presentation size={16} /> {t('Presentation')}</button>
					{/snippet}
				</Popover>
				<button class="icon" title={t('Share with your team')} onclick={() => (showMembers = true)}>
					<Users size={18} />{#if conversation.isTeam}<span class="count">{conversation.members.length}</span>{/if}
				</button>
				<Popover align="right" width="240px">
					{#snippet trigger(toggle)}<button class="icon" title={t('More')} onclick={toggle}><Ellipsis size={18} /></button>{/snippet}
					{#snippet children(close)}
						<div class="menu-label">{conversation.tokens.toLocaleString()} tokens used</div>
						<button class="menu-item" disabled={conversation.busy} onclick={() => { conversation.compress(); close(); }}><Minimize2 size={16} /> {t('Compress context')}</button>
						{#if conversation.chat?.has_summary}<div class="small muted" style="padding: 0.3rem 0.65rem">{t('Older messages are summarised.')}</div>{/if}
					{/snippet}
				</Popover>
			{/if}
		</header>

		{#if empty}
			<div class="empty">
				<div class="column">
					<Welcome bind:creative onsuggest={(text) => (draft = text)} />
					<Composer busy={false} disabled={!model} {placeholder} bind:value={draft} autofocus {disclaimer}
						onsend={send} onstop={() => {}} />
				</div>
			</div>
		{:else}
			<div class="scroll" bind:this={scroller} onscroll={onScroll}>
				<div class="column messages">
					{#if conversation.task}<TaskPanel task={conversation.task} busy={conversation.busy} onstart={() => conversation.startTaskNow()} />{/if}
					<MessageList messages={conversation.messages} members={conversation.members} files={conversation.files}
						documents={conversation.documents} live={conversation.busy} status={conversation.status}
						statusSince={conversation.statusSince} startedCalls={conversation.startedCalls} approvals={conversation.approvals}
						{canRegenerate} onregenerate={regenerate} onopendocument={(id) => (conversation.openDocumentId = id)} />
					{#if pendingSend}<div class="pending"><StatusLine text={conversation.status ?? 'Starting'} since={conversation.statusSince} /></div>{/if}
					{#each conversation.approvals as request (request.call_id)}
						<ApprovalCard {request} ondecide={(d) => conversation.decide(request, d)} />
					{/each}
				</div>
			</div>
			<footer class="column">
				{#key chatId}
					<Composer busy={conversation.busy} stopping={conversation.stopping} disabled={!model} chatId={conversation.chat?.id ?? null}
						{placeholder} bind:value={draft} {disclaimer} onsend={send} onstop={() => conversation.cancel()} />
				{/key}
			</footer>
		{/if}
	</section>

	{#if conversation.openDocument}
		<div class="handle" role="separator" aria-orientation="vertical" onpointerdown={startResize}></div>
		<aside class="doc">
			{#key conversation.openDocument.id}
				<DocumentPanel document={conversation.openDocument}
					onsaved={(d) => conversation.upsertDocument(d)} onclose={() => (conversation.openDocumentId = null)} />
			{/key}
		</aside>
	{/if}
</div>

{#if showMembers && conversation.chat}
	<MembersDialog chat={conversation.chat} bind:members={conversation.members} onclose={() => (showMembers = false)}
		onleft={() => { showMembers = false; chats.load(); goto('/'); }} />
{/if}

<style>
	.layout { flex: 1; display: flex; height: 100%; min-width: 0; }
	.chat { flex: 0 0 var(--split); display: flex; flex-direction: column; height: 100%; min-width: 0; }
	.doc { flex: 1; min-width: 0; height: 100%; }
	.handle { width: 4px; cursor: col-resize; background: var(--border); flex-shrink: 0; transition: background 0.15s; }
	.handle:hover { background: var(--primary); }
	header { display: flex; align-items: center; gap: 0.2rem; padding: 0.55rem 0.75rem; min-height: 56px; }
	.auto { display: inline-flex; align-items: center; gap: 0.45rem; font-size: 0.84rem; color: var(--muted); margin-right: 0.4rem; cursor: pointer; }
	.icon { position: relative; }
	.count { position: absolute; top: 0; right: 0; min-width: 15px; height: 15px; border-radius: 999px; background: var(--primary); color: #fff; font-size: 0.62rem; display: grid; place-items: center; padding: 0 3px; font-weight: 600; }
	.scroll { flex: 1; overflow-y: auto; }
	.column { width: 100%; max-width: 800px; margin: 0 auto; padding: 0 1.25rem; }
	.messages { display: flex; flex-direction: column; gap: 1.6rem; padding-top: 1rem; padding-bottom: 2.5rem; }
	.pending { padding-left: 2.7rem; }
	footer { padding-bottom: 0.9rem; }
	.empty { flex: 1; display: flex; align-items: center; overflow-y: auto; padding-bottom: 8vh; }
	.empty .column { display: flex; flex-direction: column; gap: 1.6rem; }
	@media (max-width: 640px) { .hide-sm { display: none; } }
</style>
