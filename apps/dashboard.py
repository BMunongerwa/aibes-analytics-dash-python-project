import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, State, ctx, no_update, dash_table, ALL
from flask import session
import pandas as pd
import datetime
import json
import numpy as np
import plotly.graph_objs as go
import io
import base64
import dash
import re
import time

# Conditional ML import
try:
    from sklearn.linear_model import LinearRegression
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False

# Function to get user-specific database engine
def get_user_db_engine():
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            from sqlalchemy import create_engine
            engine = create_engine(session['db_connection_string'])
            return engine
        except Exception as e:
            print(f"Database connection error: {e}")
            return None
    return None

# Function to create forecast data
def create_forecast(df_monthly, months_ahead=3):
    if df_monthly.empty or len(df_monthly) < 2:
        return pd.DataFrame(columns=['month', 'total_stands_sold', 'type'])
    
    try:
        if ML_AVAILABLE:
            df_monthly = df_monthly.sort_values('month')
            X = np.array(df_monthly['month']).reshape(-1, 1)
            y = df_monthly['total_stands_sold'].values
            
            if len(y) < 2 or np.all(y == 0):
                return simple_forecast(df_monthly, months_ahead)
            
            model = LinearRegression()
            model.fit(X, y)
            
            last_month = df_monthly['month'].max()
            future_months = [last_month + i for i in range(1, months_ahead + 1)]
            future_X = np.array(future_months).reshape(-1, 1)
            predictions = model.predict(future_X)
            predictions = np.maximum(predictions, 0)
            
            forecast_df = pd.DataFrame({
                'month': future_months,
                'total_stands_sold': predictions,
                'type': 'forecast'
            })
        else:
            return simple_forecast(df_monthly, months_ahead)
            
        df_monthly['type'] = 'actual'
        result_df = pd.concat([df_monthly[['month', 'total_stands_sold', 'type']], forecast_df], ignore_index=True)
        return result_df
    except Exception as e:
        print(f"Forecast error: {e}")
        return simple_forecast(df_monthly, months_ahead)

def simple_forecast(df_monthly, months_ahead=3):
    if df_monthly.empty:
        return pd.DataFrame(columns=['month', 'total_stands_sold', 'type'])
    
    df_monthly = df_monthly.sort_values('month')
    recent_data = df_monthly['total_stands_sold'].tail(min(3, len(df_monthly)))
    avg_value = recent_data.mean() if not recent_data.empty else 0
    
    last_month = df_monthly['month'].max()
    
    forecast_data = []
    for i in range(1, months_ahead + 1):
        forecast_data.append({
            'month': last_month + i,
            'total_stands_sold': max(0, avg_value),
            'type': 'forecast'
        })
    
    df_monthly['type'] = 'actual'
    result_df = pd.concat([df_monthly[['month', 'total_stands_sold', 'type']], 
                          pd.DataFrame(forecast_data)], ignore_index=True)
    return result_df

def create_simple_yoy_indicator(change_percent, previous_value, current_value, period_text):
    """Create a financial dashboard style YoY indicator with trend line and arrow"""
    
    # Handle edge cases
    if previous_value == 0:
        if current_value == 0:
            return html.Div([
                html.Div([
                    html.I(className="fas fa-minus me-1", style={"color": "#6c757d", "fontSize": "8px"}),
                ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
                html.Span("No change", className="small", style={"color": "#6c757d", "marginLeft": "8px"})
            ], className="d-flex align-items-center justify-content-center")
        else:
            # For infinite growth, show upward arrow
            return html.Div([
                html.Div([
                    html.I(className="fas fa-arrow-trend-up me-1", style={"color": "#0def42", "fontSize": "15px"}),
                ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
                html.Span(f"+∞% (Prev: 0)", className="small", style={"color": "#0def42", "marginLeft": "30px", "fontSize": "9px"})
            ], className="d-flex align-items-center justify-content-center")
    
    # Normal case
    if change_percent > 0:
        # Positive growth - green up arrow
        return html.Div([
            html.Div([
                html.I(className="fas fa-arrow-trend-up me-1", style={"color": "#0def42", "fontSize": "15px"}),
            ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
            html.Span(f"+{change_percent:.1f}% (Prev: {previous_value:,.0f})", 
                     className="small", style={"color": "#0def42", "marginLeft": "30px", "fontSize": "9px"})
        ], className="d-flex align-items-center justify-content-center")
    elif change_percent < 0:
        # Negative growth - red down arrow
        return html.Div([
            html.Div([
                html.I(className="fas fa-arrow-trend-down me-1", style={"color": "#ed081f", "fontSize": "15px"}),
            ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
            html.Span(f"{change_percent:.1f}% (Prev: {previous_value:,.0f})", 
                     className="small", style={"color": "#ed081f", "marginLeft": "30px", "fontSize": "9px"})
        ], className="d-flex align-items-center justify-content-center")
    else:
        # No change - gray horizontal arrow
        return html.Div([
            html.Div([
                html.I(className="fas fa-minus me-1", style={"color": "#6c757d", "fontSize": "12px"}),
            ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
            html.Span("0% (No change)", className="small", style={"color": "#6c757d", "marginLeft": "8px", "fontSize": "9px"})
        ], className="d-flex align-items-center justify-content-center")

# Function to create download link for CSV
def parse_contents(df):
    """Convert dataframe to CSV download link"""
    if df is None or df.empty:
        return None
    
    csv_string = df.to_csv(index=False, encoding='utf-8')
    csv_bytes = csv_string.encode('utf-8')
    b64 = base64.b64encode(csv_bytes).decode()
    href = f"data:text/csv;base64,{b64}"
    return href

# Function to create card header with view toggle controls and download button
def create_card_header(title, graph_id):
    return dbc.CardHeader([
        html.Div([
            html.Span(title, className="fw-bold me-2",style={"fontSize": "12px"}),
            html.Div([
                dbc.ButtonGroup([
                    dbc.Button([
                        html.I(className="fas fa-chart-line",style={"fontSize": "12px"}),
                    ], id=f"{graph_id}-line-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                    dbc.Button([
                        html.I(className="fas fa-chart-bar",style={"fontSize": "12px"}),
                    ], id=f"{graph_id}-bar-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                    dbc.Button([ # Changed from line to table
                        html.I(className="fas fa-table",style={"fontSize": "12px"}),
                    ], id=f"{graph_id}-table-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                ], size="sm"),
                html.A(
                    dbc.Button([
                        html.I(className="fas fa-download me-1",style={"fontSize": "12px"}),
                        "CSV"
                    ], size="sm", color="primary", className="btn-sm ms-2"),
                    id=f"{graph_id}-download-link",
                    href="",
                    download=f"{graph_id}_data.csv",
                    style={"display": "none"}
                ),
                dcc.Store(id=f"{graph_id}-view-type", data="line"),
                dcc.Store(id=f"{graph_id}-table-data", data="")
            ], className="ms-auto d-flex align-items-center")
        ], className="d-flex align-items-center w-100")
    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"})

def create_card_header_with_toggle(title, graph_id):
    return dbc.CardHeader([
        html.Div([
            html.Span(title, className="fw-bold me-2"),
            html.Div([
                dbc.ButtonGroup([
                    dbc.Button([
                        html.I(className="fas fa-chart-pie", style={"fontSize": "12px"}),
                    ], id=f"{graph_id}-pie-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                    dbc.Button([
                        html.I(className="fas fa-chart-bar",style={"fontSize": "12px"}),
                    ], id=f"{graph_id}-bar-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                    dbc.Button([ # Changed from line to table
                        html.I(className="fas fa-table", style={"fontSize": "12px"}),
                    ], id=f"{graph_id}-table-btn", color="secondary", outline=True, size="sm", className="btn-sm"),
                ], size="sm"),
                html.A(
                    dbc.Button([
                        html.I(className="fas fa-download me-1"),
                        "CSV"
                    ], size="sm", color="primary", className="btn-sm ms-2"),
                    id=f"{graph_id}-download-link",
                    href="",
                    download=f"{graph_id}_data.csv",
                    style={"display": "none"}
                ),
                dcc.Store(id=f"{graph_id}-view-type", data="pie"),
                dcc.Store(id=f"{graph_id}-table-data", data="")
            ], className="ms-auto d-flex align-items-center")
        ], className="d-flex align-items-center w-100")
    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"})

# Function to get consolidated stands statistics
def get_stands_statistics():
    """Get total stands count, square meters, and sales metrics from stands table"""
    try:
        engine = get_user_db_engine()
        if not engine:
            return {'total_stands': 0, 'total_sqm': 0, 'stands_sold': 0, 'stands_remaining': 0, 'sqm_sold': 0, 'total_value': 0, 'value_sold': 0, 'error': 'No database connection'}

        # Safer total counts and sums query
        totals_query = """
        SELECT
            COUNT(*) AS total_stands,
            COALESCE(SUM(size), 0) AS total_sqm,
            COALESCE(SUM(sale_value), 0) AS total_value
        FROM Stands
        """
        totals = pd.read_sql(totals_query, engine)

        sold_query = """
        SELECT
            COUNT(DISTINCT ca.stand_id) AS stands_sold,
            COALESCE(SUM(s.sale_value), 0) AS value_sold,
            COALESCE(SUM(CASE WHEN s.available = 1 AND s.to_sale = 1 THEN 1 ELSE 0 END), 0) AS stands_remaining,            
            COALESCE(SUM(s.size), 0) AS sqm_sold
        FROM customer_accounts ca
        LEFT JOIN Stands s ON ca.stand_id = s.id
        WHERE ca.deleted = 0 AND ca.sale_type_id !=3
        """
        sold = pd.read_sql(sold_query, engine)
        engine.dispose()

        if not totals.empty and not sold.empty:
            total_row = totals.iloc[0]
            sold_row = sold.iloc[0]

            total_stands = int(total_row['total_stands']) if total_row['total_stands'] else 0
            total_sqm = float(total_row['total_sqm']) if total_row['total_sqm'] else 0.0
            total_value = float(total_row['total_value']) if total_row['total_value'] else 0.0

            stands_sold = int(sold_row['stands_sold']) if sold_row['stands_sold'] else 0
            stands_remaining = int(sold_row['stands_remaining']) if sold_row['stands_remaining'] else 0
            sqm_sold = float(sold_row['sqm_sold']) if sold_row['sqm_sold'] else 0.0
            value_sold = float(sold_row['value_sold']) if sold_row['value_sold'] else 0.0

            stands_percentage = (stands_sold / total_stands * 100) if total_stands > 0 else 0
            sqm_percentage = (sqm_sold / total_sqm * 100) if total_sqm > 0 else 0
            value_percentage = (value_sold / total_value * 100) if total_value > 0 else 0

            return {
                'total_stands': total_stands,
                'total_sqm': total_sqm,
                'stands_sold': stands_sold,
                'sqm_sold': sqm_sold,
                'total_value': total_value,
                'value_sold': value_sold,
                'stands_remaining': stands_remaining,
                'stands_percentage': stands_percentage,
                'sqm_percentage': sqm_percentage,
                'value_percentage': value_percentage,
                'error': None
            }
        else:
            return {'total_stands': 0, 'total_sqm': 0, 'stands_sold': 0, 'stands_remaining': 0,'sqm_sold': 0, 'total_value': 0, 'value_sold': 0, 'error': 'No data found'}
    except Exception as e:
        print(f"Error getting stands statistics: {e}")
        return {'total_stands': 0, 'total_sqm': 0, 'stands_sold': 0, 'stands_remaining': 0, 'sqm_sold': 0, 'total_value': 0, 'value_sold': 0, 'error': str(e)}

def create_progress_bar(percentage, height="6px", color="#0d6efd"):
    """Create a styled progress bar for metrics"""
    return html.Div([
        html.Div(style={
            "width": "100%",
            "height": height,
            "backgroundColor": "#e9ecef",
            "borderRadius": "3px",
            "overflow": "hidden",
            "marginTop": "4px"
        }, children=[
            html.Div(style={
                "width": f"{percentage}%",
                "height": "100%",
                "backgroundColor": color,
                "transition": "width 0.3s ease"
            })
        ])
    ])

# Main layout with proper spacing for sidebar
layout = html.Div([
    # Hidden div for logout trigger
    html.Div(id="logout-trigger", style={"display": "none"}),
    # Hidden div to trigger metrics initialization on page load
    html.Div(id="dashboard-init-trigger", children="init", style={"display": "none"}),
    # Main content area 
    html.Div([
        # storing report data
        html.Div(id="report-data-store", style={"display": "none"}),
        # storing welcome stats data for charts
        dcc.Store(id='welcome-stats-store', data={}),
        dcc.Store(id='project-composite-bar-view-type', data='bar'),
        dcc.Store(id='project-composite-bar-table-data', data=''),
        dcc.Interval(id='dashboard-welcome-flash-interval', interval=5000, n_intervals=0, max_intervals=1),
        html.Div(
            id='dashboard-welcome-flash-card',
            children=[
                dbc.Card([
                    dbc.CardBody([
                        html.Div([
                            html.H5([
                                "Welcome ",
                                html.Span(id='dashboard-welcome-username', children='User', style={'color': '#FFD700'})
                            ], className='mb-2', style={'color': 'white', 'fontSize': '1rem'}),
                            html.P(
                                "Your real estate analytics dashboard gives you instant insights into your property portfolio. Monitor stands, track sales, and make data-driven decisions.",
                                className='mb-0',
                                style={'color': 'rgba(255,255,255,0.9)', 'fontSize': '0.85rem'}
                            )
                        ], className='d-flex flex-column')
                    ])
                ], className='shadow-lg', style={'borderRadius': '12px', 'background': 'linear-gradient(135deg, #052c58 0%, #0d5a9e 100%)', 'border': 'none'})
            ],
            style={'position': 'fixed', 'top': '20px', 'right': '20px', 'zIndex': '1200', 'width': 'min(360px, 92vw)', 'maxWidth': '360px', 'display': 'block'}
        ),
        
        # Main content with reduced top padding
        dbc.Container([
            # Dropdown filter section
                    dbc.Collapse([
                        dbc.Card([
                            dbc.CardBody([
                                dbc.Row([
                                    # Time Range Filter
                                    dbc.Col([
                                        html.Div([
                                            html.Small([
                                                html.I(className="fas fa-clock me-1"),
                                                "Time Range"
                                            ], className="text-muted mb-1 d-block fw-bold"),
                                            dcc.RadioItems(
                                                id="time-filter-radio",
                                                options=[
                                                    {"label": "Today", "value": "daily"},
                                                    {"label": "Last 7 Days", "value": "weekly"},
                                                    {"label": "This Year", "value": "yearly"},
                                                    
                                                ] + ([{"label": "Forecast", "value": "forecast"}] if ML_AVAILABLE else []),
                                                value="yearly",
                                                inline=True,
                                                className="modern-radio-group",
                                                inputClassName="me-1",
                                                labelClassName="d-inline-block me-2 mb-1"
                                            )
                                        ], style={"flex": "1"})
                                    ], width=12, lg=6, className="mb-3 mb-lg-0"),
                                    
                                    # Year Filter - Changed to input field
                                    dbc.Col([
                                        html.Div([
                                            html.Small([
                                                html.I(className="fas fa-calendar-alt me-1"),
                                                "Enter Year"
                                            ], className="text-muted mb-1 d-block fw-bold"),
                                            dbc.Input(
                                                id="year-input",
                                                type="number",
                                                min=2000,
                                                max=2100,
                                                step=1,
                                                value=datetime.datetime.now().year,
                                                placeholder="Enter year...",
                                                className="modern-input",
                                                style={"width": "150px"}
                                            )
                                        ], id="year-filter-container", style={"display": "inline-block"})
                                    ], width=12, lg=3, className="mb-3 mb-lg-0"),
                                ], className="g-3 align-items-end")
                            ], style={"minHeight": "100px", "paddingBottom": "2px"})
                        ], className="shadow-lg mb-5 h-100")
                    ], id="filter-collapse", is_open=False, style={"zIndex": "1000"}),
            #KPI Cards 
            dbc.Row([
                # Total Stand Value Card
                dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Total Stand Value", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="total-stand-value", children="$0", className="fw-bold text-dark mb-0", style={"fontSize": "14px"}),
                                        html.Div([
                                            html.Small(id="stand-value-period", children="Period: --", className="text-muted me-2", style={"fontSize": "9px"}),
                                            html.Div(id="stand-value-yoy", className="d-inline-block", style={"fontSize": "6px"})
                                        ], className="d-flex align-items-center mt-2")
                                    ]),

                                ], align="center", className="no-gutters")
                            ]),
                            className="border shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "0px"}
                        )
                    ], id="total-stand-value-card", n_clicks=0, style={"cursor": "pointer"})
                ], width=12, md=6, lg=3, className="mb-4"),
                
                # Stands Sold Card
                dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Stands Sold", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="stands-sold-value", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "14px"}),
                                        html.Div([
                                            html.Small(id="stands-sold-period", children="Period: --", className="text-muted me-2", style={"fontSize": "9px"}),
                                            html.Div(id="stands-sold-yoy", className="d-inline-block", style={"fontSize": "9px"})
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                ], align="center", className="no-gutters")
                            ]),
                            className="border shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "0px"}
                        )
                    ], id="stands-sold-value-card", n_clicks=0, style={"cursor": "pointer"})
                ], width=12, md=6, lg=3, className="mb-4"),
                
                # Stands Available Card
                dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Available Stands", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="stands-available-value", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "14px"}),
                                        html.Div([
                                            html.Small(id="stands-available-period", children="Period: --", className="text-muted me-2", style={"fontSize": "9px"}),
                                            html.Div(id="stands-available-yoy", className="d-inline-block", style={"fontSize": "9px"})
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                ], align="center", className="no-gutters")
                            ]),
                            className="border shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "0px"}
                        )
                    ], id="stands-available-value-card", n_clicks=0, style={"cursor": "pointer"})
                ], width=12, md=6, lg=3, className="mb-4"),
                
                # Reserved Stands Card
                dbc.Col([
                    html.Div([
                        dbc.Card(
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Div("Reserved Stands", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                        html.H3(id="stands-reserved-value", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "14px"}),
                                        html.Div([
                                            html.Small(id="stands-reserved-period", children="Period: --", className="text-muted me-2", style={"fontSize": "12px"}),
                                            html.Div(id="stands-reserved-yoy", className="d-inline-block", style={"fontSize": "12px"})
                                        ], className="d-flex align-items-center mt-2")
                                    ]),
                                ], align="center", className="no-gutters")
                            ]),
                            className="border shadow-lg h-100 py-2 bg-white",
                            style={"borderRadius": "0px"}
                        )
                    ], id="stands-reserved-value-card", n_clicks=0, style={"cursor": "pointer"})
                ], width=12, md=6, lg=3, className="mb-4"),
                
            ], className="mb-4"),
            
            # Welcome Charts Row - Moved from welcome page
            dbc.Row([
                # Stands Status Chart
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            dcc.Graph(id='stands-status-chart', style={"height": "250px", "paddingBottom": "20px"}),
                        ], className="p-4")
                    ], className="shadow-lg", style={"borderRadius": "0px", "border": "none"}),
                ], xs=12, sm=12, md=4, lg=3.5, className="mb-4"),
                
                # Square Meters Status Chart
                dbc.Col([
                    dbc.Card([

                        dbc.CardBody([
                            dcc.Graph(id='sqm-status-chart', style={"height": "250px", "paddingBottom": "20px"}),
                        ], className="p-4")
                    ], className="shadow-lg", style={"borderRadius": "0px", "border": "none"}),
                ], xs=12, sm=12, md=4, lg=3.5, className="mb-4"),
           
                # Welcome Page Metrics Card
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.I(className="fas fa-info-circle me-2"),
                            "All Time Overview"
                        ], className="bg-gradient text-black", style={"background": "linear-gradient(135deg, #052c58 0%, #0d5a9e 100%)"}),
                        dbc.CardBody([
                            # Stands Progress Section
                            html.Div([
                                html.Div("Stands Progress", className="text-muted text-uppercase fw-bold mb-2", style={"fontSize": "9px", "letterSpacing": "0.05rem"}),
                                dbc.Progress(
                                    id="dashboard-stands-progress",
                                    value=0,
                                    label="0%",
                                    color="primary",
                                    className="mb-1",
                                    style={"height": "10px"}
                                ),
                                html.Div([
                                    html.Span("Sold: ", style={"fontSize": "9px", "color": "#28a745"}),
                                    html.Span(id="dashboard-stands-sold-text", children="0", style={"fontSize": "9px", "color": "#28a745"}),
                                    html.Span(" | Total: ", style={"fontSize": "9px", "color": "#6c757d"}),
                                    html.Span(id="dashboard-total-stands-text", children="0", style={"fontSize": "9px", "color": "#6c757d"}),
                                    html.Span(" | Remaining: ", style={"fontSize": "9px", "color": "#dc3545"}),
                                    html.Span(id="dashboard-stands-remaining-text", children="0", style={"fontSize": "9px", "color": "#dc3545"}),
                                ], style={"textAlign": "center"})
                            ], className="mb-3"),
                            
                            # Value Progress Section
                            html.Div([
                                html.Div("Collections Progress", className="text-muted text-uppercase fw-bold mb-2", style={"fontSize": "9px", "letterSpacing": "0.05rem"}),
                                dbc.Progress(
                                    id="dashboard-value-progress",
                                    value=0,
                                    label="0%",
                                    color="orange",
                                    className="mb-1",
                                    style={"height": "10px", "color": "orange"}
                                ),
                                html.Div([
                                    html.Span("Collected: ", style={"fontSize": "9px", "color": "#28a745"}),
                                    html.Span(id="dashboard-collections-text", children="$0", style={"fontSize": "9px", "color": "#28a745"}),
                                    html.Span(" | Total Value: ", style={"fontSize": "9px", "color": "#6c757d"}),
                                    html.Span(id="dashboard-total-value-text", children="$0", style={"fontSize": "9px", "color": "#6c757d"}),
                                ], style={"textAlign": "center"})
                            ], className="mb-3"),
                            
                            html.Div([
                                html.Div("Square Meter Progress", className="text-muted text-uppercase fw-bold mb-2", style={"fontSize": "9px", "letterSpacing": "0.05rem"}),
                                dbc.Progress(
                                    id="dashboard-sqm-progress",
                                    value=0,
                                    label="0%",
                                    color="#f00fce",
                                    className="mb-1",
                                    style={"height": "10px"}
                                ),
                                html.Div([
                                    html.Span("Sold m²: ", style={"fontSize": "9px", "color": "#28a745"}),
                                    html.Span(id="dashboard-sold-sqm-text", children="0", style={"fontSize": "9px", "color": "#28a745"}),
                                    html.Span(" | Total m²: ", style={"fontSize": "9px", "color": "#6c757d"}),
                                    html.Span(id="dashboard-total-sqm-text", children="0", style={"fontSize": "9px", "color": "#6c757d"}),
                                ], style={"textAlign": "center"})
                            ], className="mb-3"),
                            
                            # Hidden elements for callback compatibility
                            html.Div(id="dashboard-total-stands", style={"display": "none"}),
                            html.Div(id="dashboard-total-value", style={"display": "none"}),
                            html.Div(id="dashboard-total-sqm", style={"display": "none"}),
                            html.Div(id="dashboard-stands-sold", style={"display": "none"}),
                            html.Div(id="dashboard-stands-remaining", style={"display": "none"}),
                            html.Div(id="dashboard-collections", style={"display": "none"})
                        ], className="p-3")
                    ], className="shadow-lg", style={"borderRadius": "0px", "border": "none"}),
                ], xs=12, sm=12, md=4, lg=4.5, className="mb-4"),
            ], className="mb-4"),
            
            # Project Status Summary Chart - Moved to new row below
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        create_card_header([html.I(className="fas fa-chart-bar me-2", style={"fontSize": "12px"}), "All Time Project Stand Status"], "project-composite-bar"),
                        dbc.CardBody([
                            html.Div(id="project-composite-bar-content", style={"minHeight": "350px", "paddingBottom": "10px"})
                        ])
                    ], className="shadow-lg", style={"borderRadius": "0px", "border": "none"}),
                ], width=12, className="mb-4"),
            ], className="mb-4"),
            
            # Consolidated Metrics Insights Card
            dbc.Row([
                # Area Chart with toggle controls
                dbc.Col([
                    dbc.Card([
                        create_card_header([html.I(className="fas fa-chart-line me-2",style={"fontSize": "12px"}), html.Span(id="chart-title")], "stands-sold"),
                        dbc.CardBody([
                            html.Div(id="stands-sold-content", style={"minHeight": "350px", "paddingBottom": "10px"})
                        ])
                    ], className="shadow-lg h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
                ], width=12, lg=8, className="mb-4"),

                # Pie chart with toggle controls
                dbc.Col([
                    dbc.Card([
                        create_card_header([html.I(className="fas fa-chart-pie me-2" ,style={"fontSize": "12px"}), "Payment Distribution"], "deposits-installments"),
                        dbc.CardBody([
                            html.Div(id="deposits-installments-content", style={"minHeight": "350px", "paddingBottom": "10px"})
                        ])
                    ], className="shadow-lg h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
                ], width=12, lg=4, className="mb-4"),
            ]),
                
            # Manual Report Status
            html.Div(id="manual-report-status", className="mb-3"),
            # Project Performance and Sales by Agent Side by Side
            dbc.Row([
                # Project Performance Bar Chart with toggle controls
                dbc.Col([
                    dbc.Card([
                        create_card_header([html.I(className="fas fa-chart-area me-2"), "Project Stands Sold Comparison"], "project-comparison"),
                        dbc.CardBody([
                            html.Div(id="project-comparison-content", style={"minHeight": "400px", "paddingBottom": "10px"})
                        ])
                    ], className="shadow-lg h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})

                ], width=12, className="mb-4"),  
            ], className="g-4"),
            
            # Sales by Agent
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        create_card_header_with_toggle([html.I(className="fas fa-user-tie me-2"), "Sales by Agent"], "dashboard-agent-sales"),
                        dbc.CardBody([
                            html.Div(id="dashboard-agent-sales-content", style={"minHeight": "350px", "paddingBottom": "10px"})
                        ])
                    ], className="shadow-lg h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})

                ],width=12, lg=8, className="mb-4"),
                # Customer Account Status Chart )
                dbc.Col([
                    dbc.Card([
                        create_card_header_with_toggle([html.I(className="fas fa-users me-2"), "Customer Account Status"], "customer-account-status"),
                        dbc.CardBody([
                            html.Div(id="customer-account-status-content", style={"minHeight": "350px", "paddingBottom": "10px"})
                        ])
                    ], className="shadow-lg h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
                ], width=12, lg=4, className="mb-4")
            ], className="g-4"),

        ], className="mt-2", fluid=True, style={"paddingTop": "20px"})  
    ], className="bg-light py-1", id="main-content"),
    
    # Modals for KPI card analysis
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Total Stand Value Analysis")),
        dbc.ModalBody(id="total-stand-value-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-total-stand-value-modal", className="ml-auto")
        ),
    ], id="total-stand-value-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Stands Sold Analysis")),
        dbc.ModalBody(id="dashboard-stands-sold-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-dashboard-stands-sold-modal", className="ml-auto")
        ),
    ], id="dashboard-stands-sold-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Available Stands Analysis")),
        dbc.ModalBody(id="dashboard-stands-available-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-dashboard-stands-available-modal", className="ml-auto")
        ),
    ], id="dashboard-stands-available-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Reserved Stands Analysis")),
        dbc.ModalBody(id="dashboard-stands-reserved-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-dashboard-stands-reserved-modal", className="ml-auto")
        ),
    ], id="dashboard-stands-reserved-modal", size="lg"),
    
    # Modals for graph analysis (clickable)
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Stands Sold Details")),
        dbc.ModalBody(id="stands-sold-graph-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-stands-sold-graph-modal", className="ml-auto")
        ),
    ], id="stands-sold-graph-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Payment Distribution Details")),
        dbc.ModalBody(id="deposits-installments-graph-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-deposits-installments-graph-modal", className="ml-auto")
        ),
    ], id="deposits-installments-graph-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Project Comparison Details")),
        dbc.ModalBody(id="project-comparison-graph-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-project-comparison-graph-modal", className="ml-auto")
        ),
    ], id="project-comparison-graph-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Agent Sales Details")),
        dbc.ModalBody(id="dashboard-agent-sales-graph-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-dashboard-agent-sales-graph-modal", className="ml-auto")
        ),
    ], id="dashboard-agent-sales-graph-modal", size="lg"),
    
    dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle("Customer Account Status Details")),
        dbc.ModalBody(id="customer-account-status-graph-modal-body"),
        dbc.ModalFooter(
            dbc.Button("Close", id="close-customer-account-status-graph-modal", className="ml-auto")
        ),
    ], id="customer-account-status-graph-modal", size="lg"),
], style={"position": "relative"})

@callback(
    Output('dashboard-welcome-username', 'children'),
    Input('dashboard-init-trigger', 'children'),
    prevent_initial_call=False
)
def load_dashboard_welcome_username(_):
    return session.get('user_data', {}).get('username', 'User')

@callback(
    Output('dashboard-welcome-flash-card', 'style'),
    Input('dashboard-welcome-flash-interval', 'n_intervals'),
    prevent_initial_call=False
)
def hide_dashboard_welcome_flash(n_intervals):
    if n_intervals and n_intervals > 0:
        return {"display": "none"}
    return {"position": "fixed", "top": "20px", "right": "20px", "zIndex": "1200", "width": "min(360px, 92vw)", "maxWidth": "360px", "display": "block"}

# Callback to update consolidated metrics card
@callback(
    [Output('metrics-total-stands', 'children'),
     Output('metrics-total-sqm', 'children'),
     Output('metrics-total-value', 'children'),
     Output('metrics-stands-sold', 'children'),
     Output('metrics-sqm-sold', 'children'),
     Output('metrics-value-sold', 'children'),
     Output('metrics-stands-remaining', 'children'),
     Output('metrics-stands-percentage', 'children'),
     Output('metrics-sqm-percentage', 'children'),
     Output('metrics-value-percentage', 'children')],
    Input('filter-toggle-store', 'data'),
    prevent_initial_call=True
)
def update_consolidated_metrics(filter_data):
    """Update consolidated metrics with data from get_stands_statistics()"""
    try:
        stats = get_stands_statistics()
        
        if stats.get('error'):
            return [0, 0, '$0', 0, 0, '$0', 0, '0%', '0%', '0%']
        
        # Format values
        total_stands = f"{stats.get('total_stands', 0):,}"
        total_sqm = f"{stats.get('total_sqm', 0):,.0f}"
        total_value = f"${stats.get('total_value', 0):,.0f}"
        stands_sold = f"{stats.get('stands_sold', 0):,}"
        sqm_sold = f"{stats.get('sqm_sold', 0):,.0f}"
        value_sold = f"${stats.get('value_sold', 0):,.0f}"
        stands_remaining = f"{stats.get('stands_remaining', 0):,}"
        stands_pct = f"{stats.get('stands_percentage', 0):.1f}%"
        sqm_pct = f"{stats.get('sqm_percentage', 0):.1f}%"
        value_pct = f"{stats.get('value_percentage', 0):.1f}%"
        
        return [total_stands, total_sqm, total_value, stands_sold, sqm_sold, value_sold, stands_remaining, stands_pct, sqm_pct, value_pct]
    except Exception as e:
        print(f"Error updating metrics: {e}")
        return [0, 0, '$0', 0, 0, '$0', 0, '0%', '0%', '0%']

# Callback to update progress bars for metrics
@callback(
    [Output('metrics-stands-percentage', 'style'),
     Output('metrics-sqm-percentage', 'style'),
     Output('metrics-value-percentage', 'style')],
    Input('filter-toggle-store', 'data'),
    prevent_initial_call=True
)
def update_metrics_progress(filter_data):
    """Update progress bar widths based on percentages"""
    try:
        stats = get_stands_statistics()
        stands_pct = stats.get('stands_percentage', 0)
        sqm_pct = stats.get('sqm_percentage', 0)
        value_pct = stats.get('value_percentage', 0)
        
        # Return styles with updated widths (these will be applied to progress bars via parent)
        return [
            {"fontSize": "0.85rem"},
            {"fontSize": "0.85rem"},
            {"fontSize": "0.85rem"}
        ]
    except Exception as e:
        print(f"Error updating progress: {e}")
        return [{"fontSize": "0.85rem"}, {"fontSize": "0.85rem"}, {"fontSize": "0.85rem"}]

# Callback to initialize metrics on page load
@callback(
    [Output('metrics-total-stands', 'children', allow_duplicate=True),
     Output('metrics-total-sqm', 'children', allow_duplicate=True),
     Output('metrics-total-value', 'children', allow_duplicate=True),
     Output('metrics-stands-sold', 'children', allow_duplicate=True),
     Output('metrics-sqm-sold', 'children', allow_duplicate=True),
     Output('metrics-value-sold', 'children', allow_duplicate=True),
     Output('metrics-stands-remaining', 'children', allow_duplicate=True),
     Output('metrics-stands-percentage', 'children', allow_duplicate=True),
     Output('metrics-sqm-percentage', 'children', allow_duplicate=True),
     Output('metrics-value-percentage', 'children', allow_duplicate=True)],
    [Input('dashboard-init-trigger', 'children')],
    prevent_initial_call='initial_duplicate'
)
def initialize_consolidated_metrics(init_trigger):
    """Initialize consolidated metrics on page load"""
    try:
        stats = get_stands_statistics()
        
        if stats.get('error'):
            return [0, 0, '$0', 0, 0, '$0', 0, '0%', '0%', '0%']
        
        # Format values
        total_stands = f"{stats.get('total_stands', 0):,}"
        total_sqm = f"{stats.get('total_sqm', 0):,.0f}"
        total_value = f"${stats.get('total_value', 0):,.0f}"
        stands_sold = f"{stats.get('stands_sold', 0):,}"
        sqm_sold = f"{stats.get('sqm_sold', 0):,.0f}"
        value_sold = f"${stats.get('value_sold', 0):,.0f}"
        stands_remaining = f"{stats.get('stands_remaining', 0):,}"
        stands_pct = f"{stats.get('stands_percentage', 0):.1f}%"
        sqm_pct = f"{stats.get('sqm_percentage', 0):.1f}%"
        value_pct = f"{stats.get('value_percentage', 0):.1f}%"
        
        return [total_stands, total_sqm, total_value, stands_sold, sqm_sold, value_sold, stands_remaining, stands_pct, sqm_pct, value_pct]
    except Exception as e:
        print(f"Error initializing metrics: {e}")
        return [0, 0, '$0', 0, 0, '$0', 0, '0%', '0%', '0%']

# Callback to toggle filter section
@callback(
    Output("filter-collapse", "is_open"),
    Input("filter-toggle-store", "data"),
    State("filter-collapse", "is_open"),
    prevent_initial_call=True
)
def toggle_filter_collapse(filter_data, is_open):
    if not filter_data:
        return is_open
    return not is_open

# Callback to update daily collections display
@callback(
    [Output("daily-collections-amount", "children"),
     Output("daily-collections-comparison", "children")],
    Input("filter-toggle-store", "data"),
    prevent_initial_call=False
)
def update_daily_collections(filter_data):
    """Get daily collections compared to previous day"""
    try:
        engine = get_user_db_engine()
        if not engine:
            return "$0.00", "No data"
        
        # Get today's collections
        today_query = """
        SELECT COALESCE(SUM(amount), 0) AS total_collections
        FROM transactions
        WHERE deleted = 0 
          AND transaction_type_id = 3 
          AND suspense = 1 
          AND posted = 0
          AND DATE(transaction_date) = CURDATE()
        """
        
        # Get yesterday's collections
        yesterday_query = """
        SELECT COALESCE(SUM(amount), 0) AS total_collections
        FROM transactions
        WHERE deleted = 0 
          AND transaction_type_id = 3 
          AND suspense = 1 
          AND posted = 0
          AND DATE(transaction_date) = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
        """
        
        today_df = pd.read_sql(today_query, engine)
        yesterday_df = pd.read_sql(yesterday_query, engine)
        
        today_amount = float(today_df.iloc[0]['total_collections']) if not today_df.empty else 0
        yesterday_amount = float(yesterday_df.iloc[0]['total_collections']) if not yesterday_df.empty else 0
        
        engine.dispose()
        
        # Format the amount
        amount_text = f"${today_amount:,.2f}"
        
        # Calculate comparison
        if yesterday_amount > 0:
            change = today_amount - yesterday_amount
            percentage = (change / yesterday_amount) * 100
            
            if change > 0:
                comparison_text = html.Div([
                    html.I(className="fas fa-arrow-up me-1", style={"color": "#0def42"}),
                    html.Span(f"+${change:,.2f} (+{percentage:.1f}%)", style={"color": "#0def42"})
                ], className="d-flex align-items-center")
            elif change < 0:
                comparison_text = html.Div([
                    html.I(className="fas fa-arrow-down me-1", style={"color": "#ed081f"}),
                    html.Span(f"-${abs(change):,.2f} ({percentage:.1f}%)", style={"color": "#ed081f"})
                ], className="d-flex align-items-center")
            else:
                comparison_text = html.Div([
                    html.I(className="fas fa-minus me-1", style={"color": "#6c757d"}),
                    html.Span("No change vs yesterday", style={"color": "#6c757d"})
                ], className="d-flex align-items-center")
        else:
            comparison_text = html.Span("vs yesterday: --", className="text-muted")
        
        return amount_text, comparison_text
        
    except Exception as e:
        print(f"Error fetching daily collections: {e}")
        return "$0.00", "Error loading data"

# Modal open/close callbacks for KPI cards
@callback(
    Output("total-stand-value-modal", "is_open"),
    [Input("total-stand-value-card", "n_clicks"),
     Input("close-total-stand-value-modal", "n_clicks")],
    [State("total-stand-value-modal", "is_open")],
)
def toggle_total_stand_value_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("dashboard-stands-sold-modal", "is_open"),
    [Input("stands-sold-value-card", "n_clicks"),
     Input("close-dashboard-stands-sold-modal", "n_clicks")],
    [State("dashboard-stands-sold-modal", "is_open")],
)
def toggle_dashboard_stands_sold_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("dashboard-stands-available-modal", "is_open"),
    [Input("stands-available-value-card", "n_clicks"),
     Input("close-dashboard-stands-available-modal", "n_clicks")],
    [State("dashboard-stands-available-modal", "is_open")],
)
def toggle_dashboard_stands_available_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

@callback(
    Output("dashboard-stands-reserved-modal", "is_open"),
    [Input("stands-reserved-value-card", "n_clicks"),
     Input("close-dashboard-stands-reserved-modal", "n_clicks")],
    [State("dashboard-stands-reserved-modal", "is_open")],
)
def toggle_dashboard_stands_reserved_modal(n1, n2, is_open):
    if n1 or n2:
        return not is_open
    return is_open

# Modal content callbacks for KPI cards with period comparison
@callback(
    Output("total-stand-value-modal-body", "children"),
    [Input("total-stand-value", "n_clicks")],
    [State("year-input", "value"),
     State("time-filter-radio", "value")]
)
def update_total_stand_value_modal(n_clicks, selected_year, time_filter):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current year data
        if time_filter == "yearly" or time_filter == "forecast":
            current_query = f"""
            SELECT SUM(stand_value) AS total_value, COUNT(*) AS total_stands
            FROM customer_accounts
            WHERE YEAR(registration_date) = {selected_year} AND deleted = 0 AND sale_type_id != 3
            """
        elif time_filter == "weekly":
            current_query = f"""
            SELECT SUM(stand_value) AS total_value, COUNT(*) AS total_stands
            FROM customer_accounts
            WHERE registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND deleted = 0 AND sale_type_id != 3
            """
        else:  # daily
            current_query = f"""
            SELECT SUM(stand_value) AS total_value, COUNT(*) AS total_stands
            FROM customer_accounts
            WHERE DATE(registration_date) = CURDATE() AND deleted = 0 AND sale_type_id != 3
            """
        
        current_df = pd.read_sql(current_query, engine)
        current_value = float(current_df.iloc[0]['total_value']) if not current_df.empty and current_df.iloc[0]['total_value'] else 0
        current_stands = int(current_df.iloc[0]['total_stands']) if not current_df.empty and current_df.iloc[0]['total_stands'] else 0
        
        # Previous year data
        prev_year = selected_year - 1
        prev_query = f"""
        SELECT SUM(stand_value) AS total_value, COUNT(*) AS total_stands
        FROM customer_accounts
        WHERE YEAR(registration_date) = {prev_year} AND deleted = 0 AND sale_type_id != 3
        """
        
        prev_df = pd.read_sql(prev_query, engine)
        prev_value = float(prev_df.iloc[0]['total_value']) if not prev_df.empty and prev_df.iloc[0]['total_value'] else 0
        prev_stands = int(prev_df.iloc[0]['total_stands']) if not prev_df.empty and prev_df.iloc[0]['total_stands'] else 0
        
        # Calculate changes
        change = current_value - prev_value
        percentage_change = ((change / prev_value) * 100) if prev_value != 0 else 0
        
        content = [
            html.H5(f"Total Stand Value Analysis for {selected_year}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"${current_value:,.2f}", className="text-primary"),
                            html.P(f"{current_stands:,} stands sold", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"${prev_value:,.2f}", className="text-primary"),
                            html.P(f"{prev_stands:,} stands sold", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=4),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Year-over-Year Change", className="card-title"),
                            html.H4(f"${change:+,.2f}", className="text-" + ("success" if change >= 0 else "danger")),
                            html.P(f"{percentage_change:+.1f}%", className="text-" + ("success" if percentage_change >= 0 else "danger"))
                        ])
                    ], className="mb-3")
                ], width=4)
            ]),
            html.Hr(),
            html.H6("Growth Analysis:", className="mt-3"),
            html.Div([
                dbc.Progress(
                    value=max(0, min(100, abs(percentage_change))) if abs(percentage_change) <= 100 else 100,
                    label=f"{abs(percentage_change):.1f}%" if abs(percentage_change) <= 100 else "100%+",
                    striped=abs(percentage_change) > 50,
                    animated=abs(percentage_change) > 50,
                    color="success" if change >= 0 else "danger"
                )
            ], className="mt-2")
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("dashboard-stands-sold-modal-body", "children"),
    [Input("stands-sold-value", "n_clicks")],
    [State("year-input", "value"),
     State("time-filter-radio", "value")]
)
def update_dashboard_stands_sold_modal(n_clicks, selected_year, time_filter):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data
        if time_filter == "yearly" or time_filter == "forecast":
            current_query = f"""
            SELECT COUNT(*) AS stands_sold
            FROM customer_accounts
            WHERE YEAR(registration_date) = {selected_year} AND deleted = 0 AND sale_type_id != 3
            """
        elif time_filter == "weekly":
            current_query = f"""
            SELECT COUNT(*) AS stands_sold
            FROM customer_accounts
            WHERE registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND deleted = 0 AND sale_type_id != 3
            """
        else:  # daily
            current_query = f"""
            SELECT COUNT(*) AS stands_sold
            FROM customer_accounts
            WHERE DATE(registration_date) = CURDATE() AND deleted = 0 AND sale_type_id != 3
            """
        
        current_df = pd.read_sql(current_query, engine)
        current_sold = int(current_df.iloc[0]['stands_sold']) if not current_df.empty else 0
        
        # Previous year data
        prev_year = selected_year - 1
        prev_query = f"""
        SELECT COUNT(*) AS stands_sold
        FROM customer_accounts
        WHERE YEAR(registration_date) = {prev_year} AND deleted = 0 AND sale_type_id != 3
        """
        
        prev_df = pd.read_sql(prev_query, engine)
        prev_sold = int(prev_df.iloc[0]['stands_sold']) if not prev_df.empty else 0
        
        # Calculate changes
        change = current_sold - prev_sold
        percentage_change = ((change / prev_sold) * 100) if prev_sold != 0 else 0
        
        content = [
            html.H5(f"Stands Sold Analysis for {selected_year}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_sold:,}", className="text-primary"),
                            html.P("Stands sold", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_sold:,}", className="text-primary"),
                            html.P("Stands sold", className="text-muted")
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
            ], className="mt-2")
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("dashboard-stands-available-modal-body", "children"),
    [Input("stands-available-value", "n_clicks")],
    [State("year-input", "value"),
     State("time-filter-radio", "value")]
)
def update_dashboard_stands_available_modal(n_clicks, selected_year, time_filter):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data - available stands
        if time_filter == "yearly" or time_filter == "forecast":
            current_query = f"""
            SELECT COUNT(*) AS stands_available
            FROM Stands
            WHERE YEAR(registration_date) = {selected_year} AND available = 1 AND to_sale = 1
            """
        elif time_filter == "weekly":
            current_query = f"""
            SELECT COUNT(*) AS stands_available
            FROM Stands
            WHERE registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND available = 1 AND to_sale = 1
            """
        else:  # daily
            current_query = f"""
            SELECT COUNT(*) AS stands_available
            FROM Stands
            WHERE DATE(registration_date) = CURDATE() AND available = 1 AND to_sale = 1
            """
        
        current_df = pd.read_sql(current_query, engine)
        current_available = int(current_df.iloc[0]['stands_available']) if not current_df.empty else 0
        
        # Previous year data
        prev_year = selected_year - 1
        prev_query = f"""
        SELECT COUNT(*) AS stands_available
        FROM Stands
        WHERE YEAR(registration_date) = {prev_year} AND available = 1 AND to_sale = 1
        """
        
        prev_df = pd.read_sql(prev_query, engine)
        prev_available = int(prev_df.iloc[0]['stands_available']) if not prev_df.empty else 0
        
        # Calculate changes
        change = current_available - prev_available
        percentage_change = ((change / prev_available) * 100) if prev_available != 0 else 0
        
        content = [
            html.H5(f"Available Stands Analysis for {selected_year}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_available:,}", className="text-primary"),
                            html.P("Stands available", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_available:,}", className="text-primary"),
                            html.P("Stands available", className="text-muted")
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
            ], className="mt-2")
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

@callback(
    Output("dashboard-stands-reserved-modal-body", "children"),
    [Input("stands-reserved-value", "n_clicks")],
    [State("year-input", "value"),
     State("time-filter-radio", "value")]
)
def update_dashboard_stands_reserved_modal(n_clicks, selected_year, time_filter):
    if not n_clicks:
        return ""
    
    engine = get_user_db_engine()
    if not engine:
        return "Database connection error"
    
    try:
        # Current period data - reserved stands
        if time_filter == "yearly" or time_filter == "forecast":
            current_query = f"""
            SELECT COUNT(*) AS stands_reserved
            FROM Stands
            WHERE YEAR(registration_date) = {selected_year} AND available = 1 AND to_sale = 0
            """
        elif time_filter == "weekly":
            current_query = f"""
            SELECT COUNT(*) AS stands_reserved
            FROM Stands
            WHERE registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND available = 1 AND to_sale = 0
            """
        else:  # daily
            current_query = f"""
            SELECT COUNT(*) AS stands_reserved
            FROM Stands
            WHERE DATE(registration_date) = CURDATE() AND available = 1 AND to_sale = 0
            """
        
        current_df = pd.read_sql(current_query, engine)
        current_reserved = int(current_df.iloc[0]['stands_reserved']) if not current_df.empty else 0
        
        # Previous year data
        prev_year = selected_year - 1
        prev_query = f"""
        SELECT COUNT(*) AS stands_reserved
        FROM Stands
        WHERE YEAR(registration_date) = {prev_year} AND available = 1 AND to_sale = 0
        """
        
        prev_df = pd.read_sql(prev_query, engine)
        prev_reserved = int(prev_df.iloc[0]['stands_reserved']) if not prev_df.empty else 0
        
        # Calculate changes
        change = current_reserved - prev_reserved
        percentage_change = ((change / prev_reserved) * 100) if prev_reserved != 0 else 0
        
        content = [
            html.H5(f"Reserved Stands Analysis for {selected_year}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Current Period", className="card-title"),
                            html.H4(f"{current_reserved:,}", className="text-primary"),
                            html.P("Stands reserved", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Previous Year", className="card-title"),
                            html.H4(f"{prev_reserved:,}", className="text-primary"),
                            html.P("Stands reserved", className="text-muted")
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
            ], className="mt-2")
        ]
        
        return content
            
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    finally:
        if engine:
            engine.dispose()

# Modal toggle callbacks for clickable graphs
@callback(
    Output("stands-sold-graph-modal", "is_open"),
    [Input("stands-sold-content", "n_clicks"),
     Input("close-stands-sold-graph-modal", "n_clicks")],
    [State("stands-sold-graph-modal", "is_open")],
)
def toggle_stands_sold_graph_modal(content_clicks, close_clicks, is_open):
    if content_clicks or close_clicks:
        return not is_open
    return is_open

@callback(
    Output("deposits-installments-graph-modal", "is_open"),
    [Input("deposits-installments-content", "n_clicks"),
     Input("close-deposits-installments-graph-modal", "n_clicks")],
    [State("deposits-installments-graph-modal", "is_open")],
)
def toggle_deposits_graph_modal(content_clicks, close_clicks, is_open):
    if content_clicks or close_clicks:
        return not is_open
    return is_open

@callback(
    Output("project-comparison-graph-modal", "is_open"),
    [Input("project-comparison-content", "n_clicks"),
     Input("close-project-comparison-graph-modal", "n_clicks")],
    [State("project-comparison-graph-modal", "is_open")],
)
def toggle_project_comparison_graph_modal(content_clicks, close_clicks, is_open):
    if content_clicks or close_clicks:
        return not is_open
    return is_open

@callback(
    Output("dashboard-agent-sales-graph-modal", "is_open"),
    [Input("dashboard-agent-sales-content", "n_clicks"),
     Input("close-dashboard-agent-sales-graph-modal", "n_clicks")],
    [State("dashboard-agent-sales-graph-modal", "is_open")],
)
def toggle_dashboard_agent_sales_graph_modal(content_clicks, close_clicks, is_open):
    if content_clicks or close_clicks:
        return not is_open
    return is_open

@callback(
    Output("customer-account-status-graph-modal", "is_open"),
    [Input("customer-account-status-content", "n_clicks"),
     Input("close-customer-account-status-graph-modal", "n_clicks")],
    [State("customer-account-status-graph-modal", "is_open")],
)
def toggle_customer_account_status_graph_modal(content_clicks, close_clicks, is_open):
    if content_clicks or close_clicks:
        return not is_open
    return is_open

# Modal content callbacks for graph analysis
@callback(
    Output("stands-sold-graph-modal-body", "children"),
    [Input("stands-sold-content", "n_clicks")],
    [State("time-filter-radio", "value"),
     State("year-input", "value"),
     State("stands-sold-table-data", "data")]
)
def update_stands_sold_graph_modal(n_clicks, time_filter, selected_year, table_data):
    if not n_clicks:
        return "Click on the chart to view summary details"
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return "Database connection error"
        
        # Get summary data for the current period
        if time_filter == "yearly" or time_filter == "forecast":
            query = f"""
            SELECT COUNT(*) AS total_sold, SUM(stand_value) AS total_value
            FROM customer_accounts ca
            WHERE YEAR(ca.registration_date) = {selected_year} AND ca.deleted = 0 AND ca.sale_type_id != 3
            """
        elif time_filter == "weekly":
            query = f"""
            SELECT COUNT(*) AS total_sold, SUM(stand_value) AS total_value
            FROM customer_accounts ca
            WHERE ca.registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND ca.deleted = 0 AND ca.sale_type_id != 3
            """
        else:  # daily
            query = f"""
            SELECT COUNT(*) AS total_sold, SUM(stand_value) AS total_value
            FROM customer_accounts ca
            WHERE DATE(ca.registration_date) = CURDATE() AND ca.deleted = 0 AND ca.sale_type_id != 3
            """
        
        df = pd.read_sql(query, engine)
        engine.dispose()
        
        total_sold = int(df.iloc[0]['total_sold']) if not df.empty else 0
        total_value = float(df.iloc[0]['total_value']) if not df.empty and df.iloc[0]['total_value'] else 0
        
        time_period = {"daily": "Today", "weekly": "Last 7 Days", "yearly": f"Year {selected_year}", "forecast": f"Forecast for {selected_year}"}.get(time_filter, time_filter)
        
        # Calculate average stand value
        avg_stand_value = (total_value / total_sold) if total_sold > 0 else 0
        
        # Generate recommendations
        recommendations = []
        if total_sold == 0:
            recommendations.append("⚠️ No stands sold in this period. Focus on marketing and promotions.")
        elif total_sold < 10 and time_filter in ["weekly", "yearly"]:
            recommendations.append("📈 Sales are low. Consider increasing marketing efforts or offering incentives.")
        elif total_sold > 100:
            recommendations.append("✅ Excellent sales performance! Maintain current strategies.")
        
        if avg_stand_value > 100000:
            recommendations.append("💰 High average stand values indicate premium market positioning.")
        elif avg_stand_value < 50000:
            recommendations.append("💡 Lower average stand values suggest potential for upselling.")
        
        content = [
            html.H5(f"Stands Sold Analysis - {time_period}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Total Sold", className="card-title"),
                            html.H3(f"{total_sold:,}", className="text-primary"),
                            html.P("Stands", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Total Value", className="card-title"),
                            html.H3(f"${total_value:,.2f}", className="text-success"),
                            html.P("USD", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Average Stand Value", className="card-title"),
                            html.H4(f"${avg_stand_value:,.2f}", className="text-info"),
                            html.P("Per stand", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            html.Hr(),
            html.H6("📊 Analysis & Recommendations:", className="fw-bold mb-2"),
            html.Ul([html.Li(rec, className="mb-1") for rec in recommendations] if recommendations else [html.Li("Monitor sales trends for insights.")]),
        ]
        return content
    except Exception as e:
        return f"Error: {str(e)}"

@callback(
    Output("deposits-installments-graph-modal-body", "children"),
    [Input("deposits-installments-content", "n_clicks")],
    [State("time-filter-radio", "value"),
     State("year-input", "value"),
     State("deposits-installments-table-data", "data")]
)
def update_deposits_graph_modal(n_clicks, time_filter, selected_year, table_data):
    if not n_clicks:
        return "Click on the chart to view payment details"
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return "Database connection error"
        
        # Get payment data
        if time_filter == "yearly" or time_filter == "forecast":
            deposit_query = f"""
            SELECT SUM(amount) AS total_deposit
            FROM customer_account_invoices
            WHERE YEAR(transaction_date) = {selected_year} AND description = 'Deposit' AND deleted = 0
            """
            installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE YEAR(transaction_date) = {selected_year} AND description = 'Instalment' AND deleted = 0
            """
        elif time_filter == "weekly":
            deposit_query = f"""
            SELECT SUM(amount) AS total_deposit
            FROM customer_account_invoices
            WHERE transaction_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND description = 'Deposit' AND deleted = 0
            """
            installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE transaction_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND description = 'Instalment' AND deleted = 0
            """
        else:  # daily
            deposit_query = f"""
            SELECT SUM(amount) AS total_deposit
            FROM customer_account_invoices
            WHERE DATE(transaction_date) = CURDATE() AND description = 'Deposit' AND deleted = 0
            """
            installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE DATE(transaction_date) = CURDATE() AND description = 'Instalment' AND deleted = 0
            """
        
        deposit_df = pd.read_sql(deposit_query, engine)
        installment_df = pd.read_sql(installment_query, engine)
        
        deposits = float(deposit_df.iloc[0]['total_deposit']) if not deposit_df.empty and deposit_df.iloc[0]['total_deposit'] else 0
        installments = float(installment_df.iloc[0]['total_installment']) if not installment_df.empty and installment_df.iloc[0]['total_installment'] else 0
        
        engine.dispose()
        
        time_period = {"daily": "Today", "weekly": "Last 7 Days", "yearly": f"Year {selected_year}", "forecast": f"Forecast for {selected_year}"}.get(time_filter, time_filter)
        
        total_collected = deposits + installments
        deposit_percent = (deposits / total_collected * 100) if total_collected > 0 else 0
        installment_percent = (installments / total_collected * 100) if total_collected > 0 else 0
        
        # Generate recommendations
        recommendations = []
        if total_collected == 0:
            recommendations.append("⚠️ No payments received. Follow up with customers on outstanding balances.")
        elif deposit_percent > 80:
            recommendations.append("💾 High deposit ratio. Encourage installment plans to boost cash flow.")
        elif installment_percent > 70:
            recommendations.append("📅 High installment collections indicate strong customer engagement.")
        
        if deposits > installments:
            recommendations.append("✅ Deposits exceed installments - good upfront payment collection.")
        else:
            recommendations.append("📈 Installments higher than deposits - monitor for payment delays.")
        
        content = [
            html.H5(f"Payment Distribution Analysis - {time_period}", className="mb-3"),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Deposits", className="card-title"),
                            html.H3(f"${deposits:,.2f}", className="text-info"),
                            html.P(f"{deposit_percent:.1f}% of total", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Installments", className="card-title"),
                            html.H3(f"${installments:,.2f}", className="text-warning"),
                            html.P(f"{installment_percent:.1f}% of total", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=6)
            ]),
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H6("Total Collected", className="card-title"),
                            html.H3(f"${total_collected:,.2f}", className="text-success"),
                            html.P("Combined payments", className="text-muted")
                        ])
                    ], className="mb-3")
                ], width=12)
            ]),
            html.Hr(),
            html.H6("💡 Analysis & Recommendations:", className="fw-bold mb-2"),
            html.Ul([html.Li(rec, className="mb-1") for rec in recommendations] if recommendations else [html.Li("Track payment trends for better forecasting.")]),
        ]
        return content
    except Exception as e:
        return f"Error: {str(e)}"

@callback(
    Output("project-comparison-graph-modal-body", "children"),
    [Input("project-comparison-content", "n_clicks")],
    [State("time-filter-radio", "value"),
     State("year-input", "value"),
     State("project-comparison-table-data", "data")]
)
def update_project_comparison_graph_modal(n_clicks, time_filter, selected_year, table_data):
    if not n_clicks:
        return "Click on the chart to view project details"
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return "Database connection error"
        
        # Get top projects data
        if time_filter == "yearly" or time_filter == "forecast":
            query = f"""
            SELECT p.name AS project_name, COUNT(*) AS stands_sold, SUM(ca.stand_value) AS total_value
            FROM customer_accounts ca
            JOIN Projects p ON ca.project_id = p.id
            WHERE YEAR(ca.registration_date) = {selected_year} AND ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY p.name
            ORDER BY stands_sold DESC
            LIMIT 5
            """
        elif time_filter == "weekly":
            query = f"""
            SELECT p.name AS project_name, COUNT(*) AS stands_sold, SUM(ca.stand_value) AS total_value
            FROM customer_accounts ca
            JOIN Projects p ON ca.project_id = p.id
            WHERE ca.registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY p.name
            ORDER BY stands_sold DESC
            LIMIT 5
            """
        else:  # daily
            query = f"""
            SELECT p.name AS project_name, COUNT(*) AS stands_sold, SUM(ca.stand_value) AS total_value
            FROM customer_accounts ca
            JOIN Projects p ON ca.project_id = p.id
            WHERE DATE(ca.registration_date) = CURDATE() AND ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY p.name
            ORDER BY stands_sold DESC
            LIMIT 5
            """
        
        df = pd.read_sql(query, engine)
        engine.dispose()
        
        time_period = {"daily": "Today", "weekly": "Last 7 Days", "yearly": f"Year {selected_year}", "forecast": f"Forecast for {selected_year}"}.get(time_filter, time_filter)
        
        if df.empty:
            return html.P("No project data available for the selected period.")
        
        # Create comparison table
        comparison_rows = []
        for idx, row in df.iterrows():
            comparison_rows.append(
                dbc.Row([
                    dbc.Col([html.P(row['project_name'], className="fw-bold")], width=6),
                    dbc.Col([html.P(f"{int(row['stands_sold'])} stands", className="text-muted")], width=3),
                    dbc.Col([html.P(f"${float(row['total_value']):,.0f}", className="text-success")], width=3)
                ], className="mb-2")
            )
        
        # Generate recommendations based on performance
        recommendations = []
        if not df.empty:
            top_project = df.iloc[0]
            if len(df) > 1:
                second_project = df.iloc[1]
                ratio = top_project['stands_sold'] / second_project['stands_sold'] if second_project['stands_sold'] > 0 else 1
                if ratio > 2:
                    recommendations.append(f"🏆 {top_project['project_name']} significantly outperforms others ({ratio:.1f}x).")
            
            bottom_project = df.iloc[-1]
            if bottom_project['stands_sold'] < 5:
                recommendations.append(f"⚠️ {bottom_project['project_name']} needs performance improvement - low sales volume.")
            
            if len(df) < 5:
                recommendations.append("📊 Only a few active projects. Expand portfolio for diversification.")
            else:
                recommendations.append(f"📈 Portfolio balanced across {len(df)} projects.")
        
        content = [
            html.H5(f"Top Projects Analysis - {time_period}", className="mb-3"),
            dbc.Row([
                dbc.Col([html.P("Project", className="fw-bold")], width=6),
                dbc.Col([html.P("Stands Sold", className="fw-bold")], width=3),
                dbc.Col([html.P("Value", className="fw-bold")], width=3)
            ], className="mb-3 border-bottom pb-2"),
            *comparison_rows,
            html.Hr(),
            html.H6("🎯 Performance Insights:", className="fw-bold mb-2"),
            html.Ul([html.Li(rec, className="mb-1") for rec in recommendations] if recommendations else [html.Li("Monitor project performance trends.")]),
        ]
        return content
    except Exception as e:
        return f"Error: {str(e)}"

@callback(
    Output("dashboard-agent-sales-graph-modal-body", "children"),
    [Input("dashboard-agent-sales-content", "n_clicks")],
    [State("time-filter-radio", "value"),
     State("year-input", "value"),
     State("dashboard-agent-sales-table-data", "data")]
)
def update_dashboard_agent_sales_graph_modal(n_clicks, time_filter, selected_year, table_data):
    if not n_clicks:
        return "Click on the chart to view agent sales details"
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return "Database connection error"
        
        # Get top agents data
        if time_filter == "yearly" or time_filter == "forecast":
            query = f"""
            SELECT ca.agent_name, COUNT(*) AS stands_sold, SUM(ca.stand_value) AS total_value
            FROM customer_accounts ca
            WHERE YEAR(ca.registration_date) = {selected_year} AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != ''
            GROUP BY ca.agent_name
            ORDER BY total_value DESC
            LIMIT 5
            """
        elif time_filter == "weekly":
            query = f"""
            SELECT ca.agent_name, COUNT(*) AS stands_sold, SUM(ca.stand_value) AS total_value
            FROM customer_accounts ca
            WHERE ca.registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != ''
            GROUP BY ca.agent_name
            ORDER BY total_value DESC
            LIMIT 5
            """
        else:  # daily
            query = f"""
            SELECT ca.agent_name, COUNT(*) AS stands_sold, SUM(ca.stand_value) AS total_value
            FROM customer_accounts ca
            WHERE DATE(ca.registration_date) = CURDATE() AND ca.deleted = 0 AND ca.sale_type_id != 3 AND ca.agent_name IS NOT NULL AND ca.agent_name != ''
            GROUP BY ca.agent_name
            ORDER BY total_value DESC
            LIMIT 5
            """
        
        df = pd.read_sql(query, engine)
        engine.dispose()
        
        time_period = {"daily": "Today", "weekly": "Last 7 Days", "yearly": f"Year {selected_year}", "forecast": f"Forecast for {selected_year}"}.get(time_filter, time_filter)
        
        if df.empty:
            return html.P("No agent sales data available for the selected period.")
        
        # Create top agents list
        agent_rows = []
        for idx, row in df.iterrows():
            agent_rows.append(
                dbc.Row([
                    dbc.Col([html.P(row['agent_name'], className="fw-bold")], width=5),
                    dbc.Col([html.P(f"{int(row['stands_sold'])} stands", className="text-muted")], width=3),
                    dbc.Col([html.P(f"${float(row['total_value']):,.0f}", className="text-success")], width=4)
                ], className="mb-2")
            )
        
        # Generate recommendations based on performance
        recommendations = []
        if not df.empty:
            top_agent = df.iloc[0]
            if len(df) > 1:
                second_agent = df.iloc[1]
                ratio = top_agent['total_value'] / second_agent['total_value'] if second_agent['total_value'] > 0 else 1
                if ratio > 2:
                    recommendations.append(f"⭐ {top_agent['agent_name']} leads the team ({ratio:.1f}x higher value).")
                    recommendations.append(f"🎓 Use {top_agent['agent_name']} as a mentor for other agents.")
            
            if len(df) < 5:
                recommendations.append("👥 Consider hiring more agents to increase sales capacity.")
            else:
                avg_value = df['total_value'].mean()
                underperformers = df[df['total_value'] < avg_value / 2]
                if not underperformers.empty:
                    recommendations.append(f"📈 {len(underperformers)} agent(s) need performance coaching.")
        
        content = [
            html.H5(f"Top Sales Agents - {time_period}", className="mb-3"),
            dbc.Row([
                dbc.Col([html.P("Agent", className="fw-bold")], width=5),
                dbc.Col([html.P("Stands", className="fw-bold")], width=3),
                dbc.Col([html.P("Value", className="fw-bold")], width=4)
            ], className="mb-3 border-bottom pb-2"),
            *agent_rows,
            html.Hr(),
            html.H6("👔 Performance Insights:", className="fw-bold mb-2"),
            html.Ul([html.Li(rec, className="mb-1") for rec in recommendations] if recommendations else [html.Li("Track agent performance trends.")]),
        ]
        return content
    except Exception as e:
        return f"Error: {str(e)}"

@callback(
    Output("customer-account-status-graph-modal-body", "children"),
    [Input("customer-account-status-content", "n_clicks")],
    [State("time-filter-radio", "value"),
     State("year-input", "value"),
     State("customer-account-status-table-data", "data")]
)
def update_customer_account_status_graph_modal(n_clicks, time_filter, selected_year, table_data):
    if not n_clicks:
        return "Click on the chart to view account status details"
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return "Database connection error"
        
        # Get account status summary
        if time_filter == "yearly" or time_filter == "forecast":
            query = f"""
            SELECT 
                CASE 
                    WHEN account_status = 'active' THEN 'Active'
                    WHEN account_status = 'inactive' THEN 'Inactive'
                    WHEN account_status = 'suspended' THEN 'Suspended'
                    ELSE 'Other'
                END AS status,
                COUNT(*) AS count
            FROM customer_accounts
            WHERE YEAR(registration_date) = {selected_year} AND deleted = 0
            GROUP BY account_status
            """
        elif time_filter == "weekly":
            query = f"""
            SELECT 
                CASE 
                    WHEN account_status = 'active' THEN 'Active'
                    WHEN account_status = 'inactive' THEN 'Inactive'
                    WHEN account_status = 'suspended' THEN 'Suspended'
                    ELSE 'Other'
                END AS status,
                COUNT(*) AS count
            FROM customer_accounts
            WHERE registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND deleted = 0
            GROUP BY account_status
            """
        else:  # daily
            query = f"""
            SELECT 
                CASE 
                    WHEN account_status = 'active' THEN 'Active'
                    WHEN account_status = 'inactive' THEN 'Inactive'
                    WHEN account_status = 'suspended' THEN 'Suspended'
                    ELSE 'Other'
                END AS status,
                COUNT(*) AS count
            FROM customer_accounts
            WHERE DATE(registration_date) = CURDATE() AND deleted = 0
            GROUP BY account_status
            """
        
        df = pd.read_sql(query, engine)
        engine.dispose()
        
        time_period = {"daily": "Today", "weekly": "Last 7 Days", "yearly": f"Year {selected_year}", "forecast": f"Forecast for {selected_year}"}.get(time_filter, time_filter)
        
        if df.empty:
            return html.P("No account status data available for the selected period.")
        
        # Create status breakdown
        status_rows = []
        total_accounts = df['count'].sum()
        for idx, row in df.iterrows():
            percentage = (row['count'] / total_accounts * 100) if total_accounts > 0 else 0
            status_rows.append(
                dbc.Row([
                    dbc.Col([html.P(row['status'], className="fw-bold")], width=4),
                    dbc.Col([html.P(f"{int(row['count'])} accounts", className="text-muted")], width=4),
                    dbc.Col([html.P(f"{percentage:.1f}%", className="text-info")], width=4)
                ], className="mb-2")
            )
        
        # Generate recommendations
        recommendations = []
        active_row = df[df['status'] == 'Active']
        if not active_row.empty:
            active_pct = (active_row.iloc[0]['count'] / total_accounts * 100) if total_accounts > 0 else 0
            if active_pct > 85:
                recommendations.append("✅ Excellent account health with high active status.")
            elif active_pct < 70:
                recommendations.append("⚠️ Many inactive accounts. Launch re-engagement campaign.")
        
        suspended_row = df[df['status'] == 'Suspended']
        if not suspended_row.empty and suspended_row.iloc[0]['count'] > 0:
            recommendations.append(f"🔒 {int(suspended_row.iloc[0]['count'])} suspended accounts need review.")
        
        if total_accounts > 1000:
            recommendations.append("📊 Large customer base - segment for targeted marketing.")
        elif total_accounts < 100:
            recommendations.append("📈 Focus on growing customer acquisition.")
        
        content = [
            html.H5(f"Account Status Analysis - {time_period}", className="mb-3"),
            dbc.Row([
                dbc.Col([html.P("Status", className="fw-bold")], width=4),
                dbc.Col([html.P("Count", className="fw-bold")], width=4),
                dbc.Col([html.P("Percentage", className="fw-bold")], width=4)
            ], className="mb-3 border-bottom pb-2"),
            *status_rows,
            html.Hr(),
            html.H6("📋 Account Insights:", className="fw-bold mb-2"),
            html.Ul([html.Li(rec, className="mb-1") for rec in recommendations] if recommendations else [html.Li(f"Total accounts: {total_accounts:,}.")]),
        ]
        return content
    except Exception as e:
        return f"Error: {str(e)}"

# Callback to control year filter visibility
@callback(
    Output("year-filter-container", "style"),
    Input("time-filter-radio", "value")
)
def toggle_year_filter(time_filter):
    base_style = {"display": "inline-block"}
    if time_filter in ["yearly", "forecast"]:
        return base_style
    return {"display": "none"}

# Callback to update chart title
@callback(
    Output("chart-title", "children"),
    [Input("time-filter-radio", "value"),
     Input("year-input", "value")]
)
def update_chart_title(time_filter, selected_year):
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    title_map = {
        "daily": "Hourly Stands Sales Trend",
        "weekly": "Daily Stands Sales Trend (Last 7 Days)",
        "yearly": f"Monthly Stands Sales Trend ({year})",
        "forecast": f"Monthly Forecast for {year}" if ML_AVAILABLE else f"Monthly Trend ({year})"
    }
    return title_map.get(time_filter, "Stands Sales Trend")

# Callbacks for Deposits/Installments chart view toggles
@callback(
    [Output("deposits-installments-line-btn", "outline"),
     Output("deposits-installments-bar-btn", "outline"),
     Output("deposits-installments-download-link", "style")],
    [Input("deposits-installments-line-btn", "n_clicks"),
     Input("deposits-installments-bar-btn", "n_clicks"),
     Input("deposits-installments-table-btn", "n_clicks")],
    State("deposits-installments-view-type", "data")
)
def update_deposits_buttons(line_clicks, bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        download_style = {"display": "none"} if current_view != "table" else {"display": "inline-block"}
        return [True, False, download_style]
    
    if "line" in triggered_id:
        return [False, True, {"display": "none"}]
    elif "bar" in triggered_id:
        return [True, False, {"display": "none"}]
    else:
        return [True, True, {"display": "inline-block"}]

@callback(
    Output("deposits-installments-view-type", "data"),
    Input("deposits-installments-line-btn", "n_clicks"),
    Input("deposits-installments-bar-btn", "n_clicks"),
    Input("deposits-installments-table-btn", "n_clicks")
)
def update_deposits_view_type(line_clicks, bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "pie"
    
    if "line" in triggered_id:
        return "pie"
    elif "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Callbacks for Stands Sold chart view toggles
@callback(
    [Output("stands-sold-line-btn", "outline"),
     Output("stands-sold-bar-btn", "outline"),
     Output("stands-sold-download-link", "style")],
    [Input("stands-sold-line-btn", "n_clicks"),
     Input("stands-sold-bar-btn", "n_clicks"),
     Input("stands-sold-table-btn", "n_clicks")],
    State("stands-sold-view-type", "data")
)
def update_stands_buttons(line_clicks, bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        download_style = {"display": "none"} if current_view != "table" else {"display": "inline-block"}
        return [True, False, download_style]
    
    if "line" in triggered_id:
        return [False, True, {"display": "none"}]
    elif "bar" in triggered_id:
        return [True, False, {"display": "none"}]
    else:
        return [True, True, {"display": "inline-block"}]

@callback(
    Output("stands-sold-view-type", "data"),
    Input("stands-sold-line-btn", "n_clicks"),
    Input("stands-sold-bar-btn", "n_clicks"),
    Input("stands-sold-table-btn", "n_clicks")
)
def update_stands_view_type(line_clicks, bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "line"
    
    if "line" in triggered_id:
        return "line"
    elif "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Callbacks for Sales by Agent chart view toggles (UNIQUE NAMES)
@callback(
    [Output("dashboard-agent-sales-pie-btn", "outline"),
     Output("dashboard-agent-sales-bar-btn", "outline"),
     Output("dashboard-agent-sales-download-link", "style")],
    [Input("dashboard-agent-sales-pie-btn", "n_clicks"),
     Input("dashboard-agent-sales-bar-btn", "n_clicks"),
     Input("dashboard-agent-sales-table-btn", "n_clicks")],
    State("dashboard-agent-sales-view-type", "data")
)
def update_dashboard_agent_buttons(pie_clicks, bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        download_style = {"display": "none"} if current_view != "table" else {"display": "inline-block"}
        return [True, False, download_style]
    
    if "pie" in triggered_id:
        return [False, True, {"display": "none"}]
    elif "bar" in triggered_id:
        return [True, False, {"display": "none"}]
    else:
        return [True, True, {"display": "inline-block"}]

@callback(
    Output("dashboard-agent-sales-view-type", "data"),
    Input("dashboard-agent-sales-pie-btn", "n_clicks"),
    Input("dashboard-agent-sales-bar-btn", "n_clicks"),
    Input("dashboard-agent-sales-table-btn", "n_clicks")
)
def update_dashboard_agent_view_type(pie_clicks, bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "pie"
    
    if "pie" in triggered_id:
        return "pie"
    elif "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Callbacks for Customer Account Status chart view toggles 
@callback(
    [Output("customer-account-status-pie-btn", "outline"),
     Output("customer-account-status-bar-btn", "outline"),
     Output("customer-account-status-download-link", "style")],
    [Input("customer-account-status-pie-btn", "n_clicks"),
     Input("customer-account-status-bar-btn", "n_clicks"),
     Input("customer-account-status-table-btn", "n_clicks")],
    State("customer-account-status-view-type", "data")
)
def update_customer_account_buttons(pie_clicks, bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        download_style = {"display": "none"} if current_view != "table" else {"display": "inline-block"}
        return [False, True, download_style]  # Pie is default
    
    if "pie" in triggered_id:
        return [False, True, {"display": "none"}]
    elif "bar" in triggered_id:
        return [True, False, {"display": "none"}]
    else:
        return [True, True, {"display": "inline-block"}]

@callback(
    Output("customer-account-status-view-type", "data"),
    Input("customer-account-status-pie-btn", "n_clicks"),
    Input("customer-account-status-bar-btn", "n_clicks"),
    Input("customer-account-status-table-btn", "n_clicks")
)
def update_customer_account_view_type(pie_clicks, bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "pie"
    
    if "pie" in triggered_id:
        return "pie"
    elif "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Callbacks for Project Comparison chart view toggles (UNIQUE NAMES)
@callback(
    [Output("project-comparison-line-btn", "outline"),
     Output("project-comparison-bar-btn", "outline"),
     Output("project-comparison-download-link", "style")],
    [Input("project-comparison-line-btn", "n_clicks"),
     Input("project-comparison-bar-btn", "n_clicks"),
     Input("project-comparison-table-btn", "n_clicks")],
    State("project-comparison-view-type", "data")
)
def update_project_comparison_buttons(line_clicks, bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        download_style = {"display": "none"} if current_view != "table" else {"display": "inline-block"}
        return [False, True, download_style]  # Line is default (not outlined)
    
    if "line" in triggered_id:
        return [False, True, {"display": "none"}]
    elif "bar" in triggered_id:
        return [True, False, {"display": "none"}]
    else:
        return [True, True, {"display": "inline-block"}]

@callback(
    Output("project-comparison-view-type", "data"),
    Input("project-comparison-line-btn", "n_clicks"),
    Input("project-comparison-bar-btn", "n_clicks"),
    Input("project-comparison-table-btn", "n_clicks")
)
def update_project_comparison_view_type(line_clicks, bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "line"
    
    if "line" in triggered_id:
        return "line"
    elif "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Download callbacks for each chart
@callback(
    Output("deposits-installments-download-link", "href"),
    Input("deposits-installments-table-data", "data")
)
def update_deposits_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

@callback(
    Output("stands-sold-download-link", "href"),
    Input("stands-sold-table-data", "data")
)
def update_stands_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

@callback(
    Output("project-performance-download-link", "href"),
    Input("project-performance-table-data", "data")
)
def update_project_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

# Download callback for sales by agent (UNIQUE NAME)
@callback(
    Output("dashboard-agent-sales-download-link", "href"),
    Input("dashboard-agent-sales-table-data", "data")
)
def update_dashboard_agent_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

# Download callback for customer account status 
@callback(
    Output("customer-account-status-download-link", "href"),
    Input("customer-account-status-table-data", "data")
)
def update_customer_account_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

# Download callback for project comparison (UNIQUE NAME)
@callback(
    Output("project-comparison-download-link", "href"),
    Input("project-comparison-table-data", "data")
)
def update_project_comparison_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

# Callback to render deposits/installments content based on view type
@callback(
    [Output("deposits-installments-content", "children"),
     Output("deposits-installments-table-data", "data")],
    [Input("deposits-installments-view-type", "data"),
     Input("time-filter-radio", "value"),
     Input("year-input", "value")],
    prevent_initial_call=False
)
def render_deposits_content(view_type, time_filter, selected_year):
    engine = get_user_db_engine()
    table_data_store = ""
    
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    if not engine:
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
            "Connect to database to view data"
        ], className="text-center p-3"), table_data_store]
    
    try:
        if time_filter == "daily":
            date_condition = "DATE(registration_date) = CURDATE()"
            transaction_date_condition = "DATE(transaction_date) = CURDATE()"
        elif time_filter == "weekly":
            date_condition = "registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
            transaction_date_condition = "transaction_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
        else:
            date_condition = f"YEAR(registration_date) = {year}"
            transaction_date_condition = f"YEAR(transaction_date) = {year}"
        
        #Total Deposit
        try:
            total_deposit_query = f"""
            SELECT SUM(deposit_amount) AS total_deposit
            FROM customer_accounts
            WHERE {date_condition} AND deleted = 0
            """
            deposit_df = pd.read_sql(total_deposit_query, engine)
            current_deposit = deposit_df.iloc[0]['total_deposit'] if not deposit_df.empty and not pd.isna(deposit_df.iloc[0]['total_deposit']) else 0
        except Exception as e:
            print(f"Deposit query error: {e}")
            current_deposit = 0
        
        #Total Installment
        try:
            total_installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE {transaction_date_condition} AND description = 'Instalment' AND deleted = 0
            """
            installment_df = pd.read_sql(total_installment_query, engine)
            current_installment = installment_df.iloc[0]['total_installment'] if not installment_df.empty and not pd.isna(installment_df.iloc[0]['total_installment']) else 0
        except Exception as e:
            print(f"Installment query error: {e}")
            current_installment = 0
        
        pie_data = [current_deposit, current_installment]
        pie_labels = ["Deposits", "Installments"]
        pie_colors = ["#05C8AB", "#04475F"]
        
        if view_type == "table":
            # Create data table
            table_data = pd.DataFrame({
                'Category': pie_labels,
                'Amount ($)': [f"${val:,.2f}" for val in pie_data]
            })
            table_data_store = table_data.to_json(orient='split')
            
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
            ), table_data_store]
        elif view_type == "bar":
            # Create bar chart
            fig = go.Figure(data=[go.Bar(
                x=pie_labels,
                y=pie_data,
                marker_color=pie_colors,
                text=[f"${val:,.2f}" for val in pie_data],
                textposition='auto'
            )])
            fig.update_layout(
                height=250,
                margin=dict(l=20, r=20, t=40, b=20)
            )
            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
        else:
            #  pie chart (default)
            if sum(pie_data) > 0:
                # Add explosion effect 
                fig = go.Figure(data=[go.Pie(
                    labels=pie_labels, 
                    values=pie_data, 
                    hole=.4,
                    pull=[0.05, 0.05], 
                    marker=dict(colors=pie_colors),
                    textinfo='percent+label',
                    hovertemplate="<b>%{label}</b><br>$%{value:,.2f}<br>(%{percent})",
                    textposition='outside'  
                )])
                fig.update_layout(
                    height=250,
                    margin=dict(l=20, r=20, t=40, b=20),
                    showlegend=False
                )
            else:
                fig = go.Figure()
                fig.update_layout(
                    title="No Payment Data Available",
                    height=250,
                    margin=dict(l=20, r=20, t=40, b=20)
                )
            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
    except Exception as e:
        print(f"Error in render_deposits_content: {e}")
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-danger"),
            f"Error loading data: {str(e)}"
        ], className="text-center p-3"), table_data_store]

# Callback to render stands sold content based on view type
@callback(
    [Output("stands-sold-content", "children"),
     Output("stands-sold-table-data", "data")],
    [Input("stands-sold-view-type", "data"),
     Input("time-filter-radio", "value"),
     Input("year-input", "value")],
    prevent_initial_call=False
)
def render_stands_content(view_type, time_filter, selected_year):
    engine = get_user_db_engine()
    table_data_store = ""
    
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    if not engine:
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
            "Connect to database to view data"
        ], className="text-center p-3"), table_data_store]
    
    try:
        if time_filter == "yearly" or time_filter == "forecast":
            # Updated query to include sales value
            trend_query = f"""
            SELECT 
                MONTH(registration_date) AS month,
                COUNT(customer_id) AS total_stands_sold,
                SUM(stand_value) AS total_sales_value
            FROM customer_accounts
            WHERE YEAR(registration_date) = {year} AND deleted = 0 AND sale_type_id != 3
            GROUP BY MONTH(registration_date)
            ORDER BY month
            """
            trend_df = pd.read_sql(trend_query, engine)
            
            all_months = pd.DataFrame({'month': range(1, 13)})
            trend_df = all_months.merge(trend_df, on='month', how='left').fillna(0)
            
            if time_filter == "forecast" and ML_AVAILABLE and not trend_df.empty:
                forecast_df = create_forecast(trend_df, months_ahead=3)
                
                if view_type == "table":
                    # Create data table for forecast with sales value
                    table_data = forecast_df.copy()
                    table_data['month_name'] = table_data['month'].apply(
                        lambda x: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                                  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][x-1] 
                        if 1 <= x <= 12 else f"Pred {x-12}"
                    )
                    table_data_display = table_data[['month_name', 'total_stands_sold', 'type']].copy()
                    table_data_display.columns = ['Month', 'Stands Sold', 'Type']
                    # Add sales value if available
                    if 'total_sales_value' in trend_df.columns:
                        table_data_display['Sales Value ($)'] = trend_df['total_sales_value'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                    table_data_store = table_data_display.to_json(orient='split')
                    
                    return [dash_table.DataTable(
                        data=table_data_display.to_dict('records'),
                        columns=[{"name": i, "id": i} for i in table_data_display.columns],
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
                    ), table_data_store]
                elif view_type == "bar":
                    # Create bar chart for forecast
                    x_data = [m if 1 <= m <= 12 else f"Pred {m-12}" for m in forecast_df['month']]
                    y_data = forecast_df['total_stands_sold']
                    colors = ['#007bff' if t == 'actual' else '#ffc107' for t in forecast_df['type']]
                    
                    fig = go.Figure(data=[go.Bar(
                        x=x_data,
                        y=y_data,
                        marker_color=colors,
                        text=y_data,
                        textposition='auto'
                    )])
                    fig.update_layout(
                        xaxis_title='Month',
                        yaxis_title='Stands Sold',
                        height=250,
                        margin=dict(l=40, r=20, t=10, b=40)
                    )
                    return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                else:
                    # Create line chart for forecast (default)
                    if not forecast_df.empty and len(forecast_df[forecast_df['type'] == 'forecast']) > 0:
                        area_fig = go.Figure()
                        
                        actual_df = forecast_df[forecast_df['type'] == 'actual']
                        if not actual_df.empty:
                            area_fig.add_trace(go.Scatter(
                                x=actual_df['month'],
                                y=actual_df['total_stands_sold'],
                                mode='lines+markers',
                                name='Actual',
                                line=dict(color="#007bff", width=3),
                                marker=dict(size=6)
                            ))
                        
                        forecast_points_df = forecast_df[forecast_df['type'] == 'forecast']
                        if not forecast_points_df.empty and not actual_df.empty:
                            last_actual = actual_df.iloc[-1]
                            forecast_x = [last_actual['month']] + forecast_points_df['month'].tolist()
                            forecast_y = [last_actual['total_stands_sold']] + forecast_points_df['total_stands_sold'].tolist()
                            
                            area_fig.add_trace(go.Scatter(
                                x=forecast_x,
                                y=forecast_y,
                                mode='lines+markers',
                                name='Forecast',
                                line=dict(color="#ffc107", width=3, dash='dash'),
                                marker=dict(size=6, symbol='diamond')
                            ))
                        
                        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                                      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                        extended_month_names = month_names + [f"Pred {i+1}" for i in range(3)]
                        
                        max_month = max(forecast_df['month']) if not forecast_df.empty else 12
                        area_fig.update_layout(
                            xaxis=dict(
                                tickmode='array',
                                tickvals=list(range(1, min(max_month + 1, 16))),
                                ticktext=extended_month_names[:min(max_month, 15)]
                            ),
                            xaxis_title='Month',
                            yaxis_title='Stands Sold',
                            height=250,
                            margin=dict(l=40, r=20, t=10, b=10)
                        )
                        return [dcc.Graph(figure=area_fig, config={'displayModeBar': False}), table_data_store]
                    else:
                        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                                      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                        x_data = [month_names[m-1] if 1 <= m <= 12 else f"Month {m}" for m in trend_df['month']]
                        y_data = trend_df['total_stands_sold'].tolist()
                        
                        fig = go.Figure(data=[go.Scatter(
                            x=x_data,
                            y=y_data,
                            mode='lines+markers',
                            fill='tozeroy',
                            name='Stands Sold',
                            line=dict(color="#b7a805", width=3),
                            marker=dict(size=6)
                        )])
                        fig.update_layout(
                            xaxis_title='Month',
                            yaxis_title='Stands Sold',
                            height=250,
                            margin=dict(l=40, r=20, t=40, b=40)
                        )
                        return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            else:
                if view_type == "table":
                    # Create data table for regular data with sales value
                    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                                  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                    table_data = pd.DataFrame({
                        'Month': [month_names[m-1] for m in trend_df['month']],
                        'Stands Sold': trend_df['total_stands_sold']
                    })
                    # sales value column if available
                    if 'total_sales_value' in trend_df.columns:
                        table_data['Sales Value ($)'] = trend_df['total_sales_value'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                    table_data_store = table_data.to_json(orient='split')
                    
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
                    ), table_data_store]
                elif view_type == "bar":
                    # Create bar chart for regular data
                    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                                  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                    x_data = [month_names[m-1] for m in trend_df['month']]
                    y_data = trend_df['total_stands_sold'].tolist()
                    
                    fig = go.Figure(data=[go.Bar(
                        x=x_data,
                        y=y_data,
                        marker_color="#b7a805",
                        text=y_data,
                        textposition='auto'
                    )])
                    fig.update_layout(
                        xaxis_title='Month',
                        yaxis_title='Stands Sold',
                        height=250,
                        margin=dict(l=40, r=20, t=40, b=40)
                    )
                    return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                else:
                    # Create area chart for regular data (default)
                    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                                  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                    x_data = [month_names[m-1] if 1 <= m <= 12 else f"Month {m}" for m in trend_df['month']]
                    y_data = trend_df['total_stands_sold'].tolist()
                    
                    fig = go.Figure(data=[go.Scatter(
                        x=x_data,
                        y=y_data,
                        mode='lines+markers',
                        fill='tozeroy',
                        name='Stands Sold',
                        line=dict(color="#4ECDC4", width=3),
                        marker=dict(size=6)
                    )])
                    fig.update_layout(
                       
                        xaxis_title='Month',
                        yaxis_title='Stands Sold',
                        height=250,
                        margin=dict(l=40, r=20, t=40, b=40)
                    )
                    return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                
        elif time_filter == "weekly":
            # query to include sales value
            trend_query = """
            SELECT 
                DATE(registration_date) AS day,
                COUNT(customer_id) AS total_stands_sold,
                SUM(stand_value) AS total_sales_value
            FROM customer_accounts
            WHERE registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND deleted = 0
            GROUP BY DATE(registration_date)
            ORDER BY day
            """
            trend_df = pd.read_sql(trend_query, engine)
            
            end_date = datetime.date.today()
            start_date = end_date - datetime.timedelta(days=6)
            date_range = pd.date_range(start=start_date, end=end_date, freq='D')
            date_df = pd.DataFrame({'day': date_range.date})
            trend_df['day'] = pd.to_datetime(trend_df['day']).dt.date
            trend_df = date_df.merge(trend_df, left_on='day', right_on='day', how='left').fillna(0)
            
            if view_type == "table":
                # Create data table with sales value
                table_data = trend_df[['day', 'total_stands_sold']].copy()
                table_data.columns = ['Date', 'Stands Sold']
                table_data['Date'] = table_data['Date'].apply(lambda x: x.strftime('%Y-%m-%d'))
                # Add sales value column
                table_data['Sales Value ($)'] = trend_df['total_sales_value'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                table_data_store = table_data.to_json(orient='split')
                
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
                ), table_data_store]
            elif view_type == "bar":
                # Create bar chart
                x_data = [d.strftime('%a') for d in trend_df['day']]
                y_data = trend_df['total_stands_sold'].tolist()
                
                fig = go.Figure(data=[go.Bar(
                    x=x_data,
                    y=y_data,
                    marker_color="#007bff",
                    text=y_data,
                    textposition='auto'
                )])
                fig.update_layout(
                    title='Daily Stands Sales Trend (Last 7 Days)',
                    xaxis_title='Day',
                    yaxis_title='Stands Sold',
                    height=350,
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            else:
                # Create area chart (default)
                x_data = [d.strftime('%a') for d in trend_df['day']]
                y_data = trend_df['total_stands_sold'].tolist()
                
                fig = go.Figure(data=[go.Scatter(
                    x=x_data,
                    y=y_data,
                    mode='lines+markers',
                    fill='tozeroy',
                    name='Stands Sold',
                    line=dict(color="#007bff", width=3),
                    marker=dict(size=6)
                )])
                fig.update_layout(
                    title='Daily Stands Sales Trend (Last 7 Days)',
                    xaxis_title='Day',
                    yaxis_title='Stands Sold',
                    height=350,
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                
        else:  # daily
            # Updated query to include sales value
            trend_query = """
            SELECT 
                HOUR(registration_date) AS hour,
                COUNT(customer_id) AS total_stands_sold,
                SUM(stand_value) AS total_sales_value
            FROM customer_accounts
            WHERE DATE(registration_date) = CURDATE() AND deleted = 0
            GROUP BY HOUR(registration_date)
            ORDER BY hour
            """
            trend_df = pd.read_sql(trend_query, engine)
            
            all_hours = pd.DataFrame({'hour': range(24)})
            trend_df = all_hours.merge(trend_df, on='hour', how='left').fillna(0)
            
            if view_type == "table":
                # Create data table with sales value
                table_data = trend_df[['hour', 'total_stands_sold']].copy()
                table_data.columns = ['Hour', 'Stands Sold']
                # Add sales value column
                table_data['Sales Value ($)'] = trend_df['total_sales_value'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                table_data_store = table_data.to_json(orient='split')
                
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
                ), table_data_store]
            elif view_type == "bar":
                # Create bar chart
                x_data = [f"{h}:00" for h in trend_df['hour']]
                y_data = trend_df['total_stands_sold'].tolist()
                
                fig = go.Figure(data=[go.Bar(
                    x=x_data,
                    y=y_data,
                    marker_color="#001020",
                    text=y_data,
                    textposition='auto'
                )])
                fig.update_layout(
                    title='Hourly Stands Sales Trend (Today)',
                    xaxis_title='Hour',
                    yaxis_title='Stands Sold',
                    height=350,
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            else:
                # Create area chart (default)
                x_data = [f"{h}:00" for h in trend_df['hour']]
                y_data = trend_df['total_stands_sold'].tolist()
                
                fig = go.Figure(data=[go.Scatter(
                    x=x_data,
                    y=y_data,
                    mode='lines+markers',
                    fill='tozeroy',
                    name='Stands Sold',
                    line=dict(color="#001020", width=3),
                    marker=dict(size=6)
                )])
                fig.update_layout(
                    title='Hourly Stands Sales Trend (Today)',
                    xaxis_title='Hour',
                    yaxis_title='Stands Sold',
                    height=350,
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                
    except Exception as e:
        print(f"Error in render_stands_content: {e}")
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-danger"),
            f"Error loading data: {str(e)}"
        ], className="text-center p-3"), table_data_store]

# Callback to render sales by agent content based on view type (UNIQUE NAMES)
@callback(
    [Output("dashboard-agent-sales-content", "children"),
     Output("dashboard-agent-sales-table-data", "data")],
    [Input("dashboard-agent-sales-view-type", "data"),
     Input("time-filter-radio", "value"),
     Input("year-input", "value")],
    prevent_initial_call=False
)
def render_dashboard_agent_sales_content(view_type, time_filter, selected_year):
    engine = get_user_db_engine()
    table_data_store = ""
    
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    if not engine:
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
            "Connect to database to view data"
        ], className="text-center p-3"), table_data_store]
    
    try:
        # Build date condition based on time filter
        if time_filter == "daily":
            date_condition = "DATE(ca.registration_date) = CURDATE()"
        elif time_filter == "weekly":
            date_condition = "ca.registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
        else:
            date_condition = f"YEAR(ca.registration_date) = {year}"
        
        # Sales by Agent Query - Get detailed data for the selected period
        agent_query = f"""
        SELECT 
            ca.agent_name,
            p.name AS project_name,
            COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS total_sales
        FROM customer_accounts ca
        INNER JOIN Projects p ON ca.project_id = p.id
        WHERE {date_condition} AND ca.deleted = 0
        GROUP BY ca.agent_name, p.name
        ORDER BY ca.agent_name, p.name
        """
        agent_df = pd.read_sql(agent_query, engine)
        
        if agent_df.empty:
            return [html.Div([
                html.I(className="fas fa-info-circle me-2 text-info"),
                "No agent sales data available for selected period"
            ], className="text-center p-3"), table_data_store]
        
        # Aggregate data by agent for visualization
        agent_summary = agent_df.groupby('agent_name').agg({
            'stands_sold': 'sum',
            'total_sales': 'sum'
        }).reset_index()
        agent_summary = agent_summary.sort_values('total_sales', ascending=False).head(10)
        
        if view_type == "table":
            all_projects = agent_df['project_name'].unique()
            
            # Pivot the data
            pivot_df = agent_df.pivot_table(
                index='agent_name',
                columns='project_name',
                values='stands_sold',
                aggfunc='sum',
                fill_value=0
            ).reset_index()
            
            # Ensure all projects are columns (in case some agents don't have sales in all projects)
            for project in all_projects:
                if project not in pivot_df.columns:
                    pivot_df[project] = 0
            
            # Add total stands sold column
            project_columns = [col for col in pivot_df.columns if col != 'agent_name']
            pivot_df['Total Stands'] = pivot_df[project_columns].sum(axis=1)
            
            # Add total sales column
            agent_sales_totals = agent_df.groupby('agent_name')['total_sales'].sum().reset_index()
            pivot_df = pivot_df.merge(agent_sales_totals, on='agent_name', how='left')
            pivot_df.rename(columns={'total_sales': 'Total Sales ($)'}, inplace=True)
            
            # Format currency column
            pivot_df['Total Sales ($)'] = pivot_df['Total Sales ($)'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) else "$0.00")
            
            # Reorder columns: agent_name, project columns, Total Stands, Total Sales ($)
            ordered_columns = ['agent_name'] + sorted([col for col in project_columns if col != 'Total Stands']) + ['Total Stands', 'Total Sales ($)']
            pivot_df = pivot_df[ordered_columns]
            
            # Rename columns for display
            display_columns = ['Agent Name'] + sorted([col for col in project_columns if col != 'Total Stands']) + ['Total Stands', 'Total Sales ($)']
            pivot_df_display = pivot_df.copy()
            pivot_df_display.columns = display_columns
            
            table_data_store = pivot_df_display.to_json(orient='split')
            
            return [dash_table.DataTable(
                data=pivot_df_display.to_dict('records'),
                columns=[{"name": i, "id": i} for i in pivot_df_display.columns],
                style_table={'overflowX': 'auto'},
                style_cell={
                    'textAlign': 'left',
                    'padding': '10px',
                    'fontSize': '14px',
                    'minWidth': '100px',
                    'width': '100px',
                    'maxWidth': '100px'
                },
                style_header={
                    'backgroundColor': '#0F3559',
                    'color': 'white',
                    'fontWeight': 'bold',
                    'whiteSpace': 'normal',
                    'height': 'auto'
                },
                style_data_conditional=[
                    {
                        'if': {'row_index': 'odd'},
                        'backgroundColor': 'rgb(248, 248, 248)'
                    }
                ],
                page_size=15
            ), table_data_store]
        elif view_type == "bar":
            # Create horizontal bar chart
            fig = go.Figure(data=[go.Bar(
                x=agent_summary['total_sales'],
                y=agent_summary['agent_name'],
                orientation='h',
                marker_color='#007bff',
                text=[f"${val:,.0f}" for val in agent_summary['total_sales']],
                textposition='auto'
            )])
            fig.update_layout(
                title="Top Agents by Sales Value",
                xaxis_title="Total Sales ($)",
                yaxis_title="Agent Name",
                height=400,
                margin=dict(l=150, r=20, t=40, b=40),
                yaxis={'categoryorder':'total ascending'}
            )
            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
        else:
            # Create EXPLODED pie chart (default)
            if agent_summary['total_sales'].sum() > 0:
                fig = go.Figure(data=[go.Pie(
                    labels=agent_summary['agent_name'], 
                    values=agent_summary['total_sales'], 
                    hole=.4,
                    pull=[0.05] * len(agent_summary),  # Explode all slices
                    marker=dict(colors=["#064E49", "#1304E4", "#5dd0f0", "#075493", "#297EEC", "#056965", "#032E51", "#8f42ec", "#18e0be", '#8c564b']),
                    textinfo='percent+label',
                    hovertemplate="<b>%{label}</b><br>Sales: $%{value:,.2f}<br>(%{percent})<br>Stands: %{customdata}",
                    textposition='outside',
                    customdata=agent_summary['stands_sold']
                )])
                fig.update_layout(
                    title_text='',
                    height=400,
                    margin=dict(l=20, r=20, t=50, b=20),
                    showlegend=False
                )
            else:
                fig = go.Figure()
                fig.update_layout(
                    title="No Agent Sales Data Available",
                    height=400,
                    margin=dict(l=20, r=20, t=50, b=20)
                )
            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
    except Exception as e:
        print(f"Error in render_dashboard_agent_sales_content: {e}")
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-danger"),
            f"Error loading data: {str(e)}"
        ], className="text-center p-3"), table_data_store]

# Callback to render customer account status content based on view type (NEW)
@callback(
    [Output("customer-account-status-content", "children"),
     Output("customer-account-status-table-data", "data")],
    [Input("customer-account-status-view-type", "data"),
     Input("time-filter-radio", "value"),
     Input("year-input", "value")],
    prevent_initial_call=False
)
def render_customer_account_status_content(view_type, time_filter, selected_year):
    engine = get_user_db_engine()
    table_data_store = ""
    
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    if not engine:
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
            "Connect to database to view data"
        ], className="text-center p-3"), table_data_store]
    
    try:
        # Build date condition based on time filter
        if time_filter == "daily":
            date_condition = "DATE(registration_date) = CURDATE()"
        elif time_filter == "weekly":
            date_condition = "registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
        else:
            date_condition = f"YEAR(registration_date) = {year}"
        
        # Customer Account Status Query
        status_query = f"""
        SELECT 
            status,
            COUNT(*) AS count
        FROM customer_accounts
        WHERE {date_condition} 
        GROUP BY status
        ORDER BY count DESC
        """
        status_df = pd.read_sql(status_query, engine)
        
        if status_df.empty:
            return [html.Div([
                html.I(className="fas fa-info-circle me-2 text-info"),
                "No customer account data available for selected period"
            ], className="text-center p-3"), table_data_store]
        
        # Define consistent colors for statuses including TERMINATED
        status_colors = {
            'ACTIVE': "#1a07f1",      
            'PAIDUP': "#4befec",     
            'TERMINATED': "#F50909",  
            'default': '#007bff'      # Blue (default)
        }
        
        # Assign colors to statuses
        colors = [status_colors.get(str(status), status_colors['default']) for status in status_df['status']]
        
        if view_type == "table":
            # Create data table
            table_data = status_df.copy()
            table_data['count'] = table_data['count'].apply(lambda x: f"{x:,}")
            table_data.columns = ['Status', 'Count']
            table_data_store = table_data.to_json(orient='split')
            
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
            ), table_data_store]
        elif view_type == "bar":
            # Create horizontal bar chart
            fig = go.Figure(data=[go.Bar(
                x=status_df['count'],
                y=status_df['status'],
                orientation='h',
                marker_color=colors,
                text=status_df['count'],
                textposition='auto'
            )])
            fig.update_layout(
                title="",
                xaxis_title="Number of Accounts",
                yaxis_title="Status",
                height=500,  # Increased height
                margin=dict(l=10, r=20, t=40, b=40),
                yaxis={'categoryorder':'total ascending'}
            )
            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
        else:
            # Create pie chart (default)
            if status_df['count'].sum() > 0:
                fig = go.Figure(data=[go.Pie(
                    labels=status_df['status'], 
                    values=status_df['count'], 
                    hole=.4,
                    pull=[0.05] * len(status_df),  # Explode all slices
                    marker=dict(colors=colors),
                    textinfo='percent+label',
                    hovertemplate="<b>%{label}</b><br>Accounts: %{value}<br>(%{percent})",
                    textposition='outside'
                )])
                fig.update_layout(
                    title_text='',
                    height=300,  # Increased height
                    margin=dict(l=20, r=20, t=50, b=20),
                    showlegend=False
                )
            else:
                fig = go.Figure()
                fig.update_layout(
                    title="No Customer Account Data Available",
                    height=300,  # Increased height
                    margin=dict(l=20, r=20, t=50, b=20)
                )
            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
    except Exception as e:
        print(f"Error in render_customer_account_status_content: {e}")
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-danger"),
            f"Error loading data: {str(e)}"
        ], className="text-center p-3"), table_data_store]

# Callback to render project comparison content based on view type (UNIQUE NAMES)
@callback(
    [Output("project-comparison-content", "children"),
     Output("project-comparison-table-data", "data")],
    [Input("project-comparison-view-type", "data"),
     Input("time-filter-radio", "value"),
     Input("year-input", "value")],
    prevent_initial_call=False
)
def render_project_comparison_content(view_type, time_filter, selected_year):
    engine = get_user_db_engine()
    table_data_store = ""
    
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    if not engine:
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
            "Connect to database to view data"
        ], className="text-center p-3"), table_data_store]
    
    try:
        # Build date condition based on time filter
        if time_filter == "daily":
            # Hourly data for today with sales value and stands sold
            query = f"""
            SELECT 
                p.name AS project_name,
                HOUR(ca.registration_date) AS hour,
                COUNT(ca.customer_id) AS stands_sold,
                SUM(ca.stand_value) AS sales_value
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            WHERE DATE(ca.registration_date) = CURDATE() AND deleted = 0 AND sale_type_id != 3
            GROUP BY p.name, HOUR(ca.registration_date)
            ORDER BY p.name, hour
            """
            df = pd.read_sql(query, engine)
            
            if df.empty:
                if view_type == "table":
                    return [html.Div("No data available", className="text-center p-3"), table_data_store]
                fig = go.Figure()
                fig.update_layout(
                    title="No Project Data Available for Today",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
            # Create hourly timeline
            hours = list(range(24))
            hour_labels = [f"{h}:00" for h in hours]
            
            if view_type == "table":
                # Create pivot table with hours as columns showing sales value only
                pivot_df = df.pivot(index='project_name', columns='hour', values='sales_value').fillna(0)
                pivot_df.columns = [f"Hour {col}" for col in pivot_df.columns]
                pivot_df.reset_index(inplace=True)
                
                # Calculate totals
                pivot_df['Total Sales ($)'] = pivot_df.drop('project_name', axis=1).sum(axis=1)
                
                # Format currency columns
                currency_columns = [col for col in pivot_df.columns if col.startswith('Hour')]
                for col in currency_columns:
                    pivot_df[col] = pivot_df[col].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                pivot_df['Total Sales ($)'] = pivot_df['Total Sales ($)'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                
                # Reorder columns
                cols = ['project_name'] + [f"Hour {h}" for h in range(24)] + ['Total Sales ($)']
                pivot_df = pivot_df[cols]
                pivot_df.columns = ['Project Name'] + [f"Hour {h}" for h in range(24)] + ['Total Sales ($)']
                
                table_data_store = pivot_df.to_json(orient='split')
                
                return [dash_table.DataTable(
                    data=pivot_df.to_dict('records'),
                    columns=[{"name": i, "id": i} for i in pivot_df.columns],
                    style_table={'overflowX': 'auto'},
                    style_cell={
                        'textAlign': 'left',
                        'padding': '8px',
                        'fontSize': '11px',
                        'minWidth': '80px',
                        'width': '80px',
                        'maxWidth': '80px'
                    },
                    style_header={
                        'backgroundColor': '#0F3559',
                        'color': 'white',
                        'fontWeight': 'bold',
                        'whiteSpace': 'normal',
                        'height': 'auto'
                    },
                    style_data_conditional=[
                        {
                            'if': {'row_index': 'odd'},
                            'backgroundColor': 'rgb(248, 248, 248)'
                        }
                    ],
                    page_size=15
                ), table_data_store]
            elif view_type == "bar":
                # Create grouped bar chart with hours as x-axis and projects as grouped bars showing sales value
                fig = go.Figure()
                
                # Get unique projects
                projects = df['project_name'].unique()
                
                # Define color palette
                colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9']
                
                # For each hour, create grouped bars for each project
                for i, project in enumerate(projects):
                    project_data = df[df['project_name'] == project]
                    
                    # Create complete hourly data
                    hourly_data = pd.DataFrame({'hour': hours})
                    hourly_data = hourly_data.merge(project_data[['hour', 'sales_value', 'stands_sold']], on='hour', how='left').fillna(0)
                    
                    fig.add_trace(go.Bar(
                        x=hour_labels,
                        y=hourly_data['sales_value'],
                        name=project,
                        marker_color=colors[i % len(colors)],
                        text=[f"Stands: {int(st)}<br>Value: ${val:,.0f}" for st, val in zip(hourly_data['stands_sold'], hourly_data['sales_value'])],
                        textposition='auto'
                    ))
                
                fig.update_layout(
                    title="Project Sales Value Comparison - Hourly Grouped (Today)",
                    xaxis_title="Hour",
                    yaxis_title="Sales Value ($)",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40),
                    barmode='group'
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            else:
                # Create AREA chart (default) showing sales value with tooltip showing stands sold ONLY for hovered node
                fig = go.Figure()
                
                # Get unique projects
                projects = df['project_name'].unique()
                
                # Define color palette with transparency for blending
                colors = ['rgba(255, 107, 107, 0.7)', 'rgba(78, 205, 196, 0.7)', 'rgba(69, 183, 209, 0.7)', 
                         'rgba(150, 206, 180, 0.7)', 'rgba(255, 234, 167, 0.7)', 'rgba(221, 160, 221, 0.7)', 
                         'rgba(152, 216, 200, 0.7)', 'rgba(247, 220, 111, 0.7)', 'rgba(187, 143, 206, 0.7)', 
                         'rgba(133, 193, 233, 0.7)']
                
                for i, project in enumerate(projects):
                    project_data = df[df['project_name'] == project]
                    
                    # Create complete hourly data
                    hourly_data = pd.DataFrame({'hour': hours})
                    hourly_data = hourly_data.merge(project_data[['hour', 'sales_value', 'stands_sold']], on='hour', how='left').fillna(0)
                    
                    # Create AREA chart with fill to zero
                    fig.add_trace(go.Scatter(
                        x=hour_labels,
                        y=hourly_data['sales_value'],
                        mode='lines',
                        name=project,
                        line=dict(width=2, color=colors[i % len(colors)].replace('0.7', '1')),
                        fill='tozeroy',
                        fillcolor=colors[i % len(colors)],
                        hovertemplate='<b>%{fullData.name}</b><br>' +
                                     'Hour: %{x}<br>' +
                                     'Sales Value: $%{y:,.2f}<br>' +
                                     'Stands Sold: %{customdata}<br>' +
                                     '<extra></extra>',
                        customdata=hourly_data['stands_sold']
                    ))
                
                fig.update_layout(
                    title="Project Sales Value Comparison - Hourly (Today)",
                    xaxis_title="Hour",
                    yaxis_title="Sales Value ($)",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40),
                    hovermode='closest',  # Only show tooltip for closest point
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)'
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                
        elif time_filter == "weekly":
            # Daily data for last 7 days with sales value and stands sold
            query = """
            SELECT 
                p.name AS project_name,
                DATE(ca.registration_date) AS day,
                COUNT(ca.customer_id) AS stands_sold,
                SUM(ca.stand_value) AS sales_value
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            WHERE ca.registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND deleted = 0 AND sale_type_id != 3
            GROUP BY p.name, DATE(ca.registration_date)
            ORDER BY p.name, day
            """
            df = pd.read_sql(query, engine)
            
            if df.empty:
                if view_type == "table":
                    return [html.Div("No data available", className="text-center p-3"), table_data_store]
                fig = go.Figure()
                fig.update_layout(
                    title="No Project Data Available for Last 7 Days",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
            # Create daily timeline
            end_date = datetime.date.today()
            start_date = end_date - datetime.timedelta(days=6)
            date_range = pd.date_range(start=start_date, end=end_date, freq='D')
            dates = date_range.date
            day_labels = [d.strftime('%a %m/%d') for d in dates]
            
            if view_type == "table":
                # Create pivot table with days as columns showing sales value only
                df['day'] = pd.to_datetime(df['day']).dt.date
                pivot_df = df.pivot(index='project_name', columns='day', values='sales_value').fillna(0)
                pivot_df.columns = [col.strftime('%a %m/%d') for col in pivot_df.columns]
                pivot_df.reset_index(inplace=True)
                
                # Calculate totals
                pivot_df['Total Sales ($)'] = pivot_df.drop('project_name', axis=1).sum(axis=1)
                
                # Format currency columns
                currency_columns = [col for col in pivot_df.columns if col != 'project_name' and col != 'Total Sales ($)']
                for col in currency_columns:
                    pivot_df[col] = pivot_df[col].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                pivot_df['Total Sales ($)'] = pivot_df['Total Sales ($)'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                
                # Reorder columns
                cols = ['project_name'] + [d.strftime('%a %m/%d') for d in dates] + ['Total Sales ($)']
                pivot_df = pivot_df[cols]
                pivot_df.columns = ['Project Name'] + [d.strftime('%a %m/%d') for d in dates] + ['Total Sales ($)']
                
                table_data_store = pivot_df.to_json(orient='split')
                
                return [dash_table.DataTable(
                    data=pivot_df.to_dict('records'),
                    columns=[{"name": i, "id": i} for i in pivot_df.columns],
                    style_table={'overflowX': 'auto'},
                    style_cell={
                        'textAlign': 'left',
                        'padding': '8px',
                        'fontSize': '11px',
                        'minWidth': '100px',
                        'width': '100px',
                        'maxWidth': '100px'
                    },
                    style_header={
                        'backgroundColor': '#0F3559',
                        'color': 'white',
                        'fontWeight': 'bold',
                        'whiteSpace': 'normal',
                        'height': 'auto'
                    },
                    style_data_conditional=[
                        {
                            'if': {'row_index': 'odd'},
                            'backgroundColor': 'rgb(248, 248, 248)'
                        }
                    ],
                    page_size=15
                ), table_data_store]
            elif view_type == "bar":
                # Create grouped bar chart with days as x-axis and projects as grouped bars showing sales value
                fig = go.Figure()
                
                # Get unique projects
                projects = df['project_name'].unique()
                
                # Define color palette
                colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9']
                
                # Convert dates to string for grouping
                df['day_str'] = pd.to_datetime(df['day']).dt.date.apply(lambda x: x.strftime('%a %m/%d'))
                
                # For each day, create grouped bars for each project
                for i, project in enumerate(projects):
                    project_data = df[df['project_name'] == project]
                    
                    # Create complete daily data
                    daily_data = pd.DataFrame({'day': [d.strftime('%a %m/%d') for d in dates]})
                    daily_data = daily_data.merge(project_data[['day_str', 'sales_value', 'stands_sold']], left_on='day', right_on='day_str', how='left').fillna(0)
                    
                    fig.add_trace(go.Bar(
                        x=daily_data['day'],
                        y=daily_data['sales_value'],
                        name=project,
                        marker_color=colors[i % len(colors)],
                        text=[f"Stands: {int(st)}<br>Value: ${val:,.0f}" for st, val in zip(daily_data['stands_sold'], daily_data['sales_value'])],
                        textposition='auto'
                    ))
                
                fig.update_layout(
                    title="Project Sales Value Comparison - Daily Grouped (Last 7 Days)",
                    xaxis_title="Day",
                    yaxis_title="Sales Value ($)",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40),
                    barmode='group'
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            else:
                # Create AREA chart (default) showing sales value with tooltip showing stands sold ONLY for hovered node
                fig = go.Figure()
                
                # Get unique projects
                projects = df['project_name'].unique()
                
                # Define color palette with transparency for blending
                colors = ['rgba(255, 107, 107, 0.7)', 'rgba(78, 205, 196, 0.7)', 'rgba(69, 183, 209, 0.7)', 
                         'rgba(150, 206, 180, 0.7)', 'rgba(255, 234, 167, 0.7)', 'rgba(221, 160, 221, 0.7)', 
                         'rgba(152, 216, 200, 0.7)', 'rgba(247, 220, 111, 0.7)', 'rgba(187, 143, 206, 0.7)', 
                         'rgba(133, 193, 233, 0.7)']
                
                for i, project in enumerate(projects):
                    project_data = df[df['project_name'] == project]
                    project_data['day'] = pd.to_datetime(project_data['day']).dt.date
                    
                    # Create complete daily data
                    daily_data = pd.DataFrame({'day': dates})
                    daily_data = daily_data.merge(project_data[['day', 'sales_value', 'stands_sold']], on='day', how='left').fillna(0)
                    
                    # Create AREA chart with fill to zero
                    fig.add_trace(go.Scatter(
                        x=day_labels,
                        y=daily_data['sales_value'],
                        mode='lines',
                        name=project,
                        line=dict(width=2, color=colors[i % len(colors)].replace('0.7', '1')),
                        fill='tozeroy',
                        fillcolor=colors[i % len(colors)],
                        hovertemplate='<b>%{fullData.name}</b><br>' +
                                     'Day: %{x}<br>' +
                                     'Sales Value: $%{y:,.2f}<br>' +
                                     'Stands Sold: %{customdata}<br>' +
                                     '<extra></extra>',
                        customdata=daily_data['stands_sold']
                    ))
                
                fig.update_layout(
                    title="Project Sales Value Comparison - Daily (Last 7 Days)",
                    xaxis_title="Day",
                    yaxis_title="Sales Value ($)",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40),
                    hovermode='closest',  # Only show tooltip for closest point
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)'
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
                
        else:  # yearly or forecast
            # Monthly data for selected year with sales value and stands sold
            query = f"""
            SELECT 
                p.name AS project_name,
                MONTH(ca.registration_date) AS month,
                COUNT(customer_id) AS stands_sold,
                SUM(ca.stand_value) AS sales_value
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            WHERE YEAR(ca.registration_date) = {year} AND deleted = 0 AND sale_type_id != 3
            GROUP BY p.name, MONTH(ca.registration_date)
            ORDER BY p.name, month
            """
            df = pd.read_sql(query, engine)
            
            if df.empty:
                if view_type == "table":
                    return [html.Div("No data available", className="text-center p-3"), table_data_store]
                fig = go.Figure()
                fig.update_layout(
                    title=f"No Project Data Available for {year}",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40)
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
            # Create monthly timeline
            months = list(range(1, 13))
            month_labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                           'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
            
            if view_type == "table":
                # Create pivot table with months as columns showing sales value only
                pivot_df = df.pivot(index='project_name', columns='month', values='sales_value').fillna(0)
                pivot_df.columns = [month_labels[col-1] for col in pivot_df.columns]
                pivot_df.reset_index(inplace=True)
                
                # Calculate totals
                pivot_df['Total Sales ($)'] = pivot_df.drop('project_name', axis=1).sum(axis=1)
                
                # Format currency columns
                currency_columns = [col for col in pivot_df.columns if col != 'project_name' and col != 'Total Sales ($)']
                for col in currency_columns:
                    pivot_df[col] = pivot_df[col].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                pivot_df['Total Sales ($)'] = pivot_df['Total Sales ($)'].apply(lambda x: f"${x:,.2f}" if pd.notnull(x) and x > 0 else "$0.00")
                
                # Reorder columns
                cols = ['project_name'] + month_labels + ['Total Sales ($)']
                pivot_df = pivot_df[cols]
                pivot_df.columns = ['Project Name'] + month_labels + ['Total Sales ($)']
                
                table_data_store = pivot_df.to_json(orient='split')
                
                return [dash_table.DataTable(
                    data=pivot_df.to_dict('records'),
                    columns=[{"name": i, "id": i} for i in pivot_df.columns],
                    style_table={'overflowX': 'auto'},
                    style_cell={
                        'textAlign': 'left',
                        'padding': '8px',
                        'fontSize': '11px',
                        'minWidth': '80px',
                        'width': '80px',
                        'maxWidth': '80px'
                    },
                    style_header={
                        'backgroundColor': '#0F3559',
                        'color': 'white',
                        'fontWeight': 'bold',
                        'whiteSpace': 'normal',
                        'height': 'auto'
                    },
                    style_data_conditional=[
                        {
                            'if': {'row_index': 'odd'},
                            'backgroundColor': 'rgb(248, 248, 248)'
                        }
                    ],
                    page_size=15
                ), table_data_store]
            elif view_type == "bar":
                # Create grouped bar chart with months as x-axis and projects as grouped bars showing sales value
                fig = go.Figure()
                
                # Get unique projects
                projects = df['project_name'].unique()
                
                # Define color palette
                colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9']
                
                # For each month, create grouped bars for each project
                for i, project in enumerate(projects):
                    project_data = df[df['project_name'] == project]
                    
                    # Create complete monthly data
                    monthly_data = pd.DataFrame({'month': months})
                    monthly_data = monthly_data.merge(project_data[['month', 'sales_value', 'stands_sold']], on='month', how='left').fillna(0)
                    
                    fig.add_trace(go.Bar(
                        x=month_labels,
                        y=monthly_data['sales_value'],
                        name=project,
                        marker_color=colors[i % len(colors)],
                        text=[f"Stands: {int(st)}<br>Value: ${val:,.0f}" for st, val in zip(monthly_data['stands_sold'], monthly_data['sales_value'])],
                        textposition='auto'
                    ))
                
                fig.update_layout(
                    title=f"Project Sales Value Comparison - Monthly Grouped ({year})",
                    xaxis_title="Month",
                    yaxis_title="Sales Value ($)",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40),
                    barmode='group'
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            else:
                # Create AREA chart (default) showing sales value with tooltip showing stands sold ONLY for hovered node
                fig = go.Figure()
                
                # Get unique projects
                projects = df['project_name'].unique()
                
                # Define color palette with transparency for blending
                colors = ['rgba(255, 107, 107, 0.7)', 'rgba(78, 205, 196, 0.7)', 'rgba(69, 183, 209, 0.7)', 
                         'rgba(150, 206, 180, 0.7)', 'rgba(255, 234, 167, 0.7)', 'rgba(221, 160, 221, 0.7)', 
                         'rgba(152, 216, 200, 0.7)', 'rgba(247, 220, 111, 0.7)', 'rgba(187, 143, 206, 0.7)', 
                         'rgba(133, 193, 233, 0.7)']
                
                for i, project in enumerate(projects):
                    project_data = df[df['project_name'] == project]
                    
                    # Create complete monthly data
                    monthly_data = pd.DataFrame({'month': months})
                    monthly_data = monthly_data.merge(project_data[['month', 'sales_value', 'stands_sold']], on='month', how='left').fillna(0)
                    
                    # Create AREA chart with fill to zero
                    fig.add_trace(go.Scatter(
                        x=month_labels,
                        y=monthly_data['sales_value'],
                        mode='lines',
                        name=project,
                        line=dict(width=2, color=colors[i % len(colors)].replace('0.7', '1')),
                        fill='tozeroy',
                        fillcolor=colors[i % len(colors)],
                        hovertemplate='<b>%{fullData.name}</b><br>' +
                                     'Month: %{x}<br>' +
                                     'Sales Value: $%{y:,.2f}<br>' +
                                     'Stands Sold: %{customdata}<br>' +
                                     '<extra></extra>',
                        customdata=monthly_data['stands_sold']
                    ))
                
                fig.update_layout(
                    title=f"Project Sales Value Comparison - Monthly ({year})",
                    xaxis_title="Month",
                    yaxis_title="Sales Value ($)",
                    height=600,  # Increased height
                    margin=dict(l=40, r=20, t=40, b=40),
                    hovermode='closest',  # Only show tooltip for closest point
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)'
                )
                return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
        
    except Exception as e:
        print(f"Error in render_project_comparison_content: {e}")
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-danger"),
            f"Error loading project comparison data: {str(e)}"
        ], className="text-center p-3"), table_data_store]
    finally:
        if engine:
            try:
                engine.dispose()
            except:
                pass

# Main dashboard callback 
@callback(
    [Output("total-stand-value", "children"),
     Output("stands-sold-value", "children"),
     Output("stands-available-value", "children"),
     Output("stands-reserved-value", "children"),
     Output("stand-value-period", "children"),
     Output("stands-sold-period", "children"),
     Output("stands-available-period", "children"),
     Output("stands-reserved-period", "children"),
     Output("stand-value-yoy", "children"),
     Output("stands-sold-yoy", "children"),
     Output("stands-available-yoy", "children"),
     Output("stands-reserved-yoy", "children"),
     Output("report-data-store", "children"),
     Output('welcome-stats-store', 'data')],
    [Input("time-filter-radio", "value"),
     Input("year-input", "value")],
    prevent_initial_call=False
)
def update_dashboard_metrics(time_filter, selected_year):
    engine = get_user_db_engine()
    
    # Validate year input
    try:
        year = int(selected_year) if selected_year else datetime.datetime.now().year
        if year < 2000 or year > 2100:
            year = datetime.datetime.now().year
    except:
        year = datetime.datetime.now().year
    
    period_label_map = {
        "daily": "Today",
        "weekly": "Last 7 Days",
        "yearly": f"Year: {year}",
        "forecast": f"Forecast for {year}" if ML_AVAILABLE else f"Year: {year}"
    }
    
    period_text = period_label_map.get(time_filter, "Period: --")
    
    if not engine:
        not_connected_alert = dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            "Not connected to database. Please connect first."
        ], color="warning")
        
        return ["$0", "0", "0", "0", 
                period_text, period_text, period_text, period_text,
                create_simple_yoy_indicator(0, 0, 0, period_text), 
                create_simple_yoy_indicator(0, 0, 0, period_text), 
                create_simple_yoy_indicator(0, 0, 0, period_text), 
                create_simple_yoy_indicator(0, 0, 0, period_text), 
                "{}", {}]
    
    try:
        # Get stats for charts (independent of time filter)
        stats = get_stands_statistics()
        
        # Build date conditions for current and previous periods
        if time_filter == "daily":
            # Today vs Yesterday
            current_condition = "DATE(registration_date) = CURDATE()"
            previous_condition = "DATE(registration_date) = DATE_SUB(CURDATE(), INTERVAL 1 DAY)"
            current_transaction_condition = "DATE(transaction_date) = CURDATE()"
            previous_transaction_condition = "DATE(transaction_date) = DATE_SUB(CURDATE(), INTERVAL 1 DAY)"
        elif time_filter == "weekly":
            # Last 7 days vs Previous 7 days
            current_condition = "registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
            previous_condition = "registration_date >= DATE_SUB(CURDATE(), INTERVAL 14 DAY) AND registration_date < DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
            current_transaction_condition = "transaction_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
            previous_transaction_condition = "transaction_date >= DATE_SUB(CURDATE(), INTERVAL 14 DAY) AND transaction_date < DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
        else:
            # Yearly comparisons
            current_condition = f"YEAR(registration_date) = {year}"
            previous_condition = f"YEAR(registration_date) = {year - 1}"
            current_transaction_condition = f"YEAR(transaction_date) = {year}"
            previous_transaction_condition = f"YEAR(transaction_date) = {year - 1}"
        
        # Current metrics
        # Total Stand Value
        try:
            total_stand_value_query = f"""
            SELECT SUM(stand_value) AS total_sale_value
            FROM customer_accounts
            WHERE {current_condition} AND deleted = 0 AND sale_type_id != 3
            """
            stand_value_df = pd.read_sql(total_stand_value_query, engine)
            current_stand_value = stand_value_df.iloc[0]['total_sale_value'] if not stand_value_df.empty and not pd.isna(stand_value_df.iloc[0]['total_sale_value']) else 0
        except Exception as e:
            print(f"Stand value query error: {e}")
            current_stand_value = 0
        formatted_stand_value = f"${current_stand_value:,.2f}" if current_stand_value else "$0"
        
        # Number of Stands Sold
        try:
            stands_sold_query = f"""
            SELECT COUNT(customer_id) AS total_stands_sold
            FROM customer_accounts
            WHERE {current_condition} AND deleted = 0 AND sale_type_id != 3
            """
            stands_sold_df = pd.read_sql(stands_sold_query, engine)
            current_stands_sold = stands_sold_df.iloc[0]['total_stands_sold'] if not stands_sold_df.empty and not pd.isna(stands_sold_df.iloc[0]['total_stands_sold']) else 0
        except Exception as e:
            print(f"Stands sold query error: {e}")
            current_stands_sold = 0
        formatted_stands_sold = str(current_stands_sold) if current_stands_sold else "0"
        
        # Stands Available for Sale (available = 1 AND to_sale = 1)
        try:
            stands_available_query = f"""
            SELECT COUNT(stand_number) AS total_stands_available
            FROM Stands
            WHERE {current_condition} AND available = 1 AND to_sale = 1
            """
            stands_available_df = pd.read_sql(stands_available_query, engine)
            current_stands_available = stands_available_df.iloc[0]['total_stands_available'] if not stands_available_df.empty and not pd.isna(stands_available_df.iloc[0]['total_stands_available']) else 0
        except Exception as e:
            print(f"Stands available query error: {e}")
            current_stands_available = 0
        formatted_stands_available = str(current_stands_available) if current_stands_available else "0"
        
        # Reserved Stands (available = 1 AND to_sale = 0)
        try:
            stands_reserved_query = f"""
            SELECT COUNT(stand_number) AS total_stands_reserved
            FROM Stands
            WHERE {current_condition} AND available = 1 AND to_sale = 0
            """
            stands_reserved_df = pd.read_sql(stands_reserved_query, engine)
            current_stands_reserved = stands_reserved_df.iloc[0]['total_stands_reserved'] if not stands_reserved_df.empty and not pd.isna(stands_reserved_df.iloc[0]['total_stands_reserved']) else 0
        except Exception as e:
            print(f"Stands reserved query error: {e}")
            current_stands_reserved = 0
        formatted_stands_reserved = str(current_stands_reserved) if current_stands_reserved else "0"
        
        # Total Deposit
        try:
            total_deposit_query = f"""
            SELECT SUM(deposit_amount) AS total_deposit
            FROM customer_accounts
            WHERE {current_condition} AND deleted = 0
            """
            deposit_df = pd.read_sql(total_deposit_query, engine)
            current_deposit = deposit_df.iloc[0]['total_deposit'] if not deposit_df.empty and not pd.isna(deposit_df.iloc[0]['total_deposit']) else 0
        except Exception as e:
            print(f"Deposit query error: {e}")
            current_deposit = 0
        
        # Total Installment
        try:
            total_installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE {current_transaction_condition} AND description = 'Instalment' AND deleted = 0
            """
            installment_df = pd.read_sql(total_installment_query, engine)
            current_installment = installment_df.iloc[0]['total_installment'] if not installment_df.empty and not pd.isna(installment_df.iloc[0]['total_installment']) else 0
        except Exception as e:
            print(f"Installment query error: {e}")
            current_installment = 0

        # Previous period metrics for comparison
        # Previous Stand Value
        try:
            prev_stand_value_query = f"""
            SELECT SUM(stand_value) AS total_sale_value
            FROM customer_accounts
            WHERE {previous_condition} AND deleted = 0 AND sale_type_id != 3
            """
            prev_stand_value_df = pd.read_sql(prev_stand_value_query, engine)
            previous_stand_value = prev_stand_value_df.iloc[0]['total_sale_value'] if not prev_stand_value_df.empty and not pd.isna(prev_stand_value_df.iloc[0]['total_sale_value']) else 0
        except Exception as e:
            print(f"Previous stand value query error: {e}")
            previous_stand_value = 0
        
        # Previous Stands Sold
        try:
            prev_stands_sold_query = f"""
            SELECT COUNT(customer_id) AS total_stands_sold
            FROM customer_accounts
            WHERE {previous_condition} AND deleted = 0 AND sale_type_id != 3
            """
            prev_stands_sold_df = pd.read_sql(prev_stands_sold_query, engine)
            previous_stands_sold = prev_stands_sold_df.iloc[0]['total_stands_sold'] if not prev_stands_sold_df.empty and not pd.isna(prev_stands_sold_df.iloc[0]['total_stands_sold']) else 0
        except Exception as e:
            print(f"Previous stands sold query error: {e}")
            previous_stands_sold = 0
        
        # Previous Stands Available
        try:
            prev_stands_available_query = f"""
            SELECT COUNT(stand_number) AS total_stands_available
            FROM Stands
            WHERE {previous_condition} AND available = 1 AND to_sale = 1 
            """
            prev_stands_available_df = pd.read_sql(prev_stands_available_query, engine)
            previous_stands_available = prev_stands_available_df.iloc[0]['total_stands_available'] if not prev_stands_available_df.empty and not pd.isna(prev_stands_available_df.iloc[0]['total_stands_available']) else 0
        except Exception as e:
            print(f"Previous stands available query error: {e}")
            previous_stands_available = 0
        
        # Previous Stands Reserved
        try:
            prev_stands_reserved_query = f"""
            SELECT COUNT(stand_number) AS total_stands_reserved
            FROM Stands
            WHERE {previous_condition} AND available = 1 AND to_sale = 0
            """
            prev_stands_reserved_df = pd.read_sql(prev_stands_reserved_query, engine)
            previous_stands_reserved = prev_stands_reserved_df.iloc[0]['total_stands_reserved'] if not prev_stands_reserved_df.empty and not pd.isna(prev_stands_reserved_df.iloc[0]['total_stands_reserved']) else 0
        except Exception as e:
            print(f"Previous stands reserved query error: {e}")
            previous_stands_reserved = 0
        
        # Previous Deposit
        try:
            prev_deposit_query = f"""
            SELECT SUM(deposit_amount) AS total_deposit
            FROM customer_accounts
            WHERE {previous_condition} AND deleted = 0
            """
            prev_deposit_df = pd.read_sql(prev_deposit_query, engine)
            previous_deposit = prev_deposit_df.iloc[0]['total_deposit'] if not prev_deposit_df.empty and not pd.isna(prev_deposit_df.iloc[0]['total_deposit']) else 0
        except Exception as e:
            print(f"Previous deposit query error: {e}")
            previous_deposit = 0
        
        # Previous Installment
        try:
            prev_installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE {previous_transaction_condition} AND description = 'Instalment' AND deleted = 0
            """
            prev_installment_df = pd.read_sql(prev_installment_query, engine)
            previous_installment = prev_installment_df.iloc[0]['total_installment'] if not prev_installment_df.empty and not pd.isna(prev_installment_df.iloc[0]['total_installment']) else 0
        except Exception as e:
            print(f"Previous installment query error: {e}")
            previous_installment = 0
        
        report_data = {
            'total_stand_value': formatted_stand_value,
            'stands_sold': formatted_stands_sold,
            'stands_available': formatted_stands_available,
            'stands_reserved': formatted_stands_reserved,
            'period_text': period_text
        }
        report_data_json = json.dumps(report_data)
        
        def calculate_change(current, previous):
            if previous == 0:
                if current == 0:
                    return 0, previous
                else:
                    return float('inf'), previous  # Return infinity for +∞%
            else:
                change = ((current - previous) / previous) * 100
                return change, previous
        
        # Calculate changes for each metric
        stand_value_change, stand_value_prev = calculate_change(current_stand_value, previous_stand_value)
        stands_sold_change, stands_sold_prev = calculate_change(current_stands_sold, previous_stands_sold)
        stands_available_change, stands_available_prev = calculate_change(current_stands_available, previous_stands_available)
        stands_reserved_change, stands_reserved_prev = calculate_change(current_stands_reserved, previous_stands_reserved)
        
        # Create indicators with appropriate period labels
        if time_filter == "daily":
            comparison_text = "vs Yesterday"
        elif time_filter == "weekly":
            comparison_text = "vs Prev 7 Days"
        else:
            comparison_text = f"vs {year-1}"
        
        stand_value_yoy = create_simple_yoy_indicator(stand_value_change, stand_value_prev, current_stand_value, comparison_text)
        stands_sold_yoy = create_simple_yoy_indicator(stands_sold_change, stands_sold_prev, current_stands_sold, comparison_text)
        stands_available_yoy = create_simple_yoy_indicator(stands_available_change, stands_available_prev, current_stands_available, comparison_text)
        stands_reserved_yoy = create_simple_yoy_indicator(stands_reserved_change, stands_reserved_prev, current_stands_reserved, comparison_text)
        
        return [formatted_stand_value, formatted_stands_sold, formatted_stands_available, 
            formatted_stands_reserved, 
            period_text, period_text, period_text, period_text,
            stand_value_yoy, stands_sold_yoy, stands_available_yoy, stands_reserved_yoy,
            report_data_json, stats]
        
    except Exception as e:
        print(f"Main callback error: {e}")
        
        # Return default values with simple indicators on error
        return ["$0", "0", "0", "0", 
            period_text, period_text, period_text, period_text,
            create_simple_yoy_indicator(0, 0, 0, period_text), 
            create_simple_yoy_indicator(0, 0, 0, period_text), 
            create_simple_yoy_indicator(0, 0, 0, period_text), 
            create_simple_yoy_indicator(0, 0, 0, period_text),
            create_simple_yoy_indicator(0, 0, 0, period_text),
            "{}", {}]
    finally:
        if engine:
            try:
                engine.dispose()
            except:
                pass


# Callback to update dashboard metrics from welcome page data
@callback(
    [Output('dashboard-total-stands', 'children'),
     Output('dashboard-total-value', 'children'),
     Output('dashboard-total-sqm', 'children'),
     Output('dashboard-stands-sold', 'children'),
     Output('dashboard-stands-remaining', 'children'),
     Output('dashboard-collections', 'children'),
     Output('dashboard-stands-progress', 'value'),
     Output('dashboard-stands-progress', 'label'),
     Output('dashboard-value-progress', 'value'),
     Output('dashboard-value-progress', 'label'),
     Output('dashboard-sqm-progress', 'value'),
     Output('dashboard-sqm-progress', 'label'),
     Output('dashboard-stands-sold-text', 'children'),
     Output('dashboard-total-stands-text', 'children'),
     Output('dashboard-stands-remaining-text', 'children'),
     Output('dashboard-collections-text', 'children'),
     Output('dashboard-total-value-text', 'children'),
     Output('dashboard-sold-sqm-text', 'children'),
     Output('dashboard-total-sqm-text', 'children')],
    Input('welcome-stats-store', 'data'),
    prevent_initial_call=False
)
def update_dashboard_metrics(stats_data):
    """Update dashboard metrics with all-time data from welcome page"""
    if not stats_data or isinstance(stats_data, dict) and not stats_data:
        return ["0", "$0", "0", "0", "0", "$0", 0, "0%", 0, "0%", 0, "0%", "0", "0", "0", "$0", "$0", "0", "0"]
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return ["0", "$0", "0", "0", "0", "$0", 0, "0%", 0, "0%", 0, "0%", "0", "0", "0", "$0", "$0", "0", "0"]
        
        # Query for all-time statistics
        query = """
        SELECT 
            COUNT(DISTINCT CASE WHEN available = 1 AND to_sale = 1 THEN stand_number END) AS available_stands,
            COUNT(DISTINCT CASE WHEN available = 1 AND to_sale = 0 THEN stand_number END) AS reserved_stands,
            COUNT(DISTINCT ca.stand_id) AS sold_stands,
            COALESCE(SUM(ca.stand_value), 0) AS total_value,
            COALESCE(SUM(CASE WHEN available = 1 AND to_sale = 1 THEN size ELSE 0 END), 0) AS available_sqm,
            COALESCE(SUM(CASE WHEN ca.stand_id IS NOT NULL THEN s.size ELSE 0 END), 0) AS sold_sqm
        FROM Stands s
        LEFT JOIN customer_accounts ca ON s.id = ca.stand_id AND ca.deleted = 0 AND ca.sale_type_id != 3
        """
        
        df = pd.read_sql(query, engine)
        
        if df.empty:
            return ["0", "$0", "0", "0", "0", "$0", 0, "0%", 0, "0%", 0, "0%", "0", "0", "0", "$0", "$0", "0", "0"]
        
        row = df.iloc[0]
        
        total_stands = row['available_stands'] + row['reserved_stands'] + row['sold_stands']
        total_sqm = row['available_sqm'] + row['sold_sqm']
        total_value = row['total_value']
        sold_stands = row['sold_stands']
        sold_sqm = row['sold_sqm']
        remaining_stands = row['available_stands'] + row['reserved_stands']
        
        # Query for collections
        collections_query = """
        SELECT COALESCE(SUM(amount), 0) AS total_collections
        FROM customer_account_invoices
        WHERE deleted = 0
        """
        collections_df = pd.read_sql(collections_query, engine)
        engine.dispose()
        
        total_collections = collections_df.iloc[0]['total_collections'] if not collections_df.empty else 0
        
        # Calculate percentages
        stands_percentage = (sold_stands / total_stands * 100) if total_stands > 0 else 0
        value_percentage = (total_collections / total_value * 100) if total_value > 0 else 0
        sqm_percentage = (sold_sqm / total_sqm * 100) if total_sqm > 0 else 0
        
        # Cap progress bar values at 100
        stands_progress_value = min(stands_percentage, 100)
        value_progress_value = min(value_percentage, 100)
        sqm_progress_value = min(sqm_percentage, 100)
        
        return [
            str(int(total_stands)),
            f"${total_value:,.0f}",
            str(int(total_sqm)),
            str(int(sold_stands)),
            str(int(remaining_stands)),
            f"${total_collections:,.0f}",
            stands_progress_value,
            f"{stands_percentage:.1f}%",
            value_progress_value,
            f"{value_percentage:.1f}%",
            sqm_progress_value,
            f"{sqm_percentage:.1f}%",
            str(int(sold_stands)),
            str(int(total_stands)),
            str(int(remaining_stands)),
            f"${total_collections:,.0f}",
            f"${total_value:,.0f}",
            str(int(sold_sqm)),
            str(int(total_sqm))
        ]
    except Exception as e:
        print(f"Error updating dashboard metrics: {e}")
        return ["0", "$0", "0", "0", "0", "$0", 0, "0%", 0, "0%", 0, "0%", "0", "0", "0", "$0", "$0", "0", "0"]
    finally:
        if engine:
            try:
                engine.dispose()
            except:
                pass


# Callback to update stands status chart
@callback(
    Output('stands-status-chart', 'figure'),
    Input('welcome-stats-store', 'data')
)
def update_stands_status_chart(stats_data):
    """Create pie chart of stands by status"""
    if not stats_data:
        return go.Figure()
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return go.Figure()
        
        query = """
        SELECT status, count FROM (
            SELECT 'Available' AS status, COUNT(stand_number) AS count
            FROM Stands 
            WHERE available = 1 AND to_sale = 1
            UNION ALL
            SELECT 'Reserved' AS status, COUNT(stand_number) AS count
            FROM Stands 
            WHERE available = 1 AND to_sale = 0
            UNION ALL
            SELECT 'Sold' AS status, COUNT(DISTINCT ca.stand_id) AS count
            FROM customer_accounts ca
            WHERE ca.deleted = 0 AND ca.sale_type_id != 3
        ) status_counts
        """
        
        df = pd.read_sql(query, engine)
        engine.dispose()
        
        if df.empty:
            return go.Figure()
        
        colors_map = {
            'Available': "#0EF6D3",
            'Reserved': "#067299",
            'Sold': "#1221f2",
            'Unknown': "#0cf8e0"
        }
        
        fig = go.Figure(data=[go.Pie(
            labels=df['status'],
            values=df['count'],
            hole=0.5,
            pull=[0.05] * len(df),
            marker=dict(colors=[colors_map.get(status, '#999') for status in df['status']]),
            textposition='outside',
            textinfo='percent'
        )])
        
        fig.update_layout(
            title_text="All Time Stands by Status",
            height=200,
            margin=dict(l=0, r=0, t=30, b=0),
            font=dict(size=10),
            showlegend=True,
            legend_title_text="Status"
        )
        
        return fig
    except Exception as e:
        print(f"Error creating stands status chart: {e}")
        return go.Figure()


# Callback to update square meters status chart
@callback(
    Output('sqm-status-chart', 'figure'),
    Input('welcome-stats-store', 'data')
)
def update_sqm_status_chart(stats_data):
    """Create pie chart of square meters by status"""
    if not stats_data:
        return go.Figure()
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return go.Figure()
        
        query = """
        SELECT status, total_sqm FROM (
            SELECT 'Available' AS status, COALESCE(SUM(size), 0) as total_sqm
            FROM Stands 
            WHERE available = 1 AND to_sale = 1
            UNION ALL
            SELECT 'Reserved' AS status, COALESCE(SUM(size), 0) as total_sqm
            FROM Stands 
            WHERE available = 1 AND to_sale = 0
            UNION ALL
            SELECT 'Sold' AS status, COALESCE(SUM(s.size), 0) as total_sqm
            FROM customer_accounts ca
            LEFT JOIN Stands s ON ca.stand_id = s.id
            WHERE ca.deleted = 0 AND ca.sale_type_id != 3
        ) status_counts
        """
        
        df = pd.read_sql(query, engine)
        engine.dispose()
        
        if df.empty:
            return go.Figure()
        
        colors_map = {
            'Available': "#0EF6D3",
            'Reserved': "#067299",
            'Sold': "#1221f2",
            'Unknown': '#0EF6D3'
        }
        
        fig = go.Figure(data=[go.Pie(
            labels=df['status'],
            values=df['total_sqm'],
            hole=0.5,
            pull=[0.05] * len(df),
            marker=dict(colors=[colors_map.get(status, '#999') for status in df['status']]),
            textposition='outside',
            textinfo='percent'
        )])
        
        fig.update_layout(
            title_text="All Time Square Meters by Status",
            height=200,
            margin=dict(l=0, r=0, t=30, b=0),
            font=dict(size=10),
            showlegend=True,
            legend_title_text="Status"
        )
        
        return fig
    except Exception as e:
        print(f"Error creating sqm status chart: {e}")
        return go.Figure()


# Callbacks for Project Composite Bar chart view toggles
@callback(
    [Output("project-composite-bar-bar-btn", "outline", allow_duplicate=True),
     Output("project-composite-bar-table-btn", "outline", allow_duplicate=True),
     Output("project-composite-bar-download-link", "style", allow_duplicate=True)],
    [Input("project-composite-bar-bar-btn", "n_clicks"),
     Input("project-composite-bar-table-btn", "n_clicks")],
    State("project-composite-bar-view-type", "data"),
    prevent_initial_call=True
)
def update_project_composite_buttons(bar_clicks, table_clicks, current_view):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        download_style = {"display": "none"} if current_view != "table" else {"display": "inline-block"}
        return [False, True, download_style]  # Bar is default
    
    if "bar" in triggered_id:
        return [False, True, {"display": "none"}]
    else:
        return [True, False, {"display": "inline-block"}]

@callback(
    Output("project-composite-bar-view-type", "data", allow_duplicate=True),
    [Input("project-composite-bar-bar-btn", "n_clicks"),
     Input("project-composite-bar-table-btn", "n_clicks")],
    prevent_initial_call=True
)
def update_project_composite_view_type(bar_clicks, table_clicks):
    triggered_id = ctx.triggered_id if ctx.triggered_id else None
    
    if triggered_id is None:
        return "bar"
    
    if "bar" in triggered_id:
        return "bar"
    else:
        return "table"

# Download callback for project composite bar
@callback(
    Output("project-composite-bar-download-link", "href", allow_duplicate=True),
    Input("project-composite-bar-table-data", "data"),
    prevent_initial_call=True
)
def update_project_composite_download_link(table_data):
    if not table_data:
        return ""
    try:
        df = pd.read_json(table_data, orient='split')
        return parse_contents(df)
    except:
        return ""

# Callback to render project composite bar content based on view type
@callback(
    [Output("project-composite-bar-content", "children", allow_duplicate=True),
     Output("project-composite-bar-table-data", "data", allow_duplicate=True)],
    [Input("project-composite-bar-view-type", "data"),
     Input('welcome-stats-store', 'data')],
    prevent_initial_call=True
)
def render_project_composite_bar_content(view_type, stats_data):
    table_data_store = ""
    
    # If view_type is None or stats_data is None, return loading state
    if not view_type:
        view_type = "bar"
    
    if not stats_data:
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
            "Loading data..."
        ], className="text-center p-3"), table_data_store]
    
    try:
        engine = get_user_db_engine()
        if not engine:
            return [html.Div([
                html.I(className="fas fa-exclamation-triangle me-2 text-warning"),
                "Connect to database to view data"
            ], className="text-center p-3"), table_data_store]

        query = """
        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            SUM(CASE WHEN s.available = 1 AND s.to_sale = 1 THEN 1 ELSE 0 END) AS available_stands,
            SUM(CASE WHEN s.available = 1 AND s.to_sale = 0 THEN 1 ELSE 0 END) AS reserved_stands,
            0 AS sold_stands
        FROM Stands s
        LEFT JOIN Projects p ON s.project_id = p.id
        GROUP BY p.name
        UNION ALL
        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            0 AS available_stands,
            0 AS reserved_stands,
            COUNT(DISTINCT ca.stand_id) AS sold_stands
        FROM customer_accounts ca
        LEFT JOIN Stands s ON ca.stand_id = s.id
        LEFT JOIN Projects p ON ca.project_id = p.id
        WHERE ca.deleted = 0 AND ca.sale_type_id != 3
        GROUP BY p.name
        """
        
        df = pd.read_sql(query, engine)
        engine.dispose()

        if df.empty:
            return [html.Div([
                html.I(className="fas fa-info-circle me-2 text-info"),
                "No project status data available"
            ], className="text-center p-3"), table_data_store]
        
        # Aggregate the results by project
        project_summary = df.groupby('project_name').agg({
            'available_stands': 'sum',
            'reserved_stands': 'sum',
            'sold_stands': 'sum'
        }).reset_index()

        if view_type == "table":
            # Format for table display
            table_df = project_summary.copy()
            table_df.columns = ['Project Name', 'Available', 'Reserved', 'Sold']
            table_data_store = table_df.to_json(orient='split')
            
            return [dash_table.DataTable(
                data=table_df.to_dict('records'),
                columns=[{"name": i, "id": i} for i in table_df.columns],
                style_table={'overflowX': 'auto'},
                style_cell={
                    'textAlign': 'left',
                    'padding': '10px',
                    'fontSize': '14px',
                    'minWidth': '100px'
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
                ],
                page_size=10
            ), table_data_store]
        else:
            # Bar chart view (default)
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=project_summary['project_name'],
                y=project_summary['available_stands'],
                name='Available',
                marker_color='#0EF6D3'
            ))
            fig.add_trace(go.Bar(
                x=project_summary['project_name'],
                y=project_summary['reserved_stands'],
                name='Reserved',
                marker_color='#067299'
            ))
            fig.add_trace(go.Bar(
                x=project_summary['project_name'],
                y=project_summary['sold_stands'],
                name='Sold',
                marker_color='#1221f2'
            ))

            fig.update_layout(
                xaxis_title='Project',
                yaxis_title='Number of Stands',
                barmode='group',
                hovermode='x unified',
                template='plotly_white',
                legend_title_text='Status',
                height=400,
                margin=dict(l=50, r=20, t=20, b=50)
            )

            return [dcc.Graph(figure=fig, config={'displayModeBar': False}), table_data_store]
            
    except Exception as e:
        print(f"Error in render_project_composite_bar_content: {e}")
        return [html.Div([
            html.I(className="fas fa-exclamation-triangle me-2 text-danger"),
            f"Error loading data: {str(e)}"
        ], className="text-center p-3"), table_data_store]
