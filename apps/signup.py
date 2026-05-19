import dash
from dash import dcc, html, Input, Output, State, callback
import dash_bootstrap_components as dbc
from flask import session
from sqlalchemy import create_engine, text
from apps.auth import register_user, initialize_auth_table
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

layout = html.Div([
    dcc.Location(id="signup-url", refresh=True),
    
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
                        html.H1("AIBES Analytics", className="text-white text-center mb-2"),
                        html.P("AIBES Data Analysis And Visualization", className="text-white-50 text-center mb-4")
                    ], className="mb-4"),
                    
                    # Signup Card
                    dbc.Card([
                        dbc.CardBody([
                            html.H3("Create Account", className="text-center mb-4"),
                            
                            # Connection status alert
                            html.Div(id="signup-connection-status", className="mb-3"),
                            
                            # Alert for messages
                            html.Div(id="signup-alert", className="mb-3"),
                            
                            # First Name input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("First Name", className="form-label"),
                                    dbc.Input(
                                        id="signup-first-name",
                                        type="text",
                                        placeholder="Enter first name",
                                        className="form-control",
                                        style={"padding": "10px 15px"}
                                    )
                                ], width=12, md=6, className="mb-3")
                            ]),
                            
                            # Last Name input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Last Name", className="form-label"),
                                    dbc.Input(
                                        id="signup-last-name",
                                        type="text",
                                        placeholder="Enter last name",
                                        className="form-control",
                                        style={"padding": "10px 15px"}
                                    )
                                ], width=12, md=6, className="mb-3")
                            ]),
                            
                            # Username input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Username", className="form-label"),
                                    dbc.Input(
                                        id="signup-username",
                                        type="text",
                                        placeholder="Choose a username (min 3 characters)",
                                        className="form-control",
                                        style={"padding": "10px 15px"}
                                    ),
                                    html.Small("At least 3 characters", className="form-text text-muted")
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Email input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Email Address", className="form-label"),
                                    dbc.Input(
                                        id="signup-email",
                                        type="email",
                                        placeholder="Enter email address",
                                        className="form-control",
                                        style={"padding": "10px 15px"}
                                    )
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Password input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Password", className="form-label"),
                                    dbc.Input(
                                        id="signup-password",
                                        type="password",
                                        placeholder="Enter password (min 6 characters)",
                                        className="form-control",
                                        style={"padding": "10px 15px"}
                                    ),
                                    html.Small("At least 6 characters", className="form-text text-muted")
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Confirm Password input
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Confirm Password", className="form-label"),
                                    dbc.Input(
                                        id="signup-password-confirm",
                                        type="password",
                                        placeholder="Confirm password",
                                        className="form-control",
                                        style={"padding": "10px 15px"}
                                    )
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Agree to terms
                            dbc.Row([
                                dbc.Col([
                                    dbc.Checklist(
                                        id="signup-agree",
                                        options=[
                                            {
                                                "label": html.Span(
                                                    ["I agree to the ", html.A("Terms of Service", href="#")],
                                                    className="ms-2"
                                                ),
                                                "value": 1
                                            }
                                        ],
                                        value=[],
                                        className="mb-3"
                                    )
                                ], width=12)
                            ]),
                            
                            # Signup button
                            dbc.Row([
                                dbc.Col([
                                    dbc.Button(
                                        "Create Account",
                                        id="signup-button",
                                        className="w-100",
                                        color="primary",
                                        size="lg",
                                        n_clicks=0
                                    )
                                ], width=12, className="mb-3")
                            ]),
                            
                            # Login link
                            html.Hr(),
                            html.Div([
                                html.P("Already have an account? ", className="text-center mb-0"),
                                html.A(
                                    "Login here",
                                    href="/apps/login",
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
                    'maxWidth': '450px',
                    'margin': '0 auto',
                    'paddingTop': '30px',
                    'paddingBottom': '30px'
                })
            ], width=12, md=8, lg=6, className="mx-auto")
        ], className="justify-content-center align-items-center min-vh-100")
    ], fluid=True)
], style={'minHeight': '100vh'})


@callback(
    Output("signup-connection-status", "children"),
    Input("signup-url", "pathname"),
    prevent_initial_call=False
)
def check_connection_status(pathname):
    """Check if user has connected to database"""
    try:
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
    Output("signup-url", "pathname"),
    Output("signup-alert", "children"),
    Input("signup-button", "n_clicks"),
    State("signup-first-name", "value"),
    State("signup-last-name", "value"),
    State("signup-username", "value"),
    State("signup-email", "value"),
    State("signup-password", "value"),
    State("signup-password-confirm", "value"),
    State("signup-agree", "value"),
    prevent_initial_call=True
)
def handle_signup(n_clicks, first_name, last_name, username, email, password, password_confirm, agree):
    """Handle signup button click"""
    
    # Check database connection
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
    
    # Validate required fields
    if not all([username, email, password, password_confirm]):
        alert = dbc.Alert(
            "Please fill in all required fields",
            color="warning",
            dismissable=True
        )
        return dash.no_update, alert
    
    # Check if passwords match
    if password != password_confirm:
        alert = dbc.Alert(
            "Passwords do not match",
            color="danger",
            dismissable=True
        )
        return dash.no_update, alert
    
    # Check if terms agreed
    if not agree:
        alert = dbc.Alert(
            "You must agree to the Terms of Service",
            color="warning",
            dismissable=True
        )
        return dash.no_update, alert
    
    try:
        # Create engine from stored connection string
        engine = create_engine(db_connection_string)
        
        # Ensure users table exists
        initialize_auth_table(engine)
        
        # Register user
        result = register_user(
            engine,
            username=username,
            email=email,
            password=password,
            first_name=first_name or "",
            last_name=last_name or ""
        )
        
        if result['success']:
            logger.info(f"New user registered: {username}")
            alert = dbc.Alert(
                "Account created successfully! Redirecting to login...",
                color="success",
                dismissable=True
            )
            return "/apps/login", alert
        else:
            alert = dbc.Alert(
                result['message'],
                color="danger",
                dismissable=True
            )
            return dash.no_update, alert
    
    except Exception as e:
        logger.error(f"Signup error: {e}")
        alert = dbc.Alert(
            f"Signup error: {str(e)}",
            color="danger",
            dismissable=True
        )
        return dash.no_update, alert
