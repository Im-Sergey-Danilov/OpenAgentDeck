<!-- The single input field: text, attachments (button, drag and drop, paste), Enter to send, Stop while running. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { ArrowUp, FileText, LoaderCircle, Paperclip, Square, TriangleAlert, X } from '@lucide/svelte';
	import { AttachmentQueue } from '$lib/chat/attachments.svelte';

	let {
		busy, stopping = false, disabled = false, placeholder = 'Message', chatId = null, disclaimer = '', autofocus = false,
		onsend, onstop, value = $bindable('')
	}: {
		busy: boolean;
		stopping?: boolean;
		disabled?: boolean;
		placeholder?: string;
		chatId?: string | null;
		disclaimer?: string;
		autofocus?: boolean;
		onsend: (text: string, attachments: string[]) => void;
		onstop: () => void;
		value?: string;
	} = $props();

	const queue = new AttachmentQueue();
	let dragging = $state(false);
	let area = $state<HTMLTextAreaElement>();
	let picker = $state<HTMLInputElement>();
	const ready = $derived(!!(value.trim() || queue.ids.length) && !queue.uploading && !disabled);

	$effect(() => {
		if (autofocus) area?.focus();
	});

	$effect(() => {
		void value;
		resize();
	});

	function submit() {
		if (!ready || busy) return;
		onsend(value.trim(), queue.ids);
		value = '';
		queue.clear();
	}

	function keydown(event: KeyboardEvent) {
		if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
			event.preventDefault();
			submit();
		}
	}

	function resize() {
		requestAnimationFrame(() => {
			if (!area) return;
			area.style.height = 'auto';
			area.style.height = Math.min(area.scrollHeight, 260) + 'px';
		});
	}

	function drop(event: DragEvent) {
		event.preventDefault();
		dragging = false;
		if (event.dataTransfer?.files.length) queue.add(event.dataTransfer.files, chatId);
	}

	function paste(event: ClipboardEvent) {
		const files = Array.from(event.clipboardData?.files ?? []);
		if (files.length) {
			event.preventDefault();
			queue.add(files, chatId);
		}
	}
</script>

<div class="composer-wrap">
	<div class="composer" class:dragging role="region" aria-label={t('Message input')}
		ondragover={(e) => { e.preventDefault(); dragging = true; }} ondragleave={() => (dragging = false)} ondrop={drop}>
		{#if queue.items.length}
			<div class="files">
				{#each queue.items as item (item.key)}
					<span class="chip" class:error={item.error}>
						<span class="chip-icon">
							{#if !item.file && !item.error}<LoaderCircle size={15} class="spin" />
							{:else if item.error}<TriangleAlert size={15} />
							{:else}<FileText size={15} />{/if}
						</span>
						<span class="chip-name">{item.name}</span>
						<button class="x" onclick={() => queue.remove(item.key)} aria-label={t('Remove')}><X size={13} /></button>
					</span>
				{/each}
			</div>
		{/if}
		<textarea bind:this={area} bind:value rows="1" {placeholder} onkeydown={keydown} onpaste={paste}></textarea>
		<div class="bar">
			<button class="icon" title={t('Attach files')} onclick={() => picker?.click()}><Paperclip size={18} /></button>
			<input type="file" multiple hidden bind:this={picker}
				onchange={(e) => { const t = e.target as HTMLInputElement; if (t.files) queue.add(t.files, chatId); t.value = ''; }} />
			<span class="grow"></span>
			{#if busy}
				<button class="send stop" title={t('Stop')} onclick={onstop} disabled={stopping}>
					{#if stopping}<LoaderCircle size={16} class="spin" />{:else}<Square size={13} fill="currentColor" />{/if}
				</button>
			{:else}
				<button class="send" title={t('Send')} disabled={!ready} onclick={submit}><ArrowUp size={18} /></button>
			{/if}
		</div>
		{#if dragging}<div class="drop">{t('Drop files to attach')}</div>{/if}
	</div>
	{#if disclaimer}<p class="disclaimer">{disclaimer}</p>{/if}
</div>

<style>
	.composer-wrap { width: 100%; }
	.composer { position: relative; border: 1px solid var(--border); border-radius: 26px; padding: 0.55rem 0.6rem 0.5rem 0.75rem; background: var(--background); box-shadow: var(--shadow); transition: border-color 0.15s, box-shadow 0.15s; }
	.composer:focus-within { border-color: color-mix(in srgb, var(--primary) 45%, var(--border)); }
	textarea { display: block; border: none; resize: none; padding: 0.4rem 0.4rem; max-height: 260px; background: transparent; font-size: 0.98rem; line-height: 1.55; box-shadow: none !important; }
	.bar { display: flex; align-items: center; gap: 0.25rem; }
	.send { width: 34px; height: 34px; border-radius: 50%; padding: 0; border: none; background: var(--text); color: var(--background); }
	.send:hover:not(:disabled) { background: var(--text); opacity: 0.85; }
	.send:disabled { background: var(--surface-2); color: var(--muted); opacity: 1; }
	.send.stop { background: var(--text); color: var(--background); }
	.files { display: flex; flex-wrap: wrap; gap: 0.4rem; padding: 0.15rem 0.2rem 0.45rem; }
	.chip { display: inline-flex; align-items: center; gap: 0.45rem; font-size: 0.8rem; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 0.35rem 0.35rem 0.35rem 0.5rem; max-width: 240px; }
	.chip.error { border-color: var(--danger); color: var(--danger); }
	.chip-icon { display: inline-flex; color: var(--primary); }
	.chip-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.x { padding: 0.15rem; border: none; background: transparent; border-radius: 6px; color: var(--muted); }
	.drop { position: absolute; inset: 0; border-radius: 26px; border: 2px dashed var(--primary); background: color-mix(in srgb, var(--primary) 8%, var(--background)); display: grid; place-items: center; font-weight: 500; color: var(--primary); }
	.disclaimer { text-align: center; font-size: 0.75rem; color: var(--muted); margin: 0.5rem 0 0; }
</style>
