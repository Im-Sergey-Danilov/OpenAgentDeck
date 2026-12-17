// Layout state: sidebar visibility (persisted on desktop, overlay on small screens).

class UiState {
	sidebarOpen = $state(localStorage.getItem('aui.sidebar') !== 'closed' && window.innerWidth > 900);
	mobile = $state(window.innerWidth <= 900);

	constructor() {
		window.addEventListener('resize', () => (this.mobile = window.innerWidth <= 900));
	}

	toggleSidebar() {
		this.sidebarOpen = !this.sidebarOpen;
		if (!this.mobile) localStorage.setItem('aui.sidebar', this.sidebarOpen ? 'open' : 'closed');
	}

	closeOnMobile() {
		if (this.mobile) this.sidebarOpen = false;
	}
}

export const ui = new UiState();
