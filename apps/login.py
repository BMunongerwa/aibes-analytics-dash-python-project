import dash
from dash import dcc, html, Input, Output, State, callback, ctx
import dash_bootstrap_components as dbc
from flask import session
from sqlalchemy import create_engine, text
from apps.auth import login_user, initialize_auth_table
from apps.audit import log_audit_event
from database_setup import ensure_database_connection
import datetime
import logging
import threading
import pandas as pd
from apps import cache_utils

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

layout = html.Div([
    dcc.Location(id="login-url", refresh=True),
    
    # Background
    html.Div(
        style={
            'position': 'fixed',
            'top': 0,
            'left': 0,
            'width': '100%',
            'height': '100%',
            'backgroundImage': 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            'backgroundSize': 'cover',
            'backgroundPosition': 'center',
            'backgroundRepeat': 'no-repeat',
            'zIndex': '-1'
        }
    ),
    
    # Main container
    dbc.Container([
        dbc.Row([
            dbc.Col([
                html.Div([
                    # Logo/Brand
                    html.Div([
                        html.Div("AIBES Analytics", className="text-white text-center mb-2", style={"fontSize": "24px"}),
                        html.Div("AIBES Data Analysis And Visualization", className="text-white-50 text-center mb-4", style={"fontSize": "14px"})
                    ], className="mb-4"),
                    
                    # Login Card
                    dbc.Card([
                        dbc.CardBody([
                            html.Div("Login to Your Account", className="text-center mb-4", style={"fontSize": "14px"}),
                            
                            # Connection status alert
                            html.Div(id="login-connection-status", className="mb-3", style={"fontSize": "14px"}),
                            
                            # Alert for messages
                            html.Div(id="login-alert", className="mb-3", style={"fontSize": "14px"}),
                            
                            # Username input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Username or Email", className="form-label"),
                                    dbc.Input(
                                        id="login-username",
                                        type="text",
                                        placeholder="Enter username or email",
                                        className="form-control",
                                        style={"padding": "4px 4px","fontSize": "14px"}
                                    )
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Password input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Password", className="form-label"),
                                    dbc.Input(
                                        id="login-password",
                                        type="password",
                                        placeholder="Enter password",
                                        className="form-control",
                                        style={"padding": "4px 4px", "fontSize": "14px"}
                                    )
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Remember me
                            dbc.Row([
                                dbc.Col([
                                    dbc.Checklist(
                                        id="login-remember",
                                        options=[{"label": " Remember me", "value": 1}],
                                        value=[],
                                        className="mb-3"
                                    )
                                ], width=12)
                            ]),
                            
                            # Login button
                            dbc.Row([
                                dbc.Col([
                                    dbc.Button(
                                        "Login",
                                        id="login-button",
                                        className="w-100",
                                        color="primary",
                                        size="lg",
                                        n_clicks=0
                                    )
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Links
                            html.Hr(),
                            html.Div([
                                html.P("Don't have an account? ", className="text-center mb-0"),
                                html.A(
                                    "Sign up here",
                                    href="/apps/signup",
                                    className="text-primary fw-bold"
                                )
                            ], className="text-center mt-2 mb-2"),
                            
                            html.Div([
                                html.P("Need to connect to database? ", className="text-center mb-0"),
                                html.A(
                                    "Go to Database Connection",
                                    href="/apps/db_connection",
                                    className="text-primary fw-bold"
                                )
                            ], className="text-center mt-2")
                        ])
                    ], className="shadow-lg")
                ], style={
                    'maxWidth': '400px',
                    'margin': '0 auto',
                    'paddingTop': '50px',
                    'paddingBottom': '50px'
                })
            ], width=12, md=8, lg=4, className="mx-auto")
        ], className="justify-content-center align-items-center min-vh-100")
    ], fluid=True)
], style={'minHeight': '100vh'})


@callback(
    Output("login-connection-status", "children"),
    Input("login-url", "pathname"),
    prevent_initial_call=False
)
def check_connection_status(pathname):
    """Check if user has connected to database"""
    try:
        timeout_message = session.pop('session_timeout_message', None)
        if timeout_message:
            return dbc.Alert(
                [
                    html.I(className="fas fa-info-circle me-2"),
                    timeout_message
                ],
                color="warning",
                className="mb-3",
                dismissable=True
            )

        ensure_database_connection(session)
        db_connection_string = session.get('db_connection_string')
        
        if db_connection_string:
            try:
                engine = create_engine(db_connection_string)
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                
                # Show connected status
                return dbc.Alert(
                    [
                        html.I(className="fas fa-check-circle me-2"),
                        "Database connected successfully"
                    ],
                    color="success",
                    className="mb-3"
                )
            except:
                pass
        
        # Not connected
        return dbc.Alert(
            [
                html.I(className="fas fa-exclamation-triangle me-2"),
                "No database connection. ",
                html.A("Connect here", href="/apps/db_connection", className="alert-link")
            ],
            color="warning",
            className="mb-3"
        )
    except:
        pass


@callback(
    Output("login-url", "pathname"),
    Output("login-alert", "children"),
    Input("login-button", "n_clicks"),
    State("login-username", "value"),
    State("login-password", "value"),
    State("login-remember", "value"),
    prevent_initial_call=True
)
def handle_login(n_clicks, username, password, remember):
    """Handle login button click"""
    
    # Check database connection
    ensure_database_connection(session)
    db_connection_string = session.get('db_connection_string')
    if not db_connection_string:
        alert = dbc.Alert(
            [
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Please connect to database first: ",
                html.A("Go to Database Connection", href="/apps/db_connection", className="alert-link")
            ],
            color="warning",
            dismissable=True
        )
        return dash.no_update, alert
    
    if not username or not password:
        alert = dbc.Alert(
            "Please enter both username and password",
            color="warning",
            dismissable=True
        )
        return dash.no_update, alert
    
    try:
        # Create engine from stored connection string
        engine = create_engine(db_connection_string)
        
        # Ensure users table exists
        initialize_auth_table(engine)
        
        # Authenticate user
        result = login_user(engine, username, password)
        
        if result['success']:
            log_audit_event(
                action="login",
                description="User logged in successfully",
                user_id=result.get('user_id'),
                username=username,
                source="/apps/login"
            )
            # Store in session
            session.permanent = True
            session['user_id'] = result['user_id']
            session['user_data'] = result['user_data']
            session['is_logged_in'] = True
            session['last_activity'] = datetime.datetime.utcnow().isoformat()
            
            # Prefetch commonly used datasets (ageing and debtors) in background
            def _prefetch(engine_url, user_id):
                try:
                    from sqlalchemy import create_engine
                    eng = create_engine(engine_url)
                    # Ageing analyses
                    try:
                        ageing_query = """
                        SELECT aa.* FROM ageing_analyses aa WHERE aa.debtors_balance != 0 AND aa.debtors_balance IS NOT NULL
                        ORDER BY aa.debtors_balance DESC
                        """
                        ageing_df = cache_utils.cached_read_sql(session.get('user_id'), eng, ageing_query)
                        cache_utils.set_cache(user_id, 'ageing_analyses', ageing_df, timeout=600)
                    except Exception:
                        pass

                    # Debtors (default parameters - all time, min_amount 0)
                    try:
                        debtors_query = """
                        SELECT d.*, ca.customer_id, ca.account_name, ca.registration_date, p.name AS project_name
                        FROM debtors d
                        INNER JOIN customer_accounts ca ON d.customer_account_id = ca.customer_id
                        LEFT JOIN projects p ON d.project_id = p.id
                        ORDER BY d.amount_due DESC
                        LIMIT 2000
                        """
                        debtors_df = cache_utils.cached_read_sql(session.get('user_id'), eng, debtors_query)
                        cache_utils.set_cache(user_id, 'debtors_default', debtors_df, timeout=600)
                    except Exception:
                        pass

                    try:
                        eng.dispose()
                    except Exception:
                        pass
                except Exception:
                    pass

            try:
                user_id = result['user_id']
                engine_url = db_connection_string
                t = threading.Thread(target=_prefetch, args=(engine_url, user_id), daemon=True)
                t.start()
            except Exception:
                pass
            # Redirect to dashboard
            logger.info(f"User logged in: {username}")
            return "/apps/dashboard", dbc.Alert(
                "Login successful! Redirecting...",
                color="success",
                dismissable=True
            )
        else:
            log_audit_event(
                action="login_failed",
                description=f"Failed login attempt: {result.get('message')}",
                username=username,
                source="/apps/login"
            )
            alert = dbc.Alert(
                result['message'],
                color="danger",
                dismissable=True
            )
            return dash.no_update, alert
    
    except Exception as e:
        logger.error(f"Login error: {e}")
        alert = dbc.Alert(
            f"Login error: {str(e)}",
            color="danger",
            dismissable=True
        )
        return dash.no_update, alert
