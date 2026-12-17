<!-- Sandbox terminal: remembers the working directory, keeps focus, has command history and clear. -->
<script lang="ts">
	import { tick } from 'svelte';
	import { api } from '$lib/api/client';

	let { onchange }: { onchange?: () => void } = $props();

	interface Line { cwd: string; command: string; output: string; exit: number | null; }
	const INTERACTIVE = /^\s*(sudo\s+)?(vi|vim|nvim|nano|emacs|htop|top|watch|ssh|tmux|screen|less|more|man)(\s|$)/;
	const HINTS: Record<string, string> = {
		edit: 'Full-screen editors need an interactive terminal. Use the assistant or: cat > file.txt <<\'EOF\' … EOF, or sed -i.',
		top: 'Use "ps aux" or "top -b -n 1" instead.',
		pager: 'Output is shown in full here; use the command without the pager (e.g. cat file).'
	};

	let lines = $state<Line[]>([]);
	let cwd = $state('/workspace');
	let command = $state('');
	let running = $state(false);
	let history: string[] = [];
	let historyIndex = -1;
	let screen = $state<HTMLDivElement>();
	let input = $state<HTMLInputElement>();

	const prompt = $derived(cwd.replace(/^\/workspace/, '~'));

	async function scroll() {
		await tick();
		if (screen) screen.scrollTop = screen.scrollHeight;
		input?.focus();
	}

	function hintFor(text: string): string | null {
		const match = text.match(INTERACTIVE);
		if (!match) return null;
		const name = match[2];
		if (name === 'top' && /-b/.test(text)) return null;
		if (['vi', 'vim', 'nvim', 'nano', 'emacs'].includes(name)) return HINTS.edit;
		if (['htop', 'top', 'watch'].includes(name)) return HINTS.top;
		if (['less', 'more', 'man'].includes(name)) return HINTS.pager;
		return 'Interactive programs are not supported in this terminal.';
	}

	async function run(event: SubmitEvent) {
		event.preventDefault();
		const text = command.trim();
		if (running) return;
		command = '';
		historyIndex = -1;
		if (!text) {
			lines.push({ cwd, command: '', output: '', exit: 0 });
			return scroll();
		}
		if (history.at(-1) !== text) history.push(text);
		if (text === 'clear' || text === 'cls') {
			lines = [];
			return scroll();
		}
		const hint = hintFor(text);
		if (hint) {
			lines.push({ cwd, command: text, output: hint, exit: 1 });
			return scroll();
		}
		lines.push({ cwd, command: text, output: '', exit: null });
		running = true;
		await scroll();
		try {
			const r = await api.post<{ exit_code: number; output: string; timed_out: boolean; cwd: string }>('/api/sandbox/exec', { command: text, cwd });
			lines[lines.length - 1].output = r.output + (r.timed_out ? '\n[timed out]' : '');
			lines[lines.length - 1].exit = r.exit_code;
			cwd = r.cwd;
		} catch (e) {
			lines[lines.length - 1].output = (e as Error).message;
			lines[lines.length - 1].exit = -1;
		} finally {
			running = false;
			onchange?.();
			await scroll();
		}
	}

	function keydown(event: KeyboardEvent) {
		if (event.key === 'ArrowUp' && history.length) {
			event.preventDefault();
			historyIndex = historyIndex === -1 ? history.length - 1 : Math.max(0, historyIndex - 1);
			command = history[historyIndex];
		} else if (event.key === 'ArrowDown' && historyIndex !== -1) {
			event.preventDefault();
			historyIndex = historyIndex + 1 >= history.length ? -1 : historyIndex + 1;
			command = historyIndex === -1 ? '' : history[historyIndex];
		} else if (event.key === 'l' && event.ctrlKey) {
			event.preventDefault();
			lines = [];
		}
	}

	$effect(() => {
		input?.focus();
	});
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="screen" bind:this={screen} onclick={() => { if (!window.getSelection()?.toString()) input?.focus(); }}>
	<div class="hint">Private Linux sandbox · <code>~</code> is your workspace · ↑/↓ history · <code>clear</code> or Ctrl+L to clear</div>
	{#each lines as line, i (i)}
		<div class="cmd"><span class="prompt">sandbox:{line.cwd.replace(/^\/workspace/, '~')}$</span> {line.command}</div>
		{#if line.exit === null}<div class="busy">running…</div>
		{:else if line.output}<pre class:fail={line.exit !== 0}>{line.output}</pre>{/if}
	{/each}
	<form onsubmit={run} class="input-line">
		<span class="prompt">sandbox:{prompt}$</span>
		<input bind:this={input} bind:value={command} onkeydown={keydown} autocomplete="off" spellcheck="false"
			autocapitalize="off" aria-label="Command" />
	</form>
</div>

<style>
	.screen { background: #0b0d14; color: #d4d7e0; font-family: var(--mono); font-size: 0.83rem; padding: 1rem; height: 46vh; overflow: auto; cursor: text; line-height: 1.5; }
	.hint { color: #7c8191; margin-bottom: 0.6rem; }
	.hint code { color: #a5b4fc; }
	.cmd { white-space: pre-wrap; word-break: break-all; }
	pre { margin: 0 0 0.35rem; white-space: pre-wrap; word-break: break-word; font-family: inherit; }
	pre.fail { color: #fca5a5; }
	.busy { color: #7c8191; font-style: italic; }
	.prompt { color: #34d399; white-space: nowrap; }
	.input-line { display: flex; align-items: center; gap: 0.5rem; }
	.input-line input { flex: 1; background: transparent; border: none; color: inherit; font-family: inherit; font-size: inherit; padding: 0; box-shadow: none !important; caret-color: #34d399; }
</style>
