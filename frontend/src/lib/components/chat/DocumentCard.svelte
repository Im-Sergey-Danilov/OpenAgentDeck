<!-- Card linking to a document produced in the chat; opens it in the side-by-side editor. -->
<script lang="ts">
	import { FileText, Presentation, Sheet } from '@lucide/svelte';
	import type { DocumentInfo } from '$lib/api/types';

	let { document, onopen }: { document: DocumentInfo; onopen: () => void } = $props();
	const Icon = $derived(document.kind === 'sheet' ? Sheet : document.kind === 'slides' ? Presentation : FileText);
</script>

<button class="doc" onclick={onopen}>
	<span class="icon {document.kind}"><Icon size={20} /></span>
	<span class="text"><strong>{document.title}</strong><span class="muted small">{document.format.toUpperCase()} · v{document.version} · Open in editor</span></span>
</button>

<style>
	.doc { justify-content: flex-start; gap: 0.75rem; padding: 0.6rem 1rem 0.6rem 0.6rem; border-radius: 14px; max-width: 380px; text-align: left; box-shadow: var(--shadow-sm); }
	.icon { width: 40px; height: 40px; border-radius: 10px; display: grid; place-items: center; color: #fff; background: #2563eb; flex-shrink: 0; }
	.icon.sheet { background: #16a34a; }
	.icon.slides { background: #ea580c; }
	.text { display: flex; flex-direction: column; min-width: 0; }
	.text strong { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
