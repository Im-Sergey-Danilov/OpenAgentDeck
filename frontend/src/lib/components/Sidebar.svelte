<!-- Left navigation: brand, new chat, search, chats grouped by date with item menus, and the user menu. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { goto } from '$app/navigation';
	import { BookOpen, Ellipsis, FolderOpen, LogOut, Monitor, Moon, PanelLeftClose, Pencil, Pin, PinOff, Search, Settings, Shield, Sparkles, SquarePen, Sun, Trash2, Users } from '@lucide/svelte';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { chats } from '$lib/stores/chats.svelte';
	import { live } from '$lib/stores/live.svelte';
	import { sandboxAccess } from '$lib/stores/sandbox.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { themeMode } from '$lib/stores/theme.svelte';
	import { ui } from '$lib/stores/ui.svelte';
	import { groupByRecency } from '$lib/utils/dates';
	import Popover from './ui/Popover.svelte';

	let filter = $state('');
	let renaming = $state<string | null>(null);
	let renameValue = $state('');
	const visible = $derived(chats.items.filter((c) => c.title.toLowerCase().includes(filter.toLowerCase())));
	const pinned = $derived(visible.filter((c) => c.pinned));
	const groups = $derived(groupByRecency(visible.filter((c) => !c.pinned), (c) => c.updated_at));

	function startRename(id: string, title: string) {
		renaming = id;
		renameValue = title;
	}

	async function commitRename() {
		if (renaming && renameValue.trim()) await chats.update(renaming, { title: renameValue.trim() });
		renaming = null;
	}

	async function remove(id: string) {
		if (!confirm(t('Delete this chat?'))) return;
		await chats.remove(id);
		if (chats.activeId === id) goto('/');
	}

	function logout() {
		live.disconnect();
		session.logout();
		goto('/login');
	}

	function open(path: string) {
		goto(path);
		ui.closeOnMobile();
	}
</script>

{#snippet chatItem(chat: (typeof chats.items)[number])}
	<div class="item" class:active={chat.id === chats.activeId}>
		{#if renaming === chat.id}
			<!-- svelte-ignore a11y_autofocus -->
			<input class="rename" bind:value={renameValue} autofocus onblur={commitRename}
				onkeydown={(e) => { if (e.key === 'Enter') commitRename(); if (e.key === 'Escape') renaming = null; }} />
		{:else}
			<a href="/c/{chat.id}" class="title" onclick={() => ui.closeOnMobile()}>
				{#if chat.mode === 'creative'}<Sparkles size={13} class="kind" />{/if}
				{#if chat.owner_id !== session.user?.id}<Users size={13} class="kind" />{/if}
				<span>{chat.title}</span>
			</a>
			{#if chats.unread[chat.id]}<span class="dot" title={t('New activity')}></span>{/if}
			<span class="more">
				<Popover align="right" width="190px">
					{#snippet trigger(toggle)}<button class="icon tiny" onclick={toggle} aria-label={t('Chat options')}><Ellipsis size={16} /></button>{/snippet}
					{#snippet children(close)}
						<button class="menu-item" onclick={() => { chats.update(chat.id, { pinned: !chat.pinned }); close(); }}>
							{#if chat.pinned}<PinOff size={15} /> Unpin{:else}<Pin size={15} /> Pin{/if}
						</button>
						<button class="menu-item" onclick={() => { startRename(chat.id, chat.title); close(); }}><Pencil size={15} /> {t('Rename')}</button>
						{#if chat.owner_id === session.user?.id}
							<button class="menu-item danger" onclick={() => { remove(chat.id); close(); }}><Trash2 size={15} /> {t('Delete')}</button>
						{/if}
					{/snippet}
				</Popover>
			</span>
		{/if}
	</div>
{/snippet}

<aside class:open={ui.sidebarOpen} class:mobile={ui.mobile}>
	<div class="top">
		<a class="brand" href="/" onclick={() => ui.closeOnMobile()}>
			{#if appConfig.logo}<img src={appConfig.logo} alt="" />{:else}<span class="mark"><Sparkles size={15} /></span>{/if}
			<span class="app">{appConfig.appName}</span>
		</a>
		<button class="icon" title={t('Close sidebar')} onclick={() => ui.toggleSidebar()}><PanelLeftClose size={19} /></button>
	</div>
	<button class="new" onclick={() => open('/')}><SquarePen size={17} /> {t('New chat')}</button>
	<label class="search"><Search size={15} /><input placeholder={t('Search')} bind:value={filter} /></label>

	<nav>
		{#if pinned.length}
			<div class="group">{t('Pinned')}</div>
			{#each pinned as chat (chat.id)}{@render chatItem(chat)}{/each}
		{/if}
		{#each groups as group (group.label)}
			<div class="group">{t(group.label)}</div>
			{#each group.items as chat (chat.id)}{@render chatItem(chat)}{/each}
		{/each}
		{#if !chats.items.length}<p class="small muted empty">{t('Your conversations will appear here.')}</p>{/if}
	</nav>

	{#if appConfig.config?.branding.footer_text}<p class="footer-text">{appConfig.config.branding.footer_text}</p>{/if}
	<div class="user">
		<Popover direction="up" width="236px">
			{#snippet trigger(toggle)}
				<button class="who" onclick={toggle}>
					<span class="avatar">{session.user?.name.slice(0, 1).toUpperCase()}</span>
					<span class="grow who-text"><span class="who-name">{session.user?.name}</span><span class="who-mail">{session.user?.email}</span></span>
				</button>
			{/snippet}
			{#snippet children(close)}
				<a class="menu-item" href="/settings" onclick={() => { close(); ui.closeOnMobile(); }}><Settings size={16} /> {t('Settings')}</a>
				<a class="menu-item" href="/knowledge" onclick={() => { close(); ui.closeOnMobile(); }}><BookOpen size={16} /> {t('Knowledge')}</a>
				{#if sandboxAccess.info?.allowed}
					<a class="menu-item" href="/workspace" onclick={() => { close(); ui.closeOnMobile(); }}><FolderOpen size={16} /> {t('Workspace')}</a>
				{/if}
				{#if session.isAdmin}<a class="menu-item" href="/admin" onclick={() => { close(); ui.closeOnMobile(); }}><Shield size={16} /> {t('Admin panel')}</a>{/if}
				<div class="menu-sep"></div>
				<div class="modes">
					<button class:active={themeMode.mode === 'light'} onclick={() => themeMode.set('light')} title={t('Light')}><Sun size={15} /></button>
					<button class:active={themeMode.mode === 'dark'} onclick={() => themeMode.set('dark')} title={t('Dark')}><Moon size={15} /></button>
					<button class:active={themeMode.mode === 'system'} onclick={() => themeMode.set('system')} title={t('System')}><Monitor size={15} /></button>
				</div>
				{#if appConfig.config?.branding.support_url}
					<a class="menu-item" href={appConfig.config.branding.support_url} target="_blank" rel="noreferrer">Help & support</a>
				{/if}
				<div class="menu-sep"></div>
				<button class="menu-item" onclick={logout}><LogOut size={16} /> {t('Sign out')}</button>
			{/snippet}
		</Popover>
	</div>
</aside>
{#if ui.mobile && ui.sidebarOpen}<button class="scrim" aria-label={t('Close sidebar')} onclick={() => ui.toggleSidebar()}></button>{/if}

<style>
	aside { width: 0; flex-shrink: 0; overflow: hidden; background: var(--sidebar); border-right: 1px solid var(--border); display: flex; flex-direction: column; height: 100vh; transition: width 0.2s ease; }
	aside.open { width: 268px; }
	aside.mobile { position: fixed; z-index: 70; left: 0; top: 0; }
	aside > * { min-width: 268px; }
	.scrim { position: fixed; inset: 0; z-index: 65; background: rgb(0 0 0 / 0.35); border: none; border-radius: 0; }
	.top { display: flex; align-items: center; justify-content: space-between; padding: 0.7rem 0.6rem 0.4rem 0.9rem; }
	.brand { display: flex; align-items: center; gap: 0.55rem; color: var(--text); font-weight: 650; text-decoration: none; min-width: 0; }
	.brand img { height: 26px; max-width: 150px; object-fit: contain; }
	.mark { width: 26px; height: 26px; border-radius: 8px; display: grid; place-items: center; color: #fff; background: linear-gradient(135deg, var(--primary), color-mix(in srgb, var(--primary) 55%, #a855f7)); }
	.app { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.new { margin: 0.35rem 0.6rem; justify-content: flex-start; gap: 0.6rem; border-color: transparent; background: transparent; font-weight: 500; padding: 0.55rem 0.6rem; }
	.new:hover { background: var(--surface) !important; }
	.search { display: flex; align-items: center; gap: 0.45rem; margin: 0 0.6rem 0.4rem; padding: 0 0.6rem; border-radius: 10px; color: var(--muted); }
	.search:focus-within { background: var(--surface); }
	.search input { border: none; background: transparent; padding: 0.45rem 0; font-size: 0.88rem; box-shadow: none !important; }
	nav { flex: 1; overflow-y: auto; padding: 0 0.5rem 0.5rem; }
	.group { font-size: 0.72rem; font-weight: 600; color: var(--muted); padding: 0.9rem 0.6rem 0.3rem; }
	.item { display: flex; align-items: center; border-radius: 10px; position: relative; }
	.item:hover, .item.active { background: var(--surface); }
	.item.active { background: var(--surface-2); }
	.title { flex: 1; min-width: 0; display: flex; align-items: center; gap: 0.35rem; color: var(--text); padding: 0.48rem 0.6rem; font-size: 0.88rem; text-decoration: none !important; }
	.title span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.title :global(.kind) { color: var(--muted); flex-shrink: 0; }
	.more { opacity: 0; display: flex; }
	.item:hover .more, .item.active .more, .more:focus-within { opacity: 1; }
	.tiny { padding: 0.2rem; margin-right: 0.2rem; }
	.rename { margin: 0.15rem; padding: 0.35rem 0.5rem; font-size: 0.88rem; }
	.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--primary); flex-shrink: 0; margin-right: 0.4rem; }
	.empty { padding: 1rem 0.6rem; }
	.footer-text { font-size: 0.72rem; color: var(--muted); padding: 0 1rem; margin: 0.3rem 0; }
	.user { padding: 0.5rem; border-top: 1px solid var(--border); }
	.user :global(.popover) { width: 100%; }
	.who { width: 100%; justify-content: flex-start; gap: 0.6rem; border: none; background: transparent; padding: 0.45rem; border-radius: 12px; text-align: left; }
	.who:hover { background: var(--surface) !important; }
	.avatar { width: 32px; height: 32px; border-radius: 50%; background: var(--primary); color: #fff; display: grid; place-items: center; font-size: 0.85rem; font-weight: 600; flex-shrink: 0; }
	.who-text { display: flex; flex-direction: column; min-width: 0; }
	.who-name { font-size: 0.88rem; font-weight: 550; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.who-mail { font-size: 0.74rem; color: var(--muted); font-weight: 400; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.modes { display: flex; gap: 2px; padding: 3px; background: var(--surface); border-radius: 10px; margin: 0.2rem 0.3rem; }
	.modes button { flex: 1; border: none; background: transparent; padding: 0.35rem; color: var(--muted); border-radius: 8px; }
	.modes button.active { background: var(--background); color: var(--text); box-shadow: var(--shadow-sm); }
</style>
