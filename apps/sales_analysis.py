import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, ctx, State, dash_table
from flask import session
from sqlalchemy import create_engine
import pandas as pd
from apps import cache_utils
import plotly.graph_objs as go
import datetime
import calendar
import dash
import io
import base64

# Import helper functions
try:
    from dashboard_helpers import get_lottie_animation_component
except ImportError:
    def get_lottie_animation_component():
        return dbc.Col(width=0)

# Import for PDF generation
try:
    import pdfkit
    PDFKIT_AVAILABLE = True
except ImportError:
    PDFKIT_AVAILABLE = False

# Function to get user-specific database engine
def get_user_db_engine():
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            engine = create_engine(session['db_connection_string'])
            return engine
        except Exception as e:
            print(f"Database connection error: {e}")
            return None

layout = html.Div([ 
    get_lottie_animation_component(),
    dbc.Container([
        # Filter Section 
        dbc.Collapse([
            dbc.Card([
                dbc.CardBody([
                    dbc.Row([
                        # Year Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-calendar-alt me-1"),
                                    "Select Year"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="sales-year-dropdown",
                                    options=[
                                        {'label': str(year), 'value': year} 
                                        for year in range(datetime.datetime.now().year, datetime.datetime.now().year - 5, -1)
                                    ],
                                    value=datetime.datetime.now().year,
                                    clearable=False,
                                    className="modern-dropdown",
                                )
                            ], style={"display": "inline-block", "width": "150px"})
                        ], width=12, md=3, className="mb-3 mb-md-0"),
                        
                        # Month Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-calendar me-1"),
                                    "Select Month"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="sales-month-dropdown",
                                    options=[
                                        {'label': 'All Months', 'value': 0},
                                        {'label': 'January', 'value': 1},
                                        {'label': 'February', 'value': 2},
                                        {'label': 'March', 'value': 3},
                                        {'label': 'April', 'value': 4},
                                        {'label': 'May', 'value': 5},
                                        {'label': 'June', 'value': 6},
                                        {'label': 'July', 'value': 7},
                                        {'label': 'August', 'value': 8},
                                        {'label': 'September', 'value': 9},
                                        {'label': 'October', 'value': 10},
                                        {'label': 'November', 'value': 11},
                                        {'label': 'December', 'value': 12}
                                    ],
                                    value=0,
                                    clearable=False,
                                    className="modern-dropdown",
                                )
                            ])
                        ], width=12, md=3, className="mb-3 mb-md-0"),
                        
                        # Week Filter - Updated to match settings.py format
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-calendar-week me-1"),
                                    "Select Week"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="sales-week-dropdown",
                                    options=[],
                                    placeholder="Select week",
                                    className="modern-dropdown"
                                )
                            ])
                        ], width=12, md=2, className="mb-3 mb-md-0"),
                        
                        # Project Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-building me-1"),
                                    "Select Project"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="sales-project-dropdown",
                                    options=[{'label': 'All Projects', 'value': 'all'}],
                                    value='all',
                                    placeholder="All Projects",
                                    className="modern-dropdown"
                                )
                            ])
                        ], width=12, md=2, className="mb-3 mb-md-0"),
                        
                        # Phase/Category Grouping Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-layer-group me-1"),
                                    "Group By Phase"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="sales-phase-grouping-dropdown",
                                    options=[
                                        {"label": "Class Category", "value": "class_category"},
                                        {"label": "General Plan", "value": "general_plan"}
                                    ],
                                    value="class_category",
                                    clearable=False,
                                    className="modern-dropdown"
                                )
                            ])
                        ], width=12, md=2, className="mb-3 mb-md-0"),
                        
                        # Refresh Button
                        dbc.Col([
                            html.Div([
                                dbc.Button([
                                    html.I(className="fas fa-sync me-2"),
                                    "Refresh Analysis"
                                ], id="refresh-sales-button", color="primary", className="w-100")
                            ], className="d-flex align-items-end")
                        ], width=12, md=2),
                        
                        # Download Buttons
                        dbc.Col([
                            html.Div([
                                dbc.ButtonGroup([
                                    dbc.Button([
                                        html.I(className="fas fa-file-csv me-1"),
                                        "CSV"
                                    ], id="download-csv-btn", color="success", size="sm", className="btn-sm"),
                                    dbc.Button([
                                        html.I(className="fas fa-file-pdf me-1"),
                                        "PDF"
                                    ], id="download-pdf-btn", color="danger", size="sm", className="btn-sm"),
                                ], size="sm")
                            ], className="d-flex align-items-end")
                        ], width=12, md=2)
                    ], className="g-3 align-items-end")
                ], style={"minHeight": "300px", "paddingBottom": "20px"})
            ], className="shadow-sm mb-4")
        ], id="sales-filter-collapse", is_open=False),
        
        # Metric Cards
        dbc.Row([
            dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Total Sales", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="total-sales", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Combined sales value",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "total-sales-info", color="link", size="sm", className="p-0 mt-1"),
                                        ], className="d-flex justify-content-center")

                                    ], width="auto")
                                ], align="center", className="no-gutters")
                            ]),
                            className="shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "8px", "background-color": "white", "border-left": "8px solid #092F53"}
                        )
                    ], )
                ], width=12, md=6, lg=3, className="mb-4"),

            dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Total Stands Sold", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="total-stands-sold", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Number of stands sold",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "total-stands-info", color="link", size="sm", className="p-0 mt-1"),
                                        ], className="d-flex justify-content-center")

                                    ], width="auto")
                                ], align="center", className="no-gutters")
                            ]),
                            className="shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "8px", "background-color": "white", "border-left": "8px solid #092F53"}
                        )
                    ], )
                ], width=12, md=6, lg=3, className="mb-4"),

            dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Average Sale Value", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="average-sale-value", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Per stand average",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "average-sale-info", color="link", size="sm", className="p-0 mt-1"),
                                        ], className="d-flex justify-content-center")

                                    ], width="auto")
                                ], align="center", className="no-gutters")
                            ]),
                            className="shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "8px", "background-color": "white", "border-left": "8px solid #092F53"}
                        )
                    ], )
                ], width=12, md=6, lg=3, className="mb-4"),

            dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Top Agent", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="top-agent", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "10px"}),
                                        html.Div([
                                            html.Small("Highest performing agent",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "top-agent-info", color="link", size="sm", className="p-0 mt-1"),
                                        ], className="d-flex justify-content-center")

                                    ], width="auto")
                                ], align="center", className="no-gutters")
                            ]),
                            className="shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "8px", "background-color": "white", "border-left": "8px solid #092F53"}
                        )
                    ], )
                ], width=12, md=6, lg=3, className="mb-4"),
        ], className="mb-1"),
        
        # Charts Row
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([html.I(className="fas fa-chart-line me-2"), "Project Sales"], className="fw-bold"),
                            dbc.Button(html.I(className="fas fa-lightbulb"), id="project-sales-insights-btn", color="secondary", outline=True, size="sm", className="btn-sm ms-auto", title="Show insights")
                        ], className="d-flex align-items-center w-100")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Graph(id="project-sales-chart", style={"height": "340px"})
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, md=6, lg=6, className="mb-4"),
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([html.I(className="fas fa-user-tie me-2"), "Agent Sales"], className="fw-bold"),
                            dbc.Button(html.I(className="fas fa-lightbulb"), id="agent-sales-insights-btn", color="secondary", outline=True, size="sm", className="btn-sm ms-auto", title="Show insights")
                        ], className="d-flex align-items-center w-100")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Graph(id="agent-sales-chart", style={"height": "360px"})
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, md=6, lg=6, className="mb-4")
        ]),
        
        # Sales by Project Phases and Payments Distribution
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Span([
                            html.I(className="fas fa-layer-group me-2"),
                            "Sales by Project Phases"
                        ], className="fw-bold")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Graph(id="project-phases-chart", style={"height": "340px"})
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, md=6, lg=6, className="mb-4"),
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([html.I(className="fas fa-chart-bar me-2"), "Payment Distribution"], className="fw-bold me-2"),
                            html.Div([
                                dbc.ButtonGroup([
                                    dbc.Button([html.I(className="fas fa-chart-bar")], id="deposits-bar-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                                    dbc.Button([html.I(className="fas fa-table")], id="deposits-table-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                                ], size="sm"),
                                html.A(
                                    dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm ms-2"),
                                    id="deposits-download-link",
                                    href="",
                                    download="deposits_installments_data.csv",
                                    style={"display": "none"}
                                ),
                                dcc.Store(id="deposits-view-type", data="bar"),
                                dcc.Store(id="deposits-table-data", data="")
                            ], className="ms-auto d-flex align-items-center")
                        ], className="d-flex align-items-center w-100")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        html.Div(id="deposits-installments-content", style={"minHeight": "320px", "paddingBottom": "10px"})
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, md=6, lg=6, className="mb-4")
        ]),
        
        # Collections and Targets Comparison
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Span([
                            html.I(className="fas fa-chart-bar me-2"),
                            "Collections Analysis"
                        ], className="fw-bold")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Graph(id="collections-chart", style={"height": "340px"})
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, md=6, lg=6, className="mb-4"),
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        dcc.Graph(id="targets-vs-achieved-chart", style={"height": "420px"})
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, md=6, lg=6, className="mb-4")
        ])
    ], id="main-content", className="mt-4", fluid=True, style={"paddingTop": "20px"}),

    # Right-side insights panel for sales analysis graphs
    html.Div(
        html.Div([
            html.Div([
                html.H5(id="sales-insights-panel-title", className="mb-0", style={"fontSize": "1rem", "marginBottom": "0"}),
                dbc.Button(html.I(className="fas fa-times"), id="sales-insights-panel-close-btn", color="secondary", size="sm")
            ], className="d-flex justify-content-between align-items-center mb-3"),
            html.Div(id="sales-insights-panel-body", style={"fontSize": "0.9rem", "lineHeight": "1.4"}),
        ], style={"fontSize": "0.9rem"}),
        id="sales-insights-panel",
        style={
            "display": "none",
            "position": "fixed",
            "top": "72px",
            "right": "0",
            "width": "25vw",
            "maxWidth": "360px",
            "minWidth": "280px",
            "height": "calc(100vh - 72px)",
            "backgroundColor": "#ffffff",
            "borderLeft": "1px solid #dee2e6",
            "boxShadow": "-4px 0 14px rgba(0,0,0,0.08)",
            "zIndex": "1050",
            "overflowY": "auto",
            "padding": "0.9rem"
        }
    ),

    # Modals for detailed analysis
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Total Sales Analysis")),
        dbc.ModalBody(id="total-sales-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-total-sales-modal", className="ml-auto")
        ),
    ], id="total-sales-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Total Stands Sold Analysis")),
        dbc.ModalBody(id="total-stands-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-total-stands-modal", className="ml-auto")
        ),
    ], id="total-stands-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Average Sale Value Analysis")),
        dbc.ModalBody(id="average-sale-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-average-sale-modal", className="ml-auto")
        ),
    ], id="average-sale-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Top Agent Analysis")),
        dbc.ModalBody(id="top-agent-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-top-agent-modal", className="ml-auto")
        ),
    ], id="top-agent-modal", size="lg"),
    
    # Graph analysis modals
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Project Sales Comparison Analysis")),
        dbc.ModalBody(id="project-sales-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-project-sales-modal", className="ml-auto")
        ),
    ], id="project-sales-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Agent Sales Analysis")),
        dbc.ModalBody(id="agent-sales-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-agent-sales-modal", className="ml-auto")
        ),
    ], id="agent-sales-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Targets vs Achieved Analysis")),
        dbc.ModalBody(id="targets-achieved-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-targets-achieved-modal", className="ml-auto")
        ),
    ], id="targets-achieved-modal", size="lg"),

    # Collections detailed modal (opened when a collections bar is clicked)
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Collections Breakdown")),
        dbc.ModalBody(id="collections-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-collections-modal", className="ml-auto")
        ),
    ], id="collections-modal", size="lg"),
    
    # Download component for PDF generation
    dcc.Download(id="sales-analysis-download-pdf"),
])

# Modal open/close callbacks for metric cards
@callback(
    Output("total-sales-modal", "is_open"),
    [Input("total-sales-info", "n_clicks"),
     Input("close-total-sales-modal", "n_clicks")],
    [State("total-sales-modal", "is_open")],
)
def toggle_total_sales_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("total-stands-modal", "is_open"),
    [Input("total-stands-info", "n_clicks"),
     Input("close-total-stands-modal", "n_clicks")],
    [State("total-stands-modal", "is_open")],
)
def toggle_total_stands_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("average-sale-modal", "is_open"),
    [Input("average-sale-info", "n_clicks"),
     Input("close-average-sale-modal", "n_clicks")],
    [State("average-sale-modal", "is_open")],
)
def toggle_average_sale_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("top-agent-modal", "is_open"),
    [Input("top-agent-info", "n_clicks"),
     Input("close-top-agent-modal", "n_clicks")],
    [State("top-agent-modal", "is_open")],
)
def toggle_top_agent_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

# Modal open/close callbacks for graphs
@callback(
    Output("project-sales-modal", "is_open"),
    [Input("project-sales-chart", "clickData"),
     Input("close-project-sales-modal", "n_clicks")],
    [State("project-sales-modal", "is_open")],
)
def toggle_project_sales_modal(clickData, n2, is_open):
    return False

@callback(
    Output("agent-sales-modal", "is_open"),
    [Input("agent-sales-chart", "clickData"),
     Input("close-agent-sales-modal", "n_clicks")],
    [State("agent-sales-modal", "is_open")],
)
def toggle_agent_sales_modal(clickData, n2, is_open):
    return False

@callback(
    Output("targets-achieved-modal", "is_open"),
    [Input("targets-vs-achieved-chart", "clickData"),
     Input("close-targets-achieved-modal", "n_clicks")],
    [State("targets-achieved-modal", "is_open")],
)
def toggle_targets_achieved_modal(clickData, n2, is_open):
    return False


# Open collections modal when a bar in the collections chart is clicked
@callback(
    Output("collections-modal", "is_open"),
    [Input("collections-chart", "clickData"),
     Input("close-collections-modal", "n_clicks")],
    [State("collections-modal", "is_open")]
)
def toggle_collections_modal(clickData, n2, is_open):
    return False


@callback(
    Output("sales-insights-panel", "style", allow_duplicate = True),
    Output("sales-insights-panel-title", "children", allow_duplicate = True),
    Output("main-content", "style", allow_duplicate=True),
    [
        Input("project-sales-chart", "clickData"),
        Input("agent-sales-chart", "clickData"),
        Input("targets-vs-achieved-chart", "clickData"),
        Input("collections-chart", "clickData"),
        Input("project-phases-chart", "clickData"),
        Input("payment-distribution-chart", "clickData"),
        Input("project-sales-insights-btn", "n_clicks"),
        Input("agent-sales-insights-btn", "n_clicks"),
        Input("sales-insights-panel-close-btn", "n_clicks"),
    ],
    [State("sales-insights-panel", "style")],
    prevent_initial_call=True
)
def toggle_sales_insights_panel(
    project_sales_click,
    agent_sales_click,
    targets_click,
    collections_click,
    project_phases_click,
    payment_distribution_click,
    project_insights_clicks,
    agent_insights_clicks,
    close_clicks,
    panel_style,
):
    if panel_style is None:
        panel_style = {
            "display": "none",
            "position": "fixed",
            "top": "72px",
            "right": "0",
            "width": "25vw",
            "maxWidth": "360px",
            "minWidth": "280px",
            "height": "calc(100vh - 72px)",
            "backgroundColor": "#ffffff",
            "borderLeft": "1px solid #dee2e6",
            "boxShadow": "-4px 0 14px rgba(0,0,0,0.08)",
            "zIndex": "1050",
            "overflowY": "auto",
            "padding": "0.9rem"
        }

    triggered_id = ctx.triggered_id
    if triggered_id == "sales-insights-panel-close-btn":
        panel_style["display"] = "none"
        return panel_style, dash.no_update, {"position": "relative", "marginRight": "0", "transition": "margin-right 0.3s"}

    # Only open the panel when a meaningful click or button event occurs.
    # Check for clickData presence for chart clicks to avoid opening on initial render.
    if triggered_id == "project-sales-chart" or triggered_id == "project-sales-insights-btn":
        panel_style["display"] = "block"
        return panel_style, "Project Sales Insights", {"position": "relative", "marginRight": "25vw", "transition": "margin-right 0.3s"}
    if triggered_id == "agent-sales-chart" or triggered_id == "agent-sales-insights-btn":
        panel_style["display"] = "block"
        return panel_style, "Agent Sales Insights", {"position": "relative", "marginRight": "25vw", "transition": "margin-right 0.3s"}
    if triggered_id == "targets-vs-achieved-chart":
        # ensure clickData exists
        if targets_click:
            panel_style["display"] = "block"
            return panel_style, "Targets vs Achieved Insights", {"position": "relative", "marginRight": "25vw", "transition": "margin-right 0.3s"}
        return panel_style, dash.no_update, {"position": "relative"}
    if triggered_id == "collections-chart":
        if collections_click:
            panel_style["display"] = "block"
            return panel_style, "Collections Insights", {"position": "relative", "marginRight": "25vw", "transition": "margin-right 0.3s"}
        return panel_style, dash.no_update, {"position": "relative"}
    if triggered_id == "project-phases-chart":
        if project_phases_click:
            panel_style["display"] = "block"
            return panel_style, "Project Phases Insights", {"position": "relative", "marginRight": "25vw", "transition": "margin-right 0.3s"}
        return panel_style, dash.no_update, {"position": "relative"}
    if triggered_id == "payment-distribution-chart":
        if payment_distribution_click:
            panel_style["display"] = "block"
            return panel_style, "Payment Distribution Insights", {"position": "relative", "marginRight": "25vw", "transition": "margin-right 0.3s"}
        return panel_style, dash.no_update, {"position": "relative"}

    return panel_style, dash.no_update, {"position": "relative"}


@callback(
    Output("sales-insights-panel-body", "children", allow_duplicate=True),
    [Input("project-sales-insights-btn", "n_clicks"),
     Input("agent-sales-insights-btn", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value")],
    prevent_initial_call=True
)
def update_sales_insights_button_body(project_insights_clicks, agent_insights_clicks, selected_year, selected_month, selected_week):
    triggered_id = ctx.triggered_id
    if triggered_id == "project-sales-insights-btn":
        return html.Div(
            "Click a project bar to drill into project sales insights, or adjust the filters to change the analysis period.",
            className="text-muted"
        )
    if triggered_id == "agent-sales-insights-btn":
        return html.Div(
            "Click an agent bar to see agent-specific sales insights, or adjust the filters to change the analysis period.",
            className="text-muted"
        )
    return ""



@callback(
    Output("sales-insights-panel-body", "children", allow_duplicate=True),
    [Input("project-phases-chart", "clickData"),
     Input("payment-distribution-chart", "clickData")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value"),
     State("sales-phase-grouping-dropdown", "value")],
    prevent_initial_call=True
)
def update_phases_and_payments_insights(phases_click, payments_click, selected_year, selected_month, selected_week, project_id, phase_grouping):
    # If a phase bar was clicked
    clickData = phases_click if phases_click else payments_click
    if not clickData:
        return ""

    triggered = ctx.triggered_id
    engine = get_user_db_engine()
    if not engine:
        return html.Div("Database connection error", className="text-danger p-3")

    try:
        # Build date condition similar to other callbacks
        if selected_week and selected_month != 0:
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"

        if triggered == "project-phases-chart":
            # require a specific project selection
            if not project_id or project_id == 'all':
                return html.Div("Select a specific project to view phase insights.", className='text-muted p-3')

            try:
                clicked_label = str(phases_click['points'][0]['x']).strip()
            except Exception:
                clicked_label = None

            if not clicked_label:
                return html.Div("No phase selected.", className='text-muted p-3')

            # escape single quotes
            esc_label = clicked_label.replace("'", "''")

            if phase_grouping == 'general_plan':
                phase_join = "LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id"
                phase_where = f"gp.name = '{esc_label}'"
                phase_display = 'General Plan'
            else:
                phase_join = "LEFT JOIN class_categories cc ON ca.class_category_id = cc.id"
                phase_where = f"cc.name = '{esc_label}'"
                phase_display = 'Class Category'

            # current period totals
            q = f"""
            SELECT COUNT(*) AS stands_sold, COALESCE(SUM(ca.stand_value),0) AS total_sales, COALESCE(SUM(ca.deposit_amount),0) AS total_deposits
            FROM customer_accounts ca
            {phase_join}
            WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.project_id = {project_id} AND {phase_where}
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, q)
            stands = int(df.iloc[0]['stands_sold']) if not df.empty else 0
            sales = float(df.iloc[0]['total_sales']) if not df.empty else 0.0
            deposits = float(df.iloc[0]['total_deposits']) if not df.empty else 0.0

            # top agents in this phase
            q_agents = f"""
            SELECT ca.agent_name, COUNT(*) AS stands, COALESCE(SUM(ca.stand_value),0) AS total_sales
            FROM customer_accounts ca
            {phase_join}
            WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.project_id = {project_id} AND {phase_where}
            GROUP BY ca.agent_name
            ORDER BY total_sales DESC
            LIMIT 3
            """
            agents_df = cache_utils.cached_read_sql(session.get('user_id'), engine, q_agents)

            agent_list = []
            if not agents_df.empty:
                for _, r in agents_df.iterrows():
                    name = r['agent_name'] if r['agent_name'] else 'Unknown'
                    agent_list.append(html.Li(f"{name} — {int(r['stands']):,} stands, ${float(r['total_sales']):,.2f}"))

            body = [
                html.H5(f"{phase_display} — {clicked_label}", className='mb-2'),
                html.P(f"Period: {get_period_label(selected_year, selected_month, selected_week)}", className='text-muted'),
                html.P(f"Stands Sold: {stands:,}"),
                html.P(f"Total Sales: ${sales:,.2f}"),
                html.P(f"Total Deposits: ${deposits:,.2f}"),
                html.H6("Top Agents"),
                html.Ul(agent_list) if agent_list else html.P("No agent data available", className='text-muted')
            ]

            return html.Div(body)

        elif triggered == "payment-distribution-chart":
            try:
                clicked_label = str(payments_click['points'][0]['x']).strip()
            except Exception:
                clicked_label = None

            # compute totals similar to renderer
            project_filter = ""
            if project_id and project_id != 'all':
                project_filter = f"AND ca.project_id = {project_id}"

            # date-based queries for deposits and installments
            if selected_week and selected_month != 0:
                days_in_month = calendar.monthrange(selected_year, selected_month)[1]
                days_per_week = max(1, days_in_month // 4)
                start_day = (selected_week - 1) * days_per_week + 1
                end_day = min(selected_week * days_per_week, days_in_month)
                deposit_q = f"SELECT COALESCE(SUM(deposit_amount),0) AS total FROM customer_accounts ca WHERE DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year} AND ca.deleted = 0 {project_filter}"
                installment_q = f"SELECT COALESCE(SUM(cai.amount),0) AS total FROM customer_account_invoices cai INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id WHERE DAY(cai.transaction_date) BETWEEN {start_day} AND {end_day} AND MONTH(cai.transaction_date) = {selected_month} AND YEAR(cai.transaction_date) = {selected_year} AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}"
            elif selected_month != 0:
                deposit_q = f"SELECT COALESCE(SUM(deposit_amount),0) AS total FROM customer_accounts ca WHERE YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month} AND ca.deleted = 0 {project_filter}"
                installment_q = f"SELECT COALESCE(SUM(cai.amount),0) AS total FROM customer_account_invoices cai INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id WHERE YEAR(cai.transaction_date) = {selected_year} AND MONTH(cai.transaction_date) = {selected_month} AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}"
            else:
                deposit_q = f"SELECT COALESCE(SUM(deposit_amount),0) AS total FROM customer_accounts ca WHERE YEAR(ca.registration_date) = {selected_year} AND ca.deleted = 0 {project_filter}"
                installment_q = f"SELECT COALESCE(SUM(cai.amount),0) AS total FROM customer_account_invoices cai INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id WHERE YEAR(cai.transaction_date) = {selected_year} AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}"

            ddf = cache_utils.cached_read_sql(session.get('user_id'), engine, deposit_q)
            idf = cache_utils.cached_read_sql(session.get('user_id'), engine, installment_q)
            total_deposit = float(ddf.iloc[0]['total']) if not ddf.empty else 0.0
            total_installment = float(idf.iloc[0]['total']) if not idf.empty else 0.0
            total = total_deposit + total_installment

            def pct(x):
                return f"{(x/total*100):.1f}%" if total > 0 else "0.0%"

            if clicked_label:
                if clicked_label.lower().startswith('deposit'):
                    value = total_deposit
                    label = 'Deposits'
                else:
                    value = total_installment
                    label = 'Installments'
                body = [
                    html.H5(f"Payment Distribution — {label}", className='mb-2'),
                    html.P(f"Period: {get_period_label(selected_year, selected_month, selected_week)}", className='text-muted'),
                    html.P(f"Total {label}: ${value:,.2f}"),
                    html.P(f"Share of total payments: {pct(value)}"),
                ]
                # simple suggestion
                if label == 'Deposits' and total_deposit < total_installment:
                    body.append(html.P("Deposits are lower than installments — consider reviewing upfront payment incentives.", className='text-muted'))
                if label == 'Installments' and total_installment < total_deposit:
                    body.append(html.P("Installments are lower than deposits — confirm installment schedules and collections.", className='text-muted'))
                return html.Div(body)

            return html.Div([html.P("No payment category selected.", className='text-muted')])

    except Exception as e:
        return html.Div(f"Error generating insights: {str(e)}", className='text-danger p-2')
    finally:
        if engine:
            engine.dispose()


@callback(
    Output("sales-insights-panel-body", "children", allow_duplicate=True),
    [Input("collections-chart", "clickData")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value")],
    prevent_initial_call=True
)
def update_collections_modal(clickData, selected_year, selected_month, selected_week, project_id):
    if not clickData:
        return ""

    engine = get_user_db_engine()
    if not engine:
        return html.Div("Database connection error", className="text-danger p-3")

    try:
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"

        # Determine chart granularity from filters and the clicked bar label
        clicked_x = None
        try:
            clicked_x = clickData['points'][0]['x']
        except Exception:
            clicked_x = None

        # Determine period mode: day (weekly detail), week (monthly detail), month (yearly detail)
        if selected_week and selected_month and selected_month != 0:
            period_mode = 'day'
        elif selected_month and selected_month != 0:
            period_mode = 'week'
        else:
            period_mode = 'month'

        # Helper to build SQL WHERE for a specific day range
        def day_range_where(start_day, end_day, month, year):
            return f"DAY(t.transaction_date) BETWEEN {start_day} AND {end_day} AND MONTH(t.transaction_date) = {month} AND YEAR(t.transaction_date) = {year}"

        # Build specific WHERE conditions based on clicked bar
        if period_mode == 'day' and clicked_x:
            # clicked_x expected like 'Day 5'
            try:
                day_num = int(''.join([c for c in str(clicked_x) if c.isdigit()]))
            except Exception:
                day_num = None

            if day_num:
                current_cond = f"DAY(t.transaction_date) = {day_num} AND MONTH(t.transaction_date) = {selected_month} AND YEAR(t.transaction_date) = {selected_year}"
                # previous day
                if day_num > 1:
                    prev_cond = f"DAY(t.transaction_date) = {day_num-1} AND MONTH(t.transaction_date) = {selected_month} AND YEAR(t.transaction_date) = {selected_year}"
                else:
                    # previous day falls in previous month
                    prev_month = selected_month - 1 if selected_month > 1 else 12
                    prev_year = selected_year if selected_month > 1 else selected_year - 1
                    last_day_prev = calendar.monthrange(prev_year, prev_month)[1]
                    prev_cond = f"DAY(t.transaction_date) = {last_day_prev} AND MONTH(t.transaction_date) = {prev_month} AND YEAR(t.transaction_date) = {prev_year}"
                # previous year same day/month
                prev_year_cond = f"DAY(t.transaction_date) = {day_num} AND MONTH(t.transaction_date) = {selected_month} AND YEAR(t.transaction_date) = {selected_year-1}"
            else:
                # Fallback to whole current selection
                current_cond = f"YEAR(t.transaction_date) = {selected_year}"
                prev_cond = f"YEAR(t.transaction_date) = {selected_year-1}"
                prev_year_cond = f"YEAR(t.transaction_date) = {selected_year-1}"

        elif period_mode == 'week' and clicked_x:
            # clicked_x expected like 'Week 2'
            try:
                week_num = int(''.join([c for c in str(clicked_x) if c.isdigit()]))
            except Exception:
                week_num = None

            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)

            if week_num:
                start_day = (week_num - 1) * days_per_week + 1
                end_day = min(week_num * days_per_week, days_in_month)
                current_cond = day_range_where(start_day, end_day, selected_month, selected_year)

                # previous period (previous week or previous month's last week)
                if week_num > 1:
                    prev_week = week_num - 1
                    p_start = (prev_week - 1) * days_per_week + 1
                    p_end = min(prev_week * days_per_week, days_in_month)
                    prev_cond = day_range_where(p_start, p_end, selected_month, selected_year)
                else:
                    # previous month
                    p_month = selected_month - 1 if selected_month > 1 else 12
                    p_year = selected_year if selected_month > 1 else selected_year - 1
                    p_days_in_month = calendar.monthrange(p_year, p_month)[1]
                    p_days_per_week = max(1, p_days_in_month // 4)
                    p_start = (4 - 1) * p_days_per_week + 1
                    p_end = p_days_in_month
                    prev_cond = day_range_where(p_start, p_end, p_month, p_year)

                # previous year same week number within same month
                py_year = selected_year - 1
                py_days_in_month = calendar.monthrange(py_year, selected_month)[1]
                py_days_per_week = max(1, py_days_in_month // 4)
                py_start = (week_num - 1) * py_days_per_week + 1
                py_end = min(week_num * py_days_per_week, py_days_in_month)
                prev_year_cond = day_range_where(py_start, py_end, selected_month, py_year)
            else:
                current_cond = f"YEAR(t.transaction_date) = {selected_year} AND MONTH(t.transaction_date) = {selected_month}"
                prev_cond = f"YEAR(t.transaction_date) = {selected_year} AND MONTH(t.transaction_date) = {selected_month}"
                prev_year_cond = f"YEAR(t.transaction_date) = {selected_year-1} AND MONTH(t.transaction_date) = {selected_month}"

        else:
            # period_mode == 'month' (yearly chart) - clicked_x expected like 'Jan'
            month_map = {m[:3]: i+1 for i, m in enumerate(calendar.month_name) if m}
            clicked_label = str(clicked_x).strip() if clicked_x else None
            month_num = None
            if clicked_label:
                # try direct month name match (Jan, Feb, ... or January)
                key = clicked_label[:3]
                month_num = month_map.get(key.title())
                if month_num is None:
                    # try full month name
                    for i, name in enumerate(calendar.month_name):
                        if name and name.lower() == clicked_label.lower():
                            month_num = i
                            break

            if month_num:
                current_cond = f"MONTH(t.transaction_date) = {month_num} AND YEAR(t.transaction_date) = {selected_year}"
                # previous month
                if month_num > 1:
                    prev_month = month_num - 1
                    prev_year = selected_year
                else:
                    prev_month = 12
                    prev_year = selected_year - 1
                prev_cond = f"MONTH(t.transaction_date) = {prev_month} AND YEAR(t.transaction_date) = {prev_year}"
                # previous year same month
                prev_year_cond = f"MONTH(t.transaction_date) = {month_num} AND YEAR(t.transaction_date) = {selected_year-1}"
            else:
                current_cond = f"YEAR(t.transaction_date) = {selected_year}"
                prev_cond = f"YEAR(t.transaction_date) = {selected_year-1}"
                prev_year_cond = f"YEAR(t.transaction_date) = {selected_year-1}"

        def q_by_payment(where_cond):
            q = f"""
            SELECT COALESCE(TRIM(pt.name), 'Unknown') AS payment_title, SUM(t.amount) AS amount
            FROM transactions t
            LEFT JOIN payment_titles pt ON t.payment_title_id = pt.id
            INNER JOIN customer_accounts ca ON t.customer_account_id = ca.id
            WHERE {where_cond} AND t.transaction_type_id = 3 AND t.suspense = 1 AND t.posted = 0 AND t.deleted = 0 {project_filter}
            GROUP BY COALESCE(TRIM(pt.name), 'Unknown')
            ORDER BY amount DESC
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, q)
            if not df.empty and 'payment_title' in df.columns:
                df['payment_title'] = df['payment_title'].astype(str).str.strip()
            return df

        cur_df = q_by_payment(current_cond)
        prev_df = q_by_payment(prev_cond)
        prev_year_df = q_by_payment(prev_year_cond)

        merged = pd.DataFrame()
        if not cur_df.empty:
            merged = cur_df.rename(columns={'amount':'current_amount'})[['payment_title','current_amount']]
        if not prev_df.empty:
            tmp = prev_df.rename(columns={'amount':'prev_amount'})[['payment_title','prev_amount']]
            if 'payment_title' in tmp.columns:
                tmp['payment_title'] = tmp['payment_title'].astype(str).str.strip()
            merged = pd.merge(merged, tmp, on='payment_title', how='outer') if not merged.empty else tmp
        if not prev_year_df.empty:
            tmp2 = prev_year_df.rename(columns={'amount':'prev_year_amount'})[['payment_title','prev_year_amount']]
            if 'payment_title' in tmp2.columns:
                tmp2['payment_title'] = tmp2['payment_title'].astype(str).str.strip()
            merged = pd.merge(merged, tmp2, on='payment_title', how='outer') if not merged.empty else tmp2

        if merged.empty:
            return html.Div("No collections data for selected period", className='p-3 text-muted')

        merged = merged.fillna(0)
        # Ensure all expected amount columns exist to avoid KeyError when sorting/indexing
        for col in ['current_amount', 'prev_amount', 'prev_year_amount']:
            if col not in merged.columns:
                merged[col] = 0.0
        for c in ['current_amount','prev_amount','prev_year_amount']:
            # convert to float and round where present
            if c in merged.columns:
                merged[c] = merged[c].astype(float).round(2)

        # Totals
        total_current = float(merged['current_amount'].sum()) if 'current_amount' in merged.columns else 0.0
        total_prev = float(merged['prev_amount'].sum()) if 'prev_amount' in merged.columns else 0.0
        total_prev_year = float(merged['prev_year_amount'].sum()) if 'prev_year_amount' in merged.columns else 0.0

        # Determine project name for title
        project_name = 'All Projects'
        if project_id and project_id != 'all':
            try:
                proj_q = f"SELECT name FROM Projects WHERE id = {project_id}"
                proj_df = cache_utils.cached_read_sql(session.get('user_id'), engine, proj_q)
                if not proj_df.empty:
                    project_name = proj_df.iloc[0]['name']
            except Exception:
                pass

        # Friendly period labels based on what was clicked
        def friendly_label():
            # Use clicked_x from earlier logic if available
            try:
                clicked_x = clickData['points'][0]['x']
            except Exception:
                clicked_x = None

            if period_mode == 'day' and clicked_x:
                return f"Day {clicked_x} {calendar.month_name[selected_month]} {selected_year}"
            if period_mode == 'week' and clicked_x:
                return f"{clicked_x} {calendar.month_name[selected_month]} {selected_year}"
            if period_mode == 'month' and clicked_x:
                # clicked_x might be 'Jan' or 'January'
                label = str(clicked_x)
                return f"{label} {selected_year}"
            # fallback
            if period_mode == 'month':
                return f"Year {selected_year}"
            if period_mode == 'week':
                return f"{calendar.month_name[selected_month]} {selected_year}"
            return str(selected_year)

        period_label = friendly_label()

        # Build natural language summary
        def change_text(curr, prev):
            diff = curr - prev
            if prev == 0:
                if curr == 0:
                    return "no change"
                return f"an increase of ${diff:,.2f} (no prior period to compare)"
            pct = (diff / prev) * 100
            verb = "increase" if diff > 0 else "decrease" if diff < 0 else "no change"
            return f"{verb} of ${abs(diff):,.2f} ({pct:+.1f}%)"

        summary_sentence = html.Div([
            html.H5(f"Collections — {period_label}", className='mb-2'),
            html.P(f"Project: {project_name}", className='text-muted'),
            html.P(f"For {period_label} the total collections were ${total_current:,.2f}; the previous period total was ${total_prev:,.2f} and the same period last year was ${total_prev_year:,.2f}. This represents {change_text(total_current, total_prev)} compared to the previous period and {change_text(total_current, total_prev_year)} compared to last year.")
        ], className='mb-3')

        # Prepare per-payment-title comparison sentences (amounts bolded)
        comparisons = []
        for _, row in merged.sort_values('current_amount', ascending=False).iterrows():
            title = row.get('payment_title', 'Unknown')
            cur = float(row.get('current_amount', 0.0))
            prev = float(row.get('prev_amount', 0.0)) if 'prev_amount' in row else 0.0
            pyear = float(row.get('prev_year_amount', 0.0)) if 'prev_year_amount' in row else 0.0
            comparisons.append(html.P([
                html.Span(f"{title}: "),
                html.Strong(f"${cur:,.2f}"),
                html.Span(" (previous: "),
                html.Strong(f"${prev:,.2f}"),
                html.Span("; last year: "),
                html.Strong(f"${pyear:,.2f}"),
                html.Span(").")
            ], className='mb-1'))

        # Data table for exact numbers
        table = dash_table.DataTable(
            data=merged.to_dict('records'),
            columns=[
                {'name': 'Payment Title', 'id': 'payment_title'},
                {'name': 'Current', 'id': 'current_amount', 'type': 'numeric', 'format': {'specifier': ',.2f'}},
                {'name': 'Previous Period', 'id': 'prev_amount', 'type': 'numeric', 'format': {'specifier': ',.2f'}},
                {'name': 'Previous Year', 'id': 'prev_year_amount', 'type': 'numeric', 'format': {'specifier': ',.2f'}}
            ],
            page_size=10,
            style_table={'overflowX': 'auto'},
            style_cell={'textAlign': 'left', 'padding': '6px'},
            style_header={'fontWeight': 'bold'}
        )

        # Find top and bottom payment titles
        top_row = merged.loc[merged['current_amount'].idxmax()] if 'current_amount' in merged.columns and not merged.empty else None
        bottom_row = merged.loc[merged['current_amount'].idxmin()] if 'current_amount' in merged.columns and not merged.empty else None

        # Build conclusion items with bold amounts
        conclusion_items = []
        if top_row is not None:
            conclusion_items.append(html.Li([html.Span("Highest: "), html.Strong(f"{top_row['payment_title']}"), html.Span(f" with ${float(top_row['current_amount']):,.2f}.")]))
        if bottom_row is not None:
            conclusion_items.append(html.Li([html.Span("Lowest: "), html.Strong(f"{bottom_row['payment_title']}"), html.Span(f" with ${float(bottom_row['current_amount']):,.2f}.")]))

        # Suggestions (simple heuristics)
        if top_row is not None:
            conclusion_items.append(html.Li(f"Consider maintaining or boosting promotions for {top_row['payment_title']} which is performing best."))
        if bottom_row is not None:
            conclusion_items.append(html.Li(f"Investigate why {bottom_row['payment_title']} is low; review billing or collection processes for that category."))

        conclusion = html.Div([
            html.H6("Conclusion", className='mt-3'),
            html.Ul(conclusion_items)
        ])

        return html.Div([summary_sentence, html.H6("Breakdown by Payment Title"), html.Div(comparisons), table, conclusion])
    except Exception as e:
        return html.Div(f"Error: {str(e)}", className='text-danger p-2')
    finally:
        if engine:
            engine.dispose()

# Helper function to get previous period dates
def get_previous_period_dates(selected_year, selected_month, selected_week):
    """Get previous year/month/week for comparison"""
    if selected_week and selected_month and selected_month != 0:
        # Weekly comparison - previous week
        if selected_week > 1:
            prev_week = selected_week - 1
            prev_year = selected_year
        else:
            # Go to last week of previous month/year
            prev_year = selected_year
            prev_week = 4  # Approximate
        return prev_year, selected_month, prev_week
    elif selected_month and selected_month != 0:
        # Monthly comparison - previous month
        if selected_month > 1:
            prev_month = selected_month - 1
            prev_year = selected_year
        else:
            prev_month = 12
            prev_year = selected_year - 1
        return prev_year, prev_month, 0
    else:
        # Yearly comparison - previous year
        return selected_year - 1, 0, 0

def get_period_type(month, week):
    if week and month and month != 0:
        return "Week"
    elif month and month != 0:
        return "Month"
    else:
        return "Year"

# Modal content callbacks for metric cards
@callback(
    Output("total-sales-modal-body", "children"),
    [Input("total-sales-info", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value")]
)
def update_total_sales_modal(n_clicks, selected_year, selected_month, selected_week, project_id):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Build project filter
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
        
        # Current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        where_clause = f"WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Previous period data
        prev_year, prev_month, prev_week = get_previous_period_dates(selected_year, selected_month, selected_week)
        if prev_week and prev_month and prev_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year, prev_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (prev_week - 1) * days_per_week + 1
            end_day = min(prev_week * days_per_week, days_in_month)
            prev_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {prev_month} AND YEAR(ca.registration_date) = {prev_year}"
        elif prev_month and prev_month != 0:
            # Monthly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year} AND MONTH(ca.registration_date) = {prev_month}"
        else:
            # Yearly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year}"
        
        prev_where_clause = f"WHERE {prev_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Previous year data
        prev_year_val = selected_year - 1
        if selected_week and selected_month and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year_val, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            prev_year_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {prev_year_val}"
        elif selected_month and selected_month != 0:
            # Monthly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val}"
        
        prev_year_where_clause = f"WHERE {prev_year_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Get current period data
        current_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {where_clause}
        """
        try:
            current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query, params=None, timeout=600)
        except Exception:
            current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_sales = float(current_df.iloc[0]['total_sales']) if not current_df.empty and current_df.iloc[0]['total_sales'] else 0
        current_stands = int(current_df.iloc[0]['total_stands']) if not current_df.empty and current_df.iloc[0]['total_stands'] else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_where_clause}
        """
        try:
            prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query, params=None, timeout=600)
        except Exception:
            prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_sales = float(prev_df.iloc[0]['total_sales']) if not prev_df.empty and prev_df.iloc[0]['total_sales'] else 0
        prev_stands = int(prev_df.iloc[0]['total_stands']) if not prev_df.empty and prev_df.iloc[0]['total_stands'] else 0
        
        # Get previous year data
        prev_year_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_year_where_clause}
        """
        try:
            prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query, params=None, timeout=600)
        except Exception:
            prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query)
        prev_year_sales = float(prev_year_df.iloc[0]['total_sales']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_sales'] else 0
        prev_year_stands = int(prev_year_df.iloc[0]['total_stands']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_stands'] else 0
        
        # Calculate changes and percentages
        period_change = current_sales - prev_sales
        period_percentage_change = ((period_change / prev_sales) * 100) if prev_sales != 0 else 0
        
        year_change = current_sales - prev_year_sales
        year_percentage_change = ((year_change / prev_year_sales) * 100) if prev_year_sales != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        prev_period_label = get_period_label(prev_year, prev_month, prev_week)
        
        content = [
            html.H5(f"Total Sales Analysis for {period_label}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${current_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{current_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6(f"Previous {get_period_type(selected_month, selected_week)}", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{prev_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_year_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{prev_year_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4)
            ]), 
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                f"Change vs Previous {get_period_type(selected_month, selected_week)}: ",
                html.Span(f"${period_change:+,.2f}", className="fw-bold " + ("text-success" if period_change >= 0 else "text-danger")),
                html.Span(f" ({period_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if period_percentage_change >= 0 else "text-danger"))
            ]),
            html.P([
                "Change vs Previous Year: ",
                html.Span(f"${year_change:+,.2f}", className="fw-bold " + ("text-success" if year_change >= 0 else "text-danger")),
                html.Span(f" ({year_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if year_percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(period_percentage_change))) if abs(period_percentage_change) <= 100 else 100,
                    label=f"{abs(period_percentage_change):.1f}%" if abs(period_percentage_change) <= 100 else "100%+",
                    striped=abs(period_percentage_change) > 50,
                    animated=abs(period_percentage_change) > 50,
                    color="success" if period_change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_sales_conclusion("Total Sales", current_sales, prev_sales, period_change, period_percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("total-stands-modal-body", "children"),
    [Input("total-stands-info", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value")]
)
def update_total_stands_modal(n_clicks, selected_year, selected_month, selected_week, project_id):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Build project filter
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
        
        # Current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        where_clause = f"WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Previous period data
        prev_year, prev_month, prev_week = get_previous_period_dates(selected_year, selected_month, selected_week)
        if prev_week and prev_month and prev_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year, prev_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (prev_week - 1) * days_per_week + 1
            end_day = min(prev_week * days_per_week, days_in_month)
            prev_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {prev_month} AND YEAR(ca.registration_date) = {prev_year}"
        elif prev_month and prev_month != 0:
            # Monthly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year} AND MONTH(ca.registration_date) = {prev_month}"
        else:
            # Yearly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year}"
        
        prev_where_clause = f"WHERE {prev_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Previous year data
        prev_year_val = selected_year - 1
        if selected_week and selected_month and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year_val, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            prev_year_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {prev_year_val}"
        elif selected_month and selected_month != 0:
            # Monthly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val}"
        
        prev_year_where_clause = f"WHERE {prev_year_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Get current period data
        current_query = f"""
        SELECT COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {where_clause}
        """
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_stands = int(current_df.iloc[0]['total_stands']) if not current_df.empty and current_df.iloc[0]['total_stands'] else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_where_clause}
        """
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_stands = int(prev_df.iloc[0]['total_stands']) if not prev_df.empty and prev_df.iloc[0]['total_stands'] else 0
        
        # Get previous year data
        prev_year_query = f"""
        SELECT COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_year_where_clause}
        """
        prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query)
        prev_year_stands = int(prev_year_df.iloc[0]['total_stands']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_stands'] else 0
        
        # Calculate changes and percentages
        period_change = current_stands - prev_stands
        period_percentage_change = ((period_change / prev_stands) * 100) if prev_stands != 0 else 0
        
        year_change = current_stands - prev_year_stands
        year_percentage_change = ((year_change / prev_year_stands) * 100) if prev_year_stands != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        prev_period_label = get_period_label(prev_year, prev_month, prev_week)
        
        content = [
            html.H5(f"Total Stands Sold Analysis for {period_label}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"{current_stands:,}", className="text-primary", style={"fontSize": "10px"}),
                            html.P("Stands Sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6(f"Previous {get_period_type(selected_month, selected_week)}", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"{prev_stands:,}", className="text-primary", style={"fontSize": "10px"}),
                            html.P("Stands Sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"{prev_year_stands:,}", className="text-primary", style={"fontSize": "10px"}),
                            html.P("Stands Sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                f"Change vs Previous {get_period_type(selected_month, selected_week)}: ",
                html.Span(f"{period_change:+,}", className="fw-bold " + ("text-success" if period_change >= 0 else "text-danger")),
                html.Span(f" ({period_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if period_percentage_change >= 0 else "text-danger"))
            ]),
            html.P([
                "Change vs Previous Year: ",
                html.Span(f"{year_change:+,}", className="fw-bold " + ("text-success" if year_change >= 0 else "text-danger")),
                html.Span(f" ({year_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if year_percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(period_percentage_change))) if abs(period_percentage_change) <= 100 else 100,
                    label=f"{abs(period_percentage_change):.1f}%" if abs(period_percentage_change) <= 100 else "100%+",
                    striped=abs(period_percentage_change) > 50,
                    animated=abs(period_percentage_change) > 50,
                    color="success" if period_change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_sales_conclusion("Total Stands", current_stands, prev_stands, period_change, period_percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("average-sale-modal-body", "children"),
    [Input("average-sale-info", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value")]
)
def update_average_sale_modal(n_clicks, selected_year, selected_month, selected_week, project_id):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Build project filter
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
        
        # Current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        where_clause = f"WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Previous period data
        prev_year, prev_month, prev_week = get_previous_period_dates(selected_year, selected_month, selected_week)
        if prev_week and prev_month and prev_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year, prev_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (prev_week - 1) * days_per_week + 1
            end_day = min(prev_week * days_per_week, days_in_month)
            prev_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {prev_month} AND YEAR(ca.registration_date) = {prev_year}"
        elif prev_month and prev_month != 0:
            # Monthly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year} AND MONTH(ca.registration_date) = {prev_month}"
        else:
            # Yearly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year}"
        
        prev_where_clause = f"WHERE {prev_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Previous year data
        prev_year_val = selected_year - 1
        if selected_week and selected_month and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year_val, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            prev_year_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {prev_year_val}"
        elif selected_month and selected_month != 0:
            # Monthly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val}"
        
        prev_year_where_clause = f"WHERE {prev_year_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}"
        
        # Get current period data
        current_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {where_clause}
        """
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_sales = float(current_df.iloc[0]['total_sales']) if not current_df.empty and current_df.iloc[0]['total_sales'] else 0
        current_stands = int(current_df.iloc[0]['total_stands']) if not current_df.empty and current_df.iloc[0]['total_stands'] else 0
        current_average = current_sales / current_stands if current_stands > 0 else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_where_clause}
        """
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_sales = float(prev_df.iloc[0]['total_sales']) if not prev_df.empty and prev_df.iloc[0]['total_sales'] else 0
        prev_stands = int(prev_df.iloc[0]['total_stands']) if not prev_df.empty and prev_df.iloc[0]['total_stands'] else 0
        prev_average = prev_sales / prev_stands if prev_stands > 0 else 0
        
        # Get previous year data
        prev_year_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_year_where_clause}
        """
        prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query)
        prev_year_sales = float(prev_year_df.iloc[0]['total_sales']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_sales'] else 0
        prev_year_stands = int(prev_year_df.iloc[0]['total_stands']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_stands'] else 0
        prev_year_average = prev_year_sales / prev_year_stands if prev_year_stands > 0 else 0
        
        # Calculate changes and percentages
        period_change = current_average - prev_average
        period_percentage_change = ((period_change / prev_average) * 100) if prev_average != 0 else 0
        
        year_change = current_average - prev_year_average
        year_percentage_change = ((year_change / prev_year_average) * 100) if prev_year_average != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        prev_period_label = get_period_label(prev_year, prev_month, prev_week)
        
        content = [
            html.H5(f"Average Sale Value Analysis for {period_label}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${current_average:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"From ${current_sales:,.2f} / {current_stands:,} stands", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6(f"Previous {get_period_type(selected_month, selected_week)}", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_average:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"From ${prev_sales:,.2f} / {prev_stands:,} stands", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_year_average:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"From ${prev_year_sales:,.2f} / {prev_year_stands:,} stands", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=4)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                f"Change vs Previous {get_period_type(selected_month, selected_week)}: ",
                html.Span(f"${period_change:+,.2f}", className="fw-bold " + ("text-success" if period_change >= 0 else "text-danger")),
                html.Span(f" ({period_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if period_percentage_change >= 0 else "text-danger"))
            ]),
            html.P([
                "Change vs Previous Year: ",
                html.Span(f"${year_change:+,.2f}", className="fw-bold " + ("text-success" if year_change >= 0 else "text-danger")),
                html.Span(f" ({year_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if year_percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(period_percentage_change))) if abs(period_percentage_change) <= 100 else 100,
                    label=f"{abs(period_percentage_change):.1f}%" if abs(period_percentage_change) <= 100 else "100%+",
                    striped=abs(period_percentage_change) > 50,
                    animated=abs(period_percentage_change) > 50,
                    color="success" if period_change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_sales_conclusion("Average Sale Value", current_average, prev_average, period_change, period_percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("top-agent-modal-body", "children"),
    [Input("top-agent-info", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value")]
)
def update_top_agent_modal(n_clicks, selected_year, selected_month, selected_week, project_id):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Build project filter
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
        
        # Current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        where_clause = f"WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != '' {project_filter}"
        
        # Previous period data
        prev_year, prev_month, prev_week = get_previous_period_dates(selected_year, selected_month, selected_week)
        if prev_week and prev_month and prev_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year, prev_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (prev_week - 1) * days_per_week + 1
            end_day = min(prev_week * days_per_week, days_in_month)
            prev_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {prev_month} AND YEAR(ca.registration_date) = {prev_year}"
        elif prev_month and prev_month != 0:
            # Monthly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year} AND MONTH(ca.registration_date) = {prev_month}"
        else:
            # Yearly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year}"
        
        prev_where_clause = f"WHERE {prev_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != '' {project_filter}"
        
        # Previous year data
        prev_year_val = selected_year - 1
        if selected_week and selected_month and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year_val, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            prev_year_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {prev_year_val}"
        elif selected_month and selected_month != 0:
            # Monthly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val}"
        
        prev_year_where_clause = f"WHERE {prev_year_date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != ''"
        
        # Get current period data
        current_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        {where_clause}
        GROUP BY ca.agent_name
        ORDER BY total_sales DESC
        LIMIT 1
        """
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        if not current_df.empty:
            current_agent = str(current_df.iloc[0]['agent_name']) if current_df.iloc[0]['agent_name'] else "Unknown"
            current_sales = float(current_df.iloc[0]['total_sales']) if current_df.iloc[0]['total_sales'] else 0
            current_stands = int(current_df.iloc[0]['stands_sold']) if current_df.iloc[0]['stands_sold'] else 0
        else:
            current_agent = "N/A"
            current_sales = 0
            current_stands = 0
        
        # Get previous period data
        prev_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        {prev_where_clause}
        GROUP BY ca.agent_name
        ORDER BY total_sales DESC
        LIMIT 1
        """
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        if not prev_df.empty:
            prev_agent = str(prev_df.iloc[0]['agent_name']) if prev_df.iloc[0]['agent_name'] else "Unknown"
            prev_sales = float(prev_df.iloc[0]['total_sales']) if prev_df.iloc[0]['total_sales'] else 0
            prev_stands = int(prev_df.iloc[0]['stands_sold']) if prev_df.iloc[0]['stands_sold'] else 0
        else:
            prev_agent = "N/A"
            prev_sales = 0
            prev_stands = 0
        
        # Get previous year data
        prev_year_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        {prev_year_where_clause}
        GROUP BY ca.agent_name
        ORDER BY total_sales DESC
        LIMIT 1
        """
        prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query)
        if not prev_year_df.empty:
            prev_year_agent = str(prev_year_df.iloc[0]['agent_name']) if prev_year_df.iloc[0]['agent_name'] else "Unknown"
            prev_year_sales = float(prev_year_df.iloc[0]['total_sales']) if prev_year_df.iloc[0]['total_sales'] else 0
            prev_year_stands = int(prev_year_df.iloc[0]['stands_sold']) if prev_year_df.iloc[0]['stands_sold'] else 0
        else:
            prev_year_agent = "N/A"
            prev_year_sales = 0
            prev_year_stands = 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        prev_period_label = get_period_label(prev_year, prev_month, prev_week)
        
        content = [
            html.H5(f"Top Agent Analysis for {period_label}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period Top Agent", className="card-title", style={"fontSize": "10px"}),
                            html.H4(current_agent, className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"${current_sales:,.2f} from {current_stands:,} stands", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            html.Hr(),
            html.H6("Comparison with Previous Periods:", className="mt-3"),
            html.Ul([
                html.Li(f"Previous {get_period_type(selected_month, selected_week)} Top Agent: {prev_agent} (${prev_sales:,.2f} from {prev_stands:,} stands)"),
                html.Li(f"Previous Year Top Agent: {prev_year_agent} (${prev_year_sales:,.2f} from {prev_year_stands:,} stands)")
            ]),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_agent_conclusion(current_agent, current_sales, prev_agent, prev_sales))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

# Modal content callbacks for graphs
@callback(
    Output("sales-insights-panel-body", "children", allow_duplicate=True),
    [Input("project-sales-chart", "clickData")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value")],
     prevent_initial_call = True
)
def update_project_sales_modal(clickData, selected_year, selected_month, selected_week):
    if not clickData:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        project_name = clickData['points'][0]['x']
        
        # Current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        # Get project ID
        project_query = f"SELECT id FROM Projects WHERE name = '{project_name}'"
        try:
            project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query, params=None, timeout=600)
        except Exception:
            project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query)
        if project_df.empty:
            return "Project not found"
        project_id = project_df.iloc[0]['id']
        
        where_clause = f"WHERE {date_condition} AND ca.project_id = {project_id} AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Previous period data
        prev_year, prev_month, prev_week = get_previous_period_dates(selected_year, selected_month, selected_week)
        if prev_week and prev_month and prev_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year, prev_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (prev_week - 1) * days_per_week + 1
            end_day = min(prev_week * days_per_week, days_in_month)
            prev_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {prev_month} AND YEAR(ca.registration_date) = {prev_year}"
        elif prev_month and prev_month != 0:
            # Monthly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year} AND MONTH(ca.registration_date) = {prev_month}"
        else:
            # Yearly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year}"
        
        prev_where_clause = f"WHERE {prev_date_condition} AND ca.project_id = {project_id} AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Previous year data
        prev_year_val = selected_year - 1
        if selected_week and selected_month and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year_val, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            prev_year_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {prev_year_val}"
        elif selected_month and selected_month != 0:
            # Monthly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val}"
        
        prev_year_where_clause = f"WHERE {prev_year_date_condition} AND ca.project_id = {project_id} AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Get current period data
        current_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {where_clause}
        """
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_sales = float(current_df.iloc[0]['total_sales']) if not current_df.empty and current_df.iloc[0]['total_sales'] else 0
        current_stands = int(current_df.iloc[0]['total_stands']) if not current_df.empty and current_df.iloc[0]['total_stands'] else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_where_clause}
        """
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_sales = float(prev_df.iloc[0]['total_sales']) if not prev_df.empty and prev_df.iloc[0]['total_sales'] else 0
        prev_stands = int(prev_df.iloc[0]['total_stands']) if not prev_df.empty and prev_df.iloc[0]['total_stands'] else 0
        
        # Get previous year data
        prev_year_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_year_where_clause}
        """
        prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query)
        prev_year_sales = float(prev_year_df.iloc[0]['total_sales']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_sales'] else 0
        prev_year_stands = int(prev_year_df.iloc[0]['total_stands']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_stands'] else 0
        
        # Calculate changes and percentages
        period_change = current_sales - prev_sales
        period_percentage_change = ((period_change / prev_sales) * 100) if prev_sales != 0 else 0
        
        year_change = current_sales - prev_year_sales
        year_percentage_change = ((year_change / prev_year_sales) * 100) if prev_year_sales != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        prev_period_label = get_period_label(prev_year, prev_month, prev_week)
        
        content = [
            html.H5(f"Project Sales Analysis: {project_name}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${current_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{current_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6(f"Previous {get_period_type(selected_month, selected_week)}", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{prev_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_year_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{prev_year_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                f"Change vs Previous {get_period_type(selected_month, selected_week)}: ",
                html.Span(f"${period_change:+,.2f}", className="fw-bold " + ("text-success" if period_change >= 0 else "text-danger")),
                html.Span(f" ({period_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if period_percentage_change >= 0 else "text-danger"))
            ]),
            html.P([
                "Change vs Previous Year: ",
                html.Span(f"${year_change:+,.2f}", className="fw-bold " + ("text-success" if year_change >= 0 else "text-danger")),
                html.Span(f" ({year_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if year_percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(period_percentage_change))) if abs(period_percentage_change) <= 100 else 100,
                    label=f"{abs(period_percentage_change):.1f}%" if abs(period_percentage_change) <= 100 else "100%+",
                    striped=abs(period_percentage_change) > 50,
                    animated=abs(period_percentage_change) > 50,
                    color="success" if period_change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_project_conclusion(project_name, current_sales, prev_sales, period_change, period_percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("sales-insights-panel-body", "children", allow_duplicate=True),
    [Input("agent-sales-chart", "clickData")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value")],
     prevent_initial_call = True
)
def update_agent_sales_modal(clickData, selected_year, selected_month, selected_week):
    if not clickData:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        agent_name = clickData['points'][0]['label']
        
        # Current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        where_clause = f"WHERE {date_condition} AND ca.agent_name = '{agent_name}' AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Previous period data
        prev_year, prev_month, prev_week = get_previous_period_dates(selected_year, selected_month, selected_week)
        if prev_week and prev_month and prev_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year, prev_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (prev_week - 1) * days_per_week + 1
            end_day = min(prev_week * days_per_week, days_in_month)
            prev_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {prev_month} AND YEAR(ca.registration_date) = {prev_year}"
        elif prev_month and prev_month != 0:
            # Monthly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year} AND MONTH(ca.registration_date) = {prev_month}"
        else:
            # Yearly filter
            prev_date_condition = f"YEAR(ca.registration_date) = {prev_year}"
        
        prev_where_clause = f"WHERE {prev_date_condition} AND ca.agent_name = '{agent_name}' AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Previous year data
        prev_year_val = selected_year - 1
        if selected_week and selected_month and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(prev_year_val, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            prev_year_date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {prev_year_val}"
        elif selected_month and selected_month != 0:
            # Monthly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            prev_year_date_condition = f"YEAR(ca.registration_date) = {prev_year_val}"
        
        prev_year_where_clause = f"WHERE {prev_year_date_condition} AND ca.agent_name = '{agent_name}' AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Get current period data
        current_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {where_clause}
        """
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_sales = float(current_df.iloc[0]['total_sales']) if not current_df.empty and current_df.iloc[0]['total_sales'] else 0
        current_stands = int(current_df.iloc[0]['total_stands']) if not current_df.empty and current_df.iloc[0]['total_stands'] else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_where_clause}
        """
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_sales = float(prev_df.iloc[0]['total_sales']) if not prev_df.empty and prev_df.iloc[0]['total_sales'] else 0
        prev_stands = int(prev_df.iloc[0]['total_stands']) if not prev_df.empty and prev_df.iloc[0]['total_stands'] else 0
        
        # Get previous year data
        prev_year_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {prev_year_where_clause}
        """
        prev_year_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_year_query)
        prev_year_sales = float(prev_year_df.iloc[0]['total_sales']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_sales'] else 0
        prev_year_stands = int(prev_year_df.iloc[0]['total_stands']) if not prev_year_df.empty and prev_year_df.iloc[0]['total_stands'] else 0
        
        # Calculate changes and percentages
        period_change = current_sales - prev_sales
        period_percentage_change = ((period_change / prev_sales) * 100) if prev_sales != 0 else 0
        
        year_change = current_sales - prev_year_sales
        year_percentage_change = ((year_change / prev_year_sales) * 100) if prev_year_sales != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        prev_period_label = get_period_label(prev_year, prev_month, prev_week)
        
        content = [
            html.H5(f"Agent Sales Analysis: {agent_name}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${current_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{current_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6(f"Previous {get_period_type(selected_month, selected_week)}", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{prev_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${prev_year_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{prev_year_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                f"Change vs Previous {get_period_type(selected_month, selected_week)}: ",
                html.Span(f"${period_change:+,.2f}", className="fw-bold " + ("text-success" if period_change >= 0 else "text-danger")),
                html.Span(f" ({period_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if period_percentage_change >= 0 else "text-danger"))
            ]),
            html.P([
                "Change vs Previous Year: ",
                html.Span(f"${year_change:+,.2f}", className="fw-bold " + ("text-success" if year_change >= 0 else "text-danger")),
                html.Span(f" ({year_percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if year_percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(period_percentage_change))) if abs(period_percentage_change) <= 100 else 100,
                    label=f"{abs(period_percentage_change):.1f}%" if abs(period_percentage_change) <= 100 else "100%+",
                    striped=abs(period_percentage_change) > 50,
                    animated=abs(period_percentage_change) > 50,
                    color="success" if period_change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_agent_conclusion(agent_name, current_sales, prev_sales, period_change, period_percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("sales-insights-panel-body", "children", allow_duplicate=True),
    [Input("targets-vs-achieved-chart", "clickData")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value")],
     prevent_initial_call = True
)
def update_targets_achieved_modal(clickData, selected_year, selected_month, selected_week):
    if not clickData:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        project_name = clickData['points'][0]['x']
        
        # Get target period information
        target_info = get_target_period_info(selected_year, selected_month, selected_week)
        
        # Get project targets
        project_targets_df = get_project_targets(
            engine, 
            target_info['target_type'], 
            target_info['target_year'], 
            target_info['target_month'], 
            target_info['target_week']
        )
        
        # Get project ID
        project_query = f"SELECT id FROM Projects WHERE name = '{project_name}'"
        try:
            project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query, params=None, timeout=600)
        except Exception:
            project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query)
        if project_df.empty:
            return "Project not found"
        project_id = project_df.iloc[0]['id']
        
        # Get current period data
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        where_clause = f"WHERE {date_condition} AND ca.project_id = {project_id} AND ca.deleted = 0 AND ca.sale_type_id != 3"
        
        # Get actual sales data for the project
        actual_sales_query = f"""
        SELECT 
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        {where_clause}
        """
        try:
            actual_sales_df = cache_utils.cached_read_sql(session.get('user_id'), engine, actual_sales_query, params=None, timeout=600)
        except Exception:
            actual_sales_df = cache_utils.cached_read_sql(session.get('user_id'), engine, actual_sales_query)
        if not actual_sales_df.empty:
            actual_sales = float(actual_sales_df.iloc[0]['total_sales']) if actual_sales_df.iloc[0]['total_sales'] else 0
            actual_stands = int(actual_sales_df.iloc[0]['stands_sold']) if actual_sales_df.iloc[0]['stands_sold'] else 0
        else:
            actual_sales = 0
            actual_stands = 0
        
        # Get target data
        target_row = project_targets_df[project_targets_df['project_id'] == project_id] if not project_targets_df.empty else pd.DataFrame()
        if not target_row.empty:
            target_sales = float(target_row.iloc[0]['sales_target']) if target_row.iloc[0]['sales_target'] else 0
            target_stands = int(target_row.iloc[0]['stands_target']) if target_row.iloc[0]['stands_target'] else 0
        else:
            target_sales = 0
            target_stands = 0
        
        # Calculate achievement percentages
        sales_achievement = ((actual_sales / target_sales) * 100) if target_sales > 0 else 0
        stands_achievement = ((actual_stands / target_stands) * 100) if target_stands > 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week)
        
        content = [
            html.H5(f"Targets vs Achieved Analysis: {project_name}", className="mb-3", style={"fontSize": "11px"}),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Actual Performance", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${actual_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{actual_stands:,} stands sold", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Target Goals", className="card-title", style={"fontSize": "10px"}),
                            html.H4(f"${target_sales:,.2f}", className="text-primary", style={"fontSize": "10px"}),
                            html.P(f"{target_stands:,} stands targeted", className="text-muted", style={"fontSize": "10px"})
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            html.Hr(),
            html.H6("Achievement Analysis:", className="mt-3"),
            html.P([
                "Sales Achievement: ",
                html.Span(f"{sales_achievement:.1f}%", className="fw-bold " + ("text-success" if sales_achievement >= 100 else "text-warning" if sales_achievement >= 75 else "text-danger"))
            ]),
            html.P([
                "Stands Achievement: ",
                html.Span(f"{stands_achievement:.1f}%", className="fw-bold " + ("text-success" if stands_achievement >= 100 else "text-warning" if stands_achievement >= 75 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=min(sales_achievement, 100),
                    label=f"{sales_achievement:.1f}%" if sales_achievement <= 100 else "Target Exceeded!",
                    striped=sales_achievement > 100,
                    animated=sales_achievement > 100,
                    color="success" if sales_achievement >= 100 else "warning" if sales_achievement >= 75 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_targets_conclusion(project_name, actual_sales, target_sales, sales_achievement))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

# Helper functions
def get_period_label(year, month, week):
    period = str(year)
    if month and month != 0:
        period += f" - {calendar.month_name[month]}"
        if week and week != 0:
            period += f" - Week {week}"
    return period

def get_sales_conclusion(metric_name, current_value, prev_value, change, percentage_change):
    if change > 0:
        return f"{metric_name} increased by ${abs(change):,.2f} ({percentage_change:+.1f}%) compared to the previous period, indicating positive growth."
    elif change < 0:
        return f"{metric_name} decreased by ${abs(change):,.2f} ({abs(percentage_change):.1f}%) compared to the previous period, which may require attention."
    else:
        return f"{metric_name} remained unchanged compared to the previous period."

def get_agent_conclusion(agent_name, current_sales, prev_sales, change=0, percentage_change=0):
    if change > 0:
        return f"{agent_name} performed well with ${current_sales:,.2f} in sales, showing {percentage_change:+.1f}% growth from the previous period."
    elif change < 0:
        return f"{agent_name} had ${current_sales:,.2f} in sales, which is a {abs(percentage_change):.1f}% decrease from the previous period."
    else:
        return f"{agent_name} maintained consistent performance with ${current_sales:,.2f} in sales."

def get_project_conclusion(project_name, current_sales, prev_sales, change, percentage_change):
    if change > 0:
        return f"{project_name} showed strong performance with ${current_sales:,.2f} in sales, representing {percentage_change:+.1f}% growth."
    elif change < 0:
        return f"{project_name} experienced a decline with ${current_sales:,.2f} in sales, a {abs(percentage_change):.1f}% decrease from the previous period."
    else:
        return f"{project_name} maintained steady performance with ${current_sales:,.2f} in sales."

def get_targets_conclusion(project_name, actual_sales, target_sales, achievement):
    if achievement >= 100:
        return f"{project_name} exceeded its sales target by ${(actual_sales - target_sales):,.2f}, achieving {achievement:.1f}% of goal."
    elif achievement >= 75:
        return f"{project_name} is on track to meet its target, having achieved {achievement:.1f}% of the ${target_sales:,.2f} goal."
    else:
        return f"{project_name} needs improvement to reach its target, currently at {achievement:.1f}% of the ${target_sales:,.2f} goal."

# Function to determine target period based on filters
def get_target_period_info(selected_year, selected_month, selected_week):
    """Determine the appropriate target period based on filters"""
    target_info = {
        'target_type': 'yearly',
        'target_year': selected_year,
        'target_month': None,
        'target_week': None
    }
    
    if selected_month != 0:  # Month selected
        if selected_week:  # Week selected
            target_info['target_type'] = 'weekly'
            target_info['target_month'] = selected_month
            target_info['target_week'] = selected_week
        else:  # Month only
            target_info['target_type'] = 'monthly'
            target_info['target_month'] = selected_month
    # If neither month nor week selected, it's yearly
    
    return target_info

# Function to get project targets from database
def get_project_targets(engine, target_type, target_year, target_month=None, target_week=None):
    """Get project targets from database based on target period"""
    try:
        # Query for project-specific targets with proper NULL handling
        if target_type == 'yearly':
            project_targets_query = """
            SELECT 
                pt.project_id,
                p.name as project_name,
                pt.sales_target,
                pt.stands_target
            FROM aibesinsights_project_targets pt
            LEFT JOIN Projects p ON pt.project_id = p.id
            WHERE pt.target_type = %s 
            AND pt.target_year = %s
            AND pt.target_month IS NULL
            AND pt.target_week IS NULL
            """
            params = (target_type, target_year)
        elif target_type == 'monthly':
            project_targets_query = """
            SELECT 
                pt.project_id,
                p.name as project_name,
                pt.sales_target,
                pt.stands_target
            FROM aibesinsights_project_targets pt
            LEFT JOIN Projects p ON pt.project_id = p.id
            WHERE pt.target_type = %s 
            AND pt.target_year = %s
            AND pt.target_month = %s
            AND pt.target_week IS NULL
            """
            params = (target_type, target_year, target_month)
        elif target_type == 'weekly':
            project_targets_query = """
            SELECT 
                pt.project_id,
                p.name as project_name,
                pt.sales_target,
                pt.stands_target
            FROM aibesinsights_project_targets pt
            LEFT JOIN Projects p ON pt.project_id = p.id
            WHERE pt.target_type = %s 
            AND pt.target_year = %s
            AND pt.target_month = %s
            AND pt.target_week = %s
            """
            params = (target_type, target_year, target_month, target_week)
        
        try:
            project_targets_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_targets_query, params=params, timeout=600)
        except Exception:
            project_targets_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_targets_query, params=params)
        return project_targets_df
    except Exception as e:
        print(f"Error getting project targets: {e}")
        return pd.DataFrame()

# Callback to toggle filter section
@callback(
    Output("sales-filter-collapse", "is_open"),
    Input("filter-toggle-store", "data"),
    State("sales-filter-collapse", "is_open"),
    prevent_initial_call=True
)
def toggle_sales_filter_collapse(filter_data, is_open):
    if not filter_data:
        return is_open
    return not is_open

# Callback to populate week dropdown based on year and month (4 weeks per month)
@callback(
    Output("sales-week-dropdown", "options"),
    [Input("sales-year-dropdown", "value"),
     Input("sales-month-dropdown", "value")]
)
def populate_weeks(selected_year, selected_month):
    if selected_month == 0:  # All months
        return []
    
    try:
        # Create 4 weeks per month
        weeks = []
        days_in_month = calendar.monthrange(selected_year, selected_month)[1]
        days_per_week = max(1, days_in_month // 4)  # Ensure at least 1 day per week
        
        for week_num in range(1, 5):  # Always 4 weeks
            start_day = (week_num - 1) * days_per_week + 1
            end_day = min(week_num * days_per_week, days_in_month)
            weeks.append({
                'label': f'Week {week_num} ({start_day}-{end_day})',
                'value': week_num
            })
        
        return weeks
    except Exception as e:
        print(f"Error populating weeks: {e}")
        return []

#sales analysis callback - FIXED: Added filter inputs to trigger callback
@callback(
    [Output("total-sales", "children"),
     Output("total-stands-sold", "children"),
     Output("average-sale-value", "children"),
     Output("top-agent", "children"),
     Output("project-sales-chart", "figure"),
     Output("agent-sales-chart", "figure"),
     Output("project-phases-chart", "figure"),
     Output("collections-chart", "figure"),
     Output("targets-vs-achieved-chart", "figure")],
    [Input("refresh-sales-button", "n_clicks"),
     Input("sales-year-dropdown", "value"),
     Input("sales-month-dropdown", "value"),
     Input("sales-week-dropdown", "value"),
     Input("sales-project-dropdown", "value"),
     Input("sales-phase-grouping-dropdown", "value")],
    prevent_initial_call=False
)
def update_sales_analysis(n_clicks, selected_year, selected_month, selected_week, project_id, phase_grouping):
    engine = get_user_db_engine()
    
    if not engine:
        empty_fig = go.Figure()
        empty_fig.update_layout(title="No Data - Please Connect to Database")
        
        return ["$0.00", "0 stands", "$0.00", "N/A", empty_fig, empty_fig, empty_fig, empty_fig, empty_fig]
    
    try:
        # If the refresh button triggered this callback, clear the user's cached query results
        try:
            triggered_id = ctx.triggered_id if ctx.triggered_id else None
            if triggered_id and "refresh-sales-button" in str(triggered_id):
                try:
                    cache_utils.clear_user_cache(session.get('user_id'))
                except Exception:
                    pass
        except Exception:
            pass
        # Build project filter
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
        
        # Build WHERE clause based on filters
        if selected_week and selected_month != 0:
            # Weekly filter
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            # Monthly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            # Yearly filter
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        # Add condition to exclude deleted records
        where_clause = f"WHERE {date_condition} AND ca.deleted = 0 {project_filter}"
        
        # TOTAL SALES
        total_sales_query = f"""
        SELECT SUM(ca.stand_value) AS total_sales, COUNT(*) AS total_stands 
        FROM customer_accounts ca
        {where_clause} AND sale_type_id != 3
        """
        total_df = cache_utils.cached_read_sql(session.get('user_id'), engine, total_sales_query)
        total_sales = float(total_df.iloc[0]['total_sales']) if not total_df.empty and not pd.isna(total_df.iloc[0]['total_sales']) else 0
        total_stands = int(total_df.iloc[0]['total_stands']) if not total_df.empty and not pd.isna(total_df.iloc[0]['total_stands']) else 0
        formatted_total_sales = f"${total_sales:,.2f}" if total_sales else "$0.00"
        formatted_total_stands = f"{total_stands:,} stands" if total_stands else "0 stands"
        average_sale_value = total_sales / total_stands if total_stands > 0 else 0
        formatted_average_sale = f"${average_sale_value:,.2f}" if average_sale_value else "$0.00"
        
        # TOP AGENT - Using customer_accounts table (excluding null agent names)
        top_agent_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        {where_clause} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != ''
        GROUP BY ca.agent_name
        ORDER BY total_sales DESC
        LIMIT 1
        """
        top_agent_df = cache_utils.cached_read_sql(session.get('user_id'), engine, top_agent_query)
        top_agent_name = str(top_agent_df.iloc[0]['agent_name']) if not top_agent_df.empty and top_agent_df.iloc[0]['agent_name'] else "N/A"
        
        # PROJECT SALES COMPARISON CHART - Using customer_accounts table
        project_sales_query = f"""
        SELECT 
            p.name AS project_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {where_clause} AND ca.deleted = 0 AND ca.sale_type_id != 3
        GROUP BY p.id, p.name
        ORDER BY total_sales DESC
        """
        project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_sales_query)
        
        if not project_df.empty:
            # Create grouped bar chart for project comparison
            project_fig = go.Figure()
            
            project_fig.add_trace(go.Bar(
                name='Stands Sold',
                x=project_df['project_name'],
                y=project_df['stands_sold'],
                marker_color='#007bff',
                text=[f"{int(stands):,}" for stands in project_df['stands_sold']],
                textposition='auto',
                yaxis='y'
            ))
            
            project_fig.add_trace(go.Scatter(
                name='Sales Amount',
                x=project_df['project_name'],
                y=project_df['total_sales'],
                mode='lines+markers',
                line=dict(color='#28a745', width=3),
                marker=dict(size=8),
                text=[f"${float(sales):,.0f}" for sales in project_df['total_sales']],
                textposition='top center',
                yaxis='y2'
            ))
            
            project_fig.update_layout(
                title=f"Project Sales Comparison ({selected_year}" + 
                      (f"-{selected_month}" if selected_month != 0 else "") + 
                      (f"-W{selected_week}" if selected_week and selected_month != 0 else "") + ")",
                xaxis_title="Project",
                yaxis_title="Stands Sold",
                yaxis2=dict(
                    title="Sales Amount ($)",
                    overlaying='y',
                    side='right'
                ),
                xaxis_tickangle=-45,
                hovermode='closest',
                barmode='group',
                legend=dict(
                    orientation='h',
                    yanchor='bottom',
                    y=1.02,
                    xanchor='left',
                    x=0
                ),
                template='plotly_white',
                height=400
            )
        else:
            project_fig = go.Figure()
            project_fig.update_layout(title="No Project Data Available")
        
        # AGENT SALES CHART - Using customer_accounts table (excluding null agent names)
        agent_sales_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        {where_clause} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != ''
        GROUP BY ca.agent_name
        ORDER BY total_sales DESC
        LIMIT 10
        """
        agent_df = cache_utils.cached_read_sql(session.get('user_id'), engine, agent_sales_query)
        
        if not agent_df.empty:
            # Create bar chart for agent comparison
            agent_fig = go.Figure()
            
            agent_fig.add_trace(go.Bar(
                name='Stands Sold',
                x=agent_df['agent_name'],
                y=agent_df['stands_sold'],
                marker_color='#007bff',
                text=[f"{int(stands):,}" for stands in agent_df['stands_sold']],
                textposition='auto',
                yaxis='y'
            ))
            
            agent_fig.add_trace(go.Scatter(
                name='Sales Amount',
                x=agent_df['agent_name'],
                y=agent_df['total_sales'],
                mode='lines+markers',
                line=dict(color='#28a745', width=3),
                marker=dict(size=8),
                text=[f"${float(sales):,.0f}" for sales in agent_df['total_sales']],
                textposition='top center',
                yaxis='y2'
            ))
            
            agent_fig.update_layout(
                title=f"Sales by Agent ({selected_year}" + 
                      (f"-{selected_month}" if selected_month != 0 else "") + 
                      (f"-W{selected_week}" if selected_week and selected_month != 0 else "") + ")",
                xaxis_title="Agent",
                yaxis_title="Stands Sold",
                yaxis2=dict(
                    title="Sales Amount ($)",
                    overlaying='y',
                    side='right'
                ),
                xaxis_tickangle=-45,
                hovermode='closest',
                barmode='group',
                legend=dict(
                    orientation='h',
                    yanchor='bottom',
                    y=1.02,
                    xanchor='left',
                    x=0
                ),
                template='plotly_white',
                height=400
            )
        else:
            agent_fig = go.Figure()
            agent_fig.update_layout(title="No Agent Data Available")
        
        # PROJECT PHASES DATA
        phases_df = pd.DataFrame()
        if project_id and project_id != 'all':
            if phase_grouping == "general_plan":
                phases_query = f"""
                SELECT 
                    gp.name AS phase_name,
                    COUNT(*) AS stands_sold,
                    SUM(ca.stand_value) AS total_sales,
                    SUM(ca.deposit_amount) AS total_deposits
                FROM customer_accounts ca
                LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
                WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.project_id = {project_id}
                GROUP BY gp.name, ca.general_plan_id
                ORDER BY gp.name
                """
            else:
                phases_query = f"""
                SELECT 
                    cc.name AS phase_name,
                    COUNT(*) AS stands_sold,
                    SUM(ca.stand_value) AS total_sales,
                    SUM(ca.deposit_amount) AS total_deposits
                FROM customer_accounts ca
                LEFT JOIN class_categories cc ON ca.class_category_id = cc.id
                WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.project_id = {project_id}
                GROUP BY cc.name, ca.class_category_id
                ORDER BY cc.name
                """
            phases_df = cache_utils.cached_read_sql(session.get('user_id'), engine, phases_query)
        
        phases_fig = go.Figure()
        if not phases_df.empty:
            phases_fig.add_trace(go.Bar(
                name='Stands Sold',
                x=phases_df['phase_name'],
                y=phases_df['stands_sold'],
                marker_color='#17a2b8',
                text=[f"{int(stands):,}" for stands in phases_df['stands_sold']],
                textposition='auto',
                yaxis='y'
            ))
            phases_fig.add_trace(go.Scatter(
                name='Sales Amount',
                x=phases_df['phase_name'],
                y=phases_df['total_sales'],
                mode='lines+markers',
                line=dict(color='#fd7e14', width=3),
                marker=dict(size=8),
                text=[f"${float(sales):,.0f}" for sales in phases_df['total_sales']],
                textposition='top center',
                yaxis='y2'
            ))
            phase_type = "General Plan" if phase_grouping == "general_plan" else "Class Category"
            phases_fig.update_layout(
                title=f"Sales by {phase_type} ({selected_year}" + 
                      (f"-{selected_month}" if selected_month != 0 else "") + 
                      (f"-W{selected_week}" if selected_week and selected_month != 0 else "") + ")",
                xaxis_title=phase_type,
                yaxis_title="Stands Sold",
                yaxis2=dict(
                    title="Sales Amount ($)",
                    overlaying='y',
                    side='right'
                ),
                xaxis_tickangle=-45,
                hovermode='closest',
                barmode='group',
                legend=dict(
                    orientation='h',
                    yanchor='bottom',
                    y=1.02,
                    xanchor='left',
                    x=0
                ),
                template='plotly_white',
                height=400
            )
        else:
            phases_fig.update_layout(title="Select a specific project to view phases breakdown")
        
        # TARGETS VS ACHIEVED CHART
        # Get target period information
        target_info = get_target_period_info(selected_year, selected_month, selected_week)
        
        # Get project targets
        project_targets_df = get_project_targets(
            engine, 
            target_info['target_type'], 
            target_info['target_year'], 
            target_info['target_month'], 
            target_info['target_week']
        )
        
        # Get actual sales data by project for the same period
        actual_sales_query = f"""
        SELECT 
            p.id AS project_id,
            p.name AS project_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {where_clause} AND ca.deleted = 0 AND ca.sale_type_id != 3
        GROUP BY p.id, p.name
        ORDER BY p.name
        """
        actual_sales_df = cache_utils.cached_read_sql(session.get('user_id'), engine, actual_sales_query)
        
        if not actual_sales_df.empty:
            # Merge actual sales with project targets
            if not project_targets_df.empty:
                merged_df = pd.merge(
                    actual_sales_df, 
                    project_targets_df[['project_id', 'sales_target', 'stands_target']], 
                    on='project_id', 
                    how='left'
                )
            else:
                # If no project targets set, create empty target columns
                merged_df = actual_sales_df.copy()
                merged_df['sales_target'] = None
                merged_df['stands_target'] = None
            
            # Create targets vs achieved chart - Bar graph comparison
            targets_fig = go.Figure()
            
            # Add actual sales bars
            targets_fig.add_trace(go.Bar(
                name='Actual Sales ($)',
                x=merged_df['project_name'],
                y=merged_df['total_sales'],
                marker_color='#28a745',
                text=[f"${float(sales):,.0f}" for sales in merged_df['total_sales']],
                textposition='auto'
            ))
            
            # Add sales targets bars
            if 'sales_target' in merged_df.columns and not merged_df['sales_target'].isnull().all():
                targets_fig.add_trace(go.Bar(
                    name='Sales Target ($)',
                    x=merged_df['project_name'],
                    y=merged_df['sales_target'],
                    marker_color='#ffc107',
                    text=[f"${float(target):,.0f}" if pd.notnull(target) else "No Target" for target in merged_df['sales_target']],
                    textposition='auto'
                ))
            
            # Add achievement percentage as annotations
            if 'sales_target' in merged_df.columns:
                for i, row in merged_df.iterrows():
                    if pd.notnull(row['sales_target']) and row['sales_target'] > 0:
                        pct = (row['total_sales'] / row['sales_target']) * 100
                        targets_fig.add_annotation(
                            x=row['project_name'],
                            y=max(row['total_sales'] if pd.notnull(row['total_sales']) else 0, 
                                  row['sales_target'] if pd.notnull(row['sales_target']) else 0),
                            text=f"{pct:.1f}%",
                            showarrow=False,
                            yshift=10
                        )
            
            targets_fig.update_layout(
                title=f"Sales Targets vs Achieved by Project ({selected_year}" + 
                      (f"-{selected_month}" if selected_month != 0 else "") + 
                      (f"-W{selected_week}" if selected_week and selected_month != 0 else "") + ")",
                xaxis_title="Project",
                yaxis_title="Amount ($)",
                barmode='group',
                legend=dict(
                    orientation='h',
                    yanchor='bottom',
                    y=1.02,
                    xanchor='left',
                    x=0
                ),
                xaxis_tickangle=-45,
                template='plotly_white',
                hovermode='x unified',
                height=400
            )
        else:
            targets_fig = go.Figure()
            targets_fig.update_layout(title="No Data Available for Targets Comparison")
        
        # COLLECTIONS CHART - Bar graph showing collected amounts by period
        collections_fig = go.Figure()
        try:
            project_filter = ""
            if project_id and project_id != 'all':
                project_filter = f"AND ca.project_id = {project_id}"
            
            if selected_week and selected_month != 0:
                # Weekly detail - show data for each day in the week
                days_in_month = calendar.monthrange(selected_year, selected_month)[1]
                days_per_week = max(1, days_in_month // 4)
                start_day = (selected_week - 1) * days_per_week + 1
                end_day = min(selected_week * days_per_week, days_in_month)
                
                collections_query = f"""
                SELECT 
                    DAY(t.transaction_date) AS day,
                    SUM(t.amount) AS total_collected
                FROM transactions t
                INNER JOIN customer_accounts ca ON t.customer_account_id = ca.id
                WHERE DAY(t.transaction_date) BETWEEN {start_day} AND {end_day} AND t.deleted = 0 AND t.transaction_type_id = 3 AND t.suspense = 1 AND t.posted = 0
                AND MONTH(t.transaction_date) = {selected_month}
                AND YEAR(t.transaction_date) = {selected_year}
                AND t.deleted = 0 {project_filter}
                GROUP BY DAY(t.transaction_date)
                ORDER BY day
                """
                
                collections_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_query)
                if not collections_df.empty:
                    period_type = "Day"
                    x_labels = [f"Day {int(day)}" for day in collections_df['day']]
                else:
                    x_labels = []
                    
            elif selected_month != 0:
                # Monthly detail - show data for each week in the month
                days_in_month = calendar.monthrange(selected_year, selected_month)[1]
                days_per_week = max(1, days_in_month // 4)
                
                collections_query = f"""
                SELECT 
                    CEIL(DAY(t.transaction_date) / {days_per_week}) AS week_num,
                    SUM(t.amount) AS total_collected
                FROM transactions t
                INNER JOIN customer_accounts ca ON t.customer_account_id = ca.id
                WHERE MONTH(t.transaction_date) = {selected_month} AND t.deleted = 0 AND t.transaction_type_id = 3 AND t.suspense = 1 AND t.posted = 0
                AND YEAR(t.transaction_date) = {selected_year}
                AND t.deleted = 0 {project_filter}
                GROUP BY CEIL(DAY(t.transaction_date) / {days_per_week})
                ORDER BY week_num
                """
                
                collections_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_query)
                if not collections_df.empty:
                    period_type = "Week"
                    x_labels = [f"Week {int(week)}" for week in collections_df['week_num']]
                else:
                    x_labels = []
                    
            else:
                # Yearly detail - show data for each month in the year
                collections_query = f"""
                SELECT 
                    MONTH(t.transaction_date) AS month_num,
                    SUM(t.amount) AS total_collected
                FROM transactions t
                INNER JOIN customer_accounts ca ON t.customer_account_id = ca.id
                WHERE YEAR(t.transaction_date) = {selected_year} AND t.deleted = 0 AND t.transaction_type_id = 3 AND t.suspense = 1 AND t.posted = 0
                AND t.deleted = 0 {project_filter} 
                GROUP BY MONTH(t.transaction_date)
                ORDER BY month_num
                """
                
                collections_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_query)
                if not collections_df.empty:
                    period_type = "Month"
                    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                    x_labels = [month_names[int(m)-1] for m in collections_df['month_num']]
                else:
                    x_labels = []
            
            if not collections_df.empty:
                collections_fig.add_trace(go.Bar(
                    x=x_labels,
                    y=collections_df['total_collected'],
                    marker_color='#007bff',
                    text=[f"${float(amt):,.0f}" for amt in collections_df['total_collected']],
                    textposition='auto',
                    hovertemplate='<b>%{x}</b><br>Amount Collected: $%{y:,.2f}<extra></extra>'
                ))
                
                collections_fig.update_layout(
                    title=f"Collections by {period_type} ({selected_year}" + 
                          (f"-{selected_month:02d}" if selected_month != 0 else "") + 
                          (f"-W{selected_week}" if selected_week and selected_month != 0 else "") + ")",
                    xaxis_title=period_type,
                    yaxis_title="Amount Collected ($)",
                    template='plotly_white',
                    hovermode='x',
                    height=400
                )
            else:
                collections_fig.update_layout(title="No Collections Data Available")
        except Exception as e:
            print(f"Error generating collections chart: {e}")
            collections_fig.update_layout(title=f"Error Loading Collections Data: {str(e)}")
        
        return [formatted_total_sales, formatted_total_stands, formatted_average_sale, top_agent_name, project_fig, agent_fig, phases_fig, collections_fig, targets_fig]
        
    except Exception as e:
        print(f"Error in update_sales_analysis: {e}")
        empty_fig = go.Figure()
        empty_fig.update_layout(title="Error Loading Data")
        
        return ["$0.00", "0 stands", "$0.00", "N/A", empty_fig, empty_fig, empty_fig, empty_fig, empty_fig]
    finally:
        if engine:
            engine.dispose()

# Helper function to create CSV download link
def create_csv_download_link(df):
    """Convert dataframe to CSV download link"""
    if df is None or df.empty:
        return ""
    csv_string = df.to_csv(index=False, encoding='utf-8')
    csv_bytes = csv_string.encode('utf-8')
    b64 = base64.b64encode(csv_bytes).decode()
    return f"data:text/csv;base64,{b64}"

# Callback to populate project dropdown
@callback(
    Output("sales-project-dropdown", "options"),
    [Input("refresh-sales-button", "n_clicks"),
     Input("sales-year-dropdown", "value"),
     Input("sales-month-dropdown", "value"),
     Input("sales-week-dropdown", "value")]
)
def populate_projects(n_clicks, selected_year, selected_month, selected_week):
    engine = get_user_db_engine()
    if not engine:
        return [{'label': 'All Projects', 'value': 'all'}]
    
    try:
        # If the refresh button was clicked, clear user's cache so fresh project list is fetched
        try:
            triggered_id = ctx.triggered_id if ctx.triggered_id else None
            if triggered_id and "refresh-sales-button" in str(triggered_id):
                try:
                    cache_utils.clear_user_cache(session.get('user_id'))
                except Exception:
                    pass
        except Exception:
            pass
        # Build date condition
        if selected_week and selected_month != 0:
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        query = f"""
        SELECT DISTINCT p.id, p.name
        FROM Projects p
        INNER JOIN customer_accounts ca ON p.id = ca.project_id
        WHERE {date_condition} AND ca.deleted = 0
        ORDER BY p.name
        """
        projects_df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        
        options = [{'label': 'All Projects', 'value': 'all'}]
        for _, row in projects_df.iterrows():
            options.append({'label': row['name'], 'value': row['id']})
        
        return options
    except Exception as e:
        print(f"Error populating projects: {e}")
        return [{'label': 'All Projects', 'value': 'all'}]
    finally:
        if engine:
            engine.dispose()

# Callbacks for deposits/installments view toggles
@callback(
    [Output("deposits-bar-btn", "outline"),
     Output("deposits-table-btn", "outline"),
     Output("deposits-download-link", "style")],
    [Input("deposits-bar-btn", "n_clicks"),
     Input("deposits-table-btn", "n_clicks")],
    State("deposits-view-type", "data")
)
def update_deposits_buttons(bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return [False, True, {"display": "none"}]
    
    if "bar" in triggered_id:
        return [False, True, {"display": "none"}]
    else:
        return [True, False, {"display": "inline-block"}]

@callback(
    Output("deposits-view-type", "data"),
    Input("deposits-bar-btn", "n_clicks"),
    Input("deposits-table-btn", "n_clicks")
)
def update_deposits_view_type(bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "bar"
    
    if "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Callback to render deposits/installments content
@callback(
    [Output("deposits-installments-content", "children", allow_duplicate=True),
     Output("deposits-table-data", "data"),
     Output("deposits-download-link", "href")],
    [Input("deposits-view-type", "data"),
     Input("refresh-sales-button", "n_clicks"),
     Input("sales-year-dropdown", "value"),
     Input("sales-month-dropdown", "value"),
     Input("sales-week-dropdown", "value"),
     Input("sales-project-dropdown", "value")],
    prevent_initial_call=True
)
def render_deposits_content(view_type, n_clicks, selected_year, selected_month, selected_week, project_id):
    engine = get_user_db_engine()
    table_data_store = ""
    download_href = ""
    
    if not engine:
        return [html.Div("Connect to database to view data", className="text-center p-3"), table_data_store, download_href]
    
    try:
        # Build date condition
        project_filter = ""
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
        
        if selected_week and selected_month != 0:
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
        elif selected_month != 0:
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
        else:
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
        
        # Get total deposits from customer_accounts
        deposit_query = f"""
        SELECT SUM(deposit_amount) AS total_deposit
        FROM customer_accounts ca
        WHERE {date_condition} AND ca.deleted = 0 {project_filter}
        """
        deposit_df = cache_utils.cached_read_sql(session.get('user_id'), engine, deposit_query)
        total_deposit = float(deposit_df.iloc[0]['total_deposit']) if not deposit_df.empty and not pd.isna(deposit_df.iloc[0]['total_deposit']) else 0
        
        # Get total installments from customer_account_invoices
        if selected_week and selected_month != 0:
            installment_query = f"""
            SELECT SUM(cai.amount) AS total_installment
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            WHERE DAY(cai.transaction_date) BETWEEN {start_day} AND {end_day} 
            AND MONTH(cai.transaction_date) = {selected_month}
            AND YEAR(cai.transaction_date) = {selected_year}
            AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}
            """
        elif selected_month != 0:
            installment_query = f"""
            SELECT SUM(cai.amount) AS total_installment
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            WHERE YEAR(cai.transaction_date) = {selected_year}
            AND MONTH(cai.transaction_date) = {selected_month}
            AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}
            """
        else:
            installment_query = f"""
            SELECT SUM(cai.amount) AS total_installment
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            WHERE YEAR(cai.transaction_date) = {selected_year}
            AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}
            """
        installment_df = cache_utils.cached_read_sql(session.get('user_id'), engine, installment_query)
        total_installment = float(installment_df.iloc[0]['total_installment']) if not installment_df.empty and not pd.isna(installment_df.iloc[0]['total_installment']) else 0
        
        pie_data = [total_deposit, total_installment]
        pie_labels = ["Deposits", "Installments"]
        pie_colors = ["#05C8AB", "#04475F"]
        
        if view_type == "table":
            # Create data table
            table_data = pd.DataFrame({
                'Category': pie_labels,
                'Amount ($)': [f"${val:,.2f}" for val in pie_data]
            })
            table_data_store = table_data.to_json(orient='split')
            download_href = create_csv_download_link(table_data)
            
            return [dash_table.DataTable(
                data=table_data.to_dict('records'),
                columns=[{"name": i, "id": i} for i in table_data.columns],
                style_table={'overflowX': 'auto'},
                style_cell={
                    'textAlign': 'left',
                    'padding': '10px',
                    'fontSize': '14px'
                },
                style_header={
                    'backgroundColor': '#0F3559',
                    'color': 'white',
                    'fontWeight': 'bold'
                },
                style_data_conditional=[
                    {
                        'if': {'row_index': 'odd'},
                        'backgroundColor': 'rgb(248, 248, 248)'
                    }
                ]
            ), table_data_store, download_href]
        else:
            # Create bar chart
            fig = go.Figure(data=[go.Bar(
                x=pie_labels,
                y=pie_data,
                marker_color=pie_colors,
                text=[f"${val:,.2f}" for val in pie_data],
                textposition='auto'
            )])
            fig.update_layout(
                title="Payment Distribution",
                height=350,
                margin=dict(l=20, r=20, t=40, b=20)
            )
            
            # Also create table data for download
            table_data = pd.DataFrame({
                'Category': pie_labels,
                'Amount ($)': pie_data
            })
            table_data_store = table_data.to_json(orient='split')
            download_href = create_csv_download_link(table_data)
            
            # give the graph an id so clicks can be captured for insights
            return [dcc.Graph(id="payment-distribution-chart", figure=fig, config={'displayModeBar': False}), table_data_store, download_href]
            
    except Exception as e:
        print(f"Error in render_deposits_content: {e}")
        return [html.Div(f"Error loading data: {str(e)}", className="text-center p-3"), table_data_store, download_href]
    finally:
        if engine:
            engine.dispose()

# Callback for CSV download button
@callback(
    Output("download-csv-btn", "href"),
    [Input("download-csv-btn", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value")]
)
def download_csv_report(n_clicks, selected_year, selected_month, selected_week, project_id):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return ""
    
    try:
        # Build date condition
        project_filter = ""
        project_name = "all_projects"
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
            project_name = f"project_{project_id}"
        
        if selected_week and selected_month != 0:
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
            period_label = f"{selected_year}_{selected_month}_week{selected_week}"
        elif selected_month != 0:
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
            period_label = f"{selected_year}_{selected_month}"
        else:
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
            period_label = f"{selected_year}"
        
        # Get comprehensive sales data
        sales_query = f"""
        SELECT 
            ca.customer_id,
            ca.stand_id,
            p.name AS project_name,
            ca.stand_value,
            ca.deposit_amount,
            ca.agent_name,
            ca.registration_date,
            ca.status
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}
        ORDER BY p.name, ca.registration_date
        """
        sales_df = cache_utils.cached_read_sql(session.get('user_id'), engine, sales_query)
        
        # Get payment data
        payment_query = f"""
        SELECT 
            ca.stand_id,
            p.name AS project_name,
            cai.transaction_date,
            cai.description,
            cai.amount
        FROM customer_account_invoices cai
        INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
        INNER JOIN Projects p ON ca.project_id = p.id
        WHERE YEAR(cai.transaction_date) = {selected_year}
        AND (MONTH(cai.transaction_date) = {selected_month} OR {selected_month} = 0)
        AND cai.deleted = 0 {project_filter}
        ORDER BY p.name, cai.transaction_date
        """
        payment_df = cache_utils.cached_read_sql(session.get('user_id'), engine, payment_query)
        
        # Create CSV content
        csv_buffer = io.StringIO()
        
        # Write sales data
        csv_buffer.write("SALES DATA\n")
        if not sales_df.empty:
            sales_df.to_csv(csv_buffer, index=False)
        else:
            csv_buffer.write("No sales data available\n")
        
        csv_buffer.write("\n\nPAYMENT DATA\n")
        if not payment_df.empty:
            payment_df.to_csv(csv_buffer, index=False)
        else:
            csv_buffer.write("No payment data available\n")
        
        csv_content = csv_buffer.getvalue()
        csv_bytes = csv_content.encode('utf-8')
        b64 = base64.b64encode(csv_bytes).decode()
        
        return f"data:text/csv;base64,{b64}"
        
    except Exception as e:
        print(f"Error generating CSV: {e}")
        return ""
    finally:
        if engine:
            engine.dispose()

# Callback for PDF download button
@callback(
    Output("sales-analysis-download-pdf", "data"),
    [Input("download-pdf-btn", "n_clicks")],
    [State("sales-year-dropdown", "value"),
     State("sales-month-dropdown", "value"),
     State("sales-week-dropdown", "value"),
     State("sales-project-dropdown", "value"),
     State("sales-phase-grouping-dropdown", "value")],
    prevent_initial_call=True
)
def download_pdf_report(n_clicks, selected_year, selected_month, selected_week, project_id, phase_grouping):
    if not n_clicks:
        return None
    
    engine = get_user_db_engine()
    if not engine:
        return None
    
    try:
        # Build date condition
        project_filter = ""
        project_name_text = "all_projects"
        if project_id and project_id != 'all':
            project_filter = f"AND ca.project_id = {project_id}"
            # Get project name for filename
            try:
                project_query = f"SELECT name FROM Projects WHERE id = {project_id}"
                project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query)
                if not project_df.empty:
                    project_name_text = project_df.iloc[0]['name'].replace(" ", "_")
            except:
                pass
        
        if selected_week and selected_month != 0:
            days_in_month = calendar.monthrange(selected_year, selected_month)[1]
            days_per_week = max(1, days_in_month // 4)
            start_day = (selected_week - 1) * days_per_week + 1
            end_day = min(selected_week * days_per_week, days_in_month)
            date_condition = f"DAY(ca.registration_date) BETWEEN {start_day} AND {end_day} AND MONTH(ca.registration_date) = {selected_month} AND YEAR(ca.registration_date) = {selected_year}"
            period_label = f"Week {selected_week}, {calendar.month_name[selected_month]} {selected_year}"
            filename = f"sales_report_{selected_year}_{selected_month}_w{selected_week}_{project_name_text}.pdf"
        elif selected_month != 0:
            date_condition = f"YEAR(ca.registration_date) = {selected_year} AND MONTH(ca.registration_date) = {selected_month}"
            period_label = f"{calendar.month_name[selected_month]} {selected_year}"
            filename = f"sales_report_{selected_year}_{selected_month}_{project_name_text}.pdf"
        else:
            date_condition = f"YEAR(ca.registration_date) = {selected_year}"
            period_label = f"Year {selected_year}"
            filename = f"sales_report_{selected_year}_{project_name_text}.pdf"
        
        # Get sales summary
        sales_query = f"""
        SELECT 
            p.id AS project_id,
            p.name AS project_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales,
            SUM(ca.deposit_amount) AS total_deposits
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 {project_filter}
        GROUP BY p.id, p.name
        ORDER BY p.name
        """
        sales_df = cache_utils.cached_read_sql(session.get('user_id'), engine, sales_query)
        
        # Get installments
        if selected_week and selected_month != 0:
            installment_query = f"""
            SELECT SUM(cai.amount) AS total_installments
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            WHERE DAY(cai.transaction_date) BETWEEN {start_day} AND {end_day} 
            AND MONTH(cai.transaction_date) = {selected_month}
            AND YEAR(cai.transaction_date) = {selected_year}
            AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}
            """
        elif selected_month != 0:
            installment_query = f"""
            SELECT SUM(cai.amount) AS total_installments
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            WHERE YEAR(cai.transaction_date) = {selected_year}
            AND MONTH(cai.transaction_date) = {selected_month}
            AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}
            """
        else:
            installment_query = f"""
            SELECT SUM(cai.amount) AS total_installments
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            WHERE YEAR(cai.transaction_date) = {selected_year}
            AND cai.description = 'Instalment' AND cai.deleted = 0 {project_filter}
            """
        installment_df = cache_utils.cached_read_sql(session.get('user_id'), engine, installment_query)
        total_installments = float(installment_df.iloc[0]['total_installments']) if not installment_df.empty and not pd.isna(installment_df.iloc[0]['total_installments']) else 0
        
        # Get agent sales data
        agent_sales_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != '' {project_filter}
        GROUP BY ca.agent_name
        ORDER BY total_sales DESC
        """
        agent_df = cache_utils.cached_read_sql(session.get('user_id'), engine, agent_sales_query)
        
        # Get project phases breakdown if a specific project is selected
        phases_df = pd.DataFrame()
        if project_id and project_id != 'all':
            if phase_grouping == "general_plan":
                # JOIN with general_plans table
                phases_query = f"""
                SELECT 
                    gp.name AS phase_name,
                    COUNT(*) AS stands_sold,
                    SUM(ca.stand_value) AS total_sales,
                    SUM(ca.deposit_amount) AS total_deposits
                FROM customer_accounts ca
                LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
                WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.project_id = {project_id}
                GROUP BY gp.name, ca.general_plan_id
                ORDER BY gp.name
                """
            else:  # Default to class_category
                phases_query = f"""
                SELECT 
                    cc.name AS phase_name,
                    COUNT(*) AS stands_sold,
                    SUM(ca.stand_value) AS total_sales,
                    SUM(ca.deposit_amount) AS total_deposits
                FROM customer_accounts ca
                LEFT JOIN class_categories cc ON ca.class_category_id = cc.id
                WHERE {date_condition} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.project_id = {project_id}
                GROUP BY cc.name, ca.class_category_id
                ORDER BY cc.name
                """
            phases_df = cache_utils.cached_read_sql(session.get('user_id'), engine, phases_query)
        
        # PROJECT PHASES CHART - Generate after phases_df is populated
        phases_fig = go.Figure()
        if project_id and project_id != 'all' and not phases_df.empty:
            # Create bar chart for project phases
            phases_fig.add_trace(go.Bar(
                name='Stands Sold',
                x=phases_df['phase_name'],
                y=phases_df['stands_sold'],
                marker_color='#17a2b8',
                text=[f"{int(stands):,}" for stands in phases_df['stands_sold']],
                textposition='auto',
                yaxis='y'
            ))
            
            phases_fig.add_trace(go.Scatter(
                name='Sales Amount',
                x=phases_df['phase_name'],
                y=phases_df['total_sales'],
                mode='lines+markers',
                line=dict(color='#fd7e14', width=3),
                marker=dict(size=8),
                text=[f"${float(sales):,.0f}" for sales in phases_df['total_sales']],
                textposition='top center',
                yaxis='y2'
            ))
            
            phase_type = "General Plan" if phase_grouping == "general_plan" else "Class Category"
            phases_fig.update_layout(
                title=f"Sales by {phase_type} ({selected_year}" + 
                      (f"-{selected_month}" if selected_month != 0 else "") + 
                      (f"-W{selected_week}" if selected_week and selected_month != 0 else "") + ")",
                xaxis_title=phase_type,
                yaxis_title="Stands Sold",
                yaxis2=dict(
                    title="Sales Amount ($)",
                    overlaying='y',
                    side='right'
                ),
                xaxis_tickangle=-45,
                hovermode='closest',
                barmode='group',
                legend=dict(
                    orientation='h',
                    yanchor='bottom',
                    y=1.02,
                    xanchor='left',
                    x=0
                ),
                template='plotly_white',
                height=500
            )
        else:
            phases_fig.update_layout(title="Select a specific project to view phases breakdown")
        
        # Load logo image
        logo_html = ""
        try:
            import os
            logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
            if os.path.exists(logo_path):
                with open(logo_path, 'rb') as logo_file:
                    logo_data = base64.b64encode(logo_file.read()).decode('utf-8')
                    logo_html = f'<img src="data:image/png;base64,{logo_data}" alt="Logo" style="max-width: 500px; margin-bottom: 20px;">'
        except Exception as e:
            print(f"Error loading logo: {e}")
        
        # Create HTML content for PDF
        html_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                h1 {{ color: #0F3559; }}
                h2 {{ color: #212529; border-bottom: 2px solid #0F3559; padding-bottom: 5px; }}
                table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                th {{ background-color: #0F3559; color: white; padding: 10px; text-align: left; }}
                td {{ border: 1px solid #ddd; padding: 8px; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
                .summary {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0; }}
                .metric {{ display: inline-block; margin: 10px 20px; }}
                .metric-value {{ font-size: 24px; font-weight: bold; color: #0F3559; }}
                .metric-label {{ font-size: 12px; color: #6c757d; }}
            </style>
        </head>
        <body>
            {logo_html}
            <h1>Sales Analysis Report</h1>
            <h2>Period: {period_label}</h2>
            
            <div class="summary">
                <h3>Summary</h3>
                <div class="metric">
                    <div class="metric-value">${sales_df['total_sales'].sum():,.2f}</div>
                    <div class="metric-label">Total Sales</div>
                </div>
                <div class="metric">
                    <div class="metric-value">{sales_df['stands_sold'].sum():,}</div>
                    <div class="metric-label">Stands Sold</div>
                </div>
                <div class="metric">
                    <div class="metric-value">${sales_df['total_deposits'].sum():,.2f}</div>
                    <div class="metric-label">Total Deposits</div>
                </div>
                <div class="metric">
                    <div class="metric-value">${total_installments:,.2f}</div>
                    <div class="metric-label">Total Installments</div>
                </div>
            </div>
            
            <h2>Sales by Project</h2>
            <table>
                <tr>
                    <th>Project</th>
                    <th>Stands Sold</th>
                    <th>Total Sales ($)</th>
                    <th>Deposits ($)</th>
                    <th>Total Collection Analysis ($)</th>
                </tr>
        """
        
        # Calculate date range for collections queries (used by project/phase collections)
        try:
            if selected_week and selected_month != 0:
                days_in_month = calendar.monthrange(selected_year, selected_month)[1]
                days_per_week = max(1, days_in_month // 4)
                start_day = (selected_week - 1) * days_per_week + 1
                end_day = min(selected_week * days_per_week, days_in_month)
                start_date = datetime.datetime(selected_year, selected_month, start_day)
                end_date = datetime.datetime(selected_year, selected_month, end_day)
            elif selected_month != 0:
                start_date = datetime.datetime(selected_year, selected_month, 1)
                last_day = calendar.monthrange(selected_year, selected_month)[1]
                end_date = datetime.datetime(selected_year, selected_month, last_day)
            else:
                start_date = datetime.datetime(selected_year, 1, 1)
                end_date = datetime.datetime(selected_year, 12, 31)
        except Exception:
            # Fallback to full year if anything goes wrong calculating range
            start_date = datetime.datetime(selected_year, 1, 1)
            end_date = datetime.datetime(selected_year, 12, 31)

        # Total collections (by project) for the same period
        try:
            collections_by_project_query = f"""
            SELECT
                ca.project_id,
                p.name AS project_name,
                SUM(cai.amount) AS total_collections
            FROM customer_account_invoices cai
            INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
            INNER JOIN Projects p ON ca.project_id = p.id
            WHERE cai.deleted = 0
              AND DATE(cai.transaction_date) >= '{str(datetime.datetime(start_date.year, start_date.month, start_date.day).date())}'
              AND DATE(cai.transaction_date) <= '{str(datetime.datetime(end_date.year, end_date.month, end_date.day).date())}'
              {project_filter}
            GROUP BY ca.project_id, p.name
            """
            collections_by_project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_by_project_query)
        except Exception as e:
            print(f"Error fetching collections by project for PDF: {e}")
            collections_by_project_df = pd.DataFrame(columns=['project_id', 'project_name', 'total_collections'])

        collections_map = {}
        if not collections_by_project_df.empty:
            for _, crow in collections_by_project_df.iterrows():
                pid = crow.get('project_id')
                amt = crow.get('total_collections')
                try:
                    if pid is not None and not pd.isna(pid):
                        collections_map[int(pid)] = float(amt) if amt is not None and not pd.isna(amt) else 0.0
                except Exception:
                    collections_map[str(pid)] = 0.0

        # Total collections by phase for the selected project, when available
        collections_by_phase_map = {}
        if project_id and project_id != 'all':
            try:
                if phase_grouping == 'general_plan':
                    collections_by_phase_query = f"""
                    SELECT
                        gp.id AS phase_id,
                        gp.name AS phase_name,
                        SUM(cai.amount) AS total_collections
                    FROM customer_account_invoices cai
                    INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
                    LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
                    WHERE cai.deleted = 0
                      AND DATE(cai.transaction_date) >= '{str(datetime.datetime(start_date.year, start_date.month, start_date.day).date())}'
                      AND DATE(cai.transaction_date) <= '{str(datetime.datetime(end_date.year, end_date.month, end_date.day).date())}'
                      AND ca.deleted = 0
                      AND ca.sale_type_id != 3
                      AND ca.project_id = {project_id}
                    GROUP BY gp.id, gp.name
                    ORDER BY gp.name
                    """
                else:
                    collections_by_phase_query = f"""
                    SELECT
                        cc.id AS phase_id,
                        cc.name AS phase_name,
                        SUM(cai.amount) AS total_collections
                    FROM customer_account_invoices cai
                    INNER JOIN customer_accounts ca ON cai.customer_account_id = ca.id
                    LEFT JOIN class_categories cc ON ca.class_category_id = cc.id
                    WHERE cai.deleted = 0
                      AND DATE(cai.transaction_date) >= '{str(datetime.datetime(start_date.year, start_date.month, start_date.day).date())}'
                      AND DATE(cai.transaction_date) <= '{str(datetime.datetime(end_date.year, end_date.month, end_date.day).date())}'
                      AND ca.deleted = 0
                      AND ca.sale_type_id != 3
                      AND ca.project_id = {project_id}
                    GROUP BY cc.id, cc.name
                    ORDER BY cc.name
                    """
                collections_by_phase_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_by_phase_query)
                if not collections_by_phase_df.empty:
                    for _, prow in collections_by_phase_df.iterrows():
                        pname = prow.get('phase_name')
                        amt = prow.get('total_collections')
                        if pname is not None and not pd.isna(pname):
                            collections_by_phase_map[str(pname)] = float(amt) if amt is not None and not pd.isna(amt) else 0.0
            except Exception as e:
                print(f"Error fetching collections by phase for PDF: {e}")

        for _, row in sales_df.iterrows():
            proj_id = row['project_id'] if 'project_id' in row else None
            lookup_key = int(proj_id) if proj_id is not None and not pd.isna(proj_id) else row.get('project_name')
            total_collections_amt = collections_map.get(lookup_key, 0.0)
            html_content += f"""
                <tr>
                    <td>{row['project_name']}</td>
                    <td>{row['stands_sold']}</td>
                    <td>${row['total_sales']:,.2f}</td>
                    <td>${row['total_deposits']:,.2f}</td>
                    <td>${total_collections_amt:,.2f}</td>
                </tr>
            """
        
        html_content += """
            </table>
        """
        
        # Add project phases breakdown if a specific project is selected
        if not phases_df.empty:
            phase_type = "General Plan" if phase_grouping == "general_plan" else "Class Category"
            html_content += f"""
            <h2>Sales by {phase_type}</h2>
            <table>
                <tr>
                    <th>{phase_type}</th>
                    <th>Stands Sold</th>
                    <th>Total Sales ($)</th>
                    <th>Deposits ($)</th>
                    <th>Total Collections ($)</th>
                </tr>
            """
            for _, row in phases_df.iterrows():
                phase_name = row['phase_name'] if pd.notna(row['phase_name']) else 'Unclassified'
                phase_collections_amt = collections_by_phase_map.get(str(phase_name), 0.0)
                html_content += f"""
                <tr>
                    <td>{phase_name}</td>
                    <td>{row['stands_sold']}</td>
                    <td>${row['total_sales']:,.2f}</td>
                    <td>${row['total_deposits']:,.2f}</td>
                    <td>${phase_collections_amt:,.2f}</td>
                </tr>
                """
            html_content += """
            </table>
            """
        
        html_content += """
            <h2>Sales by Agent</h2>
            <table>
                <tr>
                    <th>Agent Name</th>
                    <th>Stands Sold</th>
                    <th>Total Sales ($)</th>
                </tr>
        """
        
        for _, row in agent_df.iterrows():
            html_content += f"""
                <tr>
                    <td>{row['agent_name']}</td>
                    <td>{row['stands_sold']}</td>
                    <td>${row['total_sales']:,.2f}</td>
                </tr>
            """
        
        html_content += """
            </table>
            <br>
        """
        
        # Add Collections Analysis to HTML
        try:
            # Calculate date range for collections query
            if selected_week and selected_month != 0:
                days_in_month = calendar.monthrange(selected_year, selected_month)[1]
                days_per_week = max(1, days_in_month // 4)
                start_day = (selected_week - 1) * days_per_week + 1
                end_day = min(selected_week * days_per_week, days_in_month)
                start_date = datetime.datetime(selected_year, selected_month, start_day)
                end_date = datetime.datetime(selected_year, selected_month, end_day)
            elif selected_month != 0:
                start_date = datetime.datetime(selected_year, selected_month, 1)
                # Get last day of month
                last_day = calendar.monthrange(selected_year, selected_month)[1]
                end_date = datetime.datetime(selected_year, selected_month, last_day)
            else:
                start_date = datetime.datetime(selected_year, 1, 1)
                end_date = datetime.datetime(selected_year, 12, 31)
            
            collections_query = f"""
            SELECT 
                DATE(transaction_date) AS collection_date,
                SUM(amount) AS daily_total
            FROM customer_account_invoices
            WHERE deleted = 0 
              AND DATE(transaction_date) >= '{str(start_date.date())}' 
              AND DATE(transaction_date) <= '{str(end_date.date())}'
            GROUP BY DATE(transaction_date)
            ORDER BY DATE(transaction_date)
            """
            
            collections_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_query)
            
            if not collections_df.empty and len(collections_df) > 0:
                total_collections = collections_df['daily_total'].sum()
                collection_days = len(collections_df)
                avg_per_day = total_collections / collection_days
                
                html_content += f"""
            <h2>Collections Analysis</h2>
            <table>
                <tr>
                    <th>Metric</th>
                    <th>Amount ($)</th>
                </tr>
                <tr>
                    <td>Total Collections</td>
                    <td>${total_collections:,.2f}</td>
                </tr>
                <tr>
                    <td>Collection Days</td>
                    <td>{collection_days}</td>
                </tr>
                <tr>
                    <td>Average per Day</td>
                    <td>${avg_per_day:,.2f}</td>
                </tr>
            </table>
                """
                
                # Add daily detail if period is short (≤31 days)
                if collection_days <= 31:
                    html_content += """
            <h3>Daily Collections Detail</h3>
            <table>
                <tr>
                    <th>Date</th>
                    <th>Collections ($)</th>
                </tr>
                    """
                    for _, row in collections_df.iterrows():
                        date_str = row['collection_date'].strftime('%Y-%m-%d') if pd.notna(row['collection_date']) else 'N/A'
                        amount = float(row['daily_total']) if pd.notna(row['daily_total']) else 0
                        html_content += f"""
                <tr>
                    <td>{date_str}</td>
                    <td>${amount:,.2f}</td>
                </tr>
                        """
                    html_content += f"""
                <tr style="background-color: #e9ecef; font-weight: bold;">
                    <td>TOTAL</td>
                    <td>${total_collections:,.2f}</td>
                </tr>
            </table>
                    """
        except Exception as e:
            print(f"Error adding collections analysis to HTML: {e}")
        
        html_content += """
            <p><i>Report generated on """ + datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S") + """</i></p>
        </body>
        </html>
        """
        
        # If pdfkit is available, generate PDF
        if PDFKIT_AVAILABLE:
            try:
                pdf_bytes = pdfkit.from_string(html_content, False)
                return dcc.send_bytes(pdf_bytes, filename)
            except Exception as e:
                print(f"PDF generation error with pdfkit: {e}")
                # Try reportlab as fallback
                try:
                    from io import BytesIO
                    from reportlab.lib.pagesizes import letter, A4
                    from reportlab.lib.units import inch
                    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
                    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                    from reportlab.lib import colors
                    from reportlab.lib.enums import TA_CENTER, TA_LEFT
                    
                    pdf_buffer = BytesIO()
                    doc = SimpleDocTemplate(pdf_buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
                    
                    # Styles
                    styles = getSampleStyleSheet()
                    title_style = ParagraphStyle(
                        'CustomTitle',
                        parent=styles['Heading1'],
                        fontSize=24,
                        textColor=colors.HexColor('#0F3559'),
                        spaceAfter=12,
                        alignment=TA_CENTER
                    )
                    heading_style = ParagraphStyle(
                        'CustomHeading',
                        parent=styles['Heading2'],
                        fontSize=14,
                        textColor=colors.HexColor('#0F3559'),
                        spaceAfter=8,
                        spaceBefore=8
                    )
                    
                    story = []
                    
                    # Add logo if available
                    try:
                        import os
                        logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
                        if os.path.exists(logo_path):
                            logo_img = Image(logo_path, width=4.2*inch, height=1.0*inch)
                            story.append(logo_img)
                            story.append(Spacer(1, 0.1*inch))
                    except Exception as e:
                        print(f"Error adding logo to PDF: {e}")
                    
                    story.append(Paragraph(f"Sales Analysis Report", title_style))
                    story.append(Paragraph(f"Period: {period_label}", styles['Normal']))
                    story.append(Spacer(1, 0.3*inch))
                    
                    # Summary metrics
                    story.append(Paragraph("Summary", heading_style))
                    summary_data = [
                        ['Total Sales', f"${sales_df['total_sales'].sum():,.2f}"],
                        ['Stands Sold', f"{sales_df['stands_sold'].sum():,}"],
                        ['Total Deposits', f"${sales_df['total_deposits'].sum():,.2f}"],
                        ['Total Installments', f"${total_installments:,.2f}"]
                    ]
                    summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
                    summary_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
                        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 10),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black)
                    ]))
                    story.append(summary_table)
                    story.append(Spacer(1, 0.2*inch))
                    
                    # Sales by Project
                    story.append(Paragraph("Sales by Project", heading_style))
                    project_data = [['Project', 'Stands Sold', 'Total Sales', 'Deposits', 'Total Collection Analysis ($)']]

                    for _, row in sales_df.iterrows():
                        proj_id = row['project_id'] if 'project_id' in row else None
                        lookup_key = int(proj_id) if proj_id is not None and not pd.isna(proj_id) else row.get('project_name')
                        project_collection_amt = collections_map.get(lookup_key, 0.0)
                        project_data.append([
                            row['project_name'],
                            str(row['stands_sold']),
                            f"${row['total_sales']:,.2f}",
                            f"${row['total_deposits']:,.2f}",
                            f"${project_collection_amt:,.2f}"
                        ])
                    project_table = Table(project_data, colWidths=[1.8*inch, 1.0*inch, 1.2*inch, 1.2*inch, 1.3*inch])
                    project_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                    ]))
                    story.append(project_table)
                    story.append(Spacer(1, 0.2*inch))
                    
                    # Sales by Project Phases
                    if not phases_df.empty:
                        phase_type = "General Plan" if phase_grouping == "general_plan" else "Class Category"
                        story.append(Paragraph(f"Sales by {phase_type}", heading_style))
                        phases_data = [[phase_type, 'Stands Sold', 'Total Sales', 'Deposits', 'Total Collections ($)']]
                        for _, row in phases_df.iterrows():
                            phase_name = row['phase_name'] if pd.notna(row['phase_name']) else 'Unclassified'
                            phase_collections_amt = collections_by_phase_map.get(str(phase_name), 0.0)
                            phases_data.append([
                                phase_name,
                                str(row['stands_sold']),
                                f"${row['total_sales']:,.2f}",
                                f"${row['total_deposits']:,.2f}",
                                f"${phase_collections_amt:,.2f}"
                            ])
                        phases_table = Table(phases_data, colWidths=[1.8*inch, 1.0*inch, 1.2*inch, 1.2*inch, 1.3*inch])
                        phases_table.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, -1), 9),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                        ]))
                        story.append(phases_table)
                        story.append(Spacer(1, 0.2*inch))
                    
                    # Sales by Agent
                    if not agent_df.empty:
                        story.append(Paragraph("Sales by Agent", heading_style))
                        agent_data = [['Agent Name', 'Stands Sold', 'Total Sales']]
                        for _, row in agent_df.iterrows():
                            agent_data.append([
                                row['agent_name'],
                                str(row['stands_sold']),
                                f"${row['total_sales']:,.2f}"
                            ])
                        agent_table = Table(agent_data, colWidths=[2.5*inch, 1.2*inch, 1.8*inch])
                        agent_table.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, -1), 9),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                        ]))
                        story.append(agent_table)
                    
                    story.append(Spacer(1, 0.2*inch))
                    story.append(Paragraph(f"<i>Report generated on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>", styles['Normal']))
                    
                    doc.build(story)
                    pdf_buffer.seek(0)
                    pdf_bytes = pdf_buffer.read()
                    return dcc.send_bytes(pdf_bytes, filename)
                except Exception as e2:
                    print(f"PDF generation error with reportlab: {e2}")
                    # Fallback to HTML if all else fails
                    html_bytes = html_content.encode('utf-8')
                    return dcc.send_bytes(html_bytes, filename.replace('.pdf', '.html'))
        else:
            # Use reportlab as primary fallback when pdfkit not available
            try:
                from io import BytesIO
                from reportlab.lib.pagesizes import letter, A4
                from reportlab.lib.units import inch
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.enums import TA_CENTER, TA_LEFT
                
                pdf_buffer = BytesIO()
                doc = SimpleDocTemplate(pdf_buffer, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
                
                # Styles
                styles = getSampleStyleSheet()
                title_style = ParagraphStyle(
                    'CustomTitle',
                    parent=styles['Heading1'],
                    fontSize=24,
                    textColor=colors.HexColor('#0F3559'),
                    spaceAfter=12,
                    alignment=TA_CENTER
                )
                heading_style = ParagraphStyle(
                    'CustomHeading',
                    parent=styles['Heading2'],
                    fontSize=14,
                    textColor=colors.HexColor('#0F3559'),
                    spaceAfter=8,
                    spaceBefore=8
                )
                
                story = []
                
                # Add logo if available
                try:
                    import os
                    logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
                    if os.path.exists(logo_path):
                        logo_img = Image(logo_path, width=1.2*inch, height=1.2*inch)
                        story.append(logo_img)
                        story.append(Spacer(1, 0.1*inch))
                except Exception as e:
                    print(f"Error adding logo to PDF: {e}")
                
                story.append(Paragraph(f"Sales Analysis Report", title_style))
                story.append(Paragraph(f"Period: {period_label}", styles['Normal']))
                story.append(Spacer(1, 0.3*inch))
                
                # Summary metrics
                story.append(Paragraph("Summary", heading_style))
                summary_data = [
                    ['Total Sales', f"${sales_df['total_sales'].sum():,.2f}"],
                    ['Stands Sold', f"{sales_df['stands_sold'].sum():,}"],
                    ['Total Deposits', f"${sales_df['total_deposits'].sum():,.2f}"],
                    ['Total Installments', f"${total_installments:,.2f}"]
                ]
                summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
                summary_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
                    ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                story.append(summary_table)
                story.append(Spacer(1, 0.2*inch))
                
                # Sales by Project
                story.append(Paragraph("Sales by Project", heading_style))
                project_data = [['Project', 'Stands Sold', 'Total Sales', 'Deposits', 'Total Collection Analysis ($)']]
                for _, row in sales_df.iterrows():
                    proj_id = row['project_id'] if 'project_id' in row else None
                    lookup_key = int(proj_id) if proj_id is not None and not pd.isna(proj_id) else row.get('project_name')
                    project_collection_amt = collections_map.get(lookup_key, 0.0)
                    project_data.append([
                        row['project_name'],
                        str(row['stands_sold']),
                        f"${row['total_sales']:,.2f}",
                        f"${row['total_deposits']:,.2f}",
                        f"${project_collection_amt:,.2f}"
                    ])
                project_table = Table(project_data, colWidths=[1.8*inch, 1.0*inch, 1.2*inch, 1.2*inch, 1.3*inch])
                project_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                ]))
                story.append(project_table)
                story.append(Spacer(1, 0.2*inch))
                
                # Sales by Project Phases
                if not phases_df.empty:
                    phase_type = "General Plan" if phase_grouping == "general_plan" else "Class Category"
                    story.append(Paragraph(f"Sales by {phase_type}", heading_style))
                    phases_data = [[phase_type, 'Stands Sold', 'Total Sales', 'Deposits', 'Total Collections ($)']]
                    for _, row in phases_df.iterrows():
                        phase_name = row['phase_name'] if pd.notna(row['phase_name']) else 'Unclassified'
                        phase_collections_amt = collections_by_phase_map.get(str(phase_name), 0.0)
                        phases_data.append([
                            phase_name,
                            str(row['stands_sold']),
                            f"${row['total_sales']:,.2f}",
                            f"${row['total_deposits']:,.2f}",
                            f"${phase_collections_amt:,.2f}"
                        ])
                    phases_table = Table(phases_data, colWidths=[1.8*inch, 1.0*inch, 1.2*inch, 1.2*inch, 1.3*inch])
                    phases_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                    ]))
                    story.append(phases_table)
                    story.append(Spacer(1, 0.2*inch))
                
                # Sales by Agent
                if not agent_df.empty:
                    story.append(Paragraph("Sales by Agent", heading_style))
                    agent_data = [['Agent Name', 'Stands Sold', 'Total Sales']]
                    for _, row in agent_df.iterrows():
                        agent_data.append([
                            row['agent_name'],
                            str(row['stands_sold']),
                            f"${row['total_sales']:,.2f}"
                        ])
                    agent_table = Table(agent_data, colWidths=[2.5*inch, 1.2*inch, 1.8*inch])
                    agent_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                    ]))
                    story.append(agent_table)
                
                story.append(Spacer(1, 0.2*inch))
                
                # Collections Analysis
                try:
                    # Calculate date range for collections query
                    if selected_week and selected_month != 0:
                        days_in_month = calendar.monthrange(selected_year, selected_month)[1]
                        days_per_week = max(1, days_in_month // 4)
                        start_day = (selected_week - 1) * days_per_week + 1
                        end_day = min(selected_week * days_per_week, days_in_month)
                        start_date = datetime.datetime(selected_year, selected_month, start_day)
                        end_date = datetime.datetime(selected_year, selected_month, end_day)
                    elif selected_month != 0:
                        start_date = datetime.datetime(selected_year, selected_month, 1)
                        # Get last day of month
                        last_day = calendar.monthrange(selected_year, selected_month)[1]
                        end_date = datetime.datetime(selected_year, selected_month, last_day)
                    else:
                        start_date = datetime.datetime(selected_year, 1, 1)
                        end_date = datetime.datetime(selected_year, 12, 31)
                    
                    collections_query = f"""
                    SELECT 
                        DATE(transaction_date) AS collection_date,
                        SUM(amount) AS daily_total
                    FROM transactions
                    WHERE deleted = 0 
                      AND transaction_type_id = 3 
                      AND suspense = 1 
                      AND posted = 0
                      AND DATE(transaction_date) >= '{str(start_date.date())}' 
                      AND DATE(transaction_date) <= '{str(end_date.date())}'
                    GROUP BY DATE(transaction_date)
                    ORDER BY DATE(transaction_date)
                    """
                    
                    collections_df = cache_utils.cached_read_sql(session.get('user_id'), engine, collections_query)
                    
                    if not collections_df.empty and len(collections_df) > 0:
                        total_collections = collections_df['daily_total'].sum()
                        
                        story.append(Paragraph("Collections Analysis", heading_style))
                        
                        # Collections Summary
                        collections_summary_data = [
                            ['Metric', 'Amount ($)'],
                            ['Total Collections', f"${total_collections:,.2f}"],
                            ['Collection Days', str(len(collections_df))],
                            ['Average per Day', f"${(total_collections / len(collections_df)):,.2f}"]
                        ]
                        
                        collections_summary_table = Table(collections_summary_data, colWidths=[2.5*inch, 1.5*inch])
                        collections_summary_table.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, -1), 9),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')])
                        ]))
                        
                        story.append(collections_summary_table)
                        story.append(Spacer(1, 0.15*inch))
                        
                        # Daily Collections Detail (if not too many rows)
                        if len(collections_df) <= 31:
                            collections_detail_data = [['Date', 'Collections ($)']]
                            for _, row in collections_df.iterrows():
                                date_str = row['collection_date'].strftime('%Y-%m-%d') if pd.notna(row['collection_date']) else 'N/A'
                                amount = float(row['daily_total']) if pd.notna(row['daily_total']) else 0
                                collections_detail_data.append([date_str, f"${amount:,.2f}"])
                            
                            collections_detail_data.append(['TOTAL', f"${total_collections:,.2f}"])
                            
                            detail_table = Table(collections_detail_data, colWidths=[1.5*inch, 1.5*inch])
                            detail_table.setStyle(TableStyle([
                                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                                ('FONTSIZE', (0, 0), (-1, -1), 7),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                                ('TOPPADDING', (0, 0), (-1, -1), 4),
                                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f9f9f9')]),
                                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e9ecef'))
                            ]))
                            story.append(detail_table)
                        
                        story.append(Spacer(1, 0.2*inch))
                except Exception as e:
                    print(f"Error adding collections analysis to PDF: {e}")
                
                story.append(Paragraph(f"<i>Report generated on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>", styles['Normal']))
                
                doc.build(story)
                pdf_buffer.seek(0)
                pdf_bytes = pdf_buffer.read()
                return dcc.send_bytes(pdf_bytes, filename)
            except Exception as e:
                print(f"PDF generation error with reportlab: {e}")
                # Fallback to HTML if all else fails
                html_bytes = html_content.encode('utf-8')
                return dcc.send_bytes(html_bytes, filename.replace('.pdf', '.html'))
        
    except Exception as e:
        print(f"Error generating PDF: {e}")
        return None
    finally:
        if engine:
            engine.dispose()
