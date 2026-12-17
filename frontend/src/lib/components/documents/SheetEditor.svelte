<!-- Spreadsheet grid editor with multiple sheets; formulas are kept as text and evaluated on export. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import type { Sheet } from '$lib/api/types';

	let { sheets = $bindable(), onchange }: { sheets: Sheet[]; onchange: () => void } = $props();
	let active = $state(0);
	const sheet = $derived(sheets[Math.min(active, sheets.length - 1)]);
	const columns = $derived(Math.max(1, ...sheet.rows.map((r) => r.length)));

	function letter(index: number) {
		let name = '';
		for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) name = String.fromCharCode(65 + ((n - 1) % 26)) + name;
		return name;
	}

	function setCell(r: number, c: number, value: string) {
		while (sheet.rows[r].length <= c) sheet.rows[r].push('');
		sheet.rows[r][c] = value;
		onchange();
	}

	function addRow() {
		sheet.rows.push(Array(columns).fill(''));
		onchange();
	}

	function addColumn() {
		for (const row of sheet.rows) while (row.length <= columns) row.push('');
		onchange();
	}

	function removeRow(r: number) {
		sheet.rows.splice(r, 1);
		if (!sheet.rows.length) sheet.rows.push(['']);
		onchange();
	}

	function addSheet() {
		sheets.push({ name: `Sheet${sheets.length + 1}`, rows: [['']] });
		active = sheets.length - 1;
		onchange();
	}

	function rename() {
		const name = prompt('Sheet name', sheet.name);
		if (name) {
			sheet.name = name;
			onchange();
		}
	}
</script>

<div class="toolbar row">
	<button class="ghost small" onclick={addRow}>{t('＋ Row')}</button>
	<button class="ghost small" onclick={addColumn}>{t('＋ Column')}</button>
	<span class="grow"></span>
	<span class="small muted">{t('Cells starting with = are formulas')}</span>
</div>
<div class="grid">
	<table>
		<thead>
			<tr><th></th>{#each Array(columns) as _, c (c)}<th>{letter(c)}</th>{/each}<th></th></tr>
		</thead>
		<tbody>
			{#each sheet.rows as row, r (r)}
				<tr>
					<th>{r + 1}</th>
					{#each Array(columns) as _, c (c)}
						<td><input value={row[c] ?? ''} oninput={(e) => setCell(r, c, (e.target as HTMLInputElement).value)} /></td>
					{/each}
					<td><button class="ghost tiny" title={t('Delete row')} onclick={() => removeRow(r)}>✕</button></td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
<div class="tabs row">
	{#each sheets as s, i (i)}
		<button class="ghost small" class:active={i === active} onclick={() => (active = i)} ondblclick={rename}>{s.name}</button>
	{/each}
	<button class="ghost small" onclick={addSheet}>＋</button>
</div>

<style>
	.toolbar { padding: 0.35rem 0.5rem; border-bottom: 1px solid var(--border); }
	.grid { flex: 1; overflow: auto; }
	table { border-collapse: collapse; width: max-content; }
	th { background: var(--surface); font-size: 0.75rem; text-align: center; min-width: 32px; padding: 0.2rem; border: 1px solid var(--border); position: sticky; top: 0; }
	td { padding: 0; border: 1px solid var(--border); }
	td input { border: none; border-radius: 0; min-width: 110px; padding: 0.3rem 0.4rem; font-size: 0.85rem; }
	td input:focus { outline: 2px solid var(--primary); outline-offset: -2px; }
	.tiny { padding: 0 0.3rem; font-size: 0.7rem; }
	.tabs { border-top: 1px solid var(--border); padding: 0.25rem 0.5rem; gap: 2px; overflow-x: auto; }
	.tabs button.active { background: var(--surface); font-weight: 600; }
</style>
