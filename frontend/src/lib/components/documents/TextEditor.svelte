<!-- Rich text editor for text documents: visual editing (stored as markdown) with a markdown source mode. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import DOMPurify from 'dompurify';
	import { marked } from 'marked';
	import TurndownService from 'turndown';
	import { onMount } from 'svelte';

	let { markdown = $bindable(), onchange }: { markdown: string; onchange: () => void } = $props();

	const turndown = new TurndownService({ headingStyle: 'atx', bulletListMarker: '-', codeBlockStyle: 'fenced' });
	turndown.addRule('strike', { filter: ['del', 's'], replacement: (content) => `~~${content}~~` });
	let mode = $state<'visual' | 'source'>('visual');
	let surface = $state<HTMLDivElement>();
	let timer: ReturnType<typeof setTimeout> | undefined;

	function render() {
		if (surface) surface.innerHTML = DOMPurify.sanitize(marked.parse(markdown ?? '', { async: false }) as string);
	}

	onMount(render);

	function syncFromVisual() {
		clearTimeout(timer);
		timer = setTimeout(() => {
			if (!surface) return;
			markdown = turndown.turndown(surface.innerHTML);
			onchange();
		}, 250);
	}

	function command(name: string, value?: string) {
		surface?.focus();
		document.execCommand(name, false, value);
		syncFromVisual();
	}

	function switchMode(next: 'visual' | 'source') {
		if (next === mode) return;
		if (mode === 'visual' && surface) markdown = turndown.turndown(surface.innerHTML);
		mode = next;
		if (next === 'visual') requestAnimationFrame(render);
	}
</script>

<div class="toolbar row">
	{#if mode === 'visual'}
		<button class="ghost" title={t('Bold')} onclick={() => command('bold')}><b>B</b></button>
		<button class="ghost" title={t('Italic')} onclick={() => command('italic')}><i>I</i></button>
		<button class="ghost" title={t('Strikethrough')} onclick={() => command('strikeThrough')}><s>S</s></button>
		<button class="ghost" onclick={() => command('formatBlock', 'H1')}>H1</button>
		<button class="ghost" onclick={() => command('formatBlock', 'H2')}>H2</button>
		<button class="ghost" onclick={() => command('formatBlock', 'H3')}>H3</button>
		<button class="ghost" onclick={() => command('formatBlock', 'P')}>¶</button>
		<button class="ghost" title={t('Bulleted list')} onclick={() => command('insertUnorderedList')}>{t('• List')}</button>
		<button class="ghost" title={t('Numbered list')} onclick={() => command('insertOrderedList')}>{t('1. List')}</button>
		<button class="ghost" title={t('Quote')} onclick={() => command('formatBlock', 'BLOCKQUOTE')}>❝</button>
		<button class="ghost" title={t('Undo')} onclick={() => command('undo')}>↶</button>
		<button class="ghost" title={t('Redo')} onclick={() => command('redo')}>↷</button>
	{/if}
	<span class="grow"></span>
	<button class="ghost small" class:active={mode === 'visual'} onclick={() => switchMode('visual')}>{t('Visual')}</button>
	<button class="ghost small" class:active={mode === 'source'} onclick={() => switchMode('source')}>{t('Markdown')}</button>
</div>
{#if mode === 'visual'}
	<div class="page prose" contenteditable="true" bind:this={surface} oninput={syncFromVisual} role="textbox" tabindex="0" aria-multiline="true"></div>
{:else}
	<textarea class="source" bind:value={markdown} oninput={onchange}></textarea>
{/if}

<style>
	.toolbar { flex-wrap: wrap; gap: 2px; padding: 0.35rem 0.5rem; border-bottom: 1px solid var(--border); }
	.toolbar button { padding: 0.2rem 0.5rem; font-size: 0.85rem; }
	.toolbar button.active { background: var(--surface); font-weight: 600; }
	.page { flex: 1; overflow-y: auto; padding: 2rem 2.5rem; outline: none; background: var(--background); }
	.page :global(blockquote) { border-left: 3px solid var(--border); margin: 0.5rem 0; padding-left: 1rem; color: var(--muted); }
	.page :global(table) { border-collapse: collapse; }
	.page :global(td), .page :global(th) { border: 1px solid var(--border); padding: 0.3rem 0.5rem; }
	.source { flex: 1; border: none; border-radius: 0; font-family: ui-monospace, monospace; font-size: 0.85rem; padding: 1rem; resize: none; }
</style>
