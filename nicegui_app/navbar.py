"""
NiceGUI App Navigation Bar
Navigation bar component with buttons and status indicators.
All buttons now open floating, resizable cards instead of modal dialogs.
"""
from datetime import datetime

from nicegui import ui
from logger import get_logger
from . import get_app_instance

logger = get_logger()


def create_navbar(panels_grid=None, card_initializers=None):
    """
    Create navigation bar with status indicators and card initialization buttons.
    
    Args:
        panels_grid: The container where cards will be added.
        card_initializers: Dict with card initialization functions {'plot': func, 'upload': func, 'storage': func}.
    """
    # Track initialized cards
    initialized_cards = {}
    
    def initialize_card(card_type):
        """Initialize a card if not already initialized."""
        if card_type in initialized_cards:
            # Card already exists, scroll to it
            js_code = f'''
            (function() {{
                const card = document.querySelector('[data-section="{card_type}"]');
                const panel = card?.closest('.flexi-panel');
                if (panel) {{
                    panel.scrollIntoView({{behavior: "smooth", block: "center"}});
                    panel.style.boxShadow = '0 0 25px rgba(16, 185, 129, 0.9)';
                    setTimeout(() => {{
                        panel.style.boxShadow = '';
                    }}, 2500);
                }}
            }})();
            '''
            ui.run_javascript(js_code)
            ui.notify(f"{card_type.title()} card already open", type="info")
            return
        
        if card_initializers and card_type in card_initializers:
            try:
                card_initializers[card_type]()
                initialized_cards[card_type] = True
                ui.notify(f"{card_type.title()} card initialized", type="positive")
                
                # Scroll to the new card after a short delay
                ui.timer(0.5, lambda: ui.run_javascript(f'''
                    const card = document.querySelector('[data-section="{card_type}"]');
                    const panel = card?.closest('.flexi-panel');
                    if (panel) {{
                        panel.scrollIntoView({{behavior: "smooth", block: "center"}});
                    }}
                '''), once=True)
            except Exception as e:
                logger.error(f"Error initializing {card_type} card: {e}", exc_info=True)
                ui.notify(f"Error initializing {card_type} card: {str(e)}", type="negative")
        else:
            ui.notify(f"Card initializer not available for {card_type}", type="warning")
    
    with ui.header(fixed=True).classes("bg-blue-800 text-white p-4 shadow-lg").props('data-navbar="true"'):
        with ui.row().classes("w-full items-center justify-between").props('data-section="navbar-left"'):
            # Left: Logo/Brand and Functional buttons
            with ui.row().classes("gap-4 items-center"):
                # Brand/Logo image - click to refresh dashboard
                logo_icon = ui.image("/static/VS.png").classes("w-8 h-8 cursor-pointer hover:scale-110 transition-transform")
                logo_label = ui.label("VARIOSYNC").classes("text-xl font-bold cursor-pointer hover:text-blue-200")
                
                def refresh_dashboard():
                    """Refresh the entire dashboard."""
                    ui.notify("Refreshing dashboard...", type="info")
                    # Trigger page reload via JavaScript
                    ui.run_javascript('window.location.reload()')
                
                logo_icon.on("click", refresh_dashboard)
                logo_label.on("click", refresh_dashboard)
                
                # Functional buttons - all open floating, resizable cards
                with ui.row().classes("gap-2"):
                    # User Management - floating card
                    def init_user_info():
                        initialize_card('user_info')
                    ui.button(icon="person", on_click=init_user_info).tooltip("👤 User Info")

                    # Download - floating card
                    def init_download():
                        initialize_card('download')
                    ui.button(icon="download", on_click=init_download).tooltip("⬇️ Download from API")

                    # Live Sync Metrics - floating card
                    def init_live_sync_metrics():
                        initialize_card('plot')
                    ui.button(icon="bar_chart", on_click=init_live_sync_metrics).tooltip("📊 Live Sync Metrics")

                    # Upload - floating card
                    def init_upload():
                        initialize_card('upload')
                    ui.button(icon="upload", on_click=init_upload).tooltip("📤 Upload & Process Files")

                    # Storage - floating card
                    def init_storage():
                        initialize_card('storage')
                    ui.button(icon="storage", on_click=init_storage).tooltip("💾 Storage Browser")

                    # Conversion - floating card
                    def init_conversion():
                        initialize_card('conversion')
                    ui.button(icon="transform", on_click=init_conversion).tooltip("🔄 Convert & Clean Data")

                    # API Keys - floating card
                    def init_api_keys():
                        initialize_card('api_keys')
                    ui.button(icon="vpn_key", on_click=init_api_keys).tooltip("🔑 API Keys")

                    # Search - floating card
                    def init_search():
                        initialize_card('search')
                    ui.button(icon="search", on_click=init_search).tooltip("🔍 Search")

                    # Payment - floating card
                    def init_payment():
                        initialize_card('payment')
                    ui.button(icon="credit_card", on_click=init_payment).tooltip("💳 Payment & Billing")

                    # Settings - floating card
                    def init_settings():
                        initialize_card('settings')
                    ui.button(icon="settings", on_click=init_settings).tooltip("⚙️ Settings")
            
            # Center: Status indicators
            with ui.row().classes("gap-4 items-center flex-1 justify-center").props('data-section="navbar-center"'):
                ui.badge("33 file formats", color="info")
                with ui.row().classes("items-center gap-2"):
                    ui.icon("circle", color="green", size="sm")
                    ui.label("running")
                ui.badge("DB: available", color="success")
                ui.icon("description")
            
            # Right: Theme and usage
            with ui.row().classes("gap-4 items-center").props('data-section="navbar-right"'):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("palette")
                    ui.label("Dark")
                with ui.row().classes("items-center gap-2"):
                    ui.icon("schedule")
                    ui.label(f"{datetime.now().strftime('%H:%M')} 21s ago")
                with ui.row().classes("items-center gap-2"):
                    ui.icon("timer")
                    ui.label("Used: 0.47h")
