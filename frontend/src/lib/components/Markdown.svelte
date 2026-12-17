<!-- Renders sanitised markdown with syntax-highlighted code blocks and copy buttons. -->
<script lang="ts">
	import DOMPurify from 'dompurify';
	import hljs from 'highlight.js/lib/common';
	import { Marked } from 'marked';

	let { source }: { source: string } = $props();

	const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
	const marked = new Marked({
		breaks: true,
		gfm: true,
		renderer: {
			code({ text, lang }) {
				const language = (lang || '').split(/\s/)[0];
				const highlighted = language && hljs.getLanguage(language)
					? hljs.highlight(text, { language }).value
					: hljs.highlightAuto(text).value;
				return `<div class="codeblock"><div class="codeblock-head"><span>${escape(language || 'code')}</span>` +
					`<button type="button" data-copy>Copy</button></div><pre><code class="hljs">${highlighted}</code></pre></div>`;
			},
			link({ href, text }) {
				return `<a href="${escape(href)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
			}
		}
	});

	const html = $derived(DOMPurify.sanitize(marked.parse(source ?? '', { async: false }) as string, { ADD_ATTR: ['target', 'data-copy'] }));

	function click(event: MouseEvent) {
		const button = (event.target as HTMLElement).closest('[data-copy]') as HTMLButtonElement | null;
		if (!button) return;
		const code = button.closest('.codeblock')?.querySelector('code')?.textContent ?? '';
		navigator.clipboard.writeText(code);
		button.textContent = 'Copied';
		setTimeout(() => (button.textContent = 'Copy'), 1500);
	}
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="prose" onclick={click}>{@html html}</div>
