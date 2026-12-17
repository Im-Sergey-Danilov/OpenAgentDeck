<!-- User settings. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { BarChart3, Brain, KeyRound, NotebookPen, Plug, Send, UserRound } from '@lucide/svelte';
	import { page } from '$app/state';
	import AccountTab from '$lib/components/settings/AccountTab.svelte';
	import ApiKeysTab from '$lib/components/settings/ApiKeysTab.svelte';
	import IntegrationsTab from '$lib/components/settings/IntegrationsTab.svelte';
	import MemoryTab from '$lib/components/settings/MemoryTab.svelte';
	import NotesTab from '$lib/components/settings/NotesTab.svelte';
	import TelegramTab from '$lib/components/settings/TelegramTab.svelte';
	import UsageTab from '$lib/components/settings/UsageTab.svelte';
	import SideNav from '$lib/components/ui/SideNav.svelte';

	const groups = [{ label: '', items: [
		{ id: 'account', label: 'Account', icon: UserRound },
		{ id: 'integrations', label: 'Integrations', icon: Plug },
		{ id: 'notes', label: 'Notes', icon: NotebookPen },
		{ id: 'memory', label: 'Memory', icon: Brain },
		{ id: 'telegram', label: 'Telegram', icon: Send },
		{ id: 'keys', label: 'API keys', icon: KeyRound },
		{ id: 'usage', label: 'Usage', icon: BarChart3 }
	] }];
	const titles: Record<string, [string, string]> = {
		account: ['Account', 'Your profile and password.'],
		integrations: ['Integrations', 'Connect the company tools the assistant may use on your behalf.'],
		notes: ['Notes', 'What the assistant remembers about you from your chats.'],
		memory: ['Memory', 'Your mail and messages, digests of earlier chats and the files the assistant created.'],
		telegram: ['Telegram', 'Chat with the assistant and get notifications in Telegram.'],
		keys: ['API keys', 'Programmatic access with any OpenAI-compatible client.'],
		usage: ['Usage', 'Your token usage over the last 30 days.']
	};
	let active = $state(page.url.searchParams.get('tab') ?? 'account');
	$effect(() => {
		const tab = page.url.searchParams.get('tab');
		if (tab && titles[tab]) active = tab;
	});
</script>

<div class="page-shell">
	<div class="page-head"><div><h2>{t('Settings')}</h2></div></div>
	<div class="layout">
		<SideNav {groups} bind:active />
		<section class="grow">
			<h3 class="section-title">{t(titles[active][0])}</h3>
			<p class="section-desc">{t(titles[active][1])}</p>
			{#if active === 'account'}<AccountTab />
			{:else if active === 'integrations'}<IntegrationsTab />
			{:else if active === 'notes'}<NotesTab />
			{:else if active === 'memory'}<MemoryTab />
			{:else if active === 'telegram'}<TelegramTab />
			{:else if active === 'keys'}<ApiKeysTab />
			{:else}<UsageTab />{/if}
		</section>
	</div>
</div>

<style>
	.layout { display: flex; gap: 2.5rem; align-items: flex-start; }
	@media (max-width: 760px) { .layout { flex-direction: column; gap: 1rem; } }
</style>
