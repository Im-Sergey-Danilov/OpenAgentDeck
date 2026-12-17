<!-- App shell: fonts, colour mode, session bootstrap, live events; shows login, pending screen or the workspace. -->
<script lang="ts">
	import '@fontsource-variable/inter';
	import '@fontsource-variable/jetbrains-mono';
	import '../app.css';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { Clock, PanelLeftOpen } from '@lucide/svelte';
	import { onMount } from 'svelte';
	import AnnouncementBar from '$lib/components/AnnouncementBar.svelte';
	import Sidebar from '$lib/components/Sidebar.svelte';
	import Toasts from '$lib/components/Toasts.svelte';
	import { announcements } from '$lib/stores/announcements.svelte';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { chats } from '$lib/stores/chats.svelte';
	import { live } from '$lib/stores/live.svelte';
	import { models } from '$lib/stores/models.svelte';
	import { sandboxAccess } from '$lib/stores/sandbox.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { themeMode } from '$lib/stores/theme.svelte';
	import { ui } from '$lib/stores/ui.svelte';
	import { i18n } from '$lib/i18n/i18n.svelte';

	let { children } = $props();
	let workspaceLoadedFor: string | null = null;
	themeMode.apply();

	onMount(async () => {
		await Promise.all([appConfig.load().catch(() => {}), session.init()]);
	});

	$effect(() => {
		i18n.resolve(session.user?.preferences?.language, appConfig.config?.general.default_language);
	});

	$effect(() => {
		if (!session.ready) return;
		const onLogin = page.url.pathname === '/login';
		if (!session.user && !onLogin) goto('/login');
		else if (session.user && onLogin) goto('/');
		if (session.user && !session.isPending && workspaceLoadedFor !== session.user.id) {
			workspaceLoadedFor = session.user.id;
			live.connect();
			Promise.all([chats.load(), models.load(), announcements.load(), sandboxAccess.load()]).catch(() => {});
		}
		if (!session.user) workspaceLoadedFor = null;
	});
	const onChatPage = $derived(page.url.pathname === '/' || page.url.pathname.startsWith('/c/'));
</script>

{#if !session.ready}
	<div class="center"><div class="loader"></div></div>
{:else if !session.user}
	{@render children()}
{:else if session.isPending}
	<div class="center">
		<div class="card stack pending">
			<span class="clock"><Clock size={28} /></span>
			<h2>Waiting for approval</h2>
			<p class="muted">Your account was created. An administrator has to activate it before you can start.</p>
			<div class="row" style="justify-content: center">
				<button class="primary" onclick={() => session.refresh()}>Check again</button>
				<button class="ghost" onclick={() => { session.logout(); goto('/login'); }}>Sign out</button>
			</div>
		</div>
	</div>
{:else}
	<div class="shell">
		<Sidebar />
		<main>
			{#if !ui.sidebarOpen && !onChatPage}
				<button class="icon open-sidebar" title="Open sidebar" onclick={() => ui.toggleSidebar()}><PanelLeftOpen size={19} /></button>
			{/if}
			<AnnouncementBar />
			<div class="content">{@render children()}</div>
		</main>
	</div>
{/if}
<Toasts />

<style>
	.center { min-height: 100vh; display: grid; place-items: center; padding: 1rem; }
	.loader { width: 28px; height: 28px; border-radius: 50%; border: 3px solid var(--surface-2); border-top-color: var(--primary); animation: spin 0.8s linear infinite; }
	@keyframes spin { to { transform: rotate(360deg); } }
	.pending { max-width: 440px; text-align: center; align-items: center; padding: 2rem; }
	.pending h2 { margin: 0; }
	.pending p { margin: 0; }
	.clock { color: var(--primary); }
	.shell { display: flex; height: 100vh; overflow: hidden; }
	main { flex: 1; display: flex; flex-direction: column; min-width: 0; position: relative; }
	.open-sidebar { position: absolute; top: 0.75rem; left: 0.75rem; z-index: 20; background: var(--background); }
	.content { flex: 1; display: flex; min-height: 0; overflow: auto; }
</style>
