// Svelte action that trims an input's value when the user pastes or leaves the field.

export function trimOnBlur(node: HTMLInputElement | HTMLTextAreaElement) {
	const trim = () => {
		const trimmed = node.value.trim();
		if (trimmed !== node.value) {
			node.value = trimmed;
			node.dispatchEvent(new Event('input', { bubbles: true }));
		}
	};
	const paste = () => setTimeout(trim, 0);
	node.addEventListener('blur', trim);
	node.addEventListener('paste', paste);
	return {
		destroy() {
			node.removeEventListener('blur', trim);
			node.removeEventListener('paste', paste);
		}
	};
}
