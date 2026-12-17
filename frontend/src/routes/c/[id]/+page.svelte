<!-- An existing chat. -->
<script lang="ts">
	import { page } from '$app/state';
	import ChatView from '$lib/components/ChatView.svelte';
</script>

<ChatView chatId={page.params.id ?? null} />
