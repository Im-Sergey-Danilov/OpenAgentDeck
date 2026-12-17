// Field descriptors for the admin settings sections.

export interface FieldSpec {
	key: string;
	label: string;
	type: 'text' | 'textarea' | 'number' | 'bool' | 'select' | 'color' | 'model' | 'secret' | 'lines' | 'models';
	options?: string[];
	help?: string;
}

export const SECTIONS: Record<string, { title: string; fields: FieldSpec[] }> = {
	general: {
		title: 'General',
		fields: [
			{ key: 'app_name', label: 'Application name', type: 'text' },
			{ key: 'signup_enabled', label: 'Allow sign-up', type: 'bool' },
			{ key: 'default_language', label: 'Interface language (users can change it; auto = browser language)', type: 'select', options: ['auto', 'en', 'de'] },
			{ key: 'default_role', label: 'Role for new accounts', type: 'select', options: ['pending', 'user', 'power_user'] },
			{ key: 'suggestions', label: 'Prompt suggestions on the empty chat screen (one per line)', type: 'lines' }
		]
	},
	agent: {
		title: 'Agent',
		fields: [
			{ key: 'system_prompt', label: 'System prompt', type: 'textarea', help: 'Placeholders: {name}, {first_name}, {email}, {role}, {app}, {assistant}, {date}, {time}, {weekday}' },
			{ key: 'default_model', label: 'Default model for everybody', type: 'model' },
			{ key: 'users_choose_model', label: 'Users may choose another model (off: everyone uses the default model; admins can always choose)', type: 'bool' },
			{ key: 'new_models_public', label: 'Newly discovered models are public (otherwise private until you publish them under Models)', type: 'bool' },
			{ key: 'task_model', label: 'Model for titles and summaries', type: 'model' },
			{ key: 'max_steps', label: 'Maximum tool steps per answer', type: 'number' },
			{ key: 'clarify_complex_tasks', label: 'Ask clarifying questions and present a plan for complex tasks', type: 'bool' }
		]
	},
	sandbox: {
		title: 'Sandbox',
		fields: [
			{ key: 'enabled', label: 'Enable sandbox (terminal and run_command tool)', type: 'bool' },
			{ key: 'min_role', label: 'Minimum role', type: 'select', options: ['user', 'power_user', 'admin'] },
			{ key: 'network', label: 'Allow network access inside the sandbox', type: 'bool' },
			{ key: 'timeout_seconds', label: 'Timeout (seconds)', type: 'number' },
			{ key: 'memory_mb', label: 'Memory limit (MB)', type: 'number' },
			{ key: 'workspace_quota_mb', label: 'Workspace size per user (MB)', type: 'number' },
			{ key: 'terminal_for_users', label: 'Show the terminal in Workspace to users (admins always see it)', type: 'bool' }
		]
	},
	compression: {
		title: 'Context',
		fields: [
			{ key: 'auto', label: 'Compress automatically when the context gets large', type: 'bool' },
			{ key: 'threshold_tokens', label: 'Compression threshold (tokens)', type: 'number' },
			{ key: 'keep_last', label: 'Messages kept verbatim', type: 'number' }
		]
	},
	admin: {
		title: 'Privacy',
		fields: [{ key: 'chat_access', label: 'Admins may read user chats', type: 'bool' }]
	},
	files: {
		title: 'Files',
		fields: [
			{ key: 'max_upload_mb', label: 'Maximum upload size (MB)', type: 'number' },
			{ key: 'max_chars_in_context', label: 'Characters of each attachment put into the prompt', type: 'number' }
		]
	},
	search: {
		title: 'Web search',
		fields: [
			{ key: 'provider', label: 'Search engine', type: 'select', options: ['duckduckgo', 'searxng', 'brave', 'tavily', 'none'], help: 'DuckDuckGo needs no key but may refuse automated searches from some servers; SearXNG is the most reliable self-hosted option.' },
			{ key: 'base_url', label: 'SearXNG URL', type: 'text', help: 'Only for SearXNG, e.g. http://searxng:8080 (JSON format must be enabled)' },
			{ key: 'api_key', label: 'API key', type: 'secret', help: 'For Brave or Tavily' },
			{ key: 'result_count', label: 'Results per search', type: 'number' },
			{ key: 'allow_private_fetch', label: 'Allow reading pages on internal/private network addresses', type: 'bool' }
		]
	},
	telegram: {
		title: 'Telegram',
		fields: [
			{ key: 'enabled', label: 'Enable Telegram bot', type: 'bool' },
			{ key: 'bot_token', label: 'Bot token (from @BotFather)', type: 'secret' },
			{ key: 'chat_enabled', label: 'Users may chat with the assistant through Telegram (otherwise notifications only)', type: 'bool' }
		]
	},
	oidc: {
		title: 'Single sign-on',
		fields: [
			{ key: 'enabled', label: 'Enable OpenID Connect (Keycloak) login', type: 'bool' },
			{ key: 'display_name', label: 'Button label', type: 'text' },
			{ key: 'issuer_url', label: 'Issuer URL', type: 'text', help: 'e.g. https://sso.example.com/realms/company — redirect URI: <this site>/api/auth/oidc/callback' },
			{ key: 'client_id', label: 'Client ID', type: 'text' },
			{ key: 'client_secret', label: 'Client secret', type: 'secret' },
			{ key: 'scopes', label: 'Scopes', type: 'text' },
			{ key: 'roles_claim', label: 'Roles claim path', type: 'text', help: 'e.g. realm_access.roles or resource_access.<client>.roles' },
			{ key: 'admin_roles', label: 'IdP roles that map to admin (comma separated)', type: 'text' },
			{ key: 'power_user_roles', label: 'IdP roles that map to power user', type: 'text' },
			{ key: 'user_roles', label: 'IdP roles that map to user', type: 'text' },
			{ key: 'default_role', label: 'Role when no mapping matches', type: 'select', options: ['pending', 'user', 'power_user'] },
			{ key: 'auto_create', label: 'Create accounts on first SSO login', type: 'bool' },
			{ key: 'password_login', label: 'Also allow email/password login (the superadmin can always log in)', type: 'bool' }
		]
	},
	memory: {
		title: 'Memory',
		fields: [
			{ key: 'enabled', label: 'Enable the memory engine', type: 'bool' },
			{ key: 'interval_minutes', label: 'Sync interval (minutes)', type: 'number' },
			{ key: 'retention_days', label: 'Keep items for (days)', type: 'number' },
			{ key: 'embedding_model', label: 'Embedding model for semantic search (optional)', type: 'model' },
			{ key: 'chat_memory', label: 'Remember chats as short digests and what each created file is for (private chats only)', type: 'bool' },
			{ key: 'recent_chats_in_prompt', label: 'Recent chat digests given to the assistant in every new chat (0 = off)', type: 'number' }
		]
	},
	knowledge: {
		title: 'Knowledge',
		fields: [
			{ key: 'enabled', label: 'Enable knowledge bases', type: 'bool' },
			{ key: 'users_can_create', label: 'Every user may create private knowledge bases (power users and admins always can)', type: 'bool' },
			{ key: 'embedding_model', label: 'Embedding model for search by meaning (empty = memory embedding model, or word search)', type: 'model' },
			{ key: 'chunk_chars', label: 'Passage size (characters)', type: 'number' },
			{ key: 'chunk_overlap', label: 'Passage overlap (characters)', type: 'number' },
			{ key: 'top_k', label: 'Passages returned per search', type: 'number' }
		]
	},
	notes: {
		title: 'Notes',
		fields: [
			{ key: 'enabled', label: 'Let the assistant keep notes about each user (never used in team chats)', type: 'bool' },
			{ key: 'auto_extract', label: 'Pick up notes automatically after each answer (users can switch it off for themselves)', type: 'bool' },
			{ key: 'max_notes', label: 'Maximum notes per user (oldest automatic notes are dropped first)', type: 'number' },
			{ key: 'prompt_chars', label: 'Characters of notes put into every chat', type: 'number' },
			{ key: 'extraction_prompt', label: 'Instructions for picking up notes (must ask for JSON {"add": [], "remove": []})', type: 'textarea' }
		]
	},
	creative: {
		title: 'Creative mode',
		fields: [
			{ key: 'enabled', label: 'Enable creative mode', type: 'bool' },
			{ key: 'max_steps', label: 'Maximum tool steps for background execution', type: 'number' },
			{ key: 'interview_prompt', label: 'Instructions for the question phase', type: 'textarea' },
			{ key: 'execution_prompt', label: 'Instructions for background execution', type: 'textarea' }
		]
	},
	theme: {
		title: 'Theme',
		fields: [
			{ key: 'default_mode', label: 'Default colour mode (users can change it)', type: 'select', options: ['system', 'light', 'dark'] },
			{ key: 'primary', label: 'Primary colour', type: 'color' },
			{ key: 'background', label: 'Background (light mode)', type: 'color' },
			{ key: 'surface', label: 'Surface', type: 'color' },
			{ key: 'sidebar', label: 'Sidebar', type: 'color' },
			{ key: 'text', label: 'Text', type: 'color' },
			{ key: 'muted', label: 'Muted text', type: 'color' },
			{ key: 'border', label: 'Borders', type: 'color' },
			{ key: 'radius', label: 'Corner radius (CSS)', type: 'text' },
			{ key: 'font', label: 'Font family (CSS)', type: 'text' },
			{ key: 'custom_css', label: 'Custom CSS', type: 'textarea', help: 'Applied for every user immediately after saving.' }
		]
	}
};
