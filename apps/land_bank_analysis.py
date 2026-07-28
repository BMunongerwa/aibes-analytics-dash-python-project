import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, ctx, State, dash_table
from flask import session
from sqlalchemy import create_engine
import pandas as pd
from apps import cache_utils
import plotly.graph_objs as go
import datetime
import calendar
import io
import base64

# Import helper functions
try:
    from dashboard_helpers import get_lottie_animation_component
except ImportError:
    def get_lottie_animation_component():
        return dbc.Col(width=0)

#get user-specific database engine
def get_user_db_engine():
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            engine = create_engine(session['db_connection_string'])
            return engine
        except Exception as e:
            print(f"Database connection error: {e}")
            return None
    return None

layout = html.Div([
    get_lottie_animation_component(),
    dbc.Container([  
    dbc.Container([
        # Filter Section - Similar to Dashboard Layout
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
                                    id="project-year-dropdown",
                                    options=[
                                        {'label': 'All time', 'value': 0},
                                        *(
                                            {'label': str(year), 'value': year}
                                            for year in range(datetime.datetime.now().year, datetime.datetime.now().year - 10, -1)
                                        )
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
                                    id="project-month-dropdown",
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
                                    id="project-week-dropdown",
                                    options=[],
                                    placeholder="Select week",
                                    className="modern-dropdown"
                                )
                            ])
                        ], width=12, md=3, className="mb-3 mb-md-0"),
                        
                        # Project Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-project-diagram me-1"),
                                    "Select Project"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="project-project-dropdown",
                                    options=[],
                                    placeholder="All Projects",
                                    className="modern-dropdown"
                                )
                            ])
                        ], width=12, md=2, className="mb-3 mb-md-0"),
                        
                        # Phase/Category Grouping Filter
                        dbc.Row([
                            dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-layer-group me-1"),
                                    "Group By Phase"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="project-phase-grouping-dropdown",
                                    options=[
                                        {"label": "Class Category", "value": "class_category"},
                                        {"label": "General Plan", "value": "general_plan"}
                                    ],
                                    value="class_category",
                                    clearable=False,
                                    className="modern-dropdown"
                                )
                            ])
                        ], width=12, md=3, className="mb-3 mb-md-0"),
                        ])

                    ], className="g-3 align-items-end"),
                ], style={"minHeight": "300px", "paddingBottom": "20px"})
            ], className="shadow-sm mb-4")
        ], id="project-filter-collapse", is_open=False),  # Initially closed
        
        # KPI Cards Row - Updated with Stands metrics and info buttons
        dbc.Row([
            dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Stands Sold", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="stands-sold", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Stands with owners",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "stands-sold-info", color="link", size="sm", className="p-0 mt-1"),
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
                                        html.Div("Stands Reserved", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="stands-reserved", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Reserved stands",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "stands-reserved-info", color="link", size="sm", className="p-0 mt-1"),
                                        ], className="d-flex justify-content-center")

                                    ], width="auto")
                                ], align="center", className="no-gutters")
                            ]),
                            className=" shadow-lg h-100 py-2 bg-white",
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
                                        html.Div("Stands Available", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="stands-available", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Stands for sale",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "stands-available-info", color="link", size="sm", className="p-0 mt-1"),
                                        ], className="d-flex justify-content-center")

                                    ], width="auto")
                                ], align="center", className="no-gutters")
                            ]),
                            className="border shadow-lg h-100 py-2 bg-white",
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
                                        html.Div("Total Projects", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="total-projects", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "12px"}),
                                        html.Div([
                                            html.Small("Active projects",className="text-muted me-2", style={"fontSize": "7px"}),        
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                    dbc.Col([
                                        html.Div([
                                            dbc.Button(html.I(className="fas fa-info-circle"), id= "total-projects-info", color="link", size="sm", className="p-0 mt-1"),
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
                    dbc.Button([
                        html.I(className="fas fa-sync me-2"),
                        "Refresh Analysis"
                    ], id="refresh-project-button", color="primary", className="w-30 w-md-auto"),
                    dbc.Button([
                        html.I(className="fas fa-download me-1"),
                        "Download Summary"
                    ], id="download-summary-btn", color="success", className="ms-2 w-30 w-md-auto"),
                    dcc.Download(id="download-summary-csv")
                ], className="d-flex justify-content-center justify-content-md-start mb-4")
            ], width=12)


        ], className="mb-4"),
                        

    
        # Charts - Updated with donut chart
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.I(className="fas fa-bullseye me-2"),
                            "Stands Sold vs Target by Project",
                            html.Div([
                                dbc.Button([
                                    html.I(className="fas fa-table me-1"),
                                    "View Data"
                                ], id="toggle-project-data-btn", color="link", size="sm", className="ms-2"),
                                dcc.Download(id="download-project-csv")
                            ], className="float-end")
                        ], className="d-flex justify-content-between align-items-center")
                    ]),
                    dbc.CardBody([
                        dcc.Graph(id="stands-target-comparison-chart", style={"height": "400px"}),
                        dbc.Collapse([
                            html.Div([
                                dash_table.DataTable(
                                    id="project-data-table",
                                    columns=[],
                                    data=[],
                                    page_size=10,
                                    style_table={'overflowX': 'auto'},
                                    style_cell={
                                        'textAlign': 'left',
                                        'padding': '10px',
                                        'fontFamily': 'Arial, sans-serif'
                                    },
                                    style_header={
                                        'backgroundColor': '#007bff',
                                        'color': 'white',
                                        'fontWeight': 'bold'
                                    },
                                    style_data_conditional=[
                                        {
                                            'if': {'row_index': 'odd'},
                                            'backgroundColor': '#f8f9fa'
                                        }
                                    ]
                                ),
                                html.Div([
                                    dbc.Button([
                                        html.I(className="fas fa-download me-1"),
                                        "Download CSV"
                                    ], id="download-project-data-btn", color="primary", size="sm", className="mt-2")
                                ], className="d-flex justify-content-end")
                            ], className="mt-3")
                        ], id="project-data-collapse", is_open=False)
                    ])
                ], className="mb-4 shadow")
            ], width=12, lg=11),
            dbc.Col([
                dbc.Button(
                    html.I(className="fas fa-info-circle"),
                    id="open-project-modal",
                    color="link",
                    className="mt-3"
                )
            ], width=12, lg=1, className="d-flex align-items-center justify-content-center"),

        ]),

        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dash_table.DataTable(
                        id= 'stands-details',
                        columns=[],
                        data=[],
                        filter_action ="native",
                        sort_action = "native",
                        style_table= {'overflowX': 'auto'},
                        style_cell={'textAlign': 'left', 'padding': '10px'},
                        style_header={'fontWeight':'bold'}
                    )
                ])
            ])

        ]),
        
        # Composite Stands Chart: Available / Reserved / Sold
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        dbc.Row([
                            dbc.Col(html.Div([
                                html.I(className="fas fa-layer-group me-2"),
                                "Stands Composition - Available / Reserved / Sold"
                            ]), width=8),
                            dbc.Col(
                                dcc.RadioItems(
                                    id="stands-composite-view-mode",
                                    options=[
                                        {"label": "Chart", "value": "chart"},
                                        {"label": "Table", "value": "table"}
                                    ],
                                    value="chart",
                                    labelStyle={"display": "inline-block", "marginRight": "1rem", "fontSize": "0.85rem"},
                                    inputStyle={"marginRight": "0.35rem"}
                                ),
                                width=4,
                                className="d-flex align-items-center justify-content-end"
                            )
                        ], className="g-2 align-items-center")
                    ]),
                    dbc.CardBody([
                        html.Div([
                            dcc.Graph(id="stands-composite-chart", style={"height": "100%"})
                        ], id="stands-composite-chart-container", style={"display": "block", "height": "100%"}),
                        html.Div([
                            dash_table.DataTable(
                                id="stands-composite-data-table",
                                columns=[],
                                data=[],
                                page_size=10,
                                style_table={"overflowX": "auto", "height": "100%"},
                                style_cell={
                                    "textAlign": "left",
                                    "padding": "8px",
                                    "fontFamily": "Arial, sans-serif",
                                    "whiteSpace": "normal",
                                    "height": "auto"
                                },
                                style_header={
                                    "backgroundColor": "#007bff",
                                    "color": "white",
                                    "fontWeight": "bold"
                                },
                                style_data_conditional=[
                                    {
                                        "if": {"row_index": "odd"},
                                        "backgroundColor": "#f8f9fa"
                                    }
                                ]
                            )
                        ], id="stands-composite-table-container", style={"display": "none", "height": "100%", "overflowY": "auto"})
                    ], style={"padding": "1rem", "height": "720px"})
                ], className="mb-4 shadow", style={"height": "740px"})
            ], width=12)
        ]),
        dbc.Row([
                        
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.I(className="fas fa-chart-pie me-2"),
                        "Residential vs Commercial Stands"
                    ]),
                    dbc.CardBody([
                        dcc.Graph(id="residential-commercial-chart", style={"height": "400px"})
                    ])
                ], className="mb-4 shadow")
            ], width=12, lg=11),
            dbc.Col([
                dbc.Button(
                    html.I(className="fas fa-info-circle"),
                    id="open-residential-modal",
                    color="link",
                    className="mt-3"
                )
            ], width=12, lg=1, className="d-flex align-items-center justify-content-center")
        ]),
        
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.I(className="fas fa-user-tie me-2"),
                            "Agent Performance - Stands Sold",
                            html.Div([
                                dbc.Button([
                                    html.I(className="fas fa-table me-1"),
                                    "View Data"
                                ], id="toggle-agent-data-btn", color="link", size="sm", className="ms-2"),
                                dcc.Download(id="download-agent-csv")
                            ], className="float-end")
                        ], className="d-flex justify-content-between align-items-center")
                    ]),
                    dbc.CardBody([
                        dcc.Graph(id="agent-performance-chart", style={"height": "400px"}),
                        dbc.Collapse([
                            html.Div([
                                dash_table.DataTable(
                                    id="agent-data-table",
                                    columns=[],
                                    data=[],
                                    page_size=10,
                                    style_table={'overflowX': 'auto'},
                                    style_cell={
                                        'textAlign': 'left',
                                        'padding': '10px',
                                        'fontFamily': 'Arial, sans-serif'
                                    },
                                    style_header={
                                        'backgroundColor': '#007bff',
                                        'color': 'white',
                                        'fontWeight': 'bold'
                                    },
                                    style_data_conditional=[
                                        {
                                            'if': {'row_index': 'odd'},
                                            'backgroundColor': '#f8f9fa'
                                        }
                                    ]
                                ),
                                html.Div([
                                    dbc.Button([
                                        html.I(className="fas fa-download me-1"),
                                        "Download CSV"
                                    ], id="download-agent-data-btn", color="primary", size="sm", className="mt-2")
                                ], className="d-flex justify-content-end")
                            ], className="mt-3")
                        ], id="agent-data-collapse", is_open=False)
                    ])
                ], className="mb-4 shadow")
            ], width=12, lg=11),
            dbc.Col([
                dbc.Button(
                    html.I(className="fas fa-info-circle"),
                    id="open-agent-modal",
                    color="link",
                    className="mt-3"
                )
            ], width=12, lg=1, className="d-flex align-items-center justify-content-center")
        ])
    ], className="mt-4", fluid=True)
    ], className="mt-4", fluid=True, style={"paddingTop": "20px"}),
    
    # Modals for detailed analysis
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Residential vs Commercial Analysis")),
        dbc.ModalBody(id="residential-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-residential-modal", className="ml-auto")
        ),
    ], id="residential-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Agent Performance Analysis")),
        dbc.ModalBody(id="agent-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-agent-modal", className="ml-auto")
        ),
    ], id="agent-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Project Target Analysis")),
        dbc.ModalBody(id="project-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-project-modal", className="ml-auto")
        ),
    ], id="project-modal", size="lg"),
    
    # Metric Card Modals
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Stands Sold Analysis")),
        dbc.ModalBody(id="stands-sold-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-stands-sold-modal", className="ml-auto")
        ),
    ], id="stands-sold-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Stands Reserved Analysis")),
        dbc.ModalBody(id="stands-reserved-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-stands-reserved-modal", className="ml-auto")
        ),
    ], id="stands-reserved-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Stands Available Analysis")),
        dbc.ModalBody(id="stands-available-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-stands-available-modal", className="ml-auto")
        ),
    ], id="stands-available-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Total Projects Analysis")),
        dbc.ModalBody(id="total-projects-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-total-projects-modal", className="ml-auto")
        ),
    ], id="total-projects-modal", size="lg"),
])

# Modal open/close callbacks for metric cards
@callback(
    Output("stands-sold-modal", "is_open"),
    [Input("stands-sold-info", "n_clicks"),
     Input("close-stands-sold-modal", "n_clicks")],
    [State("stands-sold-modal", "is_open")],
)
def toggle_stands_sold_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("stands-reserved-modal", "is_open"),
    [Input("stands-reserved-info", "n_clicks"),
     Input("close-stands-reserved-modal", "n_clicks")],
    [State("stands-reserved-modal", "is_open")],
)
def toggle_stands_reserved_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("stands-available-modal", "is_open"),
    [Input("stands-available-info", "n_clicks"),
     Input("close-stands-available-modal", "n_clicks")],
    [State("stands-available-modal", "is_open")],
)
def toggle_stands_available_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("total-projects-modal", "is_open"),
    [Input("total-projects-info", "n_clicks"),
     Input("close-total-projects-modal", "n_clicks")],
    [State("total-projects-modal", "is_open")],
)
def toggle_total_projects_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

# Modal content callbacks for metric cards
@callback(
    Output("stands-sold-modal-body", "children"),
    [Input("stands-sold-info", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_stands_sold_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(ca.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"ca.registration_date >= '{week_start_date}'")
                where_conditions.append(f"ca.registration_date <= '{week_end_date}'")
        if selected_project and selected_project != 0:
            where_conditions.append(f"ca.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        where_clause += " AND ca.deleted = 0 AND sale_type_id != 3" if where_clause else "WHERE ca.deleted = 0 AND sale_type_id != 3"
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(ca.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"ca.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"ca.registration_date <= '{prev_week_end_date}'")
        if selected_project and selected_project != 0:
            prev_where_conditions.append(f"ca.project_id = {selected_project}")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        prev_where_clause += " AND ca.deleted = 0 AND sale_type_id != 3" if prev_where_clause else "WHERE ca.deleted = 0 AND sale_type_id != 3"
        
        # Get current period data
        current_query = f"""
        SELECT COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {where_clause}
        """
        
        try:
            current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query, params=None, timeout=600)
        except Exception:
            current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_sales = current_df.iloc[0]['stands_sold'] if not current_df.empty else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {prev_where_clause}
        """
        
        try:
            prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query, params=None, timeout=600)
        except Exception:
            prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_sales = prev_df.iloc[0]['stands_sold'] if not prev_df.empty else 0
        
        # Calculate change and percentage
        change = current_sales - prev_sales
        percentage_change = ((change / prev_sales) * 100) if prev_sales != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
        
        content = [
            html.H5(f"Stands Sold Analysis for {period_label}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_sales:,}", className="text-primary"),
                            html.P("Stands Sold", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_sales:,}", className="text-primary"),
                            html.P("Stands Sold", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                "Change: ",
                html.Span(f"{change:+,.0f}", className="fw-bold " + ("text-success" if change >= 0 else "text-danger")),
                html.Span(f" ({percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(percentage_change))) if abs(percentage_change) <= 100 else 100,
                    label=f"{abs(percentage_change):.1f}%" if abs(percentage_change) <= 100 else "100%+",
                    striped=abs(percentage_change) > 50,
                    animated=abs(percentage_change) > 50,
                    color="success" if change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_metric_conclusion("Stands Sold", current_sales, prev_sales, change, percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("stands-reserved-modal-body", "children"),
    [Input("stands-reserved-info", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_stands_reserved_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(s.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"s.registration_date >= '{week_start_date}'")
                where_conditions.append(f"s.registration_date <= '{week_end_date}'")
        if selected_project and selected_project != 0:
            where_conditions.append(f"s.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        where_clause += " AND s.available = 1 AND s.to_sale = 0" if where_clause else "WHERE s.available = 1 AND s.to_sale = 0"
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(s.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"s.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"s.registration_date <= '{prev_week_end_date}'")
        if selected_project and selected_project != 0:
            prev_where_conditions.append(f"s.project_id = {selected_project}")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        prev_where_clause += " AND s.available = 1 AND s.to_sale = 0" if prev_where_clause else "WHERE s.available = 1 AND s.to_sale = 0"
        
        # Get current period data
        current_query = f"""
        SELECT COUNT(*) AS stands_reserved
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {where_clause}
        """
        
        try:
            current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query, params=None, timeout=600)
        except Exception:
            current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_reserved = current_df.iloc[0]['stands_reserved'] if not current_df.empty else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT COUNT(*) AS stands_reserved
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {prev_where_clause}
        """
        
        try:
            prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query, params=None, timeout=600)
        except Exception:
            prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_reserved = prev_df.iloc[0]['stands_reserved'] if not prev_df.empty else 0
        
        # Calculate change and percentage
        change = current_reserved - prev_reserved
        percentage_change = ((change / prev_reserved) * 100) if prev_reserved != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
        
        content = [
            html.H5(f"Stands Reserved Analysis for {period_label}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_reserved:,}", className="text-primary"),
                            html.P("Stands Reserved", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_reserved:,}", className="text-primary"),
                            html.P("Stands Reserved", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                "Change: ",
                html.Span(f"{change:+,.0f}", className="fw-bold " + ("text-success" if change >= 0 else "text-danger")),
                html.Span(f" ({percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(percentage_change))) if abs(percentage_change) <= 100 else 100,
                    label=f"{abs(percentage_change):.1f}%" if abs(percentage_change) <= 100 else "100%+",
                    striped=abs(percentage_change) > 50,
                    animated=abs(percentage_change) > 50,
                    color="success" if change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_metric_conclusion("Stands Reserved", current_reserved, prev_reserved, change, percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("stands-available-modal-body", "children"),
    [Input("stands-available-info", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_stands_available_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(s.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"s.registration_date >= '{week_start_date}'")
                where_conditions.append(f"s.registration_date <= '{week_end_date}'")
        if selected_project and selected_project != 0:
            where_conditions.append(f"s.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        where_clause += " AND s.available = 1 AND s.to_sale = 1" if where_clause else "WHERE s.available = 1 AND s.to_sale = 1"
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(s.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"s.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"s.registration_date <= '{prev_week_end_date}'")
        if selected_project and selected_project != 0:
            prev_where_conditions.append(f"s.project_id = {selected_project}")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        prev_where_clause += " AND s.available = 1 AND s.to_sale = 1" if prev_where_clause else "WHERE s.available = 1 AND s.to_sale = 1"
        
        # Get current period data
        current_query = f"""
        SELECT COUNT(*) AS stands_available
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {where_clause}
        """
        
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_available = current_df.iloc[0]['stands_available'] if not current_df.empty else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT COUNT(*) AS stands_available
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {prev_where_clause}
        """
        
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_available = prev_df.iloc[0]['stands_available'] if not prev_df.empty else 0
        
        # Calculate change and percentage
        change = current_available - prev_available
        percentage_change = ((change / prev_available) * 100) if prev_available != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
        
        content = [
            html.H5(f"Stands Available Analysis for {period_label}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_available:,}", className="text-primary"),
                            html.P("Stands Available", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_available:,}", className="text-primary"),
                            html.P("Stands Available", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                "Change: ",
                html.Span(f"{change:+,.0f}", className="fw-bold " + ("text-success" if change >= 0 else "text-danger")),
                html.Span(f" ({percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(percentage_change))) if abs(percentage_change) <= 100 else 100,
                    label=f"{abs(percentage_change):.1f}%" if abs(percentage_change) <= 100 else "100%+",
                    striped=abs(percentage_change) > 50,
                    animated=abs(percentage_change) > 50,
                    color="success" if change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_metric_conclusion("Stands Available", current_available, prev_available, change, percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("total-projects-modal-body", "children"),
    [Input("total-projects-info", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_total_projects_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(s.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"s.registration_date >= '{week_start_date}'")
                where_conditions.append(f"s.registration_date <= '{week_end_date}'")
        if selected_project and selected_project != 0:
            where_conditions.append(f"s.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(s.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"s.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"s.registration_date <= '{prev_week_end_date}'")
        if selected_project and selected_project != 0:
            prev_where_conditions.append(f"s.project_id = {selected_project}")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        
        # Get current period data
        current_query = f"""
        SELECT COUNT(DISTINCT s.project_id) AS total_projects
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {where_clause}
        """
        
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        current_projects = current_df.iloc[0]['total_projects'] if not current_df.empty else 0
        
        # Get previous period data
        prev_query = f"""
        SELECT COUNT(DISTINCT s.project_id) AS total_projects
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {prev_where_clause}
        """
        
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        prev_projects = prev_df.iloc[0]['total_projects'] if not prev_df.empty else 0
        
        # Calculate change and percentage
        change = current_projects - prev_projects
        percentage_change = ((change / prev_projects) * 100) if prev_projects != 0 else 0
        
        # Create analysis content
        period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
        
        content = [
            html.H5(f"Total Projects Analysis for {period_label}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_projects:,}", className="text-primary"),
                            html.P("Active Projects", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_projects:,}", className="text-primary"),
                            html.P("Active Projects", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.P([
                "Change: ",
                html.Span(f"{change:+.0f}", className="fw-bold " + ("text-success" if change >= 0 else "text-danger")),
                html.Span(f" ({percentage_change:+.1f}%)", className="ms-1 " + ("text-success" if percentage_change >= 0 else "text-danger"))
            ]),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(percentage_change))) if abs(percentage_change) <= 100 else 100,
                    label=f"{abs(percentage_change):.1f}%" if abs(percentage_change) <= 100 else "100%+",
                    striped=abs(percentage_change) > 50,
                    animated=abs(percentage_change) > 50,
                    color="success" if change >= 0 else "danger"
                )
            ], className="mt-2"),
            html.H6("Conclusion:", className="mt-3"),
            html.P(get_metric_conclusion("Total Projects", current_projects, prev_projects, change, percentage_change))
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

# Helper function for metric conclusions
def get_metric_conclusion(metric_name, current_value, prev_value, change, percentage_change):
    if change > 0:
        return f"{metric_name} increased by {change:,} ({percentage_change:+.1f}%) compared to the previous year, indicating positive growth."
    elif change < 0:
        return f"{metric_name} decreased by {abs(change):,} ({abs(percentage_change):.1f}%) compared to the previous year, which may require attention."
    else:
        return f"{metric_name} remained unchanged compared to the previous year."

# Modal open/close callbacks for main charts
@callback(
    Output("residential-modal", "is_open"),
    [Input("open-residential-modal", "n_clicks"),
     Input("close-residential-modal", "n_clicks")],
    [State("residential-modal", "is_open")],
)
def toggle_residential_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("agent-modal", "is_open"),
    [Input("open-agent-modal", "n_clicks"),
     Input("close-agent-modal", "n_clicks")],
    [State("agent-modal", "is_open")],
)
def toggle_agent_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("project-modal", "is_open"),
    [Input("open-project-modal", "n_clicks"),
     Input("close-project-modal", "n_clicks")],
    [State("project-modal", "is_open")],
)
def toggle_project_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

# Modal content callbacks for main charts
@callback(
    Output("residential-modal-body", "children"),
    [Input("open-residential-modal", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_residential_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(s.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"s.registration_date >= '{week_start_date}'")
                where_conditions.append(f"s.registration_date <= '{week_end_date}'")
        if selected_project and selected_project != 0:
            where_conditions.append(f"s.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(s.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"s.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"s.registration_date <= '{prev_week_end_date}'")
        if selected_project and selected_project != 0:
            prev_where_conditions.append(f"s.project_id = {selected_project}")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        
        # Get current period data
        current_query = f"""
        SELECT 
            SUM(CASE WHEN s.property_description_id = 1 THEN 1 ELSE 0 END) AS residential_current,
            SUM(CASE WHEN s.property_description_id = 2 THEN 1 ELSE 0 END) AS commercial_current
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {where_clause} AND s.available = 0
        """
        
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        
        # Get previous period data
        prev_query = f"""
        SELECT 
            SUM(CASE WHEN s.property_description_id = 1 THEN 1 ELSE 0 END) AS residential_prev,
            SUM(CASE WHEN s.property_description_id = 2 THEN 1 ELSE 0 END) AS commercial_prev
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {prev_where_clause} AND s.available = 0
        """
        
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        
        # Combine data
        if not current_df.empty and not prev_df.empty:
            residential_current = current_df.iloc[0]['residential_current'] or 0
            commercial_current = current_df.iloc[0]['commercial_current'] or 0
            residential_prev = prev_df.iloc[0]['residential_prev'] or 0
            commercial_prev = prev_df.iloc[0]['commercial_prev'] or 0
            
            # Calculate changes
            residential_change = residential_current - residential_prev
            commercial_change = commercial_current - commercial_prev
            residential_percentage = ((residential_change / residential_prev) * 100) if residential_prev != 0 else 0
            commercial_percentage = ((commercial_change / commercial_prev) * 100) if commercial_prev != 0 else 0
            
            # Create analysis content
            period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
            
            content = [
                html.H5(f"Analysis for {period_label}", className="mb-3"),
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardBody([
                                html.H6("Residential Stands", className="card-title"),
                                html.H4(f"{residential_current:,}", className="text-primary"),
                                html.P(f"Previous Year: {residential_prev:,}", className="text-muted"),
                                html.P([
                                    "Change: ",
                                    html.Span(f"{residential_change:+,.0f}", className="fw-bold " + ("text-success" if residential_change >= 0 else "text-danger")),
                                    html.Span(f" ({residential_percentage:+.1f}%)", className="ms-1 " + ("text-success" if residential_percentage >= 0 else "text-danger"))
                                ])
                            ])
                        ], className="mb-3")
                    ], width=6),
                    dbc.Col([
                        dbc.Card([
                            dbc.CardBody([
                                html.H6("Commercial Stands", className="card-title"),
                                html.H4(f"{commercial_current:,}", className="text-primary"),
                                html.P(f"Previous Year: {commercial_prev:,}", className="text-muted"),
                                html.P([
                                    "Change: ",
                                    html.Span(f"{commercial_change:+,.0f}", className="fw-bold " + ("text-success" if commercial_change >= 0 else "text-danger")),
                                    html.Span(f" ({commercial_percentage:+.1f}%)", className="ms-1 " + ("text-success" if commercial_percentage >= 0 else "text-danger"))
                                ])
                            ])
                        ], className="mb-3")
                    ], width=6)
                ]),
                html.Hr(),
                html.H6("Key Insights:", className="mt-3"),
                html.Ul([
                    html.Li(f"Residential stands: {residential_current:,} (vs {residential_prev:,} last year)"),
                    html.Li(f"Commercial stands: {commercial_current:,} (vs {commercial_prev:,} last year)"),
                    html.Li(f"Total change: {residential_change + commercial_change:+,} stands")
                ])
            ]
            
            return content
        else:
            return "No data available for analysis"
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("agent-modal-body", "children"),
    [Input("open-agent-modal", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_agent_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(ca.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"ca.registration_date >= '{week_start_date}'")
                where_conditions.append(f"ca.registration_date <= '{week_end_date}'")
        if selected_project and selected_project != 0:
            where_conditions.append(f"ca.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        where_clause += " AND ca.agent_name IS NOT NULL AND ca.agent_name != '' AND ca.deleted = 0" if where_clause else "WHERE ca.agent_name IS NOT NULL AND ca.agent_name != '' AND ca.deleted = 0"
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(ca.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"ca.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"ca.registration_date <= '{prev_week_end_date}'")
        if selected_project and selected_project != 0:
            prev_where_conditions.append(f"ca.project_id = {selected_project}")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        prev_where_clause += " AND ca.agent_name IS NOT NULL AND ca.agent_name != '' AND ca.deleted = 0" if prev_where_clause else "WHERE ca.agent_name IS NOT NULL AND ca.agent_name != '' AND ca.deleted = 0"
        
        # Get current period data
        current_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {where_clause}
        GROUP BY ca.agent_name
        ORDER BY stands_sold DESC
        """
        
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        
        # Get previous period data
        prev_query = f"""
        SELECT 
            ca.agent_name,
            COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {prev_where_clause}
        GROUP BY ca.agent_name
        ORDER BY stands_sold DESC
        """
        
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        
        if not current_df.empty:
            top_agent = current_df.iloc[0]['agent_name']
            top_sales = current_df.iloc[0]['stands_sold']
            
            # Find top performer from previous year
            prev_top_agent = prev_df.iloc[0]['agent_name'] if not prev_df.empty else "N/A"
            prev_top_sales = prev_df.iloc[0]['stands_sold'] if not prev_df.empty else 0
            
            # Calculate statistics
            avg_sales = current_df['stands_sold'].mean()
            max_sales = current_df['stands_sold'].max()
            min_sales = current_df['stands_sold'].min()
            
            # Calculate growth
            top_growth = top_sales - prev_top_sales
            top_percentage_growth = ((top_growth / prev_top_sales) * 100) if prev_top_sales != 0 else 0
            
            period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
            
            content = [
                html.H5(f"Agent Performance Analysis for {period_label}", className="mb-3"),
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardBody([
                                html.H6("Top Performer", className="card-title"),
                                html.H4(top_agent, className="text-primary"),
                                html.P(f"Sales: {top_sales:,} stands", className="text-muted"),
                                html.P(f"Previous Year Top: {prev_top_agent} ({prev_top_sales:,} stands)", className="text-muted"),
                                html.P([
                                    "Growth: ",
                                    html.Span(f"{top_growth:+,}", className="fw-bold " + ("text-success" if top_growth >= 0 else "text-danger")),
                                    html.Span(f" ({top_percentage_growth:+.1f}%)", className="ms-1 " + ("text-success" if top_percentage_growth >= 0 else "text-danger"))
                                ])
                            ])
                        ], className="mb-3")
                    ], width=12)
                ]),
                html.Hr(),
                html.H6("Performance Statistics:", className="mt-3"),
                html.Ul([
                    html.Li(f"Highest Sales: {max_sales:,} stands"),
                    html.Li(f"Lowest Sales: {min_sales:,} stands"),
                    html.Li(f"Average Sales: {avg_sales:.1f} stands per agent"),
                    html.Li(f"Total Agents: {len(current_df)}")
                ]),
                html.H6("Conclusion:", className="mt-3"),
                html.P(get_agent_conclusion(top_agent, top_sales, prev_top_agent, prev_top_sales, avg_sales))
            ]
            
            return content
        else:
            return "No agent data available for analysis"
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("project-modal-body", "children"),
    [Input("open-project-modal", "n_clicks")],
    [State("project-year-dropdown", "value"),
     State("project-month-dropdown", "value"),
     State("project-week-dropdown", "value"),
     State("project-project-dropdown", "value")]
)
def update_project_modal(n_clicks, selected_year, selected_month, selected_week, selected_project):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data for all projects
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(ca.registration_date) = {selected_year}")
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"ca.registration_date >= '{week_start_date}'")
                where_conditions.append(f"ca.registration_date <= '{week_end_date}'")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        where_clause += " AND deleted = 0 AND sale_type_id != 3" if where_clause else "WHERE deleted = 0 AND sale_type_id != 3"
        
        # Previous year data
        prev_where_conditions = []
        if selected_year and selected_year != 0:
            prev_year = selected_year - 1
            prev_where_conditions.append(f"YEAR(ca.registration_date) = {prev_year}")
        if selected_month and selected_month != 0:
            prev_where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
        if selected_week and selected_month and selected_month != 0:
            prev_week_start_date, prev_week_end_date = get_week_date_range(prev_year, selected_month, selected_week)
            if prev_week_start_date and prev_week_end_date:
                prev_where_conditions.append(f"ca.registration_date >= '{prev_week_start_date}'")
                prev_where_conditions.append(f"ca.registration_date <= '{prev_week_end_date}'")
        
        prev_where_clause = "WHERE " + " AND ".join(prev_where_conditions) if prev_where_conditions else ""
        prev_where_clause += " AND deleted = 0 AND sale_type_id != 3" if prev_where_clause else "WHERE deleted = 0 AND sale_type_id != 3"
        
        # Get current period sales by project
        current_query = f"""
        SELECT 
            p.name AS project_name,
            COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {where_clause}
        GROUP BY p.name
        ORDER BY stands_sold DESC
        """
        
        current_df = cache_utils.cached_read_sql(session.get('user_id'), engine, current_query)
        
        # Get previous period sales by project
        prev_query = f"""
        SELECT 
            p.name AS project_name,
            COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {prev_where_clause}
        GROUP BY p.name
        ORDER BY stands_sold DESC
        """
        
        prev_df = cache_utils.cached_read_sql(session.get('user_id'), engine, prev_query)
        
        # Get targets for current period
        target_conditions = [f"target_year = {selected_year}"]
        if selected_month and selected_month != 0:
            target_conditions.append(f"target_month = {selected_month}")
            target_type = "monthly"
        else:
            target_type = "yearly"
            target_conditions.append(f"target_type = '{target_type}'")
        
        if selected_week and selected_month and selected_month != 0:
            actual_week = selected_week - 100 if selected_week > 100 else selected_week
            target_conditions.append(f"target_week = {actual_week}")
            target_type = "weekly"
        
        target_where_clause = "WHERE " + " AND ".join(target_conditions)
        target_query = f"""
        SELECT 
            project_id,
            stands_target
        FROM aibesinsights_project_targets
        {target_where_clause} AND target_type = '{target_type}'
        """
        
        try:
            try:
                target_df = cache_utils.cached_read_sql(session.get('user_id'), engine, target_query, params=None, timeout=600)
            except Exception:
                target_df = cache_utils.cached_read_sql(session.get('user_id'), engine, target_query)
        except:
            target_df = pd.DataFrame(columns=['project_id', 'stands_target'])
        
        # Merge data
        merged_df = current_df.copy()
        merged_df = merged_df.merge(prev_df, on='project_name', how='left', suffixes=('', '_prev'))
        merged_df['stands_sold_prev'] = merged_df['stands_sold_prev'].fillna(0)
        
        # Get project IDs for merging targets
        project_ids_query = "SELECT id, name FROM Projects"
        try:
            project_ids_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_ids_query, params=None, timeout=600)
        except Exception:
            project_ids_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_ids_query)
        merged_df = merged_df.merge(project_ids_df, left_on='project_name', right_on='name', how='left')
        
        merged_df = merged_df.merge(target_df, left_on='id', right_on='project_id', how='left')
        merged_df['stands_target'] = merged_df['stands_target'].fillna(0)
        
        # Calculate growth metrics
        merged_df['growth'] = merged_df['stands_sold'] - merged_df['stands_sold_prev']
        merged_df['growth_percentage'] = ((merged_df['growth'] / merged_df['stands_sold_prev']) * 100).round(1)
        merged_df['growth_percentage'] = merged_df['growth_percentage'].fillna(0)
        
        if not merged_df.empty:
            top_project = merged_df.iloc[0]['project_name']
            top_sales = merged_df.iloc[0]['stands_sold']
            top_prev_sales = merged_df.iloc[0]['stands_sold_prev']
            top_target = merged_df.iloc[0]['stands_target']
            top_growth = merged_df.iloc[0]['growth']
            top_growth_percentage = merged_df.iloc[0]['growth_percentage']
            
            # Calculate performance
            performance = ((top_sales / top_target) * 100) if top_target > 0 else 0
            change = top_sales - top_prev_sales
            
            period_label = get_period_label(selected_year, selected_month, selected_week, selected_project, engine)
            
            # Statistics
            avg_sales = merged_df['stands_sold'].mean()
            max_sales = merged_df['stands_sold'].max()
            min_sales = merged_df['stands_sold'].min()
            
            content = [
                html.H5(f"Project Performance Analysis for {period_label}", className="mb-3"),
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardBody([
                                html.H6("Top Performing Project", className="card-title"),
                                html.H4(top_project, className="text-primary"),
                                html.P(f"Sales: {top_sales:,} stands", className="text-muted"),
                                html.P(f"Previous Year: {top_prev_sales:,} stands", className="text-muted"),
                                html.P(f"Target: {top_target:,} stands", className="text-muted"),
                                html.P(f"Performance: {performance:.1f}% of target", className="text-muted"),
                                html.P([
                                    "Growth: ",
                                    html.Span(f"{top_growth:+,}", className="fw-bold " + ("text-success" if top_growth >= 0 else "text-danger")),
                                    html.Span(f" ({top_growth_percentage:+.1f}%)", className="ms-1 " + ("text-success" if top_growth_percentage >= 0 else "text-danger"))
                                ])
                            ])
                        ], className="mb-3")
                    ], width=12)
                ]),
                html.Hr(),
                html.H6("Overall Statistics:", className="mt-3"),
                html.Ul([
                    html.Li(f"Best Performance: {top_sales:,} stands ({top_project})"),
                    html.Li(f"Worst Performance: {min_sales:,} stands"),
                    html.Li(f"Average Performance: {avg_sales:.1f} stands per project"),
                    html.Li(f"Total Projects: {len(merged_df)}")
                ]),
                html.H6("Conclusion:", className="mt-3"),
                html.P(get_project_overall_conclusion(merged_df))
            ]
            
            return content
        else:
            return "No project data available for analysis"
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

# Helper functions
def get_period_label(year, month, week, project_id, engine):
    period = str(year)
    if month and month != 0:
        period += f" - {calendar.month_name[month]}"
        if week and week != 0:
            actual_week = week - 100 if week > 100 else week
            period += f" - Week {actual_week}"
    if project_id and project_id != 0:
        project_query = f"SELECT name FROM Projects WHERE id = {project_id}"
        try:
            try:
                project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query, params=None, timeout=600)
            except Exception:
                project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query)
            if not project_df.empty:
                period += f" - {project_df.iloc[0]['name']}"
        except:
            pass
    return period

def get_agent_conclusion(top_agent, top_sales, prev_top_agent, prev_top_sales, avg_sales):
    conclusion = f"{top_agent} was the top performer with {top_sales:,} stands sold. "
    
    if top_agent == prev_top_agent:
        conclusion += f"They maintained their top position from last year. "
    else:
        conclusion += f"The previous year's top performer was {prev_top_agent} with {prev_top_sales:,} stands. "
    
    if top_sales > avg_sales:
        conclusion += f"With {top_sales:,} sales, {top_agent} significantly outperformed the average of {avg_sales:.1f} stands per agent."
    else:
        conclusion += f"Their performance was close to the average of {avg_sales:.1f} stands per agent."
    
    return conclusion

def get_project_overall_conclusion(merged_df):
    if merged_df.empty:
        return "No data available for analysis."
    
    best_project = merged_df.loc[merged_df['stands_sold'].idxmax()]
    worst_project = merged_df.loc[merged_df['stands_sold'].idxmin()]
    
    avg_sales = merged_df['stands_sold'].mean()
    
    conclusion = f"The best performing project was {best_project['project_name']} with {best_project['stands_sold']:,} sales. "
    conclusion += f"The lowest performing project was {worst_project['project_name']} with {worst_project['stands_sold']:,} sales. "
    
    if best_project['stands_sold'] > avg_sales * 1.5:
        conclusion += f"{best_project['project_name']} significantly outperformed others. "
    
    if worst_project['stands_sold'] < avg_sales * 0.5:
        conclusion += f"{worst_project['project_name']} requires attention to improve performance. "
    
    return conclusion

# Callback to toggle filter section
@callback(
    Output("project-filter-collapse", "is_open"),
    Input("filter-toggle-store", "data"),
    State("project-filter-collapse", "is_open"),
    prevent_initial_call=True
)
def toggle_project_filter_collapse(filter_data, is_open):
    if not filter_data:
        return is_open
    return not is_open

# Callback to populate week dropdown - Updated to match settings.py format
@callback(
    Output("project-week-dropdown", "options"),
    [Input("project-year-dropdown", "value"),
     Input("project-month-dropdown", "value")]
)
def populate_weeks(selected_year, selected_month):
    if selected_month == 0:  # All months
        return []
    
    try:
        # Use ISO calendar week system to match settings.py
        # Get the first day of the selected month
        first_day = datetime.date(selected_year, selected_month, 1)
        # Get the last day of the selected month
        last_day = datetime.date(selected_year, selected_month, calendar.monthrange(selected_year, selected_month)[1])
        
        # Get ISO week numbers for first and last day
        first_week = first_day.isocalendar()[1]
        last_week = last_day.isocalendar()[1]
        year_of_first_week = first_day.isocalendar()[0]
        year_of_last_week = last_day.isocalendar()[0]
        
        # Handle year boundary cases (week 52/53 to week 1 transition)
        if last_week < first_week:
            # Month spans year boundary, weeks go from first_week of current year to last_week of next year
            weeks = []
            # Add remaining weeks of current year
            for week_num in range(first_week, 53):  # Up to week 52
                weeks.append({
                    'label': f'Week {week_num} ({selected_year})',
                    'value': week_num
                })
            # Add beginning weeks of next year
            for week_num in range(1, last_week + 1):
                weeks.append({
                    'label': f'Week {week_num} ({selected_year + 1})',
                    'value': week_num + 100  # Add 100 to distinguish next year weeks
                })
        else:
            # Normal case: all weeks in same year
            weeks = []
            for week_num in range(first_week, last_week + 1):
                weeks.append({
                    'label': f'Week {week_num} ({selected_year})',
                    'value': week_num
                })
        
        return weeks
    except Exception as e:
        print(f"Error populating weeks: {e}")
        return []

# loading project options, callback
@callback(
    Output("project-project-dropdown", "options"),
    [Input("project-year-dropdown", "value"),
     Input("project-month-dropdown", "value"),
     Input("project-week-dropdown", "value")]
)
def load_project_options(selected_year, selected_month, selected_week):
    engine = get_user_db_engine()
    if not engine:
        return []
    
    try:
        # Build WHERE clause for project options based on time filters
        where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(s.registration_date) = {selected_year}")
        
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
            
        if selected_week and selected_month and selected_month != 0:
            # Calculate date range based on ISO week number
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"s.registration_date >= '{week_start_date}'")
                where_conditions.append(f"s.registration_date <= '{week_end_date}'")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        
        # Get projects with their names
        query = f"""
        SELECT DISTINCT p.id AS project_id, p.name AS project_name
        FROM Projects p
        INNER JOIN Stands s ON p.id = s.project_id
        {where_clause}
        ORDER BY p.name
        """
        try:
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query, params=None, timeout=600)
        except Exception:
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        options = [{'label': f"{row['project_name']} (ID: {row['project_id']})", 'value': row['project_id']} for _, row in df.iterrows()]
        options.insert(0, {'label': 'All Projects', 'value': 0})
        return options
    except Exception as e:
        print(f"Error loading project options: {e}")
        return []
    finally:
        if engine:
            engine.dispose()

# Helper function to calculate week date range
def get_week_date_range(year, month, week_value):
    """Calculate start and end dates for a given week"""
    try:
        if week_value > 100:
            # This is a week from next year (handled in populate_weeks)
            week_num = week_value - 100
            target_year = year + 1
        else:
            week_num = week_value
            target_year = year
            
        # Find the date for the Monday of the specified ISO week
        # ISO week 1 is the first week with at least 4 days in the new year
        jan_4 = datetime.date(target_year, 1, 4)  # January 4th is always in week 1
        week_1_monday = jan_4 - datetime.timedelta(days=jan_4.weekday())
        
        # Calculate the Monday of the target week
        target_monday = week_1_monday + datetime.timedelta(weeks=week_num - 1)
        target_sunday = target_monday + datetime.timedelta(days=6)
        
        # But we need to make sure it's within the selected month
        month_start = datetime.date(year, month, 1)
        month_end = datetime.date(year, month, calendar.monthrange(year, month)[1])
        
        # Adjust week boundaries to stay within the month
        start_date = max(target_monday, month_start)
        end_date = min(target_sunday, month_end)
        
        return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')
    except Exception as e:
        print(f"Error calculating week date range: {e}")
        return None, None

# Toggle callbacks for data tables
@callback(
    Output("project-data-collapse", "is_open"),
    Input("toggle-project-data-btn", "n_clicks"),
    State("project-data-collapse", "is_open"),
)
def toggle_project_data(n_clicks, is_open):
    if n_clicks:
        return not is_open
    return is_open

@callback(
    Output("agent-data-collapse", "is_open"),
    Input("toggle-agent-data-btn", "n_clicks"),
    State("agent-data-collapse", "is_open"),
)
def toggle_agent_data(n_clicks, is_open):
    if n_clicks:
        return not is_open
    return is_open

# Download callbacks
@callback(
    Output("download-project-csv", "data"),
    Input("download-project-data-btn", "n_clicks"),
    State("project-data-table", "data"),
    prevent_initial_call=True,
)
def download_project_csv(n_clicks, data, ):
    if n_clicks and data:
        df = pd.DataFrame(data)
        return dcc.send_data_frame(df.to_csv, f"project_analysis_data.csv", index=False)
    return None

@callback(
    Output("download-agent-csv", "data"),
    Input("download-agent-data-btn", "n_clicks"),
    State("agent-data-table", "data"),
    prevent_initial_call=True,
)
def download_agent_csv(n_clicks, data):
    if n_clicks and data:
        df = pd.DataFrame(data)
        return dcc.send_data_frame(df.to_csv, "agent_performance_data.csv", index=False)
    return None

@callback(
    Output("download-summary-csv", "data"),
    Input("download-summary-btn", "n_clicks"),
    [State("stands-sold", "children"),
     State("stands-reserved", "children"),
     State("stands-available", "children"),
     State("agent-data-table", "data"),
     State("project-project-dropdown", "value"),
     State("project-project-dropdown", "options")],
    prevent_initial_call=True,
)
def download_summary_csv(n_clicks, stands_sold, stands_reserved, stands_available, agent_data, selected_project_value, project_options):
    if n_clicks:
        # Find project name
        project_name = "All Projects"
        if selected_project_value and project_options:
            project_name = next((opt['label'] for opt in project_options if opt['value'] == selected_project_value), "All Projects")

        filename = f"{project_name.replace(' ', '_')}_summary.csv"

        summary_data = {
            'Metric': ['Stands Sold', 'Stands Reserved', 'Stands Available'],
            'Value': [stands_sold, stands_reserved, stands_available]
        }
        summary_df = pd.DataFrame(summary_data)

        if agent_data:
            agent_df = pd.DataFrame(agent_data)
            if not agent_df.empty:
                summary_df = pd.concat([summary_df, pd.DataFrame([{}])], ignore_index=True)
                summary_df = pd.concat([summary_df, pd.DataFrame([{'Metric': 'Sales by Agent'}])], ignore_index=True)
                summary_df = pd.concat([summary_df, agent_df.rename(columns={'agent_name': 'Metric', 'stands_sold': 'Value'})], ignore_index=True)
        
        csv_string = summary_df.to_csv(index=False)
        
        # Add title to the string
        final_csv_string = f"Project Summary: {project_name}\n\n{csv_string}"

        return dict(content=final_csv_string, filename=filename)
    return None

#project analysis callback
@callback(
    [Output("stands-sold", "children"),
     Output("stands-reserved", "children"),
     Output("stands-available", "children"),
     Output("total-projects", "children"),
     Output("stands-target-comparison-chart", "figure"),
     Output("residential-commercial-chart", "figure"),
     Output("stands-composite-chart", "figure"),
     Output("stands-composite-data-table", "columns"),
     Output("stands-composite-data-table", "data"),
     Output("agent-performance-chart", "figure"),
     Output("project-data-table", "columns"),
     Output("project-data-table", "data"),
     Output("agent-data-table", "columns"),
     Output("agent-data-table", "data")],
    [Input("refresh-project-button", "n_clicks")],
    [Input("project-year-dropdown", "value"),
     Input("project-month-dropdown", "value"),
     Input("project-week-dropdown", "value"),
     Input("project-project-dropdown", "value"),
     Input("project-phase-grouping-dropdown", "value")]
)
def update_project_analysis(n_clicks, selected_year, selected_month, selected_week, selected_project, phase_grouping):
    engine = get_user_db_engine()
    
    if not engine:
        empty_fig = go.Figure()
        empty_fig.update_layout(title="No Data - Please Connect to Database")
        
        return [
            "0", "0", "0", "0",
            empty_fig, empty_fig, empty_fig, empty_fig,
            [], [], [], [], [], []
        ]
    
    try:
        # Build WHERE clause based on all filters for stands data
        where_conditions = []
        sold_where_conditions = []
        if selected_year and selected_year != 0:
            where_conditions.append(f"YEAR(s.registration_date) = {selected_year}")
            sold_where_conditions.append(f"YEAR(ca.registration_date) = {selected_year}")  # For agent data as well
        
        if selected_month and selected_month != 0:
            where_conditions.append(f"MONTH(s.registration_date) = {selected_month}")
            sold_where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
            
        if selected_week and selected_month and selected_month != 0:
            # Calculate date range based on ISO week number
            week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
            if week_start_date and week_end_date:
                where_conditions.append(f"s.registration_date >= '{week_start_date}'")
                where_conditions.append(f"s.registration_date <= '{week_end_date}'")
                sold_where_conditions.append(f"ca.registration_date >= '{week_start_date}'")
                sold_where_conditions.append(f"ca.registration_date <= '{week_end_date}'")
        
        if selected_project and selected_project != 0:
            where_conditions.append(f"s.project_id = {selected_project}")
            sold_where_conditions.append(f"ca.project_id = {selected_project}")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        sold_where_clause = "WHERE " + " AND ".join(sold_where_conditions) if sold_where_conditions else ""

        # Determine JOIN and GROUP BY based on selected_project and phase_grouping
        if selected_project == 0:
            # If All Projects is selected, group by project name, not phases
            phase_join = ""
            phase_join_sold = ""
            phase_select = "p.name AS phase_name, p.id AS project_id"
            phase_groupby = "p.id, p.name"
        elif phase_grouping == "general_plan":
            # JOIN with general_plans table
            phase_join = """
            LEFT JOIN general_plans gp ON s.general_plan_id = gp.id
            """
            phase_join_sold = """
            LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
            """
            phase_select = "COALESCE(gp.name, 'Unassigned') AS phase_name"
            phase_groupby = "COALESCE(gp.name, 'Unassigned')"
        else:  # Default to class_category
            # JOIN with class_categories table
            phase_join = """
            LEFT JOIN class_categories cc ON s.class_category_id = cc.id
            """
            phase_join_sold = """
            LEFT JOIN class_categories cc ON ca.class_category_id = cc.id
            """
            phase_select = "COALESCE(cc.name, 'Unassigned') AS phase_name"
            phase_groupby = "COALESCE(cc.name, 'Unassigned')"

        # Stands metrics - Updated to support phase grouping
        # First get stands data with phase grouping
        stands_query = f"""
        SELECT 
            {phase_select},
            COUNT(CASE WHEN s.available = 1 AND s.to_sale = 0 THEN 1 END) AS stands_reserved,
            COUNT(CASE WHEN s.available = 1 AND s.to_sale = 1 THEN 1 END) AS stands_available,
            COUNT(DISTINCT s.project_id) AS total_projects
        FROM Stands s
        INNER JOIN Projects p ON s.project_id = p.id
        {phase_join}
        {where_clause}
        GROUP BY {phase_groupby}
        ORDER BY phase_name
        """
        
        try:
            stands_df = cache_utils.cached_read_sql(session.get('user_id'), engine, stands_query, params=None, timeout=600)
        except Exception:
            stands_df = cache_utils.cached_read_sql(session.get('user_id'), engine, stands_query)
        
        # Then get sold stands data with phase grouping
        sold_query = f"""
        SELECT 
            {phase_select},
            COUNT(*) AS stands_sold
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        {phase_join_sold}
        {sold_where_clause} AND ca.deleted = 0 AND ca.sale_type_id != 3
        GROUP BY {phase_groupby}
        ORDER BY phase_name
        """
        
        try:
            sold_df = cache_utils.cached_read_sql(session.get('user_id'), engine, sold_query, params=None, timeout=600)
        except Exception:
            sold_df = cache_utils.cached_read_sql(session.get('user_id'), engine, sold_query)
        
        # Calculate totals across all phases
        if not stands_df.empty:
            stands_reserved = stands_df['stands_reserved'].sum() if 'stands_reserved' in stands_df.columns else 0
            stands_available = stands_df['stands_available'].sum() if 'stands_available' in stands_df.columns else 0
            total_projects = stands_df['total_projects'].sum() if 'total_projects' in stands_df.columns else 0
        else:
            stands_reserved = stands_available = total_projects = 0
            
        if not sold_df.empty:
            stands_sold = sold_df['stands_sold'].sum() if 'stands_sold' in sold_df.columns else 0
        else:
            stands_sold = 0
        
        # Residential vs Commercial Stands Donut Chart
        try:
            # Get residential and commercial stands counts with phase grouping
            rescomm_query = f"""
            SELECT 
                {phase_select},
                COUNT(CASE WHEN s.property_description_id = 1 AND s.available = 0 THEN 1 END) AS residential_stands,
                COUNT(CASE WHEN s.property_description_id = 2 AND s.available = 0 THEN 1 END) AS commercial_stands
            FROM Stands s
            INNER JOIN Projects p ON s.project_id = p.id
            {phase_join}
            {where_clause}
            GROUP BY {phase_groupby}
            ORDER BY phase_name
            """
            rescomm_df = cache_utils.cached_read_sql(session.get('user_id'), engine, rescomm_query)
            
            # Calculate totals across all phases
            residential_count = rescomm_df['residential_stands'].sum() if not rescomm_df.empty and 'residential_stands' in rescomm_df.columns else 0
            commercial_count = rescomm_df['commercial_stands'].sum() if not rescomm_df.empty and 'commercial_stands' in rescomm_df.columns else 0
            
            # Create donut chart
            if residential_count > 0 or commercial_count > 0:
                donut_fig = go.Figure(data=[go.Pie(
                    labels=['Residential', 'Commercial'],
                    values=[residential_count, commercial_count],
                    hole=0.7,
                    pull=[0.05, 0.05], 
                    marker_colors=["#ea0c2d", '#007bff'],
                    textinfo='label+percent',
                    textfont_size=14
                )])
                
                # Format title with period information
                period_title = str(selected_year)
                if selected_month and selected_month != 0:
                    month_name = calendar.month_name[selected_month]
                    period_title += f" - {month_name}"
                    if selected_week and selected_week != 0:
                        actual_week = selected_week - 100 if selected_week > 100 else selected_week
                        period_title += f" - Week {actual_week}"
                if selected_project and selected_project != 0:
                    # Get project name for title
                    project_name_query = f"SELECT name FROM Projects WHERE id = {selected_project}"
                    try:
                        project_name_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_name_query)
                        if not project_name_df.empty:
                            project_name = project_name_df.iloc[0]['name']
                            period_title += f" - {project_name}"
                    except Exception:
                        pass
                
                # Add phase grouping mode to title
                if selected_project == 0:
                    phase_mode = "Project"
                else:
                    phase_mode = "General Plan" if phase_grouping == "general_plan" else "Class Category"
                donut_fig.update_layout(
                    title=f'Residential vs Commercial Stands<br><sub>({period_title}) - Grouped by {phase_mode}</sub>',
                    annotations=[dict(
                        text=f'Total:<br>{residential_count + commercial_count:,}',
                        x=0.5, y=0.5, font_size=16, showarrow=False
                    )],
                    showlegend=True, height=350, margin=dict(l=20, r=20, t=40, b=20),
                )
            else:
                donut_fig = go.Figure()
                donut_fig.update_layout(title="No Residential/Commercial Data")
        except Exception as e:
            print(f"Error creating residential/commercial chart: {e}")
            donut_fig = go.Figure()
            donut_fig.update_layout(title="No Residential/Commercial Data", height=250)

        # Composite Stands Chart (Available / Reserved / Sold)
        try:
            # Merge stands and sold data on the phase/project name
            if (not stands_df.empty) or (not sold_df.empty):
                left_df = stands_df.copy() if not stands_df.empty else pd.DataFrame()
                right_df = sold_df[['phase_name', 'stands_sold']].copy() if not sold_df.empty and 'phase_name' in sold_df.columns else pd.DataFrame()

                # Ensure we have a consistent phase_name column
                if 'phase_name' not in left_df.columns and 'project_name' in left_df.columns:
                    left_df.rename(columns={'project_name': 'phase_name'}, inplace=True)
                if 'phase_name' not in right_df.columns and 'project_name' in right_df.columns:
                    right_df.rename(columns={'project_name': 'phase_name'}, inplace=True)

                composite_df = pd.merge(left_df, right_df, on='phase_name', how='outer')
                composite_df = composite_df.fillna(0)
                for col in ['stands_available', 'stands_reserved', 'stands_sold']:
                    if col in composite_df.columns:
                        composite_df[col] = composite_df[col].astype(int)
                if 'phase_name' in composite_df.columns:
                    composite_df = composite_df.sort_values('phase_name')

                composite_table_columns = [
                    {"name": "Phase / Project", "id": "phase_name"},
                    {"name": "Available", "id": "stands_available"},
                    {"name": "Reserved", "id": "stands_reserved"},
                    {"name": "Sold", "id": "stands_sold"}
                ]
                composite_table_data = composite_df.to_dict('records')

                composite_fig = go.Figure()
                composite_fig.add_trace(go.Bar(
                    name='Available',
                    x=composite_df['phase_name'],
                    y=composite_df.get('stands_available', []),
                    marker_color='#007bff',
                    text=[f"{int(v):,}" for v in composite_df.get('stands_available', [])],
                    textposition='auto'
                ))
                composite_fig.add_trace(go.Bar(
                    name='Reserved',
                    x=composite_df['phase_name'],
                    y=composite_df.get('stands_reserved', []),
                    marker_color='#ffc107',
                    text=[f"{int(v):,}" for v in composite_df.get('stands_reserved', [])],
                    textposition='auto'
                ))
                composite_fig.add_trace(go.Bar(
                    name='Sold',
                    x=composite_df['phase_name'],
                    y=composite_df.get('stands_sold', []),
                    marker_color='#28a745',
                    text=[f"{int(v):,}" for v in composite_df.get('stands_sold', [])],
                    textposition='auto'
                ))

                # Format title with period and grouping info
                period_title = str(selected_year)
                if selected_month and selected_month != 0:
                    month_name = calendar.month_name[selected_month]
                    period_title += f" - {month_name}"
                    if selected_week and selected_week != 0:
                        actual_week = selected_week - 100 if selected_week > 100 else selected_week
                        period_title += f" - Week {actual_week}"
                if selected_project and selected_project != 0:
                    try:
                        project_name_df = cache_utils.cached_read_sql(session.get('user_id'), engine, f"SELECT name FROM Projects WHERE id = {selected_project}")
                        if not project_name_df.empty:
                            project_name = project_name_df.iloc[0]['name']
                            period_title += f" - {project_name}"
                    except Exception:
                        pass

                phase_mode = "Project" if selected_project == 0 else ("General Plan" if phase_grouping == "general_plan" else "Class Category")
                composite_fig.update_layout(
                    title=f'Stands Composition by {phase_mode} ({period_title})',
                    barmode='group',
                    bargap=0.15,
                    bargroupgap=0.1,
                    template='plotly_white',
                    xaxis_tickangle=-45,
                    height=600,
                    legend=dict(
                        orientation="h",
                        yanchor="bottom",
                        y=1.02,
                        xanchor="right",
                        x=1
                    ),
                    margin=dict(l=20, r=20, t=60, b=100)
                )
            else:
                composite_fig = go.Figure()
                composite_fig.update_layout(title="No Data Available", height=250)
                composite_table_columns = []
                composite_table_data = []
        except Exception as e:
            print(f"Error creating composite stands chart: {e}")
            composite_fig = go.Figure()
            composite_fig.update_layout(title="No Data Available", height=250)
            composite_table_columns = []
            composite_table_data = []
        
        # Stands Sold vs Target Comparison Chart - Updated with phase grouping
        try:
            # Build date condition for target filtering - using ISO week system
            target_conditions = [f"target_year = {selected_year}"]
            if selected_month and selected_month != 0:
                target_conditions.append(f"target_month = {selected_month}")
                target_type = "monthly"
            else:
                target_type = "yearly"
                target_conditions.append(f"target_type = '{target_type}'")
            
            # Add week condition if selected
            if selected_week and selected_month and selected_month != 0:
                # Adjust week value for next year weeks
                actual_week = selected_week - 100 if selected_week > 100 else selected_week
                target_conditions.append(f"target_week = {actual_week}")
                target_type = "weekly"
            
            target_where_clause = "WHERE " + " AND ".join(target_conditions)
            
            # Get phase data with actual stands sold for the selected period
            project_data_query = f"""
            SELECT 
                {phase_select},
                COUNT(ca.id) AS stands_sold
            FROM customer_accounts ca
            INNER JOIN Projects p ON p.id = ca.project_id
            {phase_join_sold}
            {sold_where_clause}
            AND ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY {phase_groupby}
            ORDER BY stands_sold DESC
            """
            
            project_data_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_data_query)
            
            # Rename phase_name to project_name for consistent display
            if not project_data_df.empty and 'phase_name' in project_data_df.columns:
                project_data_df.rename(columns={'phase_name': 'project_name'}, inplace=True)
            
            if not project_data_df.empty:
                # Get targets for the selected period with correct target type
                targets_query = f"""
                SELECT 
                    project_id,
                    stands_target
                FROM aibesinsights_project_targets
                {target_where_clause}
                AND target_type = '{target_type}'
                """
                
                try:
                    targets_df = cache_utils.cached_read_sql(session.get('user_id'), engine, targets_query)
                except Exception:
                    # If targets table doesn't exist, create empty dataframe
                    targets_df = pd.DataFrame(columns=['project_id', 'stands_target'])
                
                # For phase grouping, we can't merge with project targets, so show actual only
                # If you want to map phase-based targets, you'd need a different targets table structure
                if not targets_df.empty and 'project_id' in project_data_df.columns:
                    comparison_df = pd.merge(
                        project_data_df, 
                        targets_df, 
                        left_on='project_id', 
                        right_on='project_id', 
                        how='left'
                    )
                    comparison_df['stands_target'] = comparison_df['stands_target'].fillna(0)
                else:
                    comparison_df = project_data_df.copy()
                    comparison_df['stands_target'] = 0
                
                if not comparison_df.empty:
                    # Create comparison chart
                    comparison_fig = go.Figure()
                    
                    # Add actual stands sold bars
                    comparison_fig.add_trace(go.Bar(
                        name='Actual Stands Sold',
                        x=comparison_df['project_name'],
                        y=comparison_df['stands_sold'],
                        marker_color='#28a745',
                        text=[f'{val:,}' for val in comparison_df['stands_sold']],
                        textposition='auto'
                    ))
                    
                    # Add target stands bars only if targets exist
                    if (comparison_df['stands_target'] > 0).any():
                        comparison_fig.add_trace(go.Bar(
                            name='Target Stands',
                            x=comparison_df['project_name'],
                            y=comparison_df['stands_target'],
                            marker_color='#ffc107',
                            text=[f'{val:,}' for val in comparison_df['stands_target']],
                            textposition='auto'
                        ))
                    
                    # Format title with period information
                    period_title = str(selected_year)
                    if selected_month and selected_month != 0:
                        month_name = calendar.month_name[selected_month]
                        period_title += f" - {month_name}"
                        if selected_week and selected_week != 0:
                            actual_week = selected_week - 100 if selected_week > 100 else selected_week
                            period_title += f" - Week {actual_week}"
                    
                    # Add phase grouping mode to title
                    if selected_project == 0:
                        phase_mode = "Project"
                    else:
                        phase_mode = "General Plan" if phase_grouping == "general_plan" else "Class Category"
                    comparison_fig.update_layout(
                        title=f'Stands Sold by {phase_mode} ({period_title})',
                        xaxis_title=phase_mode,
                        yaxis_title='Number of Stands',
                        template='plotly_white',
                        barmode='group',
                        height=400,
                        xaxis_tickangle=-45,
                        legend=dict(
                            orientation="h",
                            yanchor="bottom",
                            y=1.02,
                            xanchor="right",
                            x=1
                        )
                    )
                    
                    # Prepare data table
                    project_table_columns = [{"name": col, "id": col} for col in comparison_df.columns]
                    project_table_data = comparison_df.to_dict('records')
                else:
                    comparison_fig = go.Figure()
                    comparison_fig.update_layout(title="No Data Available")
                    project_table_columns = []
                    project_table_data = []
            else:
                comparison_fig = go.Figure()
                comparison_fig.update_layout(title="No Data Available")
                project_table_columns = []
                project_table_data = []
        except Exception as e:
            print(f"Error creating stands vs target chart: {e}")
            comparison_fig = go.Figure()
            comparison_fig.update_layout(title="No Data Available")
            project_table_columns = []
            project_table_data = []
        
        # Agent Performance Chart - Horizontal bar chart (independent of phase grouping)
        try:
            # Build WHERE clause for agent data
            agent_where_conditions = []
            if selected_year and selected_year != 0:
                agent_where_conditions.append(f"YEAR(ca.registration_date) = {selected_year}")
            
            if selected_month and selected_month != 0:
                agent_where_conditions.append(f"MONTH(ca.registration_date) = {selected_month}")
                
            if selected_week and selected_month and selected_month != 0:
                # Calculate date range based on ISO week number
                week_start_date, week_end_date = get_week_date_range(selected_year, selected_month, selected_week)
                if week_start_date and week_end_date:
                    agent_where_conditions.append(f"ca.registration_date >= '{week_start_date}'")
                    agent_where_conditions.append(f"ca.registration_date <= '{week_end_date}'")
            
            if selected_project and selected_project != 0:
                agent_where_conditions.append(f"ca.project_id = {selected_project}")
            
            agent_where_clause = "WHERE " + " AND ".join(agent_where_conditions) if agent_where_conditions else ""
            agent_where_clause += " AND ca.agent_name IS NOT NULL AND ca.agent_name != '' AND ca.deleted = 0" if agent_where_clause else "WHERE ca.agent_name IS NOT NULL AND ca.agent_name != '' AND ca.deleted = 0"
            
            # Get agent performance data
            agent_query = f"""
            SELECT 
                ca.agent_name,
                COUNT(*) AS stands_sold
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            {agent_where_clause}
            GROUP BY ca.agent_name
            ORDER BY stands_sold DESC
            LIMIT 15
            """
            
            agent_df = cache_utils.cached_read_sql(session.get('user_id'), engine, agent_query)
            
            if not agent_df.empty:
                # Create horizontal bar chart
                agent_fig = go.Figure()
                
                agent_fig.add_trace(go.Bar(
                    x=agent_df['stands_sold'],
                    y=agent_df['agent_name'],
                    orientation='h',
                    marker_color="#9b067d",
                    text=[f'{val:,}' for val in agent_df['stands_sold']],
                    textposition='auto'
                ))
                
                # Format title with period information
                period_title = str(selected_year)
                if selected_month and selected_month != 0:
                    month_name = calendar.month_name[selected_month]
                    period_title += f" - {month_name}"
                    if selected_week and selected_week != 0:
                        actual_week = selected_week - 100 if selected_week > 100 else selected_week
                        period_title += f" - Week {actual_week}"
                if selected_project and selected_project != 0:
                    # Get project name for title
                    project_name_query = f"SELECT name FROM Projects WHERE id = {selected_project}"
                    try:
                        project_name_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_name_query)
                        if not project_name_df.empty:
                            project_name = project_name_df.iloc[0]['name']
                            period_title += f" - {project_name}"
                    except Exception:
                        pass
                
                agent_fig.update_layout(
                    title=f'Agent Performance - Stands Sold ({period_title})',
                    xaxis_title='Number of Stands Sold',
                    yaxis_title='Agent',
                    template='plotly_white',
                    height=max(400, len(agent_df) * 30 + 100)
                )
                
                # Prepare agent data table
                agent_table_columns = [{"name": col, "id": col} for col in agent_df.columns]
                agent_table_data = agent_df.to_dict('records')
            else:
                agent_fig = go.Figure()
                agent_fig.update_layout(title="No Agent Data Available")
                agent_table_columns = []
                agent_table_data = []
        except Exception as e:
            print(f"Error creating agent performance chart: {e}")
            agent_fig = go.Figure()
            agent_fig.update_layout(title="No Agent Data Available")
            agent_table_columns = []
            agent_table_data = []
        
        return [
            f"{stands_sold:,}", 
            f"{stands_reserved:,}", 
            f"{stands_available:,}", 
            f"{total_projects:,}", 
            comparison_fig,
            donut_fig,
            composite_fig,
            composite_table_columns,
            composite_table_data,
            agent_fig,
            project_table_columns,
            project_table_data,
            agent_table_columns,
            agent_table_data
        ]
        
    except Exception as e:
        print(f"Error in update_project_analysis: {e}")
        empty_fig = go.Figure()
        empty_fig.update_layout(title="Error Loading Data")
        
        return [
            "0", "0", "0", "0",
            empty_fig, empty_fig, empty_fig, empty_fig,
            [], [], [], [], [], []
        ]
    finally:
        if engine:
            engine.dispose()


@callback(
    Output("stands-composite-chart-container", "style"),
    Output("stands-composite-table-container", "style"),
    Input("stands-composite-view-mode", "value"),
)
def update_stands_composite_view_mode(view_mode):
    if view_mode == "table":
        return {"display": "none"}, {"display": "block", "height": "100%", "overflowY": "auto"}
    return {"display": "block", "height": "100%"}, {"display": "none"}
