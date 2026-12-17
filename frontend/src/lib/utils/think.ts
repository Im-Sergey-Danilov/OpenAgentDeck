// Splits inline <think>…</think> reasoning (Qwen, DeepSeek style) from the visible answer.

export interface ThinkSplit {
	thinking: string;
	answer: string;
	open: boolean;
}

export function splitThinking(content: string): ThinkSplit {
	const start = content.indexOf('<think>');
	if (start === -1) return { thinking: '', answer: content, open: false };
	const end = content.indexOf('</think>', start);
	if (end === -1) return { thinking: content.slice(start + 7), answer: content.slice(0, start), open: true };
	return {
		thinking: content.slice(start + 7, end).trim(),
		answer: (content.slice(0, start) + content.slice(end + 8)).trim(),
		open: false
	};
}
