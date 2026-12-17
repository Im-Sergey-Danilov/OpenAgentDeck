// Human-readable labels for tool calls, mirroring the server's activity labels.
import { t } from '$lib/i18n/i18n.svelte';

const FIXED: Record<string, string> = {
	run_command: 'Ran a command in the sandbox',
	share_workspace_file: 'Shared a file from the workspace',
	list_chat_files: "Looked at the chat's files",
	memory_overview: 'Checked what is in memory',
	start_task: 'Prepared the task brief',
	update_plan: 'Updated the plan',
	forget: 'Removed a note',
	read_document: 'Read the document',
	read_file: 'Read the file',
	update_document: 'Edited the document',
	open_file_as_document: 'Opened the file in the editor'
};

function short(value: unknown, limit = 60) {
	const text = String(value ?? '').replace(/\s+/g, ' ').trim();
	return text.length <= limit ? text : text.slice(0, limit - 1) + '…';
}

export function toolLabel(name: string, rawArgs: string | undefined): string {
	let args: Record<string, unknown> = {};
	try {
		args = JSON.parse(rawArgs || '{}');
	} catch {
		/* partial */
	}
	if (FIXED[name]) return t(FIXED[name]);
	if (name === 'web_search') return t('Searched the web for “{q}”', { q: short(args.query) });
	if (name === 'fetch_url') {
		try {
			return t('Read {host}', { host: new URL(String(args.url)).hostname });
		} catch {
			return t('Read a web page');
		}
	}
	if (name === 'create_document') return t('Wrote document “{title}”', { title: short(args.title, 40) });
	if (name === 'remember') return t('Noted “{note}”', { note: short(args.note, 50) });
	if (name === 'knowledge_search') return t('Searched the knowledge base for “{q}”', { q: short(args.query) });
	if (name === 'memory_search') return args.query || args.sender ? t('Searched memory for “{q}”', { q: short(args.query || args.sender) }) : t('Searched memory');
	if (name.includes('__')) {
		const [system, operation] = name.split('__');
		return `${system.replace(/_/g, ' ')}: ${operation.replace(/_/g, ' ')}`;
	}
	return name.replace(/_/g, ' ');
}

export function toolIcon(name: string): 'globe' | 'file' | 'terminal' | 'brain' | 'plug' | 'list' {
	if (name === 'web_search' || name === 'fetch_url') return 'globe';
	if (name.includes('document') || name.includes('file')) return 'file';
	if (name === 'run_command') return 'terminal';
	if (name.startsWith('memory')) return 'brain';
	if (name === 'update_plan' || name === 'start_task') return 'list';
	return 'plug';
}
