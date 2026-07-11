import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, no_update, State, ctx, ALL, dash_table
from flask import session, url_for
import os
import json
import logging
from .reports import get_report_generator
import datetime
import dash
import hashlib
import secrets
import sys

from dateutil.relativedelta import relativedelta

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Simple layout without sidebar/appbar 
layout = html.Div([
    # Loading wrapper for main content 
    dcc.Loading(
        id="loading-main",
        type="default",
        style={"position": "fixed", "top": "10px", "left": "50%", "transform": "translateX(-50%)", "zIndex": "9999"},
        children=[
            html.Div([
                # Report generation layout 
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardHeader([
                                html.I(className="fas fa-file-pdf me-2"),
                                "Generate New Report"
                            ], className="fw-bold"),
                            dbc.CardBody([
                                dbc.Form([
                                    dbc.Row([
                                        dbc.Col([
                                            dbc.Label("Report Category", className="fw-bold"),
                                            dcc.Dropdown(
                                                id="report-category-dropdown",
                                                options=[
                                                    {"label": "All Reports (Combined)", "value": "combined"},
                                                    {"label": "Sales Performance", "value": "sales"},
                                                    {"label": "Stands Inventory", "value": "stands"},
                                                    {"label": "Customer Accounts", "value": "customer"},
                                                    {"label": "Agent Performance", "value": "agent"},
                                                    {"label": "Cancellations", "value": "cancellations"},
                                                    {"label": "Collections", "value": "collections"},
                                                    {"label": "Timeline-Based Reports", "value": "timeline"},
                                                    {"label": "Developed Stands Analysis", "value": "developed_stands"},
                                                    {"label": "Ageing Summary", "value": "ageing_summary"},
                                                    {"label": "Debtors Reports", "value": "debtors"},
                                                    {"label": "Debtors Summary", "value": "debtors_summary"}
                                                ],
                                                
                                                value="combined",
                                                className="mb-3"
                                            ),
                                        ], width=12, md=4),
                                        
                                        dbc.Col([
                                            dbc.Label("Report Type", className="fw-bold"),
                                            dcc.Dropdown(
                                                id="report-type-dropdown",
                                                options=[
                                                    {"label": "Daily", "value": "daily"},
                                                    {"label": "Weekly", "value": "weekly"},
                                                    {"label": "Monthly", "value": "monthly"},
                                                    {"label": "Yearly", "value": "yearly"},
                                                    {"label": "Custom Range", "value": "custom"}
                                                ],
                                                value="weekly",
                                                className="mb-3"
                                            ),
                                        ], width=12, md=3),
                                        
                                        dbc.Col([
                                            dbc.Label("Phase Grouping", className="fw-bold"),
                                            dcc.Dropdown(
                                                id="report-phase-grouping-dropdown",
                                                options=[
                                                    {"label": "Class Category", "value": "class_category"},
                                                    {"label": "General Plan", "value": "general_plan"}
                                                ],
                                                value="class_category",
                                                className="mb-3"
                                            ),
                                        ], width=12, md=1),
                                        
                                        dbc.Col([
                                            dbc.Label("Start Date", className="fw-bold"),
                                            dcc.DatePickerSingle(
                                                id="report-start-date",
                                                date=datetime.date.today() - datetime.timedelta(days=7),
                                                className="mb-3 w-100"
                                            ),
                                        ], width=12, md=2),
                                        
                                        dbc.Col([
                                            dbc.Label("End Date", className="fw-bold"),
                                            dcc.DatePickerSingle(
                                                id="report-end-date",
                                                date=datetime.date.today(),
                                                className="mb-3 w-100"
                                            ),
                                        ], width=12, md=2),
                                    ]),
                                    
                                    # Timeline-specific filters (hidden by default)
                                    dbc.Row([
                                        dbc.Col([
                                            dbc.Label("Year", className="fw-bold"),
                                            dcc.Dropdown(
                                                id="timeline-year-dropdown",
                                                options=[],
                                                value=None,
                                                className="mb-3"
                                            ),
                                        ], width=12, md=3, id="timeline-year-filter", style={"display": "none"}),
                                        
                                        dbc.Col([
                                            dbc.Label("Month", className="fw-bold"),
                                            dcc.Dropdown(
                                                id="timeline-month-dropdown",
                                                options=[],
                                                value=None,
                                                className="mb-3"
                                            ),
                                        ], width=12, md=3, id="timeline-month-filter", style={"display": "none"}),
                                        
                                        dbc.Col([
                                            dbc.Label("Week", className="fw-bold"),
                                            dcc.Dropdown(
                                                id="timeline-week-dropdown",
                                                options=[],
                                                value=None,
                                                className="mb-3"
                                            ),
                                        ], width=12, md=3, id="timeline-week-filter", style={"display": "none"}),
                                        
                                        dbc.Col([
                                            dbc.Label("Day (Optional)", className="fw-bold"),
                                            dcc.DatePickerSingle(
                                                id="timeline-day-picker",
                                                className="mb-3 w-100"
                                            ),
                                        ], width=12, md=3, id="timeline-day-filter", style={"display": "none"}),
                                    ]),
                                    
                                    dbc.Row([
                                        dbc.Col([
                                            dbc.Button([
                                                html.I(className="fas fa-file-pdf me-2"),
                                                "Generate Report"
                                            ], id="generate-custom-report-btn", color="success", size="lg", className="w-100 mb-2"),
                                        ], width=12, md=4),
                                        dbc.Col([
                                            dbc.Button([
                                                html.I(className="fas fa-sync me-2"),
                                                "Refresh Reports"
                                            ], id="refresh-reports-btn", color="primary", size="lg", className="w-100 mb-2"),
                                        ], width=12, md=4),
                                        # (Ageing summary is generated via the Report Category dropdown now)
                                    ], className="mt-3"),
                                ])
                            ],style={"minHeight": "390px", "paddingBottom": "20px", "borderRadius": "0px"})
                        ], className="shadow-lg mb-4"),
                    ], width=12)
                ]),
                
                # Status messages
                html.Div(id="generate-report-status", className="mb-3"),

                # Ageing summary is available via the Report Category -> Ageing Summary option
                
                # Filter area
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardHeader([
                                html.I(className="fas fa-filter me-2"),
                                "Filter Reports"
                            ], className="fw-bold"),
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        dbc.Label("Search Reports", className="fw-bold"),
                                        dbc.Input(
                                            id="reports-search-input",
                                            type="text",
                                            placeholder="Search by filename or report type...",
                                            className="mb-2"
                                        ),
                                    ], width=12, md=4),
                                    dbc.Col([
                                        dbc.Label("Report Type Filter", className="fw-bold"),
                                        dcc.Dropdown(
                                            id="reports-type-filter",
                                            options=[
                                                {"label": "All Types", "value": "all"},
                                                {"label": "Daily", "value": "daily"},
                                                {"label": "Weekly", "value": "weekly"},
                                                {"label": "Monthly", "value": "monthly"},
                                                {"label": "Yearly", "value": "yearly"},
                                                {"label": "Custom", "value": "custom"}
                                            ],
                                            value="all",
                                            className="mb-2"
                                        ),
                                    ], width=12, md=3),
                                    dbc.Col([
                                        dbc.Label("Report Category", className="fw-bold"),
                                        dcc.Dropdown(
                                            id="reports-category-filter",
                                            options=[
                                                {"label": "All Categories", "value": "all"},
                                                {"label": "Combined Reports", "value": "combined"},
                                                {"label": "Sales Reports", "value": "sales"},
                                                {"label": "Stands Reports", "value": "stands"},
                                                {"label": "Customer Reports", "value": "customer"},
                                                {"label": "Agent Reports", "value": "agent"},
                                                {"label": "Cancellations Reports", "value": "cancellations"},
                                                {"label": "Collections Reports", "value": "collections"}
                                            ],
                                            value="all",
                                            className="mb-2"
                                        ),
                                    ], width=12, md=3),
                                    dbc.Col([
                                        dbc.Label("Date Range", className="fw-bold"),
                                        dcc.DatePickerRange(
                                            id="reports-date-range",
                                            start_date=datetime.date.today() - datetime.timedelta(days=30),
                                            end_date=datetime.date.today(),
                                            className="mb-2 w-100"
                                        ),
                                    ], width=12, md=2),
                                ]),
                                dbc.Row([
                                    dbc.Col([
                                        dbc.Button([
                                            html.I(className="fas fa-times-circle me-2"),
                                            "Clear Filters"
                                        ], id="clear-filters-btn", color="secondary", size="sm"),
                                    ], width="auto", className="ms-auto"),
                                ], className="mt-2"),
                            ],style={"minHeight": "390px", "paddingBottom": "20px","borderRadius": "0px"})
                        ], className="shadow-sm mb-4"),
                    ], width=12)
                ]),
                
                # Shareable link modal
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle([
                        html.I(className="fas fa-link me-2"),
                        "Shareable Link"
                    ])),
                    dbc.ModalBody([
                        html.Div([
                            html.P("Copy this link to share the report:", className="mb-2"),
                            html.Div([
                                dbc.Input(
                                    id="shareable-link-input",
                                    type="text",
                                    readonly=True,
                                    className="mb-2"
                                ),
                                dbc.Button([
                                    html.I(className="fas fa-copy me-1"),
                                    "Copy Link"
                                ], id="copy-link-btn", color="primary", size="sm"),
                            ], className="input-group"),
                            html.Div(id="copy-link-status", className="mt-2"),
                            html.Small("Note: This link will expire after 7 days.", className="text-muted")
                        ])
                    ]),
                    dbc.ModalFooter([
                        dbc.Button("Close", id="close-share-modal-btn", color="secondary"),
                    ])
                ], id="share-modal", centered=True),
                
                # Deleting report confirmation Modal
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle([
                        html.I(className="fas fa-trash-alt me-2"),
                        "Confirm Delete"
                    ])),
                    dbc.ModalBody([
                        html.Div(id="delete-modal-content"),
                        html.P("This action cannot be undone.", className="text-danger fw-bold mt-2"),
                    ]),
                    dbc.ModalFooter([
                        dbc.Button([
                            html.I(className="fas fa-trash-alt me-2"),
                            "Delete Report"
                        ], id="confirm-delete-btn", color="danger"),
                        dbc.Button("Cancel", id="cancel-delete-btn", color="secondary"),
                    ])
                ], id="delete-modal", centered=True),
                
                # Preview modal
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle([
                        html.I(className="fas fa-file-pdf me-2"),
                        html.Span(id="preview-modal-title", children="Report Preview")
                    ]), close_button=True),
                    dbc.ModalBody([
                        html.Div(id="report-preview-content", children=[
                            html.P("Select a report to preview", className="text-muted text-center")
                        ], style={"minHeight": "500px"})
                    ]),
                    dbc.ModalFooter([
                        html.Div([
                            dbc.Button("Close", id="preview-close-btn", color="secondary"),
                        ], className="w-100 text-end")
                    ])
                ], id="preview-modal", size="xl", backdrop="static", fullscreen=True),
                
                # Email modal
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle([
                        html.I(className="fas fa-envelope me-2"),
                        "Send Report via Email"
                    ])),
                    dbc.ModalBody([
                        html.Div([
                            dbc.Label("Recipient Email(s)", className="fw-bold"),
                            dbc.Input(
                                id="email-recipient-input",
                                type="text",
                                placeholder="Enter email addresses (comma separated)",
                                className="mb-3"
                            ),
                            dbc.Label("Subject", className="fw-bold"),
                            dbc.Input(
                                id="email-subject-input",
                                type="text",
                                placeholder="Enter email subject",
                                className="mb-3"
                            ),
                            dbc.Label("Message", className="fw-bold"),
                            dbc.Textarea(
                                id="email-message-input",
                                placeholder="Enter your message...",
                                className="mb-3",
                                style={"height": "100px"}
                            ),
                            html.Div(id="email-modal-status"),
                        ])
                    ]),
                    dbc.ModalFooter([
                        dbc.Button([
                            html.I(className="fas fa-paper-plane me-2"),
                            "Send Email"
                        ], id="send-email-btn", color="primary"),
                        dbc.Button("Cancel", id="cancel-email-btn", color="secondary"),
                    ])
                ], id="email-modal", centered=True),
                
             # Automated Report Generation Section
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardHeader([
                                html.I(className="fas fa-clock me-2"),
                                "Automated Report Generation"
                            ], className="fw-bold"),
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.P([
                                            html.I(className="fas fa-info-circle me-2", style={"color": "#0D70E1"}),
                                            "Set up automatic report generation and emailing at scheduled times."
                                        ], className="small text-muted mb-3"),
                                        dbc.Button([
                                            html.I(className="fas fa-cogs me-2"),
                                            "Manage Automations"
                                        ], id="manage-automations-btn", color="info", outline=True, className="me-2"),
                                        dbc.Button([
                                            html.I(className="fas fa-sync-alt me-2"),
                                            "Refresh Status"
                                        ], id="refresh-automation-status-btn", color="secondary", outline=True),
                                    ], width=12, md=6),
                                    dbc.Col([
                                        html.Div(id="automation-status-display", className="text-end")
                                    ], width=12, md=6),
                                ]),
                                html.Hr(),
                                html.Div(id="active-automations-list")
                            ])
                        ], className="shadow-sm")
                    ], width=12)
                ], className="mb-4"),
                
                # Modal to link to Settings page
                dbc.Modal([
                    dbc.ModalHeader(dbc.ModalTitle([
                        html.I(className="fas fa-cogs me-2"),
                        "Manage Automated Report Generation"
                    ])),
                    dbc.ModalBody([
                        html.Div([
                            html.P("Configure automated report generation and emailing in the System Settings page.", className="lead"),
                            html.P("From there you can:", className="fw-bold"),
                            html.Ul([
                                html.Li("Set up automatic report generation schedules"),
                                html.Li("Configure report frequency (daily, weekly, monthly)"),
                                html.Li("Choose report types and recipients"),
                                html.Li("Enable or disable automations"),
                                html.Li("Track next scheduled send times")
                            ]),
                            html.Hr(),
                            html.P([
                                "The system will automatically generate and send reports at the scheduled times. ",
                                html.Strong("If the system is offline at a scheduled time, "),
                                "reports will be automatically generated and sent when the system comes back online."
                            ], className="text-info"),
                        ])
                    ]),
                    dbc.ModalFooter([
                        dbc.Button([
                            html.I(className="fas fa-external-link-alt me-2"),
                            "Go to Settings"
                        ], id="go-to-settings-btn", color="primary", href="/settings"),
                        dbc.Button("Close", id="close-manage-automations-btn", color="secondary"),
                    ])
                ], id="manage-automations-modal", centered=True, size="lg"),
                
                # Reports list section
                dbc.Row([
                    dbc.Col([
                        dbc.Card([
                            dbc.CardHeader([
                                html.I(className="fas fa-history me-2"),
                                "Generated Reports"
                            ], className="fw-bold"),
                            dbc.CardBody([
                                # Bulk actions bar (initially hidden)
                                html.Div([
                                    dbc.Row([
                                        dbc.Col([
                                            html.Span(id="bulk-selection-count", className="text-muted small")
                                        ], width="auto"),
                                        dbc.Col([
                                            dbc.ButtonGroup([
                                                dbc.Button([
                                                    html.I(className="fas fa-trash me-1"),
                                                    "Delete Selected"
                                                ], id="bulk-delete-btn", color="danger", size="sm", outline=True),
                                                dbc.Button([
                                                    html.I(className="fas fa-envelope me-1"),
                                                    "Email Selected"
                                                ], id="bulk-email-btn", color="warning", size="sm", outline=True),
                                                dbc.Button([
                                                    html.I(className="fas fa-times me-1"),
                                                    "Clear Selection"
                                                ], id="clear-selection-btn", color="secondary", size="sm", outline=True),
                                            ], size="sm")
                                        ], width="auto", className="ms-auto"),
                                    ], className="align-items-center")
                                ], id="bulk-actions-bar", style={"display": "none", "paddingBottom": "15px", "borderBottom": "1px solid #dee2e6", "marginBottom": "15px"}),
                                
                                # Reports table
                                html.Div(id="reports-table-container", style={"minHeight": "400px"}),
                            ])
                        ], className="shadow-sm")
                    ], width=12)
                ], className="mb-4"),
            ])
        ]
    ),
    
    #LOADING OVERLAY 
    html.Div(
        id="full-screen-loading",
        children=[
            html.Div([
                html.Div(className="spinner-border text-primary", style={"width": "20rem", "height": "10rem"}),
                html.H4("Loading Reports...", className="mt-3 text-white"),
                html.P("Please wait while we process your request", className="text-white")
            ], className="d-flex flex-column align-items-center justify-content-center", 
            style={"height": "100vh", "backgroundColor": "rgba(0,0,0,0.7)"})
        ],
        style={
            "position": "fixed",
            "top": 0,
            "left": 0,
            "width": "100%",
            "height": "100%",
            "zIndex": 9999,
            "display": "none"
        }
    ),
    
    # Hidden divs to store current filenames
    html.Div(id="current-delete-filename", style={"display": "none"}),
    html.Div(id="current-preview-filename", style={"display": "none"}),
    html.Div(id="current-email-filename", style={"display": "none"}),
    html.Div(id="current-share-filename", style={"display": "none"}),
    # Store to track which button was clicked
    dcc.Store(id="triggered-button-store", data=None),
    # Store for bulk selected reports
    dcc.Store(id="selected-reports-store", data=[]),
], className="g-0")


def get_file_size_display(filename):
    """Get human-readable file size for a report file"""
    try:
        generator = get_report_generator()
        if generator:
            filepath = os.path.join(generator.reports_dir, filename)
            if os.path.exists(filepath):
                size_bytes = os.path.getsize(filepath)
                # Convert to human-readable format
                for unit in ['B', 'KB', 'MB', 'GB']:
                    if size_bytes < 1024.0:
                        return f"{size_bytes:.1f} {unit}"
                    size_bytes /= 1024.0
                return f"{size_bytes:.1f} TB"
    except Exception as e:
        logger.warning(f"Could not get file size for {filename}: {e}")
    return "N/A"


def generate_reports_table(reports, search_term="", report_type_filter="all", 
                          report_category_filter="all", start_date=None, end_date=None):
    """Generate the reports table with filtering"""
    if not reports:
        return dbc.Alert("No reports found.", color="info")
    
    # filters application
    filtered_reports = []
    for report in reports:
        try:
            # Parse dates safely using fromisoformat (Python ≥3.7)
            generated_date_str = report['date'].split()[0]  # e.g., "2023-10-05 14:30:22"
            generated_date = datetime.date.fromisoformat(generated_date_str)
            
            report_start_date = datetime.date.fromisoformat(report['start_date'])
            report_end_date = datetime.date.fromisoformat(report['end_date'])
            
            # Search filter
            if search_term:
                search_lower = search_term.lower()
                if (search_lower not in report['filename'].lower() and 
                    search_lower not in report['report_type'].lower()):
                    continue
            
            # Type filter
            if report_type_filter != "all" and report['report_type'] != report_type_filter:
                continue
            
            # Category filter
            report_category = report.get('report_category', 'combined')
            if report_category_filter != "all":
                if report_category_filter == "combined" and report_category != "combined":
                    continue
                elif report_category_filter != "combined" and report_category != report_category_filter:
                    continue
            
            # Date range filter (filter by generated date)
            if start_date and end_date:
                if not (start_date <= generated_date <= end_date):
                    continue
            
            filtered_reports.append(report)
        except Exception as e:
            logger.warning(f"Error processing report {report.get('filename', 'unknown')}: {e}")
            continue
    
    if not filtered_reports:
        return dbc.Alert([
            html.I(className="fas fa-info-circle me-2"),
            "No reports match the current filters."
        ], color="info")
    
    # organizing reports by generated date (latest first) - robust sorting with error handling
    def get_sort_key(report):
        try:
            date_str = report['date'].split()[0] if isinstance(report['date'], str) else str(report['date']).split()[0]
            return datetime.date.fromisoformat(date_str)
        except (ValueError, IndexError, AttributeError, TypeError):
            # Fallback to epoch if date parsing fails
            logger.warning(f"Could not parse date for report {report.get('filename', 'unknown')}: {report.get('date')}")
            return datetime.date.min
    
    sorted_reports = sorted(filtered_reports, key=get_sort_key, reverse=True)
    
    # table header with sort indicator and select all checkbox
    table_header = [
        html.Thead([
            html.Tr([
                html.Th([
                    dcc.Checklist(
                        id="select-all-reports-checkbox",
                        options=[{"label": "", "value": "all"}],
                        value=[],
                        inline=True,
                        style={"marginBottom": "0px"}
                    )
                ], style={"width": "3%", "textAlign": "center"}),
                html.Th("Report Name", style={"width": "21%"}),
                html.Th("Type", style={"width": "8%"}),
                html.Th("Category", style={"width": "10%"}),
                html.Th("Period", style={"width": "17%"}),
                html.Th([
                    html.I(className="fas fa-arrow-down me-1", style={"color": "#0D70E1", "fontSize": "0.85em"}),
                    "Generated Date"
                ], style={"width": "12%"}, title="Sorted by date (newest first)"),
                html.Th("File Size", style={"width": "10%"}),
                html.Th("Actions", style={"width": "19%"})
            ])
        ])
    ]
    
    # table rows
    rows = []
    for report in sorted_reports:
        try:
            generated_date_str = report['date'].split()[0]
            generated_date = datetime.date.fromisoformat(generated_date_str)
            start_date_parsed = datetime.date.fromisoformat(report['start_date'])
            end_date_parsed = datetime.date.fromisoformat(report['end_date'])
            
            # Determine report category for display
            report_category = report.get('report_category', 'combined')
            category_display = {
                'sales': 'Sales',
                'stands': 'Stands',
                'customer': 'Customer',
                'agent': 'Agent',
                'combined': 'Combined'
            }.get(report_category, 'Combined')
            
            row = html.Tr([
                html.Td([
                    dcc.Checklist(
                        id={"type": "report-checkbox", "index": report['filename']},
                        options=[{"label": "", "value": report['filename']}],
                        value=[],
                        inline=True,
                        style={"marginBottom": "0px"}
                    )
                ], style={"textAlign": "center"}),
                html.Td(html.Strong(report['filename'])),
                html.Td(report['report_type'].title(), className="text-center"),
                html.Td(category_display, className="text-center"),
                html.Td(f"{start_date_parsed.strftime('%Y-%m-%d')} to {end_date_parsed.strftime('%Y-%m-%d')}"),
                html.Td(generated_date.strftime('%Y-%m-%d'), className="text-center"),
                html.Td([
                    html.I(className="fas fa-file-pdf me-1", style={"fontSize": "0.9em"}),
                    get_file_size_display(report['filename'])
                ], className="text-center", style={"fontSize": "0.9em"}),
                html.Td([
                    dbc.ButtonGroup([
                        dbc.Button([
                            html.I(className="fas fa-eye me-1"),
                        ], 
                        id={"type": "preview-report", "index": report['filename']},
                        size="sm",
                        color="primary",
                        title="Preview"),
                        dbc.Button([
                            html.I(className="fas fa-link me-1"),
                        ], 
                        id={"type": "share-report", "index": report['filename']},
                        size="sm",
                        color="info",
                        title="Shareable Link"),
                        dbc.Button([
                            html.I(className="fas fa-envelope me-1"),
                        ], 
                        id={"type": "email-report", "index": report['filename']},
                        size="sm",
                        color="warning",
                        title="Send via Email"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-1"),
                        ], 
                        id={"type": "delete-report", "index": report['filename']},
                        size="sm",
                        color="danger",
                        title="Delete")
                    ], size="sm")
                ])
            ])
            rows.append(row)
        except Exception as e:
            logger.warning(f"Error building row for report {report.get('filename', 'unknown')}: {e}")
            continue
    
    if not rows:
        return dbc.Alert("No valid reports found.", color="warning")
    
    table_body = [html.Tbody(rows)]
    table = dbc.Table(table_header + table_body, bordered=True, hover=True, responsive=True, striped=True)
    
    return table


@callback(
    Output("reports-table-container", "children"),
    [Input("refresh-reports-btn", "n_clicks"),
     Input("reports-search-input", "value"),
     Input("reports-type-filter", "value"),
     Input("reports-category-filter", "value"),
     Input("reports-date-range", "start_date"),
     Input("reports-date-range", "end_date")],
    prevent_initial_call=False
)
def refresh_reports(n_clicks, search_term, report_type_filter, report_category_filter, 
                   start_date_str, end_date_str):
    """Refresh and display reports with filtering - default sorted by date (newest first)"""
    try:
        # Parse date strings to date objects safely
        start_date = None
        end_date = None
        if start_date_str:
            start_date = datetime.date.fromisoformat(start_date_str)
        if end_date_str:
            end_date = datetime.date.fromisoformat(end_date_str)
        
        generator = get_report_generator()
        if not generator and session.get('db_connection_string'):
            from .reports import initialize_report_generator
            generator = initialize_report_generator(session['db_connection_string'])
        
        if generator:
            reports = generator.get_generated_reports()
            # Reports are automatically sorted by date (newest first) in generate_reports_table
            return generate_reports_table(reports, search_term, report_type_filter, 
                                        report_category_filter, start_date, end_date)
        else:
            return dbc.Alert("Reports system not initialized. Please connect to database first.", color="warning")
    except Exception as e:
        logger.error(f"Error in refresh_reports: {e}")
        return dbc.Alert(f"Error loading reports: {str(e)}", color="danger")


# Callback to clear filters
@callback(
    [Output("reports-search-input", "value"),
     Output("reports-type-filter", "value"),
     Output("reports-category-filter", "value"),
     Output("reports-date-range", "start_date"),
     Output("reports-date-range", "end_date")],
    Input("clear-filters-btn", "n_clicks"),
    prevent_initial_call=True
)
def clear_filters(n_clicks):
    """Clear all filters"""
    return "", "all", "all", datetime.date.today() - datetime.timedelta(days=30), datetime.date.today()


# Callback to update date pickers based on report type
@callback(
    [Output("report-start-date", "date"),
     Output("report-end-date", "date")],
    Input("report-type-dropdown", "value"),
    prevent_initial_call=False
)
def update_date_range(report_type):
    end_date = datetime.date.today()
    
    if report_type == "daily":
        start_date = end_date
    elif report_type == "weekly":
        start_date = end_date - datetime.timedelta(days=7)
    elif report_type == "monthly":
        start_date = end_date - relativedelta(months=1)
    elif report_type == "yearly":
        start_date = end_date - relativedelta(years=1)
    else:  # custom
        start_date = end_date - datetime.timedelta(days=7)
    
    return start_date, end_date


# Callback to show/hide timeline filters based on report category
@callback(
    [Output("timeline-year-filter", "style"),
     Output("timeline-month-filter", "style"),
     Output("timeline-week-filter", "style"),
     Output("timeline-day-filter", "style"),
     Output("timeline-year-dropdown", "options"),
     Output("timeline-month-dropdown", "options", allow_duplicate=True),
     Output("timeline-week-dropdown", "options", allow_duplicate=True)],
    [Input("report-category-dropdown", "value"),
     Input("report-type-dropdown", "value")],
    prevent_initial_call=True
)
def update_timeline_filters(category, report_type):
    """Update timeline filter visibility and options based on category and type"""
    
    # Hide all filters by default
    year_style = {"display": "none"}
    month_style = {"display": "none"}
    week_style = {"display": "none"}
    day_style = {"display": "none"}
    
    year_options = []
    month_options = []
    week_options = []
    
    if category == "timeline":
        # Show appropriate filters based on report type
        if report_type == "yearly":
            # No additional filters needed for yearly
            pass
        elif report_type == "monthly":
            year_style = {"display": "block"}
            # Get available years from database
            try:
                generator = get_report_generator()
                if generator:
                    years_df = generator.get_timeline_yearly_data()
                    if not years_df.empty:
                        year_options = [
                            {"label": str(int(year)), "value": int(year)}
                            for year in sorted(years_df['year'].unique(), reverse=True)
                        ]
            except Exception as e:
                logger.warning(f"Error getting years for timeline filter: {e}")
        
        elif report_type == "weekly":
            year_style = {"display": "block"}
            month_style = {"display": "block"}
            # Get available years
            try:
                generator = get_report_generator()
                if generator:
                    years_df = generator.get_timeline_yearly_data()
                    if not years_df.empty:
                        year_options = [
                            {"label": str(int(year)), "value": int(year)}
                            for year in sorted(years_df['year'].unique(), reverse=True)
                        ]
                        # Get months for first available year
                        first_year = int(sorted(years_df['year'].unique(), reverse=True)[0])
                        months_df = generator.get_timeline_monthly_data(first_year)
                        if not months_df.empty:
                            month_options = [
                                {"label": row['month_name'], "value": int(row['month'])}
                                for _, row in months_df.iterrows()
                            ]
            except Exception as e:
                logger.warning(f"Error getting timeline filters: {e}")
        
        elif report_type == "daily":
            year_style = {"display": "block"}
            month_style = {"display": "block"}
            day_style = {"display": "block"}
            # Similar to weekly but also show day picker
            try:
                generator = get_report_generator()
                if generator:
                    years_df = generator.get_timeline_yearly_data()
                    if not years_df.empty:
                        year_options = [
                            {"label": str(int(year)), "value": int(year)}
                            for year in sorted(years_df['year'].unique(), reverse=True)
                        ]
                        first_year = int(sorted(years_df['year'].unique(), reverse=True)[0])
                        months_df = generator.get_timeline_monthly_data(first_year)
                        if not months_df.empty:
                            month_options = [
                                {"label": row['month_name'], "value": int(row['month'])}
                                for _, row in months_df.iterrows()
                            ]
            except Exception as e:
                logger.warning(f"Error getting timeline filters: {e}")
    
    return year_style, month_style, week_style, day_style, year_options, month_options, week_options


# Callback to update month options when year changes
@callback(
    [Output("timeline-month-dropdown", "options", allow_duplicate=True),
     Output("timeline-month-dropdown", "value", allow_duplicate=True)],
    Input("timeline-year-dropdown", "value"),
    prevent_initial_call=True
)
def update_timeline_months(selected_year):
    """Update available months when year selection changes"""
    if not selected_year:
        return [], None
    
    try:
        generator = get_report_generator()
        if generator:
            months_df = generator.get_timeline_monthly_data(selected_year)
            if not months_df.empty:
                month_options = [
                    {"label": row['month_name'], "value": int(row['month'])}
                    for _, row in months_df.iterrows()
                ]
                return month_options, month_options[0]['value'] if month_options else None
    except Exception as e:
        logger.warning(f"Error updating timeline months: {e}")
    
    return [], None


# Callback to update week options when month changes
@callback(
    [Output("timeline-week-dropdown", "options", allow_duplicate=True),
     Output("timeline-week-dropdown", "value", allow_duplicate=True)],
    [Input("timeline-year-dropdown", "value"),
     Input("timeline-month-dropdown", "value")],
    prevent_initial_call=True
)
def update_timeline_weeks(selected_year, selected_month):
    """Update available weeks when month selection changes"""
    if not selected_year or not selected_month:
        return [], None
    
    try:
        generator = get_report_generator()
        if generator:
            weeks_df = generator.get_timeline_weekly_data(selected_year, selected_month)
            if not weeks_df.empty:
                week_options = [
                    {"label": f"Week {int(row['week_number'])}", "value": int(row['week_number'])}
                    for _, row in weeks_df.iterrows()
                ]
                return week_options, week_options[0]['value'] if week_options else None
    except Exception as e:
        logger.warning(f"Error updating timeline weeks: {e}")
    
    return [], None


@callback(
    [Output("generate-report-status", "children", allow_duplicate=True),
     Output("reports-table-container", "children", allow_duplicate=True)],
    Input("generate-custom-report-btn", "n_clicks"),
    [State("report-category-dropdown", "value"),
     State("report-type-dropdown", "value"),
     State("report-start-date", "date"),
     State("report-end-date", "date"),
     State("timeline-year-dropdown", "value"),
     State("timeline-month-dropdown", "value"),
     State("timeline-week-dropdown", "value"),
     State("timeline-day-picker", "date"),
     State("report-phase-grouping-dropdown", "value")],
    prevent_initial_call=True
)
def generate_custom_report(n_clicks, report_category, report_type, start_date_str, end_date_str, 
                          timeline_year, timeline_month, timeline_week, timeline_day, phase_grouping):
    """Generate a report for custom date range with specified category"""
    if n_clicks is None:
        return no_update, no_update
    
    try:
        # Compute date range first (independent of generator availability)
        if report_category == "timeline":
            if report_type == "yearly":
                start_date = datetime.date(datetime.date.today().year, 1, 1)
                end_date = datetime.date(datetime.date.today().year, 12, 31)
            elif report_type == "monthly":
                if not timeline_year:
                    return dbc.Toast([
                        html.I(className="fas fa-exclamation-triangle me-2"),
                        "Please select a year for monthly timeline report."
                    ], header="Missing Year", icon="warning", is_open=True, dismissable=True, duration=4000,
                    style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update
                start_date = datetime.date(timeline_year, 1, 1)
                end_date = datetime.date(timeline_year, 12, 31)
            elif report_type == "weekly":
                if not timeline_year or not timeline_month:
                    return dbc.Toast([
                        html.I(className="fas fa-exclamation-triangle me-2"),
                        "Please select year and month for weekly timeline report."
                    ], header="Missing Filters", icon="warning", is_open=True, dismissable=True, duration=4000,
                    style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update
                start_date = datetime.date(timeline_year, timeline_month, 1)
                from dateutil.relativedelta import relativedelta
                end_date = start_date + relativedelta(months=1) - datetime.timedelta(days=1)
            elif report_type == "daily":
                if not timeline_year or not timeline_month:
                    return dbc.Toast([
                        html.I(className="fas fa-exclamation-triangle me-2"),
                        "Please select year and month for daily timeline report."
                    ], header="Missing Filters", icon="warning", is_open=True, dismissable=True, duration=4000,
                    style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update
                start_date = datetime.date(timeline_year, timeline_month, 1)
                from dateutil.relativedelta import relativedelta
                end_date = start_date + relativedelta(months=1) - datetime.timedelta(days=1)
            else:
                start_date = datetime.date.fromisoformat(start_date_str)
                end_date = datetime.date.fromisoformat(end_date_str)
        else:
            # Standard date range for non-timeline reports
            start_date = datetime.date.fromisoformat(start_date_str)
            end_date = datetime.date.fromisoformat(end_date_str)

        # Validate date range
        if start_date > end_date:
            return dbc.Toast([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Start date cannot be after end date."
            ], header="Invalid Dates", icon="danger", is_open=True, dismissable=True, duration=4000,
            style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update
        
        # Limit date range
        if (end_date - start_date).days > 365:
            return dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Maximum date range is 365 days."
            ], color="warning"), no_update
        
        generator = get_report_generator()
        if not generator and session.get('db_connection_string'):
            from .reports import initialize_report_generator
            generator = initialize_report_generator(session['db_connection_string'])
        
        if generator:
            # Generate report with category and phase grouping specifications
            filepath = generator.generate_pdf_report(start_date, end_date, report_type, report_category, phase_grouping)
            
            if filepath:
                filename = os.path.basename(filepath)
                # Fetch updated reports list to display the newly generated report
                reports = generator.get_generated_reports()
                toast = dbc.Toast([
                    html.I(className="fas fa-check-circle me-2"),
                    f"Report generated successfully: {filename}"
                ], header="Report Generated", icon="success", is_open=True, dismissable=True, duration=4000,
                style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                return toast, generate_reports_table(reports)
            else:
                toast = dbc.Toast([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Failed to generate report. Please check the logs."
                ], header="Generation Failed", icon="danger", is_open=True, dismissable=True, duration=5000,
                style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                return toast, no_update
        else:
            toast = dbc.Toast([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Reports system not initialized. Please connect to database first."
            ], header="Not Ready", icon="danger", is_open=True, dismissable=True, duration=5000,
            style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

            return toast, no_update
    except Exception as e:
        logger.error(f"Error generating report: {e}")
        toast = dbc.Toast([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error generating report: {str(e)}"
        ], header="Error", icon="danger", is_open=True, dismissable=True, duration=5000,
        style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

        return toast, no_update


# Ageing summary PDF is generated via the Report Category -> Ageing Summary option


# Store selected filenames when buttons are clicked (improved robustness)
@callback(
    [Output("current-delete-filename", "children", allow_duplicate= True),
     Output("triggered-button-store", "data")],
    Input({"type": "delete-report", "index": ALL}, "n_clicks"),
    State({"type": "delete-report", "index": ALL}, "id"),
    prevent_initial_call=True
)
def store_delete_filename(n_clicks, ids):
    """Store the filename for delete action and track which button was clicked"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return no_update, no_update

    # Find first clicked button
    for i, click in enumerate(n_clicks):
        if click and click > 0:
            return ids[i]['index'], ids[i]  # Store both filename and button id

    return no_update, no_update


@callback(
    [Output("current-preview-filename", "children"),
     Output("triggered-button-store", "data", allow_duplicate=True)],
    Input({"type": "preview-report", "index": ALL}, "n_clicks"),
    State({"type": "preview-report", "index": ALL}, "id"),
    prevent_initial_call=True
)
def store_preview_filename(n_clicks, ids):
    """Store the filename for preview action and track which button was clicked"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return no_update, no_update

    # Find first clicked button
    for i, click in enumerate(n_clicks):
        if click and click > 0:
            return ids[i]['index'], ids[i]  # Store both filename and button id

    return no_update, no_update


# Store selected filename for email action
@callback(
    Output("current-email-filename", "children", allow_duplicate= True),
    Input({"type": "email-report", "index": ALL}, "n_clicks"),
    State({"type": "email-report", "index": ALL}, "id"),
    prevent_initial_call=True
)
def store_email_filename(n_clicks, ids):
    """Store the filename for email action"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return no_update

    # Find first clicked button
    for i, click in enumerate(n_clicks):
        if click and click > 0:
            return ids[i]['index']

    return no_update


# ============= BULK SELECTION CALLBACKS =============

# Update selected reports when individual checkboxes change
@callback(
    [Output("selected-reports-store", "data"),
     Output("bulk-actions-bar", "style"),
     Output("bulk-selection-count", "children")],
    [Input({"type": "report-checkbox", "index": ALL}, "value"),
     Input("select-all-reports-checkbox", "value")],
    [State({"type": "report-checkbox", "index": ALL}, "id"),
     State("reports-table-container", "children")],
    prevent_initial_call=False
)
def update_selected_reports(checkbox_values, select_all_value, checkbox_ids, table_content):
    """Update the store of selected reports and show/hide bulk actions bar"""
    ctx = dash.callback_context
    
    selected_reports = []
    
    # If select all is checked, get all report filenames from table
    if select_all_value and len(select_all_value) > 0:
        if checkbox_ids:
            selected_reports = [cb_id['index'] for cb_id in checkbox_ids]
    else:
        # Collect selected reports from individual checkboxes
        if checkbox_ids and checkbox_values:
            for i, cb_id in enumerate(checkbox_ids):
                if i < len(checkbox_values) and checkbox_values[i] and len(checkbox_values[i]) > 0:
                    selected_reports.append(cb_id['index'])
    
    # Determine if bulk actions bar should be visible
    bar_style = {"display": "block", "paddingBottom": "15px", "borderBottom": "1px solid #dee2e6", "marginBottom": "15px"} if selected_reports else {"display": "none"}
    
    # Create selection count text
    count_text = f"{len(selected_reports)} report{'s' if len(selected_reports) != 1 else ''} selected" if selected_reports else ""
    
    return selected_reports, bar_style, count_text


# Clear selection
@callback(
    [Output("select-all-reports-checkbox", "value"),
     Output({"type": "report-checkbox", "index": ALL}, "value")],
    Input("clear-selection-btn", "n_clicks"),
    prevent_initial_call=True
)
def clear_selection(n_clicks):
    """Clear all selections"""
    if n_clicks:
        return [], [[] for _ in range(len(dash.callback_context.outputs_list[1]))] if dash.callback_context else [], []
    return no_update, no_update


# Bulk delete confirmation
@callback(
    [Output("delete-modal", "is_open", allow_duplicate= True),
     Output("delete-modal-content", "children", allow_duplicate= True),
     Output("current-delete-filename", "children", allow_duplicate= True)],
    Input("bulk-delete-btn", "n_clicks"),
    State("selected-reports-store", "data"),
    prevent_initial_call=True
)
def bulk_delete_confirmation(n_clicks, selected_reports):
    """Show confirmation for bulk delete"""
    if not selected_reports or len(selected_reports) == 0:
        return False, no_update, no_update
    
    # Store as special format to indicate bulk delete
    bulk_marker = "BULK_DELETE:" + ",".join(selected_reports)
    
    content = html.Div([
        html.P([
            html.Strong(f"Delete {len(selected_reports)} report{'s' if len(selected_reports) != 1 else ''}?"),
            html.Br(),
            html.Small("This action cannot be undone.", className="text-danger")
        ]),
        html.Div([
            html.Ul([
                html.Li(report) for report in selected_reports[:5]
            ]),
            html.Small(f"and {len(selected_reports) - 5} more..." if len(selected_reports) > 5 else "")
        ], className="small text-muted")
    ])
    
    return True, content, bulk_marker


# Bulk email modal
@callback(
    [Output("email-modal", "is_open", allow_duplicate= True),
     Output("email-recipient-input", "value", allow_duplicate= True),
     Output("email-subject-input", "value",allow_duplicate= True),
     Output("email-message-input", "value", allow_duplicate= True),
     Output("current-email-filename", "children", allow_duplicate= True)],
    Input("bulk-email-btn", "n_clicks"),
    State("selected-reports-store", "data"),
    prevent_initial_call=True
)
def bulk_email_modal(n_clicks, selected_reports):
    """Show email modal for bulk email"""
    if not selected_reports or len(selected_reports) == 0:
        return False, "", "", "", no_update
    
    # Store as special format to indicate bulk email
    bulk_marker = "BULK_EMAIL:" + ",".join(selected_reports)
    default_subject = f"Sales Reports ({len(selected_reports)} files)"
    default_message = f"Please find the attached sales reports ({len(selected_reports)} files)."
    
    return True, "", default_subject, default_message, bulk_marker


# Store selected filename for share action

@callback(
    Output("current-share-filename", "children"),
    Input({"type": "share-report", "index": ALL}, "n_clicks"),
    State({"type": "share-report", "index": ALL}, "id"),
    prevent_initial_call=True
)
def store_share_filename(n_clicks, ids):
    """Store the filename for share action"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return no_update

    # Find first clicked button
    for i, click in enumerate(n_clicks):
        if click and click > 0:
            return ids[i]['index']

    return no_update


# Control share modal
@callback(
    [Output("share-modal", "is_open"),
     Output("shareable-link-input", "value")],
    [Input("current-share-filename", "children"),
     Input("close-share-modal-btn", "n_clicks")],
    prevent_initial_call=True
)
def control_share_modal(filename, close_clicks):
    """Control share modal state and generate shareable link"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return False, ""

    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0]

    if filename and filename != no_update and triggered_id == "current-share-filename":
        try:
            # Generate a unique token for the report
            token = secrets.token_urlsafe(32)
            
            # Store the token and filename mapping (in a real app, this would go in a database)
            # For now we'll generate a URL that can be handled by a route
            base_url = "http://localhost:8050"  # In production, get this from config
            shareable_link = f"{base_url}/shared-report/{token}?file={filename}"
            
            return True, shareable_link
        except Exception as e:
            logger.error(f"Error generating shareable link: {e}")
            return True, "Error generating link"
    elif triggered_id == "close-share-modal-btn":
        return False, ""
    
    return False, ""


# Copy link functionality
@callback(
    Output("copy-link-status", "children"),
    Input("copy-link-btn", "n_clicks"),
    State("shareable-link-input", "value"),
    prevent_initial_call=True
)
def copy_link_to_clipboard(n_clicks, link):
    """Provide feedback when copying link (client-side copy handled by browser)"""
    if n_clicks and link:
        return dbc.Alert([
            html.I(className="fas fa-check-circle me-2"),
            "Link copied to clipboard!"
        ], color="success", dismissable=True, duration=3000)
    return ""


# Control email modal
@callback(
    [Output("email-modal", "is_open", allow_duplicate= True),
     Output("email-recipient-input", "value", allow_duplicate= True),
     Output("email-subject-input", "value", allow_duplicate= True),
     Output("email-message-input", "value", allow_duplicate= True)],
    [Input("current-email-filename", "children"),
     Input("cancel-email-btn", "n_clicks"),
     Input("send-email-btn", "n_clicks")],
    prevent_initial_call=True
)
def control_email_modal(filename, cancel_clicks, send_clicks):
    """Control email modal state"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return False, "", "", ""

    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0]

    if filename and filename != no_update:
        # Pre-fill email form when opening modal
        default_subject = f"Sales Report: {filename}"
        default_message = "Please find the attached sales report."
        return True, "", default_subject, default_message
    elif triggered_id in ["cancel-email-btn", "send-email-btn"]:
        # Close modal when cancel or send is clicked
        return False, "", "", ""
    
    return False, "", "", ""


# Control delete modal
@callback(
    Output("delete-modal", "is_open", allow_duplicate= True),
    [Input("triggered-button-store", "data"),
     Input("cancel-delete-btn", "n_clicks"),
     Input("confirm-delete-btn", "n_clicks")],
    prevent_initial_call=True
)
def control_delete_modal(triggered_button, cancel_clicks, confirm_clicks):
    """Control delete modal state based on specific button click"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return False

    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0]

    if 'triggered-button-store' in triggered_id:
        # Check if the triggered button was a delete button
        if triggered_button and triggered_button.get('type') == 'delete-report':
            return True
    elif triggered_id in ['cancel-delete-btn', 'confirm-delete-btn']:
        return False

    return False


# Control preview modal
@callback(
    Output("preview-modal", "is_open"),
    [Input("triggered-button-store", "data"),
     Input("preview-close-btn", "n_clicks")],
    prevent_initial_call=True
)
def control_preview_modal(triggered_button, close_clicks):
    """Control preview modal state based on specific button click"""
    ctx = dash.callback_context

    if not ctx.triggered:
        return False

    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0]

    if 'triggered-button-store' in triggered_id:
        # Check if the triggered button was a preview button
        if triggered_button and triggered_button.get('type') == 'preview-report':
            return True
    elif triggered_id == 'preview-close-btn':
        return False

    return False


# Populate delete modal content
@callback(
    Output("delete-modal-content", "children", allow_duplicate= True),
    Input("current-delete-filename", "children"),
    prevent_initial_call=True
)
def populate_delete_modal(filename):
    """Populate delete modal content"""
    if not filename or filename == no_update:
        return no_update
    
    return html.Div([
        html.P([
            html.Strong("Are you sure you want to delete this report?"),
            html.Br(),
            html.Code(filename, className="text-danger")
        ])
    ])


# Populate preview modal content (with security)
@callback(
    [Output("report-preview-content", "children"),
     Output("preview-modal-title", "children")],
    Input("current-preview-filename", "children"),
    prevent_initial_call=True
)
def populate_preview_modal(filename):
    """Populate preview modal content with path traversal protection"""
    if not filename or filename == no_update:
        return no_update, no_update
    
    # Sanitize filename (prevent path traversal)
    safe_filename = os.path.basename(filename)
    
    # Use local disk reports folder for preview
    reports_dir = os.path.abspath(r"C:\generated_reports")
    file_path = os.path.abspath(os.path.join(reports_dir, safe_filename))
    
    # Verify file is inside reports_dir
    if not file_path.startswith(os.path.abspath(reports_dir)):
        logger.warning(f"Invalid file path attempted: {filename}")
        return dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            "Invalid file path."
        ], color="danger"), "Error"
    
    logger.info(f"Looking for report at: {file_path}")
    
    if os.path.exists(file_path):
        # Create preview content
        logger.info(f"Report found on disk: {file_path}")
        preview_content = html.Div([
            html.H5([
                html.I(className="fas fa-file-pdf me-2"),
                f"Report: {safe_filename}"
            ], className="mb-3 text-center"),
            
            # Embedded PDF viewer
            html.Div([
                html.Embed(
                    src=f"/generated_reports/{safe_filename}",
                    type="application/pdf",
                    style={
                        "width": "100%",
                        "height": "70vh",
                        "border": "1px solid #ddd",
                        "borderRadius": "4px"
                    },
                    title="PDF Preview"
                )
            ], className="mb-3"),
            
            html.P([
                html.Strong("Note: "),
                "If the PDF doesn't display properly, right-click and select 'Save As...' to download the file."
            ], className="small text-muted text-center")
        ])
        return preview_content, f"Report Preview: {safe_filename}"
    else:
        logger.warning(f"Report file not found on disk at: {file_path}. Attempting to load from database...")
        # Try to load from database via the Flask route
        preview_content = html.Div([
            html.H5([
                html.I(className="fas fa-file-pdf me-2"),
                f"Report: {safe_filename}"
            ], className="mb-3 text-center"),
            
            html.Div([
                dbc.Alert([
                    html.I(className="fas fa-info-circle me-2"),
                    "Retrieving report from database..."
                ], color="info", className="mb-3")
            ]),
            
            # Embedded PDF viewer - will attempt to fetch from database via Flask route
            html.Div([
                html.Embed(
                    src=f"/generated_reports/{safe_filename}",
                    type="application/pdf",
                    style={
                        "width": "100%",
                        "height": "70vh",
                        "border": "1px solid #ddd",
                        "borderRadius": "4px"
                    },
                    title="PDF Preview\""
                )
            ], className="mb-3"),
            
            html.P([
                html.Strong("Note: "),
                "This report is loaded from the local generated reports folder. If it doesn't display properly, try downloading it instead."
            ], className="small text-muted text-center")
        ])
        return preview_content, f"Report Preview: {safe_filename}"


# Handle sending email
@callback(
    [Output("generate-report-status", "children", allow_duplicate=True),
     Output("selected-reports-store", "data", allow_duplicate=True)],
    [Input("send-email-btn", "n_clicks")],
    [State("current-email-filename", "children"),
     State("email-recipient-input", "value"),
     State("email-subject-input", "value"),
     State("email-message-input", "value")],
    prevent_initial_call=True
)
def send_email(send_clicks, filename, recipient_emails, subject, message):
    """Send report(s) via email - supports both single and bulk operations"""
    if send_clicks is None or not filename:
        return no_update, no_update

    try:
        # Validate inputs
        if not recipient_emails:
            return dbc.Toast([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Please enter at least one recipient email address."
            ], header="Missing Recipients", icon="danger", is_open=True, dismissable=True, duration=4000,
            style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update

        # Parse recipient emails
        recipients = [email.strip() for email in recipient_emails.split(',') if email.strip()]
        if not recipients:
            return dbc.Toast([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Please enter valid email addresses."
            ], header="Invalid Emails", icon="danger", is_open=True, dismissable=True, duration=4000,
            style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update

        # Get report generator
        generator = get_report_generator()
        if not generator:
            return dbc.Toast([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Reports system not initialized. Please connect to database first."
            ], header="Not Ready", icon="danger", is_open=True, dismissable=True, duration=4000,
            style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update

        # Check if this is a bulk operation
        is_bulk = filename.startswith("BULK_EMAIL:")
        
        if is_bulk:
            # Bulk email operation
            file_list = filename.replace("BULK_EMAIL:", "").split(",")
            successful = 0
            failed = 0
            
            for fname in file_list:
                try:
                    filepath = os.path.join(generator.reports_dir, fname.strip())
                    success, _ = generator.send_report_via_email(
                        filepath=filepath,
                        recipient_emails=recipients,
                        subject=subject,
                        message=message
                    )
                    if success:
                        successful += 1
                    else:
                        failed += 1
                except Exception as e:
                    logger.warning(f"Failed to email {fname}: {e}")
                    failed += 1
            
            message_text = f"{successful} report{'s' if successful != 1 else ''} sent successfully"
            if failed > 0:
                message_text += f", {failed} failed"
            
            return dbc.Toast([
                html.I(className="fas fa-check-circle me-2"),
                message_text
            ], header="Bulk Email Complete", icon="success", is_open=True, dismissable=True, duration=4000,
            style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), []
        else:
            # Single email operation
            filepath = os.path.join(generator.reports_dir, filename)
            
            success, result_message = generator.send_report_via_email(
                filepath=filepath,
                recipient_emails=recipients,
                subject=subject,
                message=message
            )

            if success:
                return dbc.Toast([
                    html.I(className="fas fa-check-circle me-2"),
                    f"Report sent successfully to {', '.join(recipients)}"
                ], header="Email Sent", icon="success", is_open=True, dismissable=True, duration=4000,
                style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update
            else:
                return dbc.Toast([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    f"Failed to send email: {result_message}"
                ], header="Send Failed", icon="danger", is_open=True, dismissable=True, duration=5000,
                style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update

    except Exception as e:
        logger.error(f"Error sending email: {e}")
        return dbc.Toast([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error sending email: {str(e)}"
        ], header="Error", icon="danger", is_open=True, dismissable=True, duration=5000,
        style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000}), no_update


@callback(
    [Output("generate-report-status", "children", allow_duplicate=True),
     Output("reports-table-container", "children", allow_duplicate=True),
     Output("preview-modal", "is_open", allow_duplicate=True),
     Output("selected-reports-store", "data", allow_duplicate=True)],
    Input("confirm-delete-btn", "n_clicks"),
    State("current-delete-filename", "children"),
    prevent_initial_call=True
)
def delete_report(confirm_clicks, filename):
    """Delete report(s) - supports both single and bulk operations"""
    if not ctx.triggered or confirm_clicks is None:
        return no_update, no_update, no_update, no_update
    
    try:
        if filename and filename != no_update:
            generator = get_report_generator()
            if generator:
                # Check if this is a bulk delete operation
                is_bulk = filename.startswith("BULK_DELETE:")
                
                if is_bulk:
                    # Bulk delete operation
                    file_list = filename.replace("BULK_DELETE:", "").split(",")
                    successful = 0
                    failed = 0
                    
                    for fname in file_list:
                        try:
                            success, _ = generator.delete_report(fname.strip())
                            if success:
                                successful += 1
                            else:
                                failed += 1
                        except Exception as e:
                            logger.warning(f"Failed to delete {fname}: {e}")
                            failed += 1
                    
                    # Fetch updated reports list
                    reports = generator.get_generated_reports()
                    
                    message_text = f"{successful} report{'s' if successful != 1 else ''} deleted successfully"
                    if failed > 0:
                        message_text += f", {failed} failed"
                    
                    toast = dbc.Toast([
                        html.I(className="fas fa-check-circle me-2"),
                        message_text
                    ], header="Bulk Delete Complete", icon="success", is_open=True, dismissable=True, duration=4000,
                    style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                    return toast, generate_reports_table(reports), False, []
                else:
                    # Single delete operation
                    success, message = generator.delete_report(filename)
                    if success:
                        # Fetch updated reports list
                        reports = generator.get_generated_reports()
                        toast = dbc.Toast([
                            html.I(className="fas fa-check-circle me-2"),
                            f"Report '{filename}' deleted successfully!"
                        ], header="Deleted", icon="success", is_open=True, dismissable=True, duration=4000,
                        style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                        return toast, generate_reports_table(reports), False, no_update
                    else:
                        toast = dbc.Toast([
                            html.I(className="fas fa-exclamation-triangle me-2"),
                            f"Failed to delete report: {message}"
                        ], header="Delete Failed", icon="danger", is_open=True, dismissable=True, duration=5000,
                        style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                        return toast, no_update, no_update, no_update
            else:
                toast = dbc.Toast([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Reports system not initialized"
                ], header="Not Ready", icon="danger", is_open=True, dismissable=True, duration=4000,
                style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                return toast, no_update, no_update, no_update
        else:
                toast = dbc.Toast([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Could not determine which report to delete"
                ], header="Error", icon="danger", is_open=True, dismissable=True, duration=4000,
                style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

                return toast, no_update, no_update, no_update
            
    except Exception as e:
        logger.error(f"Error deleting report: {e}")
        toast = dbc.Toast([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error deleting report: {str(e)}"
        ], header="Error", icon="danger", is_open=True, dismissable=True, duration=5000,
        style={"position": "fixed", "top": "1rem", "right": "1rem", "zIndex": 2000})

        return toast, no_update, no_update, no_update


# ============= AUTOMATION MANAGEMENT CALLBACKS =============

@callback(
    Output("manage-automations-modal", "is_open"),
    [Input("manage-automations-btn", "n_clicks"),
     Input("close-manage-automations-btn", "n_clicks")],
    State("manage-automations-modal", "is_open"),
    prevent_initial_call=True
)
def toggle_manage_automations_modal(open_clicks, close_clicks, is_open):
    """Toggle the manage automations modal"""
    if open_clicks or close_clicks:
        return not is_open
    return is_open


@callback(
    [Output("active-automations-list", "children"),
     Output("automation-status-display", "children")],
    [Input("reports-table-container", "id"),  # Trigger on page load
     Input("refresh-automation-status-btn", "n_clicks")],
    prevent_initial_call=False
)
def load_automation_status(*args):
    """Load and display active automations status"""
    try:
        if 'db_connection_string' not in session:
            return (
                dbc.Alert([
                    html.I(className="fas fa-exclamation-circle me-2"),
                    "Database not connected"
                ], color="warning"),
                dbc.Alert([
                    html.I(className="fas fa-exclamation-circle me-2"),
                    "Not connected"
                ], color="warning")
            )
        
        from sqlalchemy import create_engine, text
        
        engine = create_engine(session['db_connection_string'])
        
        query = """
        SELECT COUNT(*) as total, SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active
        FROM aibes_analysis_email_automation
        """
        
        with engine.connect() as conn:
            result = conn.execute(text(query)).fetchone()
        
        total = result[0] if result and result[0] else 0
        active = result[1] if result and result[1] else 0
        
        # Get active automations
        automations_query = """
        SELECT id, automation_name, frequency, schedule_time, next_scheduled_date, report_type
        FROM aibes_analysis_email_automation
        WHERE is_active = 1
        ORDER BY next_scheduled_date ASC
        LIMIT 5
        """
        
        with engine.connect() as conn:
            automations = conn.execute(text(automations_query)).fetchall()
        
        # Status display
        status_display = dbc.Row([
            dbc.Col([
                html.H5(str(active), className="text-success fw-bold mb-0"),
                html.Small("Active Automations", className="text-muted")
            ], width=6),
            dbc.Col([
                html.H5(str(total), className="text-info fw-bold mb-0"),
                html.Small("Total Configured", className="text-muted")
            ], width=6),
        ], className="text-center")
        
        # Automations list
        if automations:
            rows = []
            for automation in automations:
                automation_id = automation[0]
                name = automation[1]
                frequency = automation[2].replace('_', ' ').title()
                schedule_time = str(automation[3])
                next_scheduled = automation[4]
                report_type = automation[5].replace('_', ' ').title()
                
                next_scheduled_str = "Not scheduled"
                if next_scheduled:
                    next_scheduled_str = next_scheduled.strftime('%b %d at %I:%M %p')
                
                rows.append(
                    dbc.Row([
                        dbc.Col([
                            html.Div([
                                html.Strong(name, className="d-block"),
                                html.Small(f"🔄 {frequency} • 📊 {report_type} • ⏰ {schedule_time}", className="text-muted d-block"),
                                html.Small(f"Next: {next_scheduled_str}", className="text-info d-block small")
                            ])
                        ], width=12),
                    ], className="mb-2 pb-2 border-bottom small")
                )
            
            automations_list = html.Div([
                html.H6("Next 5 Scheduled Reports:", className="mb-2 fw-bold text-black"),
                html.Div(rows)
            ])
        else:
            automations_list = dbc.Alert([
                html.I(className="fas fa-info-circle me-2"),
                "No automated reports configured. Click 'Manage Automations' to set one up!"
            ], color="info", className="mb-0")
        
        return automations_list, status_display
        
    except Exception as e:
        logger.error(f"Error loading automation status: {e}")
        return (
            dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                f"Error: {str(e)}"
            ], color="danger"),
            dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Error loading status"
            ], color="danger")
        )