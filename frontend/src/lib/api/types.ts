// Shared API data types mirroring backend DTOs.

export type Role = 'pending' | 'user' | 'power_user' | 'admin';

export interface User {
	id: string;
	email: string;
	name: string;
	role: Role;
	is_superadmin: boolean;
	created_at: string;
	last_seen_at: string | null;
	preferences?: { default_model?: string | null; language?: string | null };
}

export interface Chat {
	id: string;
	owner_id: string;
	mode: 'chat' | 'creative';
	title: string;
	model: string | null;
	auto_approve: boolean;
	pinned: boolean;
	archived: boolean;
	has_summary: boolean;
	created_at: string;
	updated_at: string;
}

export interface ToolCall {
	id: string;
	type: 'function';
	function: { name: string; arguments: string };
}

export interface Message {
	id: string;
	seq: number;
	role: 'user' | 'assistant' | 'tool' | 'system';
	author_id: string | null;
	content: string;
	tool_calls: ToolCall[] | null;
	tool_call_id: string | null;
	name: string | null;
	model: string | null;
	status: 'done' | 'running' | 'waiting' | 'error' | 'cancelled';
	run_id: string | null;
	prompt_tokens: number;
	completion_tokens: number;
	attachments: string[] | null;
	reasoning: string | null;
	created_at: string;
}

export interface FileInfo {
	id: string;
	filename: string;
	mime: string;
	size: number;
	chat_id: string | null;
	owner_id: string;
	created_at: string;
}

export type DocumentKind = 'text' | 'sheet' | 'slides';

export interface Sheet {
	name: string;
	rows: string[][];
}

export interface Slide {
	title: string;
	bullets: string[];
	notes: string;
}

export interface DocumentInfo {
	id: string;
	chat_id?: string;
	title: string;
	kind: DocumentKind;
	format: string;
	content: { markdown?: string; sheets?: Sheet[]; slides?: Slide[] };
	version: number;
	last_editor: string;
	updated_at?: string;
}

export interface Member {
	id: string;
	name: string;
	email: string;
}

export interface Task {
	id: string;
	chat_id: string;
	status: 'interview' | 'accepted' | 'running' | 'done' | 'failed';
	brief: string;
	result: string;
	plan: { title: string; status: 'pending' | 'in_progress' | 'done' | 'skipped'; note?: string }[];
	created_at: string;
	finished_at: string | null;
}

export interface ModelInfo {
	id: string;
	name: string;
	description: string;
	provider: string;
	owned_by: string;
}

export interface Theme {
	logo_url: string;
	primary: string;
	background: string;
	surface: string;
	sidebar: string;
	text: string;
	muted: string;
	border: string;
	radius: string;
	font: string;
	default_mode: 'system' | 'light' | 'dark';
	custom_css: string;
}

export interface Branding {
	tagline: string;
	logo_url: string;
	logo_dark_url: string;
	favicon_url: string;
	assistant_name: string;
	assistant_avatar_url: string;
	welcome_title: string;
	welcome_subtitle: string;
	login_title: string;
	login_subtitle: string;
	login_image_url: string;
	composer_disclaimer: string;
	footer_text: string;
	support_url: string;
}

export interface PublicConfig {
	general: { app_name: string; signup_enabled: boolean; suggestions: string[]; default_language?: string };
	branding: Branding;
	auth: { oidc_enabled: boolean; oidc_name: string; password_login: boolean };
	features: { creative: boolean; telegram: boolean };
	theme: Theme;
	first_run: boolean;
}

export interface Announcement {
	id: string;
	title: string;
	body: string;
	level: 'info' | 'warning' | 'success' | 'error';
	active: boolean;
	expires_at: string | null;
	created_at: string;
}

export interface CredentialField {
	key: string;
	label: string;
	secret: boolean;
	required: boolean;
	help: string;
	default: string;
}

export interface Integration {
	id: string;
	name: string;
	kind: string;
	title: string;
	description: string;
	base_url: string;
	credential_fields: CredentialField[];
	configured: boolean;
	managed: boolean;
	credential_help: string;
}

export interface ApprovalRequest {
	message_id: string;
	call_id: string;
	tool: string;
	source: string;
	arguments: string;
}

export interface RunEvent {
	type: string;
	message?: Message;
	message_id?: string;
	content?: string;
	text?: string;
	error?: string;
	call_id?: string;
	tool?: string;
	source?: string;
	arguments?: string;
	decision?: string;
	document?: DocumentInfo;
	status?: string;
	plan?: Task['plan'];
	name?: string;
	label?: string;
}
