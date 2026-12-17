<!-- Admin panel with grouped sections. -->
<script lang="ts">
	import { goto } from '$app/navigation';
	import {
		BarChart3, BookOpen, Bot, Brain, Code, Cpu, FileStack, Globe, KeyRound, Lock, Megaphone, MessagesSquare, Minimize2, NotebookPen, Palette,
		Plug, Send, Server, Settings2, Sparkles, SquareTerminal, Users, UsersRound, Wallet, Paintbrush
	} from '@lucide/svelte';
	import type { User } from '$lib/api/types';
	import AnnouncementsTab from '$lib/components/admin/AnnouncementsTab.svelte';
	import BrandingTab from '$lib/components/admin/BrandingTab.svelte';
	import BudgetsTab from '$lib/components/admin/BudgetsTab.svelte';
	import ChatsTab from '$lib/components/admin/ChatsTab.svelte';
	import ConnectorsTab from '$lib/components/admin/ConnectorsTab.svelte';
	import { SECTIONS } from '$lib/components/admin/fields';
	import FunctionsTab from '$lib/components/admin/FunctionsTab.svelte';
	import GroupsTab from '$lib/components/admin/GroupsTab.svelte';
	import ModelsTab from '$lib/components/admin/ModelsTab.svelte';
	import ProvidersTab from '$lib/components/admin/ProvidersTab.svelte';
	import SettingsSection from '$lib/components/admin/SettingsSection.svelte';
	import UsageTab from '$lib/components/admin/UsageTab.svelte';
	import UsersTab from '$lib/components/admin/UsersTab.svelte';
	import SideNav from '$lib/components/ui/SideNav.svelte';
	import { session } from '$lib/stores/session.svelte';

	const groups = [
		{ label: 'People', items: [{ id: 'users', label: 'Users', icon: Users }, { id: 'groups', label: 'Groups', icon: UsersRound }] },
		{ label: 'Models', items: [{ id: 'models', label: 'Models', icon: Cpu }, { id: 'providers', label: 'Connections', icon: Server }, { id: 'budgets', label: 'Budgets', icon: Wallet }] },
		{ label: 'Agent', items: [
			{ id: 'agent', label: 'Agent', icon: Bot }, { id: 'creative', label: 'Creative mode', icon: Sparkles },
			{ id: 'notes', label: 'Notes', icon: NotebookPen }, { id: 'knowledge', label: 'Knowledge', icon: BookOpen },
			{ id: 'compression', label: 'Context', icon: Minimize2 }, { id: 'functions', label: 'Functions', icon: Code }
		] },
		{ label: 'Integrations', items: [
			{ id: 'connectors', label: 'Integrations', icon: Plug }, { id: 'search', label: 'Web search', icon: Globe },
			{ id: 'memory', label: 'Memory', icon: Brain }, { id: 'telegram', label: 'Telegram', icon: Send }
		] },
		{ label: 'Workspace', items: [{ id: 'sandbox', label: 'Sandbox', icon: SquareTerminal }, { id: 'files', label: 'Files', icon: FileStack }] },
		{ label: 'Appearance', items: [
			{ id: 'branding', label: 'Branding', icon: Paintbrush }, { id: 'theme', label: 'Theme', icon: Palette },
			{ id: 'announcements', label: 'Announcements', icon: Megaphone }
		] },
		{ label: 'System', items: [
			{ id: 'general', label: 'General', icon: Settings2 }, { id: 'oidc', label: 'Single sign-on', icon: KeyRound },
			{ id: 'admin', label: 'Privacy', icon: Lock }
		] },
		{ label: 'Insights', items: [{ id: 'usage', label: 'Usage', icon: BarChart3 }, { id: 'chats', label: 'Chats', icon: MessagesSquare }] }
	];
	const titles: Record<string, string> = {
		users: 'Manage accounts and roles. New sign-ups wait as pending until approved.',
		groups: 'Groups decide who can use which integrations.',
		providers: 'Connect LiteLLM, vLLM or any OpenAI-compatible API.',
		models: 'Choose which models users see. Private models are only for admins and the groups you pick. The default model and whether users may switch are under Agent.',
		budgets: 'Spending and rate limits per role, enforced by LiteLLM.',
		functions: 'Custom Python tools that run in each user\'s sandbox.',
		connectors: 'Company systems the assistant can use. Includes custom APIs of your own systems.',
		knowledge: 'Document collections users search through the assistant. Users manage them under Knowledge in their menu. Changing the embedding model needs a re-index.',
		notes: 'Short notes the assistant keeps about each user and reads in every new chat. Users see and edit theirs under Settings → Notes.',
		branding: 'Logos, names and texts users see. Changes apply instantly for everyone.',
		announcements: 'Banners shown to every user.',
		usage: 'Token usage per user.',
		chats: 'Read-only access to users\' chats.'
	};
	let active = $state('users');
	let chatsUser = $state<User | null>(null);
	const label = $derived(groups.flatMap((g) => g.items).find((i) => i.id === active)?.label ?? '');

	$effect(() => {
		if (session.user && !session.isAdmin) goto('/');
	});
</script>

<div class="page-shell wide">
	<div class="page-head"><div><h2>Admin panel</h2></div></div>
	<div class="layout">
		<SideNav {groups} bind:active />
		<section class="grow">
			<h3 class="section-title">{label}</h3>
			{#if titles[active]}<p class="section-desc">{titles[active]}</p>{:else}<div style="height: 0.75rem"></div>{/if}
			{#if active === 'users'}<UsersTab onviewchats={(u) => { chatsUser = u; active = 'chats'; }} />
			{:else if active === 'groups'}<GroupsTab />
			{:else if active === 'models'}<ModelsTab />
			{:else if active === 'providers'}<ProvidersTab />
			{:else if active === 'connectors'}<ConnectorsTab />
			{:else if active === 'functions'}<FunctionsTab />
			{:else if active === 'budgets'}<BudgetsTab />
			{:else if active === 'branding'}<BrandingTab />
			{:else if active === 'announcements'}<AnnouncementsTab />
			{:else if active === 'usage'}<UsageTab />
			{:else if active === 'chats'}<ChatsTab user={chatsUser} />
			{:else if SECTIONS[active]}
				{#key active}<SettingsSection section={active} title={SECTIONS[active].title} fields={SECTIONS[active].fields} />{/key}
			{/if}
		</section>
	</div>
</div>

<style>
	.wide { max-width: 1320px; }
	.layout { display: flex; gap: 2.5rem; align-items: flex-start; }
	@media (max-width: 760px) { .layout { flex-direction: column; gap: 1rem; } }
</style>
