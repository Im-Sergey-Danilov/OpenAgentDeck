<!-- Presentation outline editor: slide titles, bullet points and speaker notes. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import type { Slide } from '$lib/api/types';

	let { slides = $bindable(), onchange }: { slides: Slide[]; onchange: () => void } = $props();

	function add(index: number) {
		slides.splice(index + 1, 0, { title: '', bullets: [], notes: '' });
		onchange();
	}

	function remove(index: number) {
		slides.splice(index, 1);
		onchange();
	}

	function move(index: number, delta: number) {
		const target = index + delta;
		if (target < 0 || target >= slides.length) return;
		[slides[index], slides[target]] = [slides[target], slides[index]];
		onchange();
	}
</script>

<div class="slides">
	{#each slides as slide, i (i)}
		<div class="slide card stack">
			<div class="row">
				<span class="badge">{i + 1}</span>
				<input class="title" placeholder={t('Slide title')} bind:value={slide.title} oninput={onchange} />
				<button class="ghost small" title={t('Move up')} onclick={() => move(i, -1)}>↑</button>
				<button class="ghost small" title={t('Move down')} onclick={() => move(i, 1)}>↓</button>
				<button class="ghost small danger" title={t('Delete slide')} onclick={() => remove(i)}>✕</button>
			</div>
			<textarea rows="4" placeholder={t('One bullet point per line')} value={slide.bullets.join('\n')}
				oninput={(e) => { slide.bullets = (e.target as HTMLTextAreaElement).value.split('\n'); onchange(); }}></textarea>
			<input class="small" placeholder={t('Speaker notes')} bind:value={slide.notes} oninput={onchange} />
			<div><button class="ghost small" onclick={() => add(i)}>{t('＋ Slide after')}</button></div>
		</div>
	{:else}
		<button onclick={() => add(-1)}>{t('＋ Add slide')}</button>
	{/each}
</div>

<style>
	.slides { flex: 1; overflow-y: auto; padding: 1rem; display: flex; flex-direction: column; gap: 0.75rem; background: var(--surface); }
	.slide { gap: 0.5rem; }
	.title { font-weight: 600; font-size: 1.05rem; }
	textarea { resize: vertical; }
</style>
