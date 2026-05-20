import base64
import dash
from dash import dcc, html, callback, Input, Output, State, ctx
from dash.dependencies import ClientsideFunction
import dash_bootstrap_components as dbc
from flask import session, send_from_directory
import datetime
import uuid
import os
import sqlite3
from sqlalchemy import create_engine, text
import sys
import atexit
import signal
import logging
import tempfile
import json
import hashlib
import pandas as pd
from pystray import MenuItem as item
import pystray
from PIL import Image
import threading
from apps import home, dashboard, db_connection, land_bank_analysis, sales_analysis, reports_view, settings, chatbot, login, signup, profile, debtors, about, custom_analysis
from apps.auth import initialize_auth_table

# Handle PyInstaller paths early for logging
if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

# Set up logging to BOTH FILE AND CONSOLE
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),  # ✅ Console output
        logging.FileHandler(os.path.join(application_path, 'aibes_debug.log'))  # ✅ File output
    ]
)
logger = logging.getLogger(__name__)

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    
    return os.path.join(base_path, relative_path)

# Add project directory to Python path for PyInstaller compatibility
if getattr(sys, 'frozen', False):
    sys.path.insert(0, sys._MEIPASS)

# App configuration
APP_NAME = "AIBES Analytics"  

# Initializing the dash app with suppress_callback_exceptions=True
app = dash.Dash(__name__, 
                external_stylesheets=[
                    dbc.themes.BOOTSTRAP,
                    "https://use.fontawesome.com/releases/v6.0.0/css/all.css"
                ],
                suppress_callback_exceptions=True,
                server=True,
                title=APP_NAME,  
                assets_folder=resource_path('assets'),  # PyInstaller compatible assets folder
                meta_tags=[  #viewport meta tag for better mobile responsiveness
                    {"name": "viewport", "content": "width=device-width, initial-scale=1"}
                ])

# Make the server object available for gunicorn
server = app.server

if not hasattr(server, 'session_cookie_name'):
    server.session_cookie_name = 'session'
# Use filesystem sessions with temporary directory
server.config['SECRET_KEY'] = 'bati-aibes'
server.config['SESSION_TYPE'] = 'filesystem'
server.config['SESSION_FILE_DIR'] = tempfile.mkdtemp()
server.config['SESSION_PERMANENT'] = False
server.config['SESSION_USE_SIGNER'] = True
server.config['SESSION_KEY_PREFIX'] = 'aibes_'
# Import and initialize Flask-Session after config
from flask_session import Session
Session(server)

# Store active connections for cleanup
active_connections = {}

# Function to cleanup database connections on shutdown
def cleanup_connections():
    """Clean up all active database connections"""
    try:
        for user_id, conn_string in list(active_connections.items()):
            logger.info(f"Cleaning up connection for user: {user_id}")
            # Remove from active connections
            active_connections.pop(user_id, None)
        logger.info("All connections cleaned up successfully")
    except Exception as e:
        logger.error(f"Error cleaning up connections: {e}")

# Register cleanup function
atexit.register(cleanup_connections)

# Handle SIGTERM (graceful shutdown)
def signal_handler(sig, frame):
    cleanup_connections()
    logger.info("Application shutdown gracefully")
    sys.exit(0)

signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

# Serve generated reports 
@app.server.route('/generated_reports/<path:filename>')
def serve_report(filename):
    """Serve generated reports from the correct directory"""
    try:
        # Use the local disk path for generated reports
        reports_dir = os.path.abspath(r"C:\generated_reports")
        
        # Ensure directory exists
        if not os.path.exists(reports_dir):
            os.makedirs(reports_dir)
            logger.info(f"Created reports directory: {reports_dir}")
        
        # Security: Prevent directory traversal attacks
        filepath = os.path.normpath(os.path.join(reports_dir, filename))
        if not filepath.startswith(os.path.normpath(reports_dir)):
            logger.warning(f"Attempted directory traversal: {filename}")
            return {"error": "Invalid file path"}, 403
        
        # Check if file exists on disk
        if os.path.exists(filepath):
            logger.info(f"Serving report from disk: {filepath}")
            return send_from_directory(reports_dir, filename)

        logger.warning(f"Report file not found on disk: {filename}")
        return {"error": f"Report '{filename}' not found"}, 404
        
    except Exception as e:
        logger.error(f"Error serving report: {e}", exc_info=True)
        return {"error": f"Error serving report: {str(e)}"}, 500

@app.server.route('/download-report/<filename>')
def download_report(filename):
    """Download PDF report directly"""
    try:
        # Use the same path logic as ReportGenerator
        reports_dir = os.path.abspath(r"C:\generated_reports")
        
        # Ensure directory exists
        if not os.path.exists(reports_dir):
            os.makedirs(reports_dir)
        
        # Security: Prevent directory traversal attacks
        filepath = os.path.normpath(os.path.join(reports_dir, filename))
        if not filepath.startswith(os.path.normpath(reports_dir)):
            logger.warning(f"Attempted directory traversal: {filename}")
            return {"error": "Invalid file path"}, 403
        
        # Check if file exists on disk
        if os.path.exists(filepath):
            logger.info(f"Downloading report from disk: {filepath}")
            return send_from_directory(reports_dir, filename, as_attachment=True, download_name=filename)

        logger.warning(f"Download: Report not found on disk: {filename}")
        return {"error": "File not found"}, 404
        
    except Exception as e:
        logger.error(f"Error downloading report: {e}", exc_info=True)
        return {"error": "Error downloading report"}, 500

@app.server.route('/serve-logo/<path:filename>')
def serve_logo(filename):
    """Serve company logo files from the logos directory"""
    try:
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        
        logos_dir = os.path.join(base_dir, "logos")
        
        # Security: Prevent directory traversal attacks
        filepath = os.path.normpath(os.path.join(logos_dir, filename))
        if not filepath.startswith(os.path.normpath(logos_dir)):
            logger.warning(f"Attempted directory traversal for logo: {filename}")
            return {"error": "Invalid file path"}, 403
        
        logger.info(f"Serving logo from: {filepath}")
        return send_from_directory(logos_dir, filename)
    except Exception as e:
        logger.error(f"Error serving logo: {e}", exc_info=True)
        return {"error": f"Error serving logo: {str(e)}"}, 500

# Initializing the database tables function
def initialize_database_tables():
    """Initialize all required database tables"""
    try:
        settings_db_path = os.path.join(application_path, "settings.db")
        conn = sqlite3.connect(settings_db_path)
        cursor = conn.cursor()
        
        #company settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS company_settings (
                id INTEGER PRIMARY KEY,
                company_name TEXT,
                logo_path TEXT,
                logo_data BLOB,
                updated_date DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        #email settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS email_settings (
                id INTEGER PRIMARY KEY,
                smtp_server TEXT,
                smtp_port INTEGER,
                email_username TEXT,
                email_password TEXT,
                sender_email TEXT,
                sender_name TEXT,
                updated_date DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Insert default company settings if none exist
        cursor.execute("SELECT COUNT(*) FROM company_settings")
        if cursor.fetchone()[0] == 0:
            cursor.execute('''
                INSERT INTO company_settings (id, company_name) 
                VALUES (1, 'AIBES Analytics')
            ''')
        
        # Insert default email settings if none exist
        cursor.execute("SELECT COUNT(*) FROM email_settings")
        if cursor.fetchone()[0] == 0:
            cursor.execute('''
                INSERT INTO email_settings (id, smtp_server, smtp_port) 
                VALUES (1, 'smtp.gmail.com', 587)
            ''')
        
        conn.commit()
        conn.close()
        logger.info("Database tables initialized successfully")
    except Exception as e:
        logger.error(f"Error initializing database tables: {e}")

# Import apps after basic app initialization but before layout definition
try:
    from apps import home, dashboard, db_connection, land_bank_analysis, sales_analysis,  reports_view, settings, chatbot, login, signup, profile
    from apps.auth import initialize_auth_table
except Exception as e:
    logger.warning(f"Error importing apps: {e}")
    # Create mock modules for development
    class MockLayout:
        def __init__(self, err):
            self.layout = html.Div([html.H3("App not available"), html.P(f"Error: {err}")], className="p-5 text-center")
    
    home = MockLayout(e)
    dashboard = MockLayout(e)
    db_connection = MockLayout(e)
    land_bank_analysis = MockLayout(e)
    sales_analysis = MockLayout(e)
    reports_view = MockLayout(e)
    settings = MockLayout(e)
    debtors = MockLayout(e)
    chatbot = MockLayout(e)
    login = MockLayout(e)
    signup = MockLayout(e)
    profile = MockLayout(e)

# Function to get connection status for appbar
def get_connection_status_component():
    with server.app_context():
        is_connected = ('db_connection_string' in session and 
                       session['db_connection_string'] and
                       session.get('user_id'))
        
        if is_connected:
            try:
                # Add connection timeout to prevent UI hang
                conn_str = session['db_connection_string']
                if conn_str.startswith('mysql://'):
                    conn_str = conn_str.replace('mysql://', 'mysql+pymysql://')
                
                engine = create_engine(conn_str, connect_args={'connect_timeout': 10})
                logger.info(f"Attempting connection check for user {session.get('user_id')}")
                
                with engine.connect() as connection:
                    result = connection.execute(text("SELECT 1"))
                    result.fetchone()
                logger.info("Connection check successful")
                # Get database name 
                try:
                    from sqlalchemy.engine.url import make_url
                    url = make_url(session['db_connection_string'])
                    db_label = url.database or url.host
                except:
                    db_label = session['db_connection_string'].split('/')[-1]
                
                # Store active connection
                user_id = session.get('user_id', 'unknown')
                active_connections[user_id] = session['db_connection_string']
                
                return html.Div([
                    html.Span([
                        html.I(className="fas fa-check-circle text-success me-1"),
                        html.Span(f"Connected: {db_label}", className="d-none d-md-inline"),
                        html.Span("✓", className="d-md-none")
                    ], className="text-success small")
                ], className="d-flex align-items-center")
            except Exception as e:
                logger.error(f"Connection status check error: {e}")
                return html.Div([
                    html.Span([
                        html.I(className="fas fa-exclamation-triangle text-warning me-1"),
                        html.Span("Connection Lost", className="d-none d-md-inline"),
                        html.Span("⚠", className="d-md-none")
                    ], className="text-warning small")
                ], className="d-flex align-items-center")
        else:
            return html.Div([
                html.Span([
                    html.I(className="fas fa-times-circle text-danger me-1"),
                    html.Span("Not Connected", className="d-none d-md-inline"),
                    html.Span("✗", className="d-md-none")
                ], className="text-danger small")
            ], className="d-flex align-items-center")

# Function to create auth button based on connection state
def create_auth_button(is_logged_in):
    if is_logged_in:
        # Identity and Logout are now handled by the profile picture hover menu
        return None
    else:
        return dbc.ButtonGroup([
            dbc.Button([
                html.I(className="fas fa-sign-in-alt me-2"),
                "Login"
            ], href="/apps/login", color="primary", size="sm", className="btn-sm shadow-sm"),
            dbc.Button([
                html.I(className="fas fa-user-plus me-2"),
                "Sign Up"
            ], href="/apps/signup", color="success", size="sm", className="btn-sm shadow-sm")
        ], size="sm", className="gap-1")

#top appbar component - Modern and Standard Design
def create_top_appbar():
    return html.Div([

        dbc.Row([
            dbc.Col([
                html.Div([
                    html.Button([
                        html.I(className="fas fa-bars")
                    ], id="sidebar-toggle", className="btn btn-sm btn-light border-0 shadow-none me-3", 
                       style={"fontSize": "1.1rem", "backgroundColor": "transparent"}),
                    html.A([
                        html.Img(src="/assets/aibes.png", height="32px", className="me-2"),
                        html.Span(APP_NAME, className="fs-5 fw-bold", style={"color": "#092f53", "letterSpacing": "0.2px"})
                    ], href="/", className="d-flex align-items-center text-decoration-none")
                ], className="d-flex align-items-center")
            ], width="auto"),
            
            dbc.Col([], width=True),
            
            dbc.Col([
                html.Div([
                    # Connection Status
                    html.Div(id="appbar-connection-status", className="me-3 d-none d-md-block px-2 py-1 rounded", 
                             style={"backgroundColor": "#f8f9fa"}),
                    # Action Icons
                    html.Div([
                        # Global page filter toggle
                        dbc.Button(
                            html.I(className="fas fa-sliders-h"),
                            id="appbar-filter-toggle-btn",
                            color="light",
                            size="sm",
                            className="btn-sm border-0 shadow-none",
                            title="Toggle Filters",
                            style={"fontSize": "1rem", "backgroundColor": "transparent", "color": "#212529"}
                        ),
                    ], className="d-flex align-items-center gap-2 me-3"),
                    # Auth Area
                    html.Div(id="auth-button-container"),
                    html.Div(
                        id="appbar-profile-photo",
                        className="appbar-profile-photo-container",
                        
                    ),
                ], className="d-flex align-items-center justify-content-end")
            ], width="auto")
        ], className="gx-0 w-100 align-items-center")
    ], className="px-4", 
       style={
           "height": "64px",
           "position": "fixed",
           "backgroundColor": "rgba(255, 255, 255, 0.9)",
           "backdropFilter": "blur(8px)",
           "top": "0",
           "left": "0",
           "right": "0",
           "zIndex": "1050",
           "borderBottom": "1px solid #e2e8f0",
           "boxShadow": "0 4px 6px -1px rgba(0, 0, 0, 0.05)",
           "display": "flex",
           "alignItems": "center"
       })

# Shared topbar filter toggle callback
@callback(
    Output("filter-toggle-store", "data"),
    Input("appbar-filter-toggle-btn", "n_clicks"),
    State("filter-toggle-store", "data"),
    prevent_initial_call=True
)
def toggle_appbar_filter(n_clicks, filter_data):
    if not filter_data:
        filter_data = {"toggle": 0}
    return {"toggle": filter_data.get("toggle", 0) + 1}

# Create sidebar component
def create_sidebar():
    return html.Div([
        # Sidebar Navigation
        dbc.Nav([

            dbc.NavLink([
                html.I(className="fas fa-home me-2", title="Home"),
                html.Span("Home", id="nav-text-home", className="nav-text")
            ], href="/", active="exact"),

            dbc.NavLink([
                html.I(className="fas fa-database me-2", title="Database"),
                html.Span("Database", id="nav-text-database", className="nav-text")
            ], href="/apps/db_connection", active="exact"),    

            dbc.NavLink([
                html.I(className="fas fa-tachometer-alt me-2", title="Quick Insights"),
                html.Span("Quick Insights", id="nav-text-dashboard", className="nav-text")
            ], href="/apps/dashboard", active="exact"),
            
            dbc.NavLink([
                html.I(className="fas fa-map me-2", title="Project And Stands Analysis"),
                html.Span("Project And Stands Analysis", id="nav-text-land-bank", className="nav-text")
            ], href="/apps/land_bank_analysis", active="exact"),
            
            dbc.NavLink([
                html.I(className="fas fa-dollar-sign me-2", title="Sales Analysis"),
                html.Span("Sales Analysis", id="nav-text-sales-analysis", className="nav-text")
            ], href="/apps/sales_analysis", active="exact"),
            
            dbc.NavLink([
                html.I(className="fas fa-money-bill-wave me-2", title="Debtors"),
                html.Span("Debtors", id="nav-text-debtors", className="nav-text")
            ], href="/apps/debtors", active="exact"),
            
            dbc.NavLink([
                html.I(className="fas fa-chart-line me-2", title="Custom Analysis"),
                html.Span("Custom Analysis", id="nav-text-custom-analysis", className="nav-text")
            ], href="/apps/custom_analysis", active="exact"),
            
            dbc.NavLink([
                html.I(className="fas fa-file-alt me-2", title="Reports"),
                html.Span("Reports", id="nav-text-reports", className="nav-text")
            ], href="/apps/reports_view", active="exact"),
              
            dbc.NavLink([
                html.I(className="fas fa-cogs me-2", title="Configurations"),
                html.Span("Configurations", id="nav-text-settings", className="nav-text")
            ], href="/apps/settings", active="exact"),

            dbc.NavLink([
                html.I(className="fas fa-info-circle me-2", title="About"),
                html.Span("About", id="nav-text-about", className="nav-text")
            ], href="/apps/about", active="exact"),     

            dbc.NavLink([
                html.I(className="fas fa-user-circle me-2", title="My Profile"),
                html.Span("My Profile", id="nav-text-profile", className="nav-text")
            ], href="/apps/profile", active="exact"),
        ], vertical=True, pills=True, className="flex-column px-2 py-3"),
    ], className="text-white vh-100 position-fixed", 
       style={
           "width": "250px", 
           "zIndex": 1000, 
           "transition": "all 0.3s", 
           "top": "60px",
           "backgroundColor": "#092F53"  # Dark blue background
       },
       id="main-sidebar")

# Logout confirmation modal
logout_modal = dbc.Modal([
    dbc.ModalHeader(dbc.ModalTitle([
        html.I(className="fas fa-sign-out-alt me-2"),
        "Confirm Logout"
    ])),
    dbc.ModalBody([
        html.P("Are you sure you want to logout?"),
        html.Small("You can login again anytime.", className="text-muted")
    ]),
    dbc.ModalFooter([
        dbc.Button([
            html.I(className="fas fa-check me-2"),
            "Yes, Logout"
        ], id="confirm-logout-btn", color="danger"),
        dbc.Button([
            html.I(className="fas fa-times me-2"),
            "Cancel"
        ], id="cancel-logout-btn", color="secondary"),
    ]),
], id="logout-modal", centered=True, size="md")
# Login error modal
login_error_modal = dbc.Modal([
    dbc.ModalHeader(dbc.ModalTitle([
        html.I(className="fas fa-exclamation-triangle me-2"),
        "Login Required"
    ])),
    dbc.ModalBody([
        html.P("Please login to access this page."),
        html.Div(id="login-error-message")
    ]),
    dbc.ModalFooter([
        dbc.Button([
            html.I(className="fas fa-sign-in-alt me-2"),
            "Login"
        ], href="/apps/login", id="login-error-btn", color="primary"),
        dbc.Button([
            html.I(className="fas fa-times me-2"),
            "Cancel"
        ],  id="cancel-login-error-btn", color="secondary"),
    ]),
], id="login-error-modal", centered=True)

# App layout with appbar and sidebar
app.layout = html.Div([
    dcc.Location(id='url', refresh=False),
    # Multi-user session management
    dcc.Store(id='session-id'), 
    dcc.Store(id='chatbot-conversation-store', data=[]),
    dcc.Store(id='chatbot-current-query-store', data=""),
    dcc.Store(id='chatbot-viz-data-store', data={}),
    dcc.Store(id='chatbot-report-data-store', data=None),
    # Store to track sidebar state
    dcc.Store(id='sidebar-state', data=True),  # True = expanded, False = collapsed
    # Shared filter-toggle event for page-specific collapses
    dcc.Store(id='filter-toggle-store', data={'toggle': 0}),
    # Interval for flash card
    dcc.Interval(id='flash-card-interval', interval=10000, n_intervals=0, max_intervals=1),
    html.Div(id='print-trigger', style={'display': 'none'}),
    # Logout confirmation modal
    logout_modal,
    # Login error modal for protected pages
    login_error_modal,
    # Top Appbar (FIXED)
    create_top_appbar(),
    # Sidebar (POSITIONED BELOW APPBAR)
    create_sidebar(),
    # Floating AI Assistant Button (Moved from Appbar)
    html.Div(
        html.Button(
            html.I(className="fas fa-comments"),
            className="appbar-pulse-button",
            title="AI Assistant",
            id="appbar-pulse-button",
            style={
                "width": "54px",
                "height": "54px",
                "borderRadius": "50%",
                "border": "none",
               # "background": "linear-gradient(135deg, #128C7E 0%, #075E54 100%)",
                "background": "#092F53",
                "color": "white",
                "fontSize": "24px",
                "boxShadow": "0 4px 15px rgba(0,0,0,0.3)",
                "cursor": "pointer",
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "center"
            }
        ),
        id="appbar-pulse-container",
        style={
            "display": "none" # Visibility and fixed position handled by callback
        }
    ),
    # Flash card for AI Assistant introduction
    html.Div(
        "Hi, my name is AIBES Assistant! Let's chat.",
        id="ai-assistant-flash-card", 
        style={
            "position": "fixed",
            "bottom": "100px",
            "right": "30px",
            "background-color": "#092F53",
            "color": "white",
            "padding": "10px 15px",
            "borderRadius": "8px",
            "zIndex": "1061",
            "display": "none",  # Initially hidden
            "fontSize": "10px",
            "fontWeight": "bold",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.3)"
        }
    ),
    # Page content with margin for sidebar and appbar
    html.Div(id='page-content', children=[], className="", 
             style={
                 "marginLeft": "250px", 
                 "marginTop": "60px",
                 "minHeight": "calc(100vh - 60px)", 
                 "transition": "margin-left 0.3s"
             })
])

# Validation layout includes all dynamically loaded page layouts
app.validation_layout = html.Div([
    app.layout,
    home.layout,
    dashboard.layout,
    db_connection.layout,
    land_bank_analysis.layout,
    sales_analysis.layout,
    reports_view.layout,
    settings.layout,
    chatbot.layout,
    login.layout,
    signup.layout,
    profile.layout,
    debtors.layout,
    about.layout
])

# Session initialization callback
@callback(Output('session-id', 'data'),
          Input('url', 'pathname'))
def initialize_session(pathname):
    # Initializing session for each user
    if 'user_id' not in session:
        session['user_id'] = str(uuid.uuid4())
        session['db_connection_string'] = None
        session['is_logged_in'] = False
    return session['user_id']

# Logout button click - Open logout modal
@callback(
    Output("logout-modal", "is_open",allow_duplicate=True),
    Input("logout-btn", "n_clicks"),
    State("logout-modal", "is_open"),
    prevent_initial_call=True
)
def open_logout_modal(n_clicks, is_open):
    if n_clicks:
        return True
    return is_open

# Chatbot button click - Navigate to chatbot
@callback(
    Output("url", "pathname",  allow_duplicate=True),
    Input("chatbot-btn", "n_clicks"),
    prevent_initial_call=True
)
def navigate_to_chatbot(n_clicks):
    if n_clicks:
        return "/apps/chatbot"
    return dash.no_update

# Appbar Pulse Button Click - Navigate to chatbot
@callback(
    Output("url", "pathname",  allow_duplicate=True),
    Input("appbar-pulse-button", "n_clicks"),
    prevent_initial_call=True
)
def navigate_to_chatbot_from_appbar(n_clicks):
    if n_clicks:
        return "/apps/chatbot"
    return dash.no_update

# Sidebar toggle callback
@callback(
    [Output('main-sidebar', 'style'),
     Output('page-content', 'style'),
     Output('sidebar-state', 'data'),
     Output('nav-text-home', 'className'),
     Output('nav-text-dashboard', 'className'),
     Output('nav-text-land-bank', 'className'),
     Output('nav-text-sales-analysis', 'className'),
     Output('nav-text-debtors', 'className'),
     Output('nav-text-custom-analysis', 'className'),
     Output('nav-text-about', 'className'),
     Output('nav-text-reports', 'className'),
     Output('nav-text-database', 'className'),
     Output('nav-text-settings', 'className'),
     Output('nav-text-profile', 'className')],
    [Input('sidebar-toggle', 'n_clicks')],
    [State('sidebar-state', 'data')],
    prevent_initial_call=False
)
def toggle_sidebar(n_clicks, sidebar_expanded):
    if n_clicks is None:
        # Initial state - collapsed
        new_sidebar_style = {
            "width": "60px",
            "zIndex": 1000,
            "transition": "all 0.3s",
            "top": "60px",
            "backgroundColor": "#092F53"
        }
        new_content_style = {"marginLeft": "60px", "marginTop": "60px", "minHeight": "calc(100vh - 60px)", "transition": "margin-left 0.3s"}
        new_sidebar_state = True
        nav_classes = "d-none"
        
    else:
        # Toggle state
        if sidebar_expanded:
            # expanded sidebar
            new_sidebar_style = {
                "width": "250px",
                "zIndex": 1000,
                "transition": "all 0.3s",
                "top": "60px",
                "backgroundColor": "#092F53",
                "maxHeight": "none",
                "overflow": "auto",
                "opacity": 1,
                "transform": "translateY(0)"
            }
            new_content_style = {"marginLeft": "250px", "marginTop": "60px", "minHeight": "calc(100vh - 60px)", "transition": "margin-left 0.3s"}
            new_sidebar_state = False
            nav_classes = "nav-text"

        else:
            # collapsed sidebar
            new_sidebar_style = {
                "width": "60px",
                "zIndex": 1000,
                "transition": "all 0.3s",
                "top": "60px",
                "backgroundColor": "#092F53"
            }
            new_content_style = {"marginLeft": "60px", "marginTop": "60px", "minHeight": "calc(100vh - 60px)", "transition": "margin-left 0.3s"}
            new_sidebar_state = True
            nav_classes = "d-none"
    
    return [new_sidebar_style, new_content_style, new_sidebar_state, nav_classes, nav_classes,
            nav_classes, nav_classes, nav_classes, nav_classes, nav_classes, nav_classes, nav_classes, nav_classes, nav_classes]

# Update connection status and auth button in appbar
@callback(
    [Output('appbar-connection-status', 'children'),
     Output('auth-button-container', 'children'),
     Output('appbar-pulse-container', 'style'),
     Output('ai-assistant-flash-card', 'style', allow_duplicate=True),
     Output('appbar-profile-photo', 'children'),
     Output('appbar-profile-photo', 'style')],
    [Input('url', 'pathname')],
    [State('flash-card-interval', 'n_intervals')],
    prevent_initial_call=True
)
def update_appbar_components(pathname, n_intervals):
    # Get connection status
    connection_status = get_connection_status_component()
    
    # Check if user is logged in
    is_logged_in = (session.get('is_logged_in', False) and 
                   session.get('user_id') and
                   session.get('db_connection_string'))
    
    db_connection_string = session.get('db_connection_string') if is_logged_in else None
    user_id = session.get('user_id') if is_logged_in else None
    
    # Create appropriate auth button
    auth_button = create_auth_button(is_logged_in)
    
    # Define analysis and dashboard pages where the floating button should appear
    analysis_pages = [
        '/apps/dashboard', 
        '/apps/land_bank_analysis', 
        '/apps/sales_analysis',
        '/apps/reports_view',
        '/apps/custom_analysis',
        '/apps/debtors'
    ]
    
    # Show pulse button as floating button only on specific pages if logged in
    show_pulse = is_logged_in and pathname in analysis_pages
    pulse_style = {
        "position": "fixed",
        "bottom": "30px",
        "right": "30px",
        "zIndex": "1060", # Ensures it stays above other content
        "display": "block" if show_pulse else "none"
    }
    
    # Introduction flash card logic: only show if pulse is active AND timer hasn't finished (n_intervals == 0)
    show_flash = show_pulse and (n_intervals is None or n_intervals == 0)

    # Flash card style
    flash_style = {
        "position": "fixed",
        "bottom": "100px",
        "right": "30px",
        "background": "rgba(0, 0, 0, 0.8)",
        "color": "white",
        "padding": "10px 15px",
        "borderRadius": "8px",
        "zIndex": "1061",
        "display": "block" if show_flash else "none",
        "fontSize": "14px",
        "fontWeight": "bold",
        "boxShadow": "0 2px 10px rgba(0,0,0,0.3)"
    }
    
    # Load profile photo if logged in
    profile_photo_children = ""
    profile_photo_style = {"display": "none"}
    
    username = "User"
    
    if is_logged_in and db_connection_string and user_id:
        user_data = session.get('user_data', {})
        username = user_data.get('username', 'User')
        try:
            from apps.auth import get_profile_picture
            engine = create_engine(db_connection_string)
            picture_data = get_profile_picture(engine, user_id)
            engine.dispose()

            if picture_data and picture_data['picture']:
                # Convert binary to base64
                b64_string = base64.b64encode(picture_data['picture']).decode()
                profile_trigger = html.Img(
                    src=f"data:image/png;base64,{b64_string}",
                    className="appbar-profile-photo",
                    style={
                        "width": "40px",
                        "height": "40px",
                        "borderRadius": "50%",
                        "objectFit": "cover",
                        "backgroundColor": "#ffffff",
                        "border": "1px solid #dee2e6",
                        "cursor": "pointer",
                        "transition": "all 0.3s ease",
                    }
                )
            else:
                # Fallback initial-based avatar (no person icon)
                initial = username[0].upper() if username else "U"
                profile_trigger = html.Div(
                    initial,
                    className="appbar-profile-avatar text-dark",
                    style={
                        "width": "40px",
                        "height": "40px",
                        "borderRadius": "50%",
                        "display": "flex",
                        "alignItems": "center",
                        "justifyContent": "center",
                        "fontSize": "18px",
                        "fontWeight": "bold",
                        "color": "#0F3559",
                        "backgroundColor": "#ffffff",
                        "cursor": "pointer",
                        "border": "1px solid #dee2e6",
                        "transition": "all 0.3s ease",
                    }
                )

            # Construct the click-based user menu using DropdownMenu
            profile_photo_children = dbc.DropdownMenu(
                children=[
                    dbc.DropdownMenuItem([
                        html.I(className="fas fa-user-circle me-2"),
                        "View Profile"
                    ], href="/apps/profile"),
                    dbc.DropdownMenuItem(divider=True),
                    dbc.DropdownMenuItem([
                        html.I(className="fas fa-cogs me-2"),
                        "Settings"
                    ], href="/apps/Settings"),
                    dbc.DropdownMenuItem(divider=True),                    
                    dbc.DropdownMenuItem([
                        html.I(className="fas fa-sign-out-alt me-2"),
                        "Logout"
                    ], id="logout-btn", className="text-danger"),
                ],
                label=profile_trigger,
                toggleClassName="p-0 border-0 bg-transparent shadow-none",
                caret=False,
                align_end=True,
            )

            profile_photo_style = {"display": "block"}
        except Exception as e:
            logger.error(f"Error loading profile picture: {e}")
    
    return [connection_status, auth_button, pulse_style, flash_style, profile_photo_children, profile_photo_style]

# Hide flash card after 20 seconds
@callback(
    Output('ai-assistant-flash-card', 'style', allow_duplicate=True),
    Input('flash-card-interval', 'n_intervals'),
    State('ai-assistant-flash-card', 'style'),
    prevent_initial_call=True
)
def hide_flash_card(n_intervals, current_style):
    if n_intervals >= 1:
        return {**current_style, 'display': 'none'}
    return current_style

# Handle logout confirmation
@callback(
    [Output("logout-modal", "is_open", allow_duplicate=True),
     Output("url", "pathname", allow_duplicate=True)],
    Input("confirm-logout-btn", "n_clicks"),
    prevent_initial_call=True
)
def handle_logout_confirmation(n_clicks):
    if n_clicks:
        # Clean up connection
        with server.app_context():
            user_id = session.get('user_id')
            if user_id:
                active_connections.pop(user_id, None)
            session.pop('db_connection_string', None)
            session.pop('user_id', None)
            session.pop('is_logged_in', None)
            session.pop('user_data', None)
        return False, "/"
    return False, dash.no_update

# Main page content callback
@callback(
    Output('page-content', 'children'),
    [Input('url', 'pathname'),
     Input('confirm-logout-btn', 'n_clicks')],
    prevent_initial_call=False
)
def display_page(pathname, logout_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    # Handle logout
    if triggered_id == 'confirm-logout-btn':
        # Clean up connection
        user_id = session.get('user_id')
        if user_id:
            active_connections.pop(user_id, None)
        session.pop('db_connection_string', None)
        session.pop('user_id', None)
        session.pop('is_logged_in', None)
        session.pop('user_data', None)
        
        # logout success page
        logout_success_page = html.Div([
            dbc.Container([
                dbc.Alert([
                    html.I(className="fas fa-check-circle me-2"),
                    "You have been logged out successfully!"
                ], color="success", className="mt-5 text-center"),
                dbc.Row([
                    dbc.Col([
                        dbc.Button([
                            html.I(className="fas fa-sign-in-alt me-2"),
                            "Login Again"
                        ], href="/", color="primary", className="me-2")
                    ], width="auto"),
                    dbc.Col([
                        dbc.Button([
                            html.I(className="fas fa-home me-2"),
                            "Go to Home"
                        ], href="/", color="secondary")
                    ], width="auto")
                ], className="justify-content-center mt-3")
            ], className="text-center")
        ])
        return logout_success_page
    
    # Check login status
    is_logged_in = (session.get('is_logged_in', False) and 
                   session.get('user_id') and
                   session.get('db_connection_string'))
    user_role = session.get('user_data', {}).get('role', 'user')
    
    # Protected pages - require login
    protected_pages = [
        '/apps/dashboard', 
        '/apps/settings', 
        '/apps/profile',
        '/apps/land_bank_analysis', 
        '/apps/sales_analysis',
        '/apps/agent_analysis',
        '/apps/ageing_analysis', 
        '/apps/reports_view',
        '/apps/custom_analysis',
        '/apps/chatbot',
        '/apps/debtors'
    ]
    
    if pathname in protected_pages:
        if not is_logged_in:
            # Show error page for protected routes
            error_page = html.Div([
                dbc.Container([
                    dbc.Alert([
                        html.I(className="fas fa-lock me-2"),
                        "This page requires login"
                    ], color="danger", className="mt-5 text-center"),
                    html.P("Please login to access this page", className="mt-3"),
                    dbc.Button([
                        html.I(className="fas fa-sign-in-alt me-2"),
                        "Login"
                    ], href="/apps/login", id="redirect-login-btn", color="primary", className="mt-3")
                ], className="text-center", style={"marginTop": "100px"})
            ])
            return error_page
            
    # Admin-only pages
    admin_pages = ['/apps/settings']
    if pathname in admin_pages:
        if user_role != 'admin':
            return html.Div([
                dbc.Container([
                    dbc.Alert([
                        html.I(className="fas fa-user-shield me-2"),
                        "Access Denied"
                    ], color="warning", className="mt-5 text-center"),
                    html.P("Administrator privileges are required to access settings.", className="mt-3"),
                    dbc.Button("Back to Dashboard", href="/apps/dashboard", color="secondary", className="mt-3")
                ], className="text-center", style={"marginTop": "100px"})
            ])
    
    # Pages accessible only before login
    if pathname == '/apps/db_connection':
        if is_logged_in:
            # Already connected message
            already_connected_page = html.Div([
                dbc.Container([
                    dbc.Alert([
                        html.I(className="fas fa-check-circle me-2"),
                        "You are already logged in!"
                    ], color="success", className="mt-5 text-center"),
                    dbc.Row([
                        dbc.Col([
                            dbc.Button([
                                html.I(className="fas fa-chart-line me-2"),
                                "Go to Dashboard"
                            ], href="/apps/dashboard", color="primary", className="me-2")
                        ], width="auto"),
                        dbc.Col([
                            dbc.Button([
                                html.I(className="fas fa-home me-2"),
                                "Go to Home"
                            ], href="/", color="secondary")
                        ], width="auto")
                    ], className="justify-content-center mt-3")
                ], className="text-center")
            ])
            return already_connected_page
    
    # Page routing
    if pathname == '/':
        return home.layout
    elif pathname == '/apps/login':
        return login.layout
    elif pathname == '/apps/signup':
        return signup.layout
    elif pathname == '/apps/profile':
        return profile.layout
    elif pathname == '/apps/db_connection':
        return db_connection.layout
    elif pathname == '/apps/dashboard':
        return dashboard.layout
    elif pathname == '/apps/land_bank_analysis':
        return land_bank_analysis.layout
    elif pathname == '/apps/sales_analysis':
        return sales_analysis.layout
    elif pathname == '/apps/chatbot':
        return chatbot.layout
    elif pathname == '/apps/reports_view':
        return reports_view.layout
    elif pathname == '/apps/about':
        return about.layout
    elif pathname == '/apps/settings':
        return settings.layout
    elif pathname == '/apps/debtors':
        return debtors.layout
    elif pathname == '/apps/custom_analysis':
        return custom_analysis.layout
    else:
        not_found = dbc.Container([
            html.H1("404 - Page not found"),
            html.P("The requested page does not exist."),
            dbc.Button("Go Home", href="/", color="primary", className="mt-3")
        ], className="text-center mt-5")
        return not_found

# Clientside print callback for Print/PDF button
app.clientside_callback(
    ClientsideFunction(
        namespace='clientside',
        function_name='printPage'
    ),
    Output('print-trigger', 'children'),
    Input('print-trigger', 'children'),  # Changed to non-existent input to prevent execution
    prevent_initial_call=True
)

# Function to get user-specific database connection with connection tracking
def get_user_db_connection():
    with server.app_context():
        if 'db_connection_string' in session and session['db_connection_string']:
            try:
                conn_str = session['db_connection_string']
                if conn_str.startswith('mysql://'):
                    conn_str = conn_str.replace('mysql://', 'mysql+pymysql://')
                
                engine = create_engine(conn_str, connect_args={'connect_timeout': 10})
                # Store active connection
                user_id = session.get('user_id', 'unknown')
                if user_id:
                    active_connections[user_id] = session['db_connection_string']
                return engine
            except Exception as e:
                logger.error(f"Database connection error: {e}")
                # Remove from active connections on error
                user_id = session.get('user_id')
                if user_id:
                    active_connections.pop(user_id, None)
                return None
        return None

# Initialize database tables when the app starts
initialize_database_tables()

# Initialize favicon route
@app.server.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.server.root_path, 'assets'),
                             'favicon.ico', mimetype='image/vnd.microsoft.icon')
    
# Add session context processor for Jinja templates (if needed)
@server.context_processor
def inject_session():
    return dict(session=session)

if __name__ == '__main__':
    # Get port from environment variable (for Render) or default to 8050
    port = int(os.environ.get('PORT', 8050))
    
    # Run the app
    app.run(host='0.0.0.0', port=port, debug=False)
    #app.run(debug=True)