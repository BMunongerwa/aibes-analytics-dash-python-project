import dash
from dash import html, dcc, Input, Output, State, callback, no_update, ALL, ctx
import dash_bootstrap_components as dbc
from flask import session
from sqlalchemy import create_engine, text
from apps import cache_utils
import base64
from io import BytesIO
from PIL import Image
import uuid
import os
import sys
import sqlite3
import pandas as pd
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import json
from datetime import datetime, timedelta
import schedule
import threading
import time

# Set up logging - BOTH FILE AND CONSOLE
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),  # Console output
        logging.FileHandler('email_automation.log')  # File output
    ]
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# Simple layout without sidebar/appbar 
layout = dbc.Row([
    dbc.Col([
        html.H2([
            html.I(className="fas fa-cogs me-2"),
            "System Settings"
        ], className="mb-4 text-black"),
        
        # Collapsible sections instead of tabs
        html.Div([
            # Company Information Section
            dbc.Card([
                dbc.CardHeader([
                    dbc.Button([
                        html.I(className="fas fa-building me-2"),
                        "Company Information"
                    ], id="company-collapse-button", color="white", className="w-100 text-white fw-bold")
                ]),
                dbc.Collapse([
                    dbc.CardBody([
                        dbc.Form([
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Company Name", className="fw-bold"),
                                    dbc.Input(
                                        type="text", 
                                        id="company-name-input",
                                        placeholder="Enter company name",
                                        className="form-control-lg"
                                    ),
                                ], width=12, className="mb-3"),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Company Logo", className="fw-bold"),
                                    dcc.Upload(
                                        id='upload-logo',
                                        children=html.Div([
                                            html.I(className="fas fa-cloud-upload-alt me-2"),
                                            'Drag and Drop or ',
                                            html.A('Select Logo File', className="fw-bold")
                                        ], className="text-center"),
                                        style={
                                            'width': '100%',
                                            'height': '100px',
                                            'lineHeight': '100px',
                                            'borderWidth': '2px',
                                            'borderStyle': 'dashed',
                                            'borderRadius': '10px',
                                            'textAlign': 'center',
                                            'margin': '10px 0'
                                        },
                                        multiple=False,
                                        accept='image/*'
                                    ),
                                    html.Div(id='logo-upload-status'),
                                ], width=12, className="mb-3"),
                            ]),
                        ]),
                        
                        # Logo preview 
                        html.Div(id="logo-preview-section"),
                        
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Company Settings"
                        ], id="save-company-settings-btn", color="primary", size="lg", className="w-100 mt-3"),
                    ])
                ], id="company-collapse", is_open=True)
            ], className="shadow-sm mb-3"),
            
            # Email Settings Section
            dbc.Card([
                dbc.CardHeader([
                    dbc.Button([
                        html.I(className="fas fa-envelope me-2"),
                        "Email Settings"
                    ], id="email-collapse-button", color="white", className="w-100 text-white fw-bold")
                ]),
                dbc.Collapse([
                    dbc.CardBody([
                        html.H5("Email Configuration", className="mb-3 text-black"),
                        dbc.Form([
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("SMTP Server", className="fw-bold"),
                                    dbc.Input(
                                        type="text", 
                                        id="smtp-server-input",
                                        placeholder="smtp.gmail.com"
                                    ),
                                ], width=12, md=6, className="mb-3"),
                                dbc.Col([
                                    dbc.Label("SMTP Port", className="fw-bold"),
                                    dbc.Input(
                                        type="number", 
                                        id="smtp-port-input",
                                        placeholder="587",
                                        value=587
                                    ),
                                ], width=12, md=6, className="mb-3"),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Email Username", className="fw-bold"),
                                    dbc.Input(
                                        type="email", 
                                        id="email-username-input",
                                        placeholder="your-email@gmail.com"
                                    ),
                                ], width=12, className="mb-3"),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Email Password", className="fw-bold"),
                                    dbc.Input(
                                        type="password", 
                                        id="email-password-input",
                                        placeholder="Your email password or app password"
                                    ),
                                    html.Small("Use app-specific password for Gmail", className="text-muted")
                                ], width=12, className="mb-3"),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Sender Email", className="fw-bold"),
                                    dbc.Input(
                                        type="email", 
                                        id="sender-email-input",
                                        placeholder="sender@company.com"
                                    ),
                                ], width=12, md=6, className="mb-3"),
                                dbc.Col([
                                    dbc.Label("Sender Name", className="fw-bold"),
                                    dbc.Input(
                                        type="text", 
                                        id="sender-name-input",
                                        placeholder="Report System"
                                    ),
                                ], width=12, md=6, className="mb-3"),
                            ]),
                        ]),
                        
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Email Settings"
                        ], id="save-email-settings-btn", color="success", size="lg", className="w-100 mt-3"),
                        
                        html.Hr(),
                        
                        # Testing email
                        html.H5("Test Email Settings", className="mt-4 mb-3"),
                        dbc.Input(
                            type="email", 
                            id="test-email-input",
                            placeholder="recipient@example.com",
                            className="mb-2"
                        ),
                        dbc.Button([
                            html.I(className="fas fa-paper-plane me-2"),
                            "Send Test Email"
                        ], id="send-test-email-btn", color="info", className="w-100"),
                        html.Div(id="test-email-status", className="mt-2"),
                        
                        html.Hr(className="mt-4 mb-4"),
                        
                        # Email Automation Section
                        html.H5("Automate Report Email Sending", className="mt-4 mb-3 text-black"),
                        dbc.Form([
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Email Automation Name", className="fw-bold"),
                                    dbc.Input(
                                        type="text",
                                        id="email-automation-name",
                                        placeholder="e.g., Weekly Sales Report Email",
                                        className="mb-3"
                                    ),
                                ], width=12),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Schedule Time (HH:MM)", className="fw-bold"),
                                    dbc.Input(
                                        type="time",
                                        id="email-automation-time",
                                        placeholder="09:00",
                                        className="mb-3"
                                    ),
                                ], width=12, md=6),
                                dbc.Col([
                                    dbc.Label("Frequency", className="fw-bold"),
                                    dcc.Dropdown(
                                        id="email-automation-frequency",
                                        options=[
                                            {"label": "Daily", "value": "daily"},
                                            {"label": "Weekly (Monday)", "value": "weekly_monday"},
                                            {"label": "Weekly (Friday)", "value": "weekly_friday"},
                                            {"label": "Monthly (1st)", "value": "monthly_1st"},
                                            {"label": "Monthly (15th)", "value": "monthly_15th"}
                                        ],
                                        placeholder="Select frequency...",
                                        className="mb-3"
                                    ),
                                ], width=12, md=6),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Recipient Email(s)", className="fw-bold"),
                                    dbc.Textarea(
                                        id="email-automation-recipients",
                                        placeholder="email1@example.com\\nemail2@example.com\\n(comma or newline separated)",
                                        rows=3,
                                        className="mb-3"
                                    ),
                                ], width=12),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Report Category", className="fw-bold"),
                                    dcc.Dropdown(
                                        id="email-automation-report-type",
                                        options=[
                                            {"label": "All Reports (Combined)", "value": "combined"},
                                            {"label": "Sales Performance", "value": "sales"},
                                            {"label": "Stands Inventory", "value": "stands"},
                                            {"label": "Customer Accounts", "value": "customer"},
                                            {"label": "Agent Performance", "value": "agent"},
                                            {"label": "Cancellations", "value": "cancellations"},
                                            {"label": "Timeline-Based Reports", "value": "timeline"},
                                            {"label": "Developed Stands Analysis", "value": "developed_stands"}
                                        ],
                                        value="combined",
                                        placeholder="Select report category...",
                                        className="mb-3"
                                    ),
                                ], width=12, md=6),
                                dbc.Col([
                                    dbc.Label("Email Subject", className="fw-bold"),
                                    dbc.Input(
                                        type="text",
                                        id="email-automation-subject",
                                        placeholder="Automated Report - {DATE}",
                                        className="mb-3"
                                    ),
                                ], width=12, md=6),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("Email Message", className="fw-bold"),
                                    dbc.Textarea(
                                        id="email-automation-message",
                                        placeholder="Include any custom message to be sent with the report...",
                                        rows=3,
                                        className="mb-3"
                                    ),
                                ], width=12),
                            ]),
                            
                            dbc.Row([
                                dbc.Col([
                                    dbc.Checklist(
                                        id="email-automation-active",
                                        options=[{"label": " Enable this automation", "value": 1}],
                                        value=[1],
                                        className="mb-3"
                                    ),
                                ], width=12),
                            ]),
                        ]),
                        
                        dbc.Button([
                            html.I(className="fas fa-plus me-2"),
                            "Add Email Automation"
                        ], id="add-email-automation-btn", color="success", size="lg", className="w-100 mb-3"),
                        html.Div(id="email-automation-status", className="mb-3"),
                        
                        html.Hr(),
                        
                        # Scheduled Automations List
                        html.H5("Active Email Automations", className="mt-4 mb-3 text-black"),
                        html.Div(id="email-automation-list"),
                        
                        html.Hr(),
                        
                        # Execution History Section
                        html.H5("Execution History", className="mt-4 mb-3 text-black"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Select Automation:", className="fw-bold"),
                                dcc.Dropdown(
                                    id="history-automation-select",
                                    placeholder="Select an automation to view history...",
                                    className="mb-3"
                                )
                            ], md=6),
                            dbc.Col([
                                dbc.Label("Status Filter:", className="fw-bold"),
                                dcc.Dropdown(
                                    id="history-status-filter",
                                    options=[
                                        {"label": "All", "value": "all"},
                                        {"label": "Success", "value": "success"},
                                        {"label": "Failure", "value": "failure"},
                                        {"label": "Partial", "value": "partial"}
                                    ],
                                    value="all",
                                    className="mb-3"
                                )
                            ], md=6)
                        ]),
                        
                        # Statistics Cards
                        html.Div(id="execution-stats-cards", className="mb-3"),
                        
                        # History Table
                        html.Div(id="execution-history-table", className="mb-3"),
                    ])
                ], id="email-collapse", is_open=False)
            ], className="shadow-sm mb-3"),
            


            # Admin User Management Section
            dbc.Card([
                dbc.CardHeader([
                    dbc.Button([
                        html.I(className="fas fa-users-cog me-2"),
                        "User Management (Admin)"
                    ], id="user-mgmt-collapse-button", color="white", className="w-100 text-white fw-bold")
                ]),
                dbc.Collapse([
                    dbc.CardBody([
                        html.Div([
                            # User Stats Row
                            dbc.Row([
                                dbc.Col(dbc.Card(dbc.CardBody([
                                    html.H6("Total Users", className="text-muted"),
                                    html.H4(id="admin-total-users-count", children="0")
                                ]), className="text-center shadow-sm"), width=6, md=4),
                                dbc.Col(dbc.Card(dbc.CardBody([
                                    html.H6("Active Accounts", className="text-muted"),
                                    html.H4(id="admin-active-users-count", children="0", className="text-success")
                                ]), className="text-center shadow-sm"), width=6, md=4),
                            ], className="mb-4 g-2"),

                            dbc.Row([
                                dbc.Col([
                                    dbc.Button([
                                        html.I(className="fas fa-user-plus me-2"),
                                        "Add New User"
                                    ], id="admin-add-user-btn", color="primary", className="mb-3 me-2"),
                                    dbc.Button([
                                        html.I(className="fas fa-sync-alt me-2"),
                                        "Refresh Table"
                                    ], id="admin-refresh-user-table-btn", color="info", className="mb-3"),
                                ], width=12)
                            ]),
                            
                            # User Table
                            html.Div(id="admin-user-table-container"),
                            
                            # Add User Modal
                            dbc.Modal([
                                dbc.ModalHeader(dbc.ModalTitle("Add New User")),
                                dbc.ModalBody([
                                    dbc.Input(id="admin-add-username", placeholder="Username", className="mb-2"),
                                    dbc.Input(id="admin-add-email", placeholder="Email", type="email", className="mb-2"),
                                    dbc.Input(id="admin-add-first-name", placeholder="First Name", className="mb-2"),
                                    dbc.Input(id="admin-add-last-name", placeholder="Last Name", className="mb-2"),
                                    dbc.Input(id="admin-add-password", placeholder="Password", type="password", className="mb-2"),
                                    dbc.Select(
                                        id="admin-add-role",
                                        options=[{"label": "User", "value": "user"}, {"label": "Admin", "value": "admin"}],
                                        value="user", className="mb-2"
                                    ),
                                    html.Div(id="admin-add-user-status")
                                ]),
                                dbc.ModalFooter([
                                    dbc.Button("Cancel", id="admin-cancel-add-user", color="secondary"),
                                    dbc.Button("Save User", id="admin-confirm-add-user", color="primary"),
                                ])
                            ], id="admin-add-user-modal", centered=True),
                            
                            # Reset Password Modal
                            dbc.Modal([
                                dbc.ModalHeader(dbc.ModalTitle("Reset Password")),
                                dbc.ModalBody([
                                    html.P(id="admin-reset-pwd-text"),
                                    dbc.Input(id="admin-new-password", placeholder="New Password", type="password", className="mb-2"),
                                    html.Div(id="admin-reset-pwd-status")
                                ]),
                                dbc.ModalFooter([
                                    dbc.Button("Cancel", id="admin-cancel-reset-pwd", color="secondary"),
                                    dbc.Button("Reset", id="admin-confirm-reset-pwd", color="danger"),
                                ])
                            ], id="admin-reset-pwd-modal", centered=True),

                            # Role Change Modal
                            dbc.Modal([
                                dbc.ModalHeader(dbc.ModalTitle("Change User Role")),
                                dbc.ModalBody([
                                    html.P(id="admin-change-role-text"),
                                    dbc.Select(id="admin-new-role", options=[{"label": "User", "value": "user"}, {"label": "Admin", "value": "admin"}], className="mb-2"),
                                    html.Div(id="admin-change-role-status")
                                ]),
                                dbc.ModalFooter([
                                    dbc.Button("Cancel", id="admin-cancel-change-role", color="secondary"),
                                    dbc.Button("Update", id="admin-confirm-change-role", color="info"),
                                ])
                            ], id="admin-change-role-modal", centered=True),
                            
                            # Delete User Modal
                            dbc.Modal([
                                dbc.ModalHeader(dbc.ModalTitle("Confirm Deletion")),
                                dbc.ModalBody([
                                    html.P(id="admin-delete-user-text"),
                                    html.Div(id="admin-delete-user-status")
                                ]),
                                dbc.ModalFooter([
                                    dbc.Button("Cancel", id="admin-cancel-delete-user", color="secondary"),
                                    dbc.Button("Delete", id="admin-confirm-delete-user", color="danger"),
                                ])
                            ], id="admin-delete-user-modal", centered=True),
                            
                            dcc.Store(id="admin-selected-user-id")
                        ])
                    ])
                ], id="user-mgmt-collapse", is_open=False)
            ], id="admin-mgmt-card", className="shadow-sm mb-3", style={"display": "none"}),
            
            # Targets Settings Section
            dbc.Card([
                dbc.CardHeader([
                    dbc.Button([
                        html.I(className="fas fa-bullseye me-2"),
                        "Targets Configuration"
                    ], id="targets-collapse-button", color="white", className="w-100 text-white fw-bold")
                ]),
                dbc.Collapse([
                    dbc.CardBody([
                        html.H5("Targets Configuration", className="mb-3 text-black"),
                        
                        # Yearly Targets Section
                        html.H6("Yearly Targets", className="fw-bold mb-3"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Target Year", className="fw-bold"),
                                dbc.Select(
                                    id="year-target-year",
                                    options=[{"label": str(year), "value": year} for year in range(2020, 2031)],
                                    value=pd.Timestamp.now().year
                                ),
                            ], width=12, md=4, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Sales Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="year-sales-target",
                                    placeholder="Enter yearly sales target",
                                    min=0
                                ),
                            ], width=12, md=4, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Stands Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="year-stands-target",
                                    placeholder="Enter yearly stands target",
                                    min=0
                                ),
                            ], width=12, md=4, className="mb-3"),
                        ]),
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Yearly Targets"
                        ], id="save-yearly-targets-btn", color="primary", className="mb-2"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-2"),
                            "Delete Yearly Targets"
                        ], id="delete-yearly-targets-btn", color="danger", outline=True, className="mb-4 ms-2"),
                        
                        # Monthly Targets Section
                        html.H6("Monthly Targets", className="fw-bold mb-3"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Target Year", className="fw-bold"),
                                dbc.Select(
                                    id="month-target-year",
                                    options=[{"label": str(year), "value": year} for year in range(2020, 2031)],
                                    value=pd.Timestamp.now().year
                                ),
                            ], width=12, md=3, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Target Month", className="fw-bold"),
                                dbc.Select(
                                    id="month-target-month",
                                    options=[
                                        {"label": "January", "value": 1},
                                        {"label": "February", "value": 2},
                                        {"label": "March", "value": 3},
                                        {"label": "April", "value": 4},
                                        {"label": "May", "value": 5},
                                        {"label": "June", "value": 6},
                                        {"label": "July", "value": 7},
                                        {"label": "August", "value": 8},
                                        {"label": "September", "value": 9},
                                        {"label": "October", "value": 10},
                                        {"label": "November", "value": 11},
                                        {"label": "December", "value": 12}
                                    ],
                                    value=pd.Timestamp.now().month
                                ),
                            ], width=12, md=3, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Sales Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="month-sales-target",
                                    placeholder="Enter monthly sales target",
                                    min=0
                                ),
                            ], width=12, md=3, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Stands Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="month-stands-target",
                                    placeholder="Enter monthly stands target",
                                    min=0
                                ),
                            ], width=12, md=3, className="mb-3"),
                        ]),
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Monthly Targets"
                        ], id="save-monthly-targets-btn", color="success", className="mb-2"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-2"),
                            "Delete Monthly Targets"
                        ], id="delete-monthly-targets-btn", color="danger", outline=True, className="mb-4 ms-2"),
                        
                        # Weekly Targets Section
                        html.H6("Weekly Targets", className="fw-bold mb-3"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Target Year", className="fw-bold"),
                                dbc.Select(
                                    id="week-target-year",
                                    options=[{"label": str(year), "value": year} for year in range(2020, 2031)],
                                    value=pd.Timestamp.now().year
                                ),
                            ], width=12, md=3, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Target Week", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="week-target-week",
                                    placeholder="Enter week number (1-52)",
                                    min=1,
                                    max=52,
                                    value=pd.Timestamp.now().isocalendar()[1]
                                ),
                            ], width=12, md=3, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Sales Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="week-sales-target",
                                    placeholder="Enter weekly sales target",
                                    min=0
                                ),
                            ], width=12, md=3, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Stands Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="week-stands-target",
                                    placeholder="Enter weekly stands target",
                                    min=0
                                ),
                            ], width=12, md=3, className="mb-3"),
                        ]),
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Weekly Targets"
                        ], id="save-weekly-targets-btn", color="warning", className="mb-2"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-2"),
                            "Delete Weekly Targets"
                        ], id="delete-weekly-targets-btn", color="danger", outline=True, className="mb-4 ms-2"),
                        
                        # Project Targets Section
                        html.Hr(),
                        html.H5("Project-Specific Targets", className="fw-bold mb-3"),
                        
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Select Project", className="fw-bold"),
                                dcc.Dropdown(
                                    id="project-target-project",
                                    options=[],  # Will be populated dynamically
                                    placeholder="Select a project"
                                ),
                            ], width=12, md=4, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Target Type", className="fw-bold"),
                                dbc.Select(
                                    id="project-target-type",
                                    options=[
                                        {"label": "Yearly", "value": "yearly"},
                                        {"label": "Monthly", "value": "monthly"},
                                        {"label": "Weekly", "value": "weekly"}
                                    ],
                                    value="yearly"
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Target Year", className="fw-bold"),
                                dbc.Select(
                                    id="project-target-year",
                                    options=[{"label": str(year), "value": year} for year in range(2020, 2031)],
                                    value=pd.Timestamp.now().year
                                ),
                            ], width=12, md=2, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Target Period", className="fw-bold"),
                                # Pre-create all possible dropdowns but hide/show as needed
                                html.Div([
                                    # Monthly dropdown (initially hidden)
                                    html.Div([
                                        dbc.Select(
                                            id="project-target-month-select",
                                            options=[
                                                {"label": "January", "value": 1},
                                                {"label": "February", "value": 2},
                                                {"label": "March", "value": 3},
                                                {"label": "April", "value": 4},
                                                {"label": "May", "value": 5},
                                                {"label": "June", "value": 6},
                                                {"label": "July", "value": 7},
                                                {"label": "August", "value": 8},
                                                {"label": "September", "value": 9},
                                                {"label": "October", "value": 10},
                                                {"label": "November", "value": 11},
                                                {"label": "December", "value": 12}
                                            ],
                                            value=pd.Timestamp.now().month
                                        )
                                    ], id="project-target-month-container", style={"display": "none"}),
                                    
                                    # Weekly dropdown (initially hidden)
                                    html.Div([
                                        dbc.Select(
                                            id="project-target-week-select",
                                            options=[{"label": f"Week {i}", "value": i} for i in range(1, 53)],
                                            value=pd.Timestamp.now().isocalendar()[1]
                                        )
                                    ], id="project-target-week-container", style={"display": "none"}),
                                    
                                    # Yearly placeholder (initially visible)
                                    html.Div([
                                        "N/A - Yearly targets don't require period selection"
                                    ], id="project-target-yearly-container", style={"display": "block"})
                                ], id="project-target-period-container")
                            ], width=12, md=3, className="mb-3"),
                        ]),
                        
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Sales Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="project-sales-target",
                                    placeholder="Enter sales target",
                                    min=0
                                ),
                            ], width=12, md=6, className="mb-3"),
                            dbc.Col([
                                dbc.Label("Stands Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="project-stands-target",
                                    placeholder="Enter stands target",
                                    min=0
                                ),
                            ], width=12, md=6, className="mb-3"),
                        ]),
                        
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Project Targets"
                        ], id="save-project-targets-btn", color="info", className="mb-2"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-2"),
                            "Delete Project Targets"
                        ], id="delete-project-targets-btn", color="danger", outline=True, className="mb-4 ms-2"),
                        
                        # Agent Targets Section
                        html.Hr(),
                        html.H5("Agent-Specific Targets", className="fw-bold mb-3"),
                        
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Select Agent", className="fw-bold"),
                                dcc.Dropdown(
                                    id="agent-target-agent",
                                    options=[],  # Will be populated dynamically
                                    placeholder="Select an agent"
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Select Project", className="fw-bold"),
                                dcc.Dropdown(
                                    id="agent-target-project",
                                    options=[],  # Will be populated dynamically
                                    placeholder="Select a project"
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Target Month", className="fw-bold"),
                                dbc.Select(
                                    id="agent-target-month",
                                    options=[
                                        {"label": "January", "value": 1},
                                        {"label": "February", "value": 2},
                                        {"label": "March", "value": 3},
                                        {"label": "April", "value": 4},
                                        {"label": "May", "value": 5},
                                        {"label": "June", "value": 6},
                                        {"label": "July", "value": 7},
                                        {"label": "August", "value": 8},
                                        {"label": "September", "value": 9},
                                        {"label": "October", "value": 10},
                                        {"label": "November", "value": 11},
                                        {"label": "December", "value": 12}
                                    ],
                                    value=pd.Timestamp.now().month,
                                    className="mb-3"
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Monthly Target", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="agent-monthly-target",
                                    placeholder="Enter monthly sales target",
                                    min=0
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Stands Target", className="fw-bold"),
                                dbc.Input(
                                    type="number",
                                    id="agent-stands-target",
                                    placeholder="Enter monthly stands target",
                                    min=0
                                ),
                            ], width=12, md=3, className="mb-3"),
                        ]),
                        
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Weekly Target (Auto-calculated)", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="agent-weekly-target",
                                    placeholder="Monthly target / 4",
                                    readonly=True
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Yearly Target (Auto-calculated)", className="fw-bold"),
                                dbc.Input(
                                    type="number", 
                                    id="agent-yearly-target",
                                    placeholder="Monthly target * 12",
                                    readonly=True
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Label("Weekly Stands Target (Auto-calculated)", className="fw-bold"),
                                dbc.Input(
                                    type="number",
                                    id="agent-weekly-stands-target",
                                    placeholder="Monthly stands target / 4",
                                    readonly=True
                                ),
                            ], width=12, md=3, className="mb-3"),
                            
                            dbc.Col([
                                dbc.Button([
                                    html.I(className="fas fa-calculator me-2"),
                                    "Calculate Targets"
                                ], id="calculate-agent-targets-btn", color="secondary", className="mt-4"),
                            ], width=12, md=3, className="mb-3"),
                        ]),
                        
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Agent Targets"
                        ], id="save-agent-targets-btn", color="success", className="mb-2"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-2"),
                            "Delete Agent Targets"
                        ], id="delete-agent-targets-btn", color="danger", outline=True, className="mb-4 ms-2"),
                        
                        # Targets Display
                        html.Hr(),
                        html.H5("Current Targets", className="mt-4 mb-3"),
                        html.Div(id="current-targets-display"),
                        
                    ])
                ], id="targets-collapse", is_open=False)
            ], className="shadow-sm mb-3"),
        ], className="mb-4"),
        
        # Current settings display
        html.Hr(),
        html.H5("Current Settings", className="mt-4"),
        html.Div(id="current-settings-display"),
        
        # Confirmation modal for target deletion
        dbc.Modal([
            dbc.ModalHeader(dbc.ModalTitle("Confirm Deletion")),
            dbc.ModalBody([
                html.Div(id="delete-target-modal-body"),
                html.P("This action cannot be undone.", className="text-danger fw-bold mt-2"),
            ]),
            dbc.ModalFooter([
                dbc.Button("Cancel", id="cancel-delete-target-btn", color="secondary"),
                dbc.Button([
                    html.I(className="fas fa-trash me-2"),
                    "Delete"
                ], id="confirm-delete-target-btn", color="danger"),
            ])
        ], id="delete-target-modal", centered=True),
        
        dcc.Store(id="delete-target-type"),
        
    ], width=12, lg=8),
], className="justify-content-center g-0")

# Collapse toggle callbacks
@callback(
    [Output("company-collapse", "is_open", allow_duplicate=True)],
    [Input("company-collapse-button", "n_clicks")],
    [State("company-collapse", "is_open")],
    prevent_initial_call=True
)
def toggle_company_collapse(n_clicks, is_open):
    if n_clicks:
        return not is_open
    return is_open

@callback(
    [Output("email-collapse", "is_open", allow_duplicate=True)],
    [Input("email-collapse-button", "n_clicks")],
    [State("email-collapse", "is_open")],
    prevent_initial_call=True
)
def toggle_email_collapse(n_clicks, is_open):
    if n_clicks:
        return not is_open
    return is_open

@callback(
    [Output("company-collapse", "is_open"),
     Output("email-collapse", "is_open"),
     Output("targets-collapse", "is_open"),
     Output("user-mgmt-collapse", "is_open")],
    [Input("company-collapse-button", "n_clicks"),
     Input("email-collapse-button", "n_clicks"),
     Input("targets-collapse-button", "n_clicks"),
     Input("user-mgmt-collapse-button", "n_clicks")],
    [State("company-collapse", "is_open"),
     State("email-collapse", "is_open"),
     State("targets-collapse", "is_open"),
     State("user-mgmt-collapse", "is_open")],
    prevent_initial_call=True
)
def toggle_settings_collapses(c_n, e_n, t_n, u_n, c_is, e_is, t_is, u_is):
    trigger = ctx.triggered_id
    if trigger == "company-collapse-button": return not c_is, e_is, t_is, u_is
    if trigger == "email-collapse-button": return c_is, not e_is, t_is, u_is
    if trigger == "targets-collapse-button": return c_is, e_is, not t_is, u_is
    if trigger == "user-mgmt-collapse-button": return c_is, e_is, t_is, not u_is
    return no_update

def clear_settings_cache():
    """Clear cached settings data from session to ensure fresh database reads"""
    cache_keys = [
        'cached_company_settings',
        'cached_email_settings',
        'cached_targets',
        'cached_project_targets',
        'cached_admin_users',
        'last_db_connection'
    ]
    for key in cache_keys:
        if key in session:
            del session[key]
            logger.info(f"Cleared cache key: {key}")
    session.modified = True

def get_db_engine():
    """Get database engine from session with cache invalidation on connection change"""
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            current_connection = session['db_connection_string']
            last_connection = session.get('last_db_connection', None)
            
            # Clear cache if database connection has changed
            if last_connection != current_connection:
                logger.info("Database connection changed - clearing cached settings")
                clear_settings_cache()
                session['last_db_connection'] = current_connection
                session.modified = True
            
            # Use the connected database for settings instead of local settings.db
            engine = create_engine(session['db_connection_string'])
            return engine
        except Exception as e:
            logger.error(f"Error creating engine: {e}")
            return None
    return None

# Fixed version - targets table with single TIMESTAMP column
def init_database_settings(engine):
    """Initialize settings tables in the connected database"""
    try:
        # Create company settings table if not exists
        company_table_query = """
        CREATE TABLE IF NOT EXISTS aibesinsights_company_settings (
            id INT PRIMARY KEY,
            company_name VARCHAR(255),
            logo_path VARCHAR(500),
            updated_date DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
        
        # Create email settings table if not exists
        email_table_query = """
        CREATE TABLE IF NOT EXISTS aibesinsights_email_settings (
            id INT PRIMARY KEY,
            smtp_server VARCHAR(255),
            smtp_port INT,
            email_username VARCHAR(255),
            email_password VARCHAR(255),
            sender_email VARCHAR(255),
            sender_name VARCHAR(255),
            updated_date DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
        
        # Create email automation table if not exists
        email_automation_table_query = """
        CREATE TABLE IF NOT EXISTS aibes_analysis_email_automation (
            id INT AUTO_INCREMENT PRIMARY KEY,
            automation_name VARCHAR(255) NOT NULL,
            schedule_time TIME NOT NULL,
            frequency VARCHAR(50) NOT NULL,
            recipient_emails LONGTEXT NOT NULL,
            report_type VARCHAR(100) NOT NULL,
            email_subject VARCHAR(500),
            email_message LONGTEXT,
            is_active BOOLEAN DEFAULT TRUE,
            created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_date DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            last_sent_date DATETIME,
            next_scheduled_date DATETIME,
            INDEX idx_active (is_active),
            INDEX idx_frequency (frequency)
        )
        """
        
        # Create targets table if not exists (Single TIMESTAMP column)
        targets_table_query = """
        CREATE TABLE IF NOT EXISTS aibesinsights_targets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            target_type ENUM('yearly', 'monthly', 'weekly') NOT NULL,
            target_year INT NOT NULL,
            target_month INT,
            target_week INT,
            sales_target DECIMAL(15,2),
            stands_target INT,
            last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY unique_target (target_type, target_year, target_month, target_week)
        )
        """
        
        # Create project targets table
        project_targets_table_query = """
        CREATE TABLE IF NOT EXISTS aibesinsights_project_targets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            target_type ENUM('yearly', 'monthly', 'weekly') NOT NULL,
            target_year INT NOT NULL,
            target_month INT,
            target_week INT,
            sales_target DECIMAL(15,2),
            stands_target INT,
            last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY unique_project_target (project_id, target_type, target_year, target_month, target_week),
            FOREIGN KEY (project_id) REFERENCES Projects(id) ON DELETE CASCADE
        )
        """
        
        # Create agent targets table if not exists
        agent_targets_table_query = """
        CREATE TABLE IF NOT EXISTS analytic_agent_targets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            agent_id INT NOT NULL,
            agent_name VARCHAR(255) NOT NULL,
            project_id INT NOT NULL,
            target_month INT,
            monthly_target DECIMAL(15,2),
            stands_target INT,
            weekly_target DECIMAL(15,2),
            yearly_target DECIMAL(15,2),
            last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY unique_agent_project_month (agent_id, project_id, target_month),
            FOREIGN KEY (agent_id) REFERENCES agents(id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES Projects(id) ON DELETE CASCADE
        )
        """
        
        # Create user analytics table if not exists
        user_analytics_table_query = """
        CREATE TABLE IF NOT EXISTS aibes_analytics_user (
            id VARCHAR(36) PRIMARY KEY,
            username VARCHAR(255) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            first_name VARCHAR(255),
            last_name VARCHAR(255),
            user_role VARCHAR(50) DEFAULT 'user',
            profile_picture LONGBLOB,
            profile_picture_filename VARCHAR(255),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_login DATETIME NULL,
            is_active INT DEFAULT 1,
            INDEX idx_username (username),
            INDEX idx_email (email)
        )
        """
        
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                conn.execute(text(company_table_query))
                conn.execute(text(email_table_query))
                conn.execute(text(email_automation_table_query))
                conn.execute(text(targets_table_query))
                conn.execute(text(project_targets_table_query))
                conn.execute(text(agent_targets_table_query))
                # Ensure existing analytic_agent_targets tables include stands_target
                # Use information_schema to avoid unsupported ALTER syntax on older MySQL versions.
                column_check_query = text("""
                    SELECT COUNT(*)
                    FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = DATABASE()
                      AND TABLE_NAME = 'analytic_agent_targets'
                      AND COLUMN_NAME = 'stands_target'
                """)
                result = conn.execute(column_check_query).scalar()
                if result == 0:
                    conn.execute(text("ALTER TABLE analytic_agent_targets ADD COLUMN stands_target INT"))
                conn.execute(text(user_analytics_table_query))
                trans.commit()
            except Exception as e:
                trans.rollback()
                raise e
            
        # Insert default records if they don't exist
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                # Check and insert default company settings
                result = conn.execute(text("SELECT COUNT(*) FROM aibesinsights_company_settings WHERE id = 1"))
                if result.fetchone()[0] == 0:
                    conn.execute(text("""
                        INSERT INTO aibesinsights_company_settings (id, company_name) 
                        VALUES (1, 'AIBES Real Estate')
                    """))
                
                # Check and insert default email settings
                result = conn.execute(text("SELECT COUNT(*) FROM aibesinsights_email_settings WHERE id = 1"))
                if result.fetchone()[0] == 0:
                    conn.execute(text("""
                        INSERT INTO aibesinsights_email_settings (id, smtp_server, smtp_port) 
                        VALUES (1, 'smtp.gmail.com', 587)
                    """))
                
                trans.commit()
            except Exception as e:
                trans.rollback()
                raise e
            
        logger.info("Settings tables initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Error initializing settings tables: {e}")
        return False

def save_company_settings(engine, company_name=None, logo_path=None):
    """Save company settings to database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                if logo_path and company_name:
                    # Use REPLACE to handle both insert and update
                    query = """
                        REPLACE INTO aibesinsights_company_settings (id, company_name, logo_path, updated_date)
                        VALUES (1, :company_name, :logo_path, CURRENT_TIMESTAMP)
                    """
                    conn.execute(text(query), {"company_name": company_name, "logo_path": logo_path})
                elif company_name:
                    # Use REPLACE to handle both insert and update
                    query = """
                        REPLACE INTO aibesinsights_company_settings (id, company_name, updated_date)
                        VALUES (1, :company_name, CURRENT_TIMESTAMP)
                    """
                    conn.execute(text(query), {"company_name": company_name})
                
                trans.commit()
                logger.info(f"Company settings saved: {company_name}")
                return True, "Company settings saved successfully"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error saving company settings: {e}")
        return False, f"Error saving company settings: {str(e)}"

def save_email_settings(engine, smtp_server=None, smtp_port=None, email_username=None, 
                       email_password=None, sender_email=None, sender_name=None):
    """Save email settings to database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                query = """
                    UPDATE aibesinsights_email_settings 
                    SET smtp_server = :smtp_server, smtp_port = :smtp_port, email_username = :email_username, 
                        email_password = :email_password, sender_email = :sender_email, sender_name = :sender_name, 
                        updated_date = CURRENT_TIMESTAMP
                    WHERE id = 1
                """
                conn.execute(text(query), {
                    "smtp_server": smtp_server, 
                    "smtp_port": smtp_port, 
                    "email_username": email_username,
                    "email_password": email_password, 
                    "sender_email": sender_email, 
                    "sender_name": sender_name
                })
                trans.commit()
                return True, "Email settings saved successfully"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error saving email settings: {e}")
        return False, f"Error saving email settings: {str(e)}"

# Updated function to work with single TIMESTAMP column
def save_target_settings(engine, target_type, target_year, target_month=None, target_week=None, 
                        sales_target=None, stands_target=None):
    """Save target settings to database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                # Check if target already exists
                check_query = """
                    SELECT id FROM aibesinsights_targets 
                    WHERE target_type = :target_type 
                    AND target_year = :target_year 
                    AND (:target_month IS NULL OR target_month = :target_month)
                    AND (:target_week IS NULL OR target_week = :target_week)
                """
                
                params = {
                    "target_type": target_type,
                    "target_year": target_year,
                    "target_month": target_month,
                    "target_week": target_week
                }
                
                result = conn.execute(text(check_query), params)
                existing_record = result.fetchone()
                
                if existing_record:
                    # Update existing record
                    update_query = """
                        UPDATE aibesinsights_targets 
                        SET sales_target = :sales_target, stands_target = :stands_target, last_updated = CURRENT_TIMESTAMP
                        WHERE id = :id
                    """
                    conn.execute(text(update_query), {
                        "sales_target": sales_target,
                        "stands_target": stands_target,
                        "id": existing_record[0]
                    })
                else:
                    # Insert new record
                    insert_query = """
                        INSERT INTO aibesinsights_targets 
                        (target_type, target_year, target_month, target_week, sales_target, stands_target)
                        VALUES (:target_type, :target_year, :target_month, :target_week, :sales_target, :stands_target)
                    """
                    conn.execute(text(insert_query), {
                        "target_type": target_type,
                        "target_year": target_year,
                        "target_month": target_month,
                        "target_week": target_week,
                        "sales_target": sales_target,
                        "stands_target": stands_target
                    })
                
                trans.commit()
                return True, f"{target_type.capitalize()} targets saved successfully"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error saving {target_type} targets: {e}")
        return False, f"Error saving {target_type} targets: {str(e)}"

def save_project_target_settings(engine, project_id, target_type, target_year, target_month=None, target_week=None, 
                                sales_target=None, stands_target=None):
    """Save project-specific target settings to database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                # Check if target already exists
                check_query = """
                    SELECT id FROM aibesinsights_project_targets 
                    WHERE project_id = :project_id
                    AND target_type = :target_type 
                    AND target_year = :target_year 
                    AND (:target_month IS NULL OR target_month = :target_month)
                    AND (:target_week IS NULL OR target_week = :target_week)
                """
                
                params = {
                    "project_id": project_id,
                    "target_type": target_type,
                    "target_year": target_year,
                    "target_month": target_month,
                    "target_week": target_week
                }
                
                result = conn.execute(text(check_query), params)
                existing_record = result.fetchone()
                
                if existing_record:
                    # Update existing record
                    update_query = """
                        UPDATE aibesinsights_project_targets 
                        SET sales_target = :sales_target, stands_target = :stands_target, last_updated = CURRENT_TIMESTAMP
                        WHERE id = :id
                    """
                    conn.execute(text(update_query), {
                        "sales_target": sales_target,
                        "stands_target": stands_target,
                        "id": existing_record[0]
                    })
                else:
                    # Insert new record
                    insert_query = """
                        INSERT INTO aibesinsights_project_targets 
                        (project_id, target_type, target_year, target_month, target_week, sales_target, stands_target)
                        VALUES (:project_id, :target_type, :target_year, :target_month, :target_week, :sales_target, :stands_target)
                    """
                    conn.execute(text(insert_query), {
                        "project_id": project_id,
                        "target_type": target_type,
                        "target_year": target_year,
                        "target_month": target_month,
                        "target_week": target_week,
                        "sales_target": sales_target,
                        "stands_target": stands_target
                    })
                
                trans.commit()
                return True, f"Project {target_type} targets saved successfully"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error saving project {target_type} targets: {e}")
        return False, f"Error saving project {target_type} targets: {str(e)}"

def save_agent_target_settings(engine, agent_id, agent_name, project_id, target_month, monthly_target, stands_target, weekly_target, yearly_target):
    """Save agent-specific target settings to database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                # Check if target already exists
                check_query = """
                    SELECT id FROM analytic_agent_targets
                    WHERE agent_id = :agent_id AND project_id = :project_id AND target_month = :target_month
                """

                params = {
                    "agent_id": agent_id,
                    "project_id": project_id,
                    "target_month": target_month
                }

                result = conn.execute(text(check_query), params)
                existing_record = result.fetchone()

                if existing_record:
                    # Update existing record
                    update_query = """
                        UPDATE analytic_agent_targets
                        SET agent_name = :agent_name, monthly_target = :monthly_target,
                            stands_target = :stands_target,
                            weekly_target = :weekly_target, yearly_target = :yearly_target,
                            last_updated = CURRENT_TIMESTAMP
                        WHERE id = :id
                    """
                    conn.execute(text(update_query), {
                        "agent_name": agent_name,
                        "monthly_target": monthly_target,
                        "stands_target": stands_target,
                        "weekly_target": weekly_target,
                        "yearly_target": yearly_target,
                        "id": existing_record[0]
                    })
                else:
                    # Insert new record
                    insert_query = """
                        INSERT INTO analytic_agent_targets
                        (agent_id, agent_name, project_id, target_month, monthly_target, stands_target, weekly_target, yearly_target)
                        VALUES (:agent_id, :agent_name, :project_id, :target_month, :monthly_target, :stands_target, :weekly_target, :yearly_target)
                    """
                    conn.execute(text(insert_query), {
                        "agent_id": agent_id,
                        "agent_name": agent_name,
                        "project_id": project_id,
                        "target_month": target_month,
                        "monthly_target": monthly_target,
                        "stands_target": stands_target,
                        "weekly_target": weekly_target,
                        "yearly_target": yearly_target
                    })

                trans.commit()
                return True, f"Agent targets saved successfully"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error saving agent targets: {e}")
        return False, f"Error saving agent targets: {str(e)}"

def delete_agent_target_settings(engine, agent_id, project_id):
    """Delete agent target settings from database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                delete_query = """
                    DELETE FROM analytic_agent_targets
                    WHERE agent_id = :agent_id AND project_id = :project_id
                """
                result = conn.execute(text(delete_query), {
                    "agent_id": agent_id,
                    "project_id": project_id
                })
                
                trans.commit()
                if result.rowcount > 0:
                    return True, f"Agent targets deleted successfully"
                else:
                    return False, "No agent targets found to delete"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error deleting agent targets: {e}")
        return False, f"Error deleting agent targets: {str(e)}"

def delete_target_settings(engine, target_type, target_year, target_month=None, target_week=None):
    """Delete target settings from database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                # Delete target record
                delete_query = """
                    DELETE FROM aibesinsights_targets 
                    WHERE target_type = :target_type 
                    AND target_year = :target_year 
                    AND (:target_month IS NULL OR target_month = :target_month)
                    AND (:target_week IS NULL OR target_week = :target_week)
                """
                
                params = {
                    "target_type": target_type,
                    "target_year": target_year,
                    "target_month": target_month,
                    "target_week": target_week
                }
                
                result = conn.execute(text(delete_query), params)
                rows_affected = result.rowcount
                
                trans.commit()
                
                if rows_affected > 0:
                    return True, f"{target_type.capitalize()} targets deleted successfully"
                else:
                    return False, f"No {target_type} targets found for the specified criteria"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error deleting {target_type} targets: {e}")
        return False, f"Error deleting {target_type} targets: {str(e)}"

def delete_project_target_settings(engine, project_id, target_type, target_year, target_month=None, target_week=None):
    """Delete project-specific target settings from database"""
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                # Delete project target record
                delete_query = """
                    DELETE FROM aibesinsights_project_targets 
                    WHERE project_id = :project_id
                    AND target_type = :target_type 
                    AND target_year = :target_year 
                    AND (:target_month IS NULL OR target_month = :target_month)
                    AND (:target_week IS NULL OR target_week = :target_week)
                """
                
                params = {
                    "project_id": project_id,
                    "target_type": target_type,
                    "target_year": target_year,
                    "target_month": target_month,
                    "target_week": target_week
                }
                
                result = conn.execute(text(delete_query), params)
                rows_affected = result.rowcount
                
                trans.commit()
                
                if rows_affected > 0:
                    return True, f"Project {target_type} targets deleted successfully"
                else:
                    return False, f"No project {target_type} targets found for the specified criteria"
            except Exception as e:
                trans.rollback()
                raise e
    except Exception as e:
        logger.error(f"Error deleting project {target_type} targets: {e}")
        return False, f"Error deleting project {target_type} targets: {str(e)}"

def get_company_settings(engine):
    """Get current company settings from database - always fetch fresh data"""
    try:
        # First, check if running from exe and logo.png exists
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
            logos_dir = os.path.join(base_dir, "logos")
            logo_path = os.path.join(logos_dir, "logo.png")
            
            if os.path.exists(logo_path):
                logger.info(f"Using logo from exe location: {logo_path}")
                # Return settings with exe logo path
                return {
                    'company_name': 'AIBES Real Estate',
                    'logo_path': logo_path,
                    'updated_date': None
                }
        
        # Always bypass cache and fetch directly from database
        query = "SELECT company_name, logo_path, updated_date FROM aibesinsights_company_settings WHERE id = 1"
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        
        if not result.empty:
            row = result.iloc[0]
            # Ensure company_name is never empty - use default if needed
            company_name = row['company_name'] if row['company_name'] and str(row['company_name']).strip() else 'AIBES Real Estate'
            settings_data = {
                'company_name': company_name,
                'logo_path': row['logo_path'],
                'updated_date': row['updated_date']
            }
            logger.info(f"Fetched fresh company settings from database: {company_name}")
            return settings_data
        else:
            # Return defaults
            logger.warning("No company settings found in database")
            return {
                'company_name': 'AIBES Real Estate',
                'logo_path': None,
                'updated_date': None
            }
    except Exception as e:
        logger.error(f"Error getting company settings: {e}")
        return {
            'company_name': 'AIBES Real Estate',
            'logo_path': None,
            'updated_date': None
        }

def get_email_settings(engine):
    """Get current email settings from database - always fetch fresh data"""
    try:
        query = """
        SELECT smtp_server, smtp_port, email_username, email_password, 
               sender_email, sender_name, updated_date 
        FROM aibesinsights_email_settings WHERE id = 1
        """
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        
        if not result.empty:
            row = result.iloc[0]
            settings_data = {
                'smtp_server': row['smtp_server'] or 'smtp.gmail.com',
                'smtp_port': row['smtp_port'] or 587,
                'email_username': row['email_username'],
                'email_password': row['email_password'],
                'sender_email': row['sender_email'],
                'sender_name': row['sender_name'] or 'AIBES Reports',
                'updated_date': row['updated_date']
            }
            logger.info(f"Fetched fresh email settings from database")
            return settings_data
        else:
            # Return defaults
            logger.warning("No email settings found in database")
            return {
                'smtp_server': 'smtp.gmail.com',
                'smtp_port': 587,
                'email_username': None,
                'email_password': None,
                'sender_email': None,
                'sender_name': 'AIBES Reports',
                'updated_date': None
            }
    except Exception as e:
        logger.error(f"Error getting email settings: {e}")
        return {
            'smtp_server': 'smtp.gmail.com',
            'smtp_port': 587,
            'email_username': None,
            'email_password': None,
            'sender_email': None,
            'sender_name': 'AIBES Reports',
            'updated_date': None
        }

def get_all_targets(engine):
    """Get all targets from database"""
    try:
        query = """
        SELECT target_type, target_year, target_month, target_week, sales_target, stands_target, last_updated
        FROM aibesinsights_targets
        ORDER BY target_type, target_year, target_month, target_week
        """
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        return result
    except Exception as e:
        logger.error(f"Error getting targets: {e}")
        return pd.DataFrame()

def get_all_project_targets(engine):
    """Get all project targets from database with project names"""
    try:
        query = """
        SELECT pt.project_id, p.name as project_name, pt.target_type, pt.target_year, 
               pt.target_month, pt.target_week, pt.sales_target, pt.stands_target, pt.last_updated
        FROM aibesinsights_project_targets pt
        LEFT JOIN Projects p ON pt.project_id = p.id
        ORDER BY pt.project_id, pt.target_type, pt.target_year, pt.target_month, pt.target_week
        """
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        return result
    except Exception as e:
        logger.error(f"Error getting project targets: {e}")
        return pd.DataFrame()

def get_all_agent_targets(engine):
    """Get all agent targets from database with agent and project names"""
    try:
        query = """
        SELECT at.agent_id, at.agent_name, at.project_id, p.name as project_name,
               at.target_month, at.monthly_target, at.stands_target, at.weekly_target, at.yearly_target, at.last_updated
        FROM analytic_agent_targets at
        LEFT JOIN Projects p ON at.project_id = p.id
        ORDER BY at.agent_name, at.project_id, at.target_month
        """
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        return result
    except Exception as e:
        logger.error(f"Error getting agent targets: {e}")
        return pd.DataFrame()

def get_projects_list(engine):
    """Get list of projects from database"""
    try:
        query = "SELECT id, name FROM Projects ORDER BY name"
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        return result
    except Exception as e:
        logger.error(f"Error getting projects list: {e}")
        return pd.DataFrame()

def get_agents_list(engine):
    """Get list of agents from database"""
    try:
        # Simple query to get all agents with id and agent_name
        query = "SELECT id, agent_name FROM agents ORDER BY agent_name"
        result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
        
        if result.empty:
            logger.warning("No agents found in database")
            return pd.DataFrame(columns=['id', 'agent_name'])
        
        return result
    except Exception as e:
        logger.error(f"Error getting agents list: {e}")
        return pd.DataFrame(columns=['id', 'agent_name'])

def save_logo_file(logo_data, filename):
    """Save uploaded logo to file system"""
    try:
        # Create logos directory in the application root
        app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        logos_dir = os.path.join(app_root, "logos")
        if not os.path.exists(logos_dir):
            os.makedirs(logos_dir)
        
        # Create unique filename
        file_extension = os.path.splitext(filename)[1]
        unique_filename = f"logo_{uuid.uuid4().hex}{file_extension}"
        file_path = os.path.join(logos_dir, unique_filename)
        
        # Save file
        with open(file_path, 'wb') as f:
            f.write(logo_data)
        
        return file_path
    except Exception as e:
        logger.error(f"Error saving logo file: {e}")
        return None

# Callbacks for settings functionality
@callback(
    [Output('logo-upload-status', 'children'),
     Output('logo-preview-section', 'children')],
    Input('upload-logo', 'contents'),
    State('upload-logo', 'filename'),
    prevent_initial_call=True
)
def handle_logo_upload(contents, filename):
    """Handle logo upload and preview"""
    if contents is not None:
        try:
            # Parse the uploaded content
            content_type, content_string = contents.split(',')
            decoded = base64.b64decode(content_string)
            
            # Validate image
            try:
                img = Image.open(BytesIO(decoded))
                img.verify()
            except Exception:
                return [dbc.Alert([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Invalid image file"
                ], color="danger"), None]
            
            # Create preview
            preview = html.Div([
                dbc.Card([
                    dbc.CardHeader("Logo Preview", className="fw-bold"),
                    dbc.CardBody([
                        html.Div([
                            html.Img(
                                src=contents,
                                style={'max-width': '200px', 'max-height': '100px'}
                            )
                        ], className="text-center"),
                        html.Small(f"File: {filename}", className="text-muted d-block text-center mt-2")
                    ])
                ], className="shadow-sm")
            ], className="mt-3")
            
            return [dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                f"Logo ready for upload: {filename}"
            ], color="success"), preview]
            
        except Exception as e:
            return [dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                f"Error processing logo: {str(e)}"
            ], color="danger"), None]
    
    return ["", None]

# Callback to control visibility of project target period containers
@callback(
    [Output('project-target-month-container', 'style'),
     Output('project-target-week-container', 'style'),
     Output('project-target-yearly-container', 'style')],
    Input('project-target-type', 'value')
)
def update_project_target_visibility(target_type):
    """Show/hide the appropriate project target period container"""
    if target_type == 'monthly':
        return [{"display": "block"}, {"display": "none"}, {"display": "none"}]
    elif target_type == 'weekly':
        return [{"display": "none"}, {"display": "block"}, {"display": "none"}]
    else:  # yearly
        return [{"display": "none"}, {"display": "none"}, {"display": "block"}]

# Callbacks for delete target confirmation
@callback(
    [Output('delete-target-modal', 'is_open'),
     Output('delete-target-modal-body', 'children'),
     Output('delete-target-type', 'data')],
    [Input('delete-yearly-targets-btn', 'n_clicks'),
     Input('delete-monthly-targets-btn', 'n_clicks'),
     Input('delete-weekly-targets-btn', 'n_clicks'),
     Input('delete-project-targets-btn', 'n_clicks'),
     Input('delete-agent-targets-btn', 'n_clicks'),
     Input('cancel-delete-target-btn', 'n_clicks'),
     Input('confirm-delete-target-btn', 'n_clicks')],
    [State('year-target-year', 'value'),
     State('month-target-year', 'value'),
     State('month-target-month', 'value'),
     State('week-target-year', 'value'),
     State('week-target-week', 'value'),
     State('project-target-project', 'value'),
     State('project-target-type', 'value'),
     State('project-target-year', 'value'),
     State('project-target-month-select', 'value'),
     State('project-target-week-select', 'value'),
     State('agent-target-agent', 'value'),
     State('agent-target-project', 'value')],
    prevent_initial_call=True
)
def control_delete_target_modal(yearly_clicks, monthly_clicks, weekly_clicks, project_clicks, agent_clicks,
                              cancel_clicks, confirm_clicks,
                              year_target_year, month_target_year, month_target_month,
                              week_target_year, week_target_week,
                              project_id, project_target_type, project_target_year,
                              project_target_month, project_target_week,
                              agent_id, agent_project_id):
    """Control delete target confirmation modal"""
    ctx = dash.callback_context
    if not ctx.triggered:
        return False, ""
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    # Handle opening the modal
    if trigger_id in ['delete-yearly-targets-btn', 'delete-monthly-targets-btn', 'delete-weekly-targets-btn', 'delete-project-targets-btn', 'delete-agent-targets-btn']:
        if trigger_id == 'delete-yearly-targets-btn':
            message = f"Are you sure you want to delete yearly targets for {year_target_year}?"
            return True, message, 'yearly'
        elif trigger_id == 'delete-monthly-targets-btn':
            month_names = {
                1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
                7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December"
            }
            month_name = month_names.get(month_target_month, f"Month {month_target_month}")
            message = f"Are you sure you want to delete monthly targets for {month_target_year} - {month_name}?"
            return True, message, 'monthly'
        elif trigger_id == 'delete-weekly-targets-btn':
            message = f"Are you sure you want to delete weekly targets for {week_target_year} - Week {week_target_week}?"
            return True, message, 'weekly'
        elif trigger_id == 'delete-project-targets-btn':
            if not project_id:
                return False, "Please select a project first.", None
            
            # Get project name
            engine = get_db_engine()
            if engine:
                projects_df = get_projects_list(engine)
                project_name = "Unknown Project"
                if not projects_df.empty:
                    project_row = projects_df[projects_df['id'] == project_id]
                    if not project_row.empty:
                        project_name = project_row.iloc[0]['name']
                
                if project_target_type == 'yearly':
                    message = f"Are you sure you want to delete yearly targets for project '{project_name}' in {project_target_year}?"
                elif project_target_type == 'monthly':
                    month_names = {
                        1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
                        7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December"
                    }
                    month_name = month_names.get(project_target_month, f"Month {project_target_month}")
                    message = f"Are you sure you want to delete monthly targets for project '{project_name}' in {project_target_year} - {month_name}?"
                else:  # weekly
                    message = f"Are you sure you want to delete weekly targets for project '{project_name}' in {project_target_year} - Week {project_target_week}?"
                return True, message, 'project'
            else:
                return False, "Database connection error.", None
        
        elif trigger_id == 'delete-agent-targets-btn':
            if not agent_id or not agent_project_id:
                return False, "Please select an agent and project first.", None
            
            # Get agent and project names
            engine = get_db_engine()
            if engine:
                # Get agent name
                agents_df = get_agents_list(engine)
                agent_name = "Unknown Agent"
                if not agents_df.empty:
                    agent_row = agents_df[agents_df['id'] == agent_id]
                    if not agent_row.empty:
                        agent_name = agent_row.iloc[0].get('agent_name', agent_name)
                
                # Get project name
                projects_df = get_projects_list(engine)
                project_name = "Unknown Project"
                if not projects_df.empty:
                    project_row = projects_df[projects_df['id'] == agent_project_id]
                    if not project_row.empty:
                        project_name = project_row.iloc[0]['name']
                
                message = f"Are you sure you want to delete targets for agent '{agent_name}' in project '{project_name}'?"
                return True, message, 'agent'
            else:
                return False, "Database connection error.", None
    
    # Handle closing the modal
    elif trigger_id in ['cancel-delete-target-btn', 'confirm-delete-target-btn']:
        return False, "", None
    
    return False, ""

# Combined callback for loading current settings
@callback(
    [Output('company-name-input', 'value'),
     Output('smtp-server-input', 'value'),
     Output('smtp-port-input', 'value'),
     Output('email-username-input', 'value'),
     Output('sender-email-input', 'value'),
     Output('sender-name-input', 'value'),
     Output('current-settings-display', 'children'),
     Output('current-targets-display', 'children'),
     Output('project-target-project', 'options'),
     Output('agent-target-agent', 'options'),
     Output('agent-target-project', 'options'),
     Output('admin-mgmt-card', 'style')],
    Input('targets-collapse', 'is_open')
)
def load_current_settings(is_open):
    """Load current settings into form fields when targets section is opened - always fetch fresh data"""
    engine = get_db_engine()
    if not engine:
        error_display = dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            "Database not connected. Please connect to a database first."
        ], color="warning")
        logger.warning("Database engine not available in load_current_settings")
        return ["", "", "", "", "", "", error_display, error_display, [], {"display": "none"}]
    
    # Clear any cached settings to ensure fresh data
    clear_settings_cache()
    logger.info("Cleared settings cache and loading fresh data from database")
    
    # Initialize settings tables if needed
    init_database_settings(engine)
    
    # Always fetch fresh data directly from database
    company_settings = get_company_settings(engine)
    email_settings = get_email_settings(engine)
    targets_display = get_targets_display(engine)
    
    # Get projects for dropdown
    projects_df = get_projects_list(engine)
    project_options = []
    if not projects_df.empty:
        for _, row in projects_df.iterrows():
            project_options.append({
                "label": row['name'],
                "value": row['id']
            })
    
    # Get agents for dropdown
    agents_df = get_agents_list(engine)
    agent_options = []
    if not agents_df.empty:
        for _, row in agents_df.iterrows():
            agent_name = row.get('agent_name', '') or f"Agent ID: {row['id']}"
            agent_options.append({
                "label": f"{agent_name} (ID: {row['id']})",
                "value": row['id']
            })
    
    # Admin Check - verify user is admin from their session data
    user_data = session.get('user_data', {})
    admin_style = {"display": "block"} if user_data.get('role') == 'admin' else {"display": "none"}
    
    logger.info(f"Loaded settings - Company: {company_settings['company_name']}, Email User: {email_settings['email_username']}")

    return [
        company_settings['company_name'],
        email_settings['smtp_server'],
        email_settings['smtp_port'],
        email_settings['email_username'],
        email_settings['sender_email'],
        email_settings['sender_name'],
        get_current_settings_display(engine),
        targets_display,
        project_options,
        agent_options,
        project_options,  # Same options for agent project dropdown
        admin_style
    ]

@callback(
    [Output("admin-user-table-container", "children"),
     Output("admin-total-users-count", "children"),
     Output("admin-active-users-count", "children")],
    [Input("user-mgmt-collapse", "is_open"),
     Input("admin-confirm-add-user", "n_clicks"),
     Input("admin-confirm-delete-user", "n_clicks"),
     Input("admin-confirm-reset-pwd", "n_clicks"),
     Input("admin-confirm-change-role", "n_clicks"),
     Input("admin-refresh-user-table-btn", "n_clicks")],
    prevent_initial_call=False
)
def refresh_admin_user_table(is_open, *args):
    """Refresh admin user table - always fetch fresh data from aibes_analytics_user table"""
    if not is_open: 
        return [no_update]*3
    
    engine = get_db_engine()
    if not engine: 
        logger.warning("Database not connected in refresh_admin_user_table")
        return ["No DB Connection", "0", "0"]
    
    # Clear cache to ensure fresh data
    clear_settings_cache()
    logger.info("Refreshing admin user table with fresh database data")
    
    from apps.auth import get_all_users
    users = get_all_users(engine)
    if not users: 
        logger.warning("No users found in database")
        return ["No users found", "0", "0"]
    
    total_users = len(users)
    active_users = sum(1 for u in users if u.get('is_active', 0) == 1)
    
    logger.info(f"Found {total_users} total users, {active_users} active users")
    
    rows = []
    for u in users:
        # Handle both 'role' and 'user_role' field names
        user_role = u.get('user_role') or u.get('role', 'user')
        role_badge = dbc.Badge(user_role.upper(), color="info" if user_role.lower() == 'admin' else "secondary")
        
        # Active check: last login within 10 mins
        is_active = False
        if u.get('last_login'):
            try:
                last = pd.to_datetime(u['last_login'])
                is_active = (datetime.now() - last).total_seconds() < 600
            except: pass
        
        status = html.Div([
            html.Span([html.I(className="fas fa-circle text-success me-1"), "Online"] if is_active else "Offline", className="small text-muted d-block"),
            dbc.Badge("ACTIVE" if u.get('is_active') else "INACTIVE", color="success" if u.get('is_active') else "danger", className="mt-1")
        ])
        
        rows.append(html.Tr([
            html.Td(u.get('username', 'N/A'), className="fw-bold"),
            html.Td(u.get('email', 'N/A')),
            html.Td(role_badge),
            html.Td(status),
            html.Td(str(u.get('last_login', '')) if u.get('last_login') else "Never"),
            html.Td([
                dbc.ButtonGroup([
                    dbc.Button(html.I(className="fas fa-key me-1"), id={"type": "admin-btn-reset", "id": u['id']}, size="sm", color="warning", title="Reset Password"),
                    dbc.Button(html.I(className="fas fa-user-tag me-1"), id={"type": "admin-btn-role", "id": u['id']}, size="sm", color="info", title="Change Role"),
                    dbc.Button(html.I(className="fas fa-trash me-1"), id={"type": "admin-btn-delete", "id": u['id']}, size="sm", color="danger", title="Delete User"),
                ])
            ])
        ]))
    
    table = dbc.Table([
        html.Thead(html.Tr([html.Th("Username"), html.Th("Email"), html.Th("Role"), html.Th("Status"), html.Th("Last Login"), html.Th("Actions")])),
        html.Tbody(rows)
    ], bordered=True, hover=True, striped=True, className="mt-3")
    
    return table, str(total_users), str(active_users)

@callback(
    [Output("admin-add-user-modal", "is_open"),
     Output("admin-delete-user-modal", "is_open"),
     Output("admin-reset-pwd-modal", "is_open"),
     Output("admin-change-role-modal", "is_open"),
     Output("admin-selected-user-id", "data"),
     Output("admin-reset-pwd-text", "children"),
     Output("admin-change-role-text", "children"),
     Output("admin-delete-user-text", "children"),
     Output("admin-new-role", "value")],
    [Input("admin-add-user-btn", "n_clicks"),
     Input("admin-cancel-add-user", "n_clicks"),
     Input("admin-confirm-add-user", "n_clicks"),
     Input({"type": "admin-btn-delete", "id": ALL}, "n_clicks"),
     Input("admin-cancel-delete-user", "n_clicks"),
     Input("admin-confirm-delete-user", "n_clicks"),
     Input({"type": "admin-btn-reset", "id": ALL}, "n_clicks"),
     Input("admin-cancel-reset-pwd", "n_clicks"),
     Input("admin-confirm-reset-pwd", "n_clicks"),
     Input({"type": "admin-btn-role", "id": ALL}, "n_clicks"),
     Input("admin-cancel-change-role", "n_clicks"),
     Input("admin-confirm-change-role", "n_clicks")],
    prevent_initial_call=True
)
def control_admin_modals(*args):
    trigger = ctx.triggered_id
    if not trigger: return [False]*4 + [None, "", "", "", "user"]
    
    # Ensure the trigger was an actual click (n_clicks > 0) to prevent auto-opening on render
    if not ctx.triggered[0]['value']:
        return [False, False, False, False, no_update, no_update, no_update, no_update, no_update]

    # Open add user modal
    if trigger == "admin-add-user-btn": 
        return True, False, False, False, None, "", "", "", "user"
    
    # Close add user modal
    if trigger in ["admin-cancel-add-user", "admin-confirm-add-user"]:
        return False, False, False, False, None, "", "", "", "user"
    
    if isinstance(trigger, dict):
        uid = trigger['id']
        engine = get_db_engine()
        from apps.auth import get_user_by_id
        user = get_user_by_id(engine, uid)
        uname = user['username'] if user else "Unknown"
        user_role = user.get('user_role') or user.get('role', 'user') if user else 'user'
        
        # Delete button clicked
        if trigger['type'] == "admin-btn-delete": 
            return False, True, False, False, uid, "", "", f"Are you sure you want to delete user '{uname}'? This action cannot be undone.", "user"
        
        # Reset password button clicked
        if trigger['type'] == "admin-btn-reset": 
            return False, False, True, False, uid, f"Set new password for '{uname}':", "", "", "user"
        
        # Change role button clicked
        if trigger['type'] == "admin-btn-role": 
            return False, False, False, True, uid, "", f"Change role for '{uname}':", "", user_role
    
    # Close delete modal
    if trigger in ["admin-cancel-delete-user", "admin-confirm-delete-user"]:
        return no_update, False, no_update, no_update, no_update, no_update, no_update, no_update, no_update
    
    # Close reset password modal
    if trigger in ["admin-cancel-reset-pwd", "admin-confirm-reset-pwd"]:
        return no_update, no_update, False, no_update, no_update, no_update, no_update, no_update, no_update
    
    # Close change role modal
    if trigger in ["admin-cancel-change-role", "admin-confirm-change-role"]:
        return no_update, no_update, no_update, False, no_update, no_update, no_update, no_update, no_update
            
    return no_update

@callback(
    Output("admin-add-user-status", "children"),
    Input("admin-confirm-add-user", "n_clicks"),
    [State("admin-add-username", "value"), State("admin-add-email", "value"),
     State("admin-add-first-name", "value"), State("admin-add-last-name", "value"),
     State("admin-add-password", "value"), State("admin-add-role", "value")],
    prevent_initial_call=True
)
def admin_process_add(n, u, e, fn, ln, p, r):
    if not n: return ""
    from apps.auth import register_user
    res = register_user(get_db_engine(), u, e, p, user_role=r, first_name=fn, last_name=ln)
    return dbc.Alert(res['message'], color="success" if res['success'] else "danger")

@callback(
    Output("admin-delete-user-status", "children"),
    Input("admin-confirm-delete-user", "n_clicks"),
    State("admin-selected-user-id", "data"),
    prevent_initial_call=True
)
def admin_process_del(n, uid):
    if not n: return ""
    from apps.auth import delete_user
    res = delete_user(get_db_engine(), uid)
    return dbc.Alert(res['message'], color="success" if res['success'] else "danger")

@callback(
    Output("admin-reset-pwd-status", "children"),
    Input("admin-confirm-reset-pwd", "n_clicks"),
    [State("admin-selected-user-id", "data"),
     State("admin-new-password", "value")],
    prevent_initial_call=True
)
def admin_process_reset(n, uid, pwd):
    if not n or not pwd: return dbc.Alert("Please enter a new password", color="warning")
    from apps.auth import admin_reset_password
    res = admin_reset_password(get_db_engine(), uid, pwd)
    return dbc.Alert(res['message'], color="success" if res['success'] else "danger")

@callback(
    Output("admin-change-role-status", "children"),
    Input("admin-confirm-change-role", "n_clicks"),
    [State("admin-selected-user-id", "data"),
     State("admin-new-role", "value")],
    prevent_initial_call=True
)
def admin_process_role(n, uid, role):
    if not n: return ""
    from apps.auth import update_user_role
    res = update_user_role(get_db_engine(), uid, role)
    return dbc.Alert(res['message'], color="success" if res['success'] else "danger")

@callback(
    [Output('current-settings-display', 'children', allow_duplicate=True),
     Output('current-targets-display', 'children', allow_duplicate=True)],
    [Input('save-company-settings-btn', 'n_clicks'),
     Input('save-email-settings-btn', 'n_clicks'),
     Input('save-yearly-targets-btn', 'n_clicks'),
     Input('save-monthly-targets-btn', 'n_clicks'),
     Input('save-weekly-targets-btn', 'n_clicks'),
     Input('save-project-targets-btn', 'n_clicks'),
     Input('save-agent-targets-btn', 'n_clicks'),
     Input('confirm-delete-target-btn', 'n_clicks')],
    [State('company-name-input', 'value'),
     State('upload-logo', 'contents'),
     State('upload-logo', 'filename'),
     State('smtp-server-input', 'value'),
     State('smtp-port-input', 'value'),
     State('email-username-input', 'value'),
     State('email-password-input', 'value'),
     State('sender-email-input', 'value'),
     State('sender-name-input', 'value'),
     State('year-target-year', 'value'),
     State('year-sales-target', 'value'),
     State('year-stands-target', 'value'),
     State('month-target-year', 'value'),
     State('month-target-month', 'value'),
     State('month-sales-target', 'value'),
     State('month-stands-target', 'value'),
     State('week-target-year', 'value'),
     State('week-target-week', 'value'),
     State('week-sales-target', 'value'),
     State('week-stands-target', 'value'),
     State('project-target-project', 'value'),
     State('project-target-type', 'value'),
     State('project-target-year', 'value'),
     State('project-target-month-select', 'value'),
     State('project-target-week-select', 'value'),
     State('project-sales-target', 'value'),
     State('project-stands-target', 'value'),
     State('agent-target-agent', 'value'),
     State('agent-target-project', 'value'),
     State('agent-target-month', 'value'),
     State('agent-monthly-target', 'value'),
     State('agent-stands-target', 'value'),
     State('agent-weekly-target', 'value'),
     State('agent-yearly-target', 'value'),
     State('delete-target-type', 'data')],
    prevent_initial_call=True
)
def save_settings(company_clicks, email_clicks, yearly_clicks, monthly_clicks, weekly_clicks, project_clicks, agent_clicks, delete_clicks,
                 company_name, logo_contents, logo_filename,
                 smtp_server, smtp_port, email_username, email_password, sender_email, sender_name,
                 year_target_year, year_sales_target, year_stands_target,
                 month_target_year, month_target_month, month_sales_target, month_stands_target,
                 week_target_year, week_target_week, week_sales_target, week_stands_target,
                 project_id, project_target_type, project_target_year, project_target_month, project_target_week,
                 project_sales_target, project_stands_target,
                 agent_id, agent_project_id, agent_target_month, agent_monthly_target, agent_stands_target, agent_weekly_target, agent_yearly_target, delete_target_type):
    """Save either company, email, or target settings based on which button was clicked"""
    ctx = dash.callback_context
    if not ctx.triggered:
        engine = get_db_engine()
        if engine:
            return [get_current_settings_display(engine), get_targets_display(engine)]
        else:
            error_alert = dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Database not connected. Please connect to a database first."
            ], color="warning")
            return [error_alert, error_alert]
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    engine = get_db_engine()
    if not engine:
        error_alert = dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            "Database not connected. Please connect to a database first."
        ], color="warning")
        return [error_alert, error_alert]
    
    # Initialize settings tables if needed
    init_database_settings(engine)
    
    if trigger_id == 'save-company-settings-btn':
        # Handle logo upload if provided
        logo_path = None
        
        if logo_contents and logo_filename:
            try:
                # Parse logo data
                content_type, content_string = logo_contents.split(',')
                logo_data = base64.b64decode(content_string)
                
                # Save logo file
                logo_path = save_logo_file(logo_data, logo_filename)
                if not logo_path:
                    error_alert = dbc.Alert([
                        html.I(className="fas fa-exclamation-triangle me-2"),
                        "Error saving logo file"
                    ], color="danger")
                    return [error_alert, get_targets_display(engine)]
                
            except Exception as e:
                error_alert = dbc.Alert([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    f"Error processing logo: {str(e)}"
                ], color="danger")
                return [error_alert, get_targets_display(engine)]
        
        # Save company settings
        success, message = save_company_settings(engine, company_name, logo_path)
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [alert, get_targets_display(engine)]
    
    elif trigger_id == 'save-email-settings-btn':
        # Save email settings
        success, message = save_email_settings(
            engine, smtp_server, smtp_port, email_username, email_password, sender_email, sender_name
        )
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [alert, get_targets_display(engine)]
    
    elif trigger_id == 'save-yearly-targets-btn':
        # Save yearly targets
        success, message = save_target_settings(
            engine, 'yearly', year_target_year, None, None, year_sales_target, year_stands_target
        )
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [get_current_settings_display(engine), alert]
    
    elif trigger_id == 'save-monthly-targets-btn':
        # Save monthly targets
        success, message = save_target_settings(
            engine, 'monthly', month_target_year, month_target_month, None, month_sales_target, month_stands_target
        )
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [get_current_settings_display(engine), alert]
    
    elif trigger_id == 'save-weekly-targets-btn':
        # Save weekly targets
        success, message = save_target_settings(
            engine, 'weekly', week_target_year, None, week_target_week, week_sales_target, week_stands_target
        )
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [get_current_settings_display(engine), alert]
    
    elif trigger_id == 'save-project-targets-btn':
        # Save project targets
        if not project_id:
            alert = dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Please select a project"
            ], color="warning")
            return [get_current_settings_display(engine), alert]
        
        # Determine target period based on target type
        target_month = None
        target_week = None
        if project_target_type == 'monthly':
            target_month = project_target_month
        elif project_target_type == 'weekly':
            target_week = project_target_week
        
        success, message = save_project_target_settings(
            engine, project_id, project_target_type, project_target_year, 
            target_month, target_week, project_sales_target, project_stands_target
        )
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [get_current_settings_display(engine), alert]
    
    elif trigger_id == 'save-agent-targets-btn':
        # Save agent targets
        if not agent_id or not agent_project_id:
            alert = dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Please select an agent and project"
            ], color="warning")
            return [get_current_settings_display(engine), alert]
        
        if not agent_monthly_target:
            alert = dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                "Please enter a monthly target"
            ], color="warning")
            return [get_current_settings_display(engine), alert]
        
        # Get agent name
        try:
            with engine.connect() as conn:
                result = conn.execute(text("SELECT (agent_name) as name FROM agents WHERE id = :agent_id"), {"agent_id": agent_id})
                agent_row = result.fetchone()
                if not agent_row:
                    alert = dbc.Alert([
                        html.I(className="fas fa-exclamation-triangle me-2"),
                        "Agent not found"
                    ], color="danger")
                    return [get_current_settings_display(engine), alert]
                agent_name = agent_row[0]
        except Exception as e:
            alert = dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                f"Error retrieving agent name: {str(e)}"
            ], color="danger")
            return [get_current_settings_display(engine), alert]
        
        success, message = save_agent_target_settings(
            engine, agent_id, agent_name, agent_project_id, agent_target_month,
            agent_monthly_target, agent_stands_target, agent_weekly_target, agent_yearly_target
        )
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [get_current_settings_display(engine), alert]
    
    elif trigger_id == 'confirm-delete-target-btn':
        if delete_target_type == 'agent':
            if agent_id and agent_project_id:
                success, message = delete_agent_target_settings(engine, agent_id, agent_project_id)
            else:
                success, message = False, "Agent and project not specified"
        elif delete_target_type == 'project':
            if project_id:
                # Determine target period based on target type
                target_month = None
                target_week = None
                if project_target_type == 'monthly':
                    target_month = project_target_month
                elif project_target_type == 'weekly':
                    target_week = project_target_week
                
                success, message = delete_project_target_settings(
                    engine, project_id, project_target_type, project_target_year,
                    target_month, target_week
                )
            else:
                success, message = False, "Project not specified"
        elif delete_target_type in ['yearly', 'monthly', 'weekly']:
            # Handle general targets deletion
            target_month = None
            target_week = None
            if delete_target_type == 'monthly':
                target_month = month_target_month
                target_year = month_target_year
            elif delete_target_type == 'weekly':
                target_week = week_target_week
                target_year = week_target_year
            else:  # yearly
                target_year = year_target_year
            
            success, message = delete_target_settings(
                engine, delete_target_type, target_year, target_month, target_week
            )
        else:
            success, message = False, "Unknown deletion type"
        
        alert = dbc.Alert([
            html.I(className="fas fa-check-circle me-2" if success else "fas fa-exclamation-triangle me-2"),
            message
        ], color="success" if success else "danger")
        
        return [get_current_settings_display(engine), alert]
    
    # Fallback case
    return [get_current_settings_display(engine), get_targets_display(engine)]

@callback(
    Output('test-email-status', 'children'),
    Input('send-test-email-btn', 'n_clicks'),
    State('test-email-input', 'value'),
    prevent_initial_call=True
)
def send_test_email(n_clicks, test_email):
    """Send a test email to verify settings"""
    if n_clicks and test_email:
        try:
            engine = get_db_engine()
            if not engine:
                return dbc.Alert([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Database not connected. Please connect to a database first."
                ], color="warning")
            
            # Get email settings
            email_settings = get_email_settings(engine)
            
            if not email_settings['smtp_server'] or not email_settings['email_username']:
                return dbc.Alert([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Email settings not configured. Please save email settings first."
                ], color="warning")
            
            # Try to send test email (this is a simplified example)
            # In a real implementation, you would use the actual email sending logic
            return dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                f"Test email functionality would send to {test_email}! (In a real implementation, this would actually send an email)"
            ], color="success")
        except Exception as e:
            return dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                f"Failed to send test email: {str(e)}"
            ], color="danger")
    
    return no_update

def get_current_settings_display(engine):
    """Get current settings display component"""
    if not engine:
        return dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            "Database not connected. Please connect to a database first."
        ], color="warning")
    
    # Initialize settings tables if needed
    init_database_settings(engine)
    
    company_settings = get_company_settings(engine)
    email_settings = get_email_settings(engine)
    
    # Logo preview
    logo_preview = "No logo uploaded"
    if company_settings['logo_path'] and os.path.exists(company_settings['logo_path']):
        try:
            logo_filename = os.path.basename(company_settings['logo_path'])
            logo_preview = html.Img(
                src=f"/serve-logo/{logo_filename}",
                style={'max-width': '150px', 'max-height': '75px'}
            )
        except:
            logo_preview = "Logo file not found"
    elif company_settings['logo_path']:
        # If logo path exists but file not found, show path
        logo_preview = f"Logo path: {company_settings['logo_path']}"
    
    return dbc.Row([
        dbc.Col([
            html.H6("Company Settings", className="fw-bold mb-1"),
            html.P(f"Name: {company_settings['company_name']}", className="mb-1"),
            html.Div([html.Strong("Logo: "), logo_preview], className="mb-3"),
            html.Small(f"Last updated: {company_settings['updated_date'] or 'Never'}", className="text-muted d-block mb-3"),
        ], width=12, md=6),
        dbc.Col([
            html.H6("Email Settings", className="fw-bold mb-1"),
            html.P(f"SMTP Server: {email_settings['smtp_server']}:{email_settings['smtp_port']}", className="mb-1"),
            html.P(f"Username: {email_settings['email_username'] or 'Not set'}", className="mb-1"),
            html.P(f"Sender: {email_settings['sender_email']} ({email_settings['sender_name']})", className="mb-1"),
            html.Small(f"Last updated: {email_settings['updated_date'] or 'Never'}", className="text-muted d-block"),
        ], width=12, md=6),
    ])

def get_targets_display(engine):
    """Get current targets display component"""
    try:
        targets_df = get_all_targets(engine)
        project_targets_df = get_all_project_targets(engine)
        agent_targets_df = get_all_agent_targets(engine)
        
        if targets_df.empty and project_targets_df.empty and agent_targets_df.empty:
            return dbc.Alert([
                html.I(className="fas fa-info-circle me-2"),
                "No targets have been set yet."
            ], color="info")
        
        # Group targets by type
        yearly_targets = targets_df[targets_df['target_type'] == 'yearly']
        monthly_targets = targets_df[targets_df['target_type'] == 'monthly']
        weekly_targets = targets_df[targets_df['target_type'] == 'weekly']
        
        # Group project targets by type
        project_yearly_targets = project_targets_df[project_targets_df['target_type'] == 'yearly']
        project_monthly_targets = project_targets_df[project_targets_df['target_type'] == 'monthly']
        project_weekly_targets = project_targets_df[project_targets_df['target_type'] == 'weekly']
        
        target_cards = []
        
        # Yearly targets card
        if not yearly_targets.empty or not project_yearly_targets.empty:
            yearly_rows = []
            
            # Overall yearly targets
            for _, row in yearly_targets.iterrows():
                yearly_rows.append(
                    html.Tr([
                        html.Td("Overall"),
                        html.Td(row['target_year']),
                        html.Td(f"${row['sales_target']:,.2f}" if row['sales_target'] else "Not set"),
                        html.Td(row['stands_target'] if row['stands_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            # Project yearly targets
            for _, row in project_yearly_targets.iterrows():
                yearly_rows.append(
                    html.Tr([
                        html.Td(f"Project: {row['project_name']}" if row['project_name'] else f"Project ID: {row['project_id']}"),
                        html.Td(row['target_year']),
                        html.Td(f"${row['sales_target']:,.2f}" if row['sales_target'] else "Not set"),
                        html.Td(row['stands_target'] if row['stands_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            target_cards.append(
                dbc.Card([
                    dbc.CardHeader(html.H6("Yearly Targets", className="mb-0")),
                    dbc.CardBody([
                        dbc.Table([
                            html.Thead([
                                html.Tr([
                                    html.Th("Target For"),
                                    html.Th("Year"),
                                    html.Th("Sales Target"),
                                    html.Th("Stands Target"),
                                    html.Th("Last Updated")
                                ])
                            ]),
                            html.Tbody(yearly_rows)
                        ], striped=True, bordered=True, hover=True, responsive=True, size="sm")
                    ])
                ], className="mb-3")
            )
        
        # Monthly targets card
        if not monthly_targets.empty or not project_monthly_targets.empty:
            monthly_rows = []
            month_names = {
                1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"
            }
            
            # Overall monthly targets
            for _, row in monthly_targets.iterrows():
                month_name = month_names.get(row['target_month'], f"Month {row['target_month']}")
                monthly_rows.append(
                    html.Tr([
                        html.Td("Overall"),
                        html.Td(f"{row['target_year']}-{month_name}"),
                        html.Td(f"${row['sales_target']:,.2f}" if row['sales_target'] else "Not set"),
                        html.Td(row['stands_target'] if row['stands_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            # Project monthly targets
            for _, row in project_monthly_targets.iterrows():
                month_name = month_names.get(row['target_month'], f"Month {row['target_month']}")
                monthly_rows.append(
                    html.Tr([
                        html.Td(f"Project: {row['project_name']}" if row['project_name'] else f"Project ID: {row['project_id']}"),
                        html.Td(f"{row['target_year']}-{month_name}"),
                        html.Td(f"${row['sales_target']:,.2f}" if row['sales_target'] else "Not set"),
                        html.Td(row['stands_target'] if row['stands_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            target_cards.append(
                dbc.Card([
                    dbc.CardHeader(html.H6("Monthly Targets", className="mb-0")),
                    dbc.CardBody([
                        dbc.Table([
                            html.Thead([
                                html.Tr([
                                    html.Th("Target For"),
                                    html.Th("Period"),
                                    html.Th("Sales Target"),
                                    html.Th("Stands Target"),
                                    html.Th("Last Updated")
                                ])
                            ]),
                            html.Tbody(monthly_rows)
                        ], striped=True, bordered=True, hover=True, responsive=True, size="sm")
                    ])
                ], className="mb-3")
            )
        
        # Weekly targets card
        if not weekly_targets.empty or not project_weekly_targets.empty:
            weekly_rows = []
            
            # Overall weekly targets
            for _, row in weekly_targets.iterrows():
                weekly_rows.append(
                    html.Tr([
                        html.Td("Overall"),
                        html.Td(f"{row['target_year']}-W{row['target_week']}"),
                        html.Td(f"${row['sales_target']:,.2f}" if row['sales_target'] else "Not set"),
                        html.Td(row['stands_target'] if row['stands_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            # Project weekly targets
            for _, row in project_weekly_targets.iterrows():
                weekly_rows.append(
                    html.Tr([
                        html.Td(f"Project: {row['project_name']}" if row['project_name'] else f"Project ID: {row['project_id']}"),
                        html.Td(f"{row['target_year']}-W{row['target_week']}"),
                        html.Td(f"${row['sales_target']:,.2f}" if row['sales_target'] else "Not set"),
                        html.Td(row['stands_target'] if row['stands_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            target_cards.append(
                dbc.Card([
                    dbc.CardHeader(html.H6("Weekly Targets", className="mb-0")),
                    dbc.CardBody([
                        dbc.Table([
                            html.Thead([
                                html.Tr([
                                    html.Th("Target For"),
                                    html.Th("Period"),
                                    html.Th("Sales Target"),
                                    html.Th("Stands Target"),
                                    html.Th("Last Updated")
                                ])
                            ]),
                            html.Tbody(weekly_rows)
                        ], striped=True, bordered=True, hover=True, responsive=True, size="sm")
                    ])
                ], className="mb-3")
            )
        
        # Agent targets card
        if not agent_targets_df.empty:
            agent_rows = []
            
            for _, row in agent_targets_df.iterrows():
                agent_rows.append(
                    html.Tr([
                        html.Td(row['agent_name'] if row['agent_name'] else f"Agent ID: {row['agent_id']}"),
                        html.Td(row['project_name'] if row['project_name'] else f"Project ID: {row['project_id']}"),
                        html.Td(f"${row['monthly_target']:,.2f}" if row['monthly_target'] else "Not set"),
                        html.Td(f"${row['weekly_target']:,.2f}" if row['weekly_target'] else "Not set"),
                        html.Td(f"${row['yearly_target']:,.2f}" if row['yearly_target'] else "Not set"),
                        html.Td(row['last_updated'].strftime('%Y-%m-%d') if row['last_updated'] else "Never")
                    ])
                )
            
            target_cards.append(
                dbc.Card([
                    dbc.CardHeader(html.H6("Agent Targets", className="mb-0")),
                    dbc.CardBody([
                        dbc.Table([
                            html.Thead([
                                html.Tr([
                                    html.Th("Agent"),
                                    html.Th("Project"),
                                    html.Th("Monthly Target"),
                                    html.Th("Weekly Target"),
                                    html.Th("Yearly Target"),
                                    html.Th("Last Updated")
                                ])
                            ]),
                            html.Tbody(agent_rows)
                        ], striped=True, bordered=True, hover=True, responsive=True, size="sm")
                    ])
                ], className="mb-3")
            )
        
        if not target_cards:
            return dbc.Alert([
                html.I(className="fas fa-info-circle me-2"),
                "No targets have been set yet."
            ], color="info")
        
        return html.Div(target_cards)
        
    except Exception as e:
        logger.error(f"Error displaying targets: {e}")
        return dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error loading targets: {str(e)}"
        ], color="danger")


# ============= LEGACY EMAIL REPORT MANAGER (Backward Compatibility) =============

class EmailReportManager:
    """Manages email sharing and automated report distribution"""
    
    def __init__(self):
        self.scheduled_reports = {}
        self.email_config = {}
    
    def load_email_config(self):
        """Load email settings from session or database"""
        try:
            if 'email_config' in session:
                self.email_config = session['email_config']
            return self.email_config
        except Exception as e:
            logger.error(f"Error loading email config: {e}")
            return None
    
    def send_report_email(self, recipient_email, subject, body, report_data=None, report_filename="report.pdf"):
        """Send report via email with attachment"""
        try:
            config = self.load_email_config()
            if not config or not config.get('smtp_server'):
                logger.error("Email config not available")
                return False, "Email settings not configured"
            
            message = MIMEMultipart()
            message['From'] = config.get('sender_email', config.get('email_username'))
            message['To'] = recipient_email
            message['Subject'] = subject
            
            message.attach(MIMEText(body, 'html'))
            
            if report_data:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(report_data)
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename= {report_filename}')
                message.attach(part)
            
            with smtplib.SMTP(config.get('smtp_server'), config.get('smtp_port', 587)) as server:
                server.starttls()
                server.login(config.get('email_username'), config.get('email_password'))
                server.send_message(message)
            
            logger.info(f"✅ Report email sent to {recipient_email}")
            return True, "Report sent successfully"
        
        except Exception as e:
            logger.error(f"Error sending report email: {e}")
            return False, f"Error: {str(e)}"


# ============= EMAIL AUTOMATION SCHEDULER =============

class EmailAutomationScheduler:
    """Background task to check and send automated emails with report generation"""
    
    def __init__(self, engine):
        print("\n" + "="*80)
        print("📧 INITIALIZING EMAIL AUTOMATION SCHEDULER")
        print("="*80)
        sys.stdout.flush()
        
        self.engine = engine
        self.running = False
        self.thread = None
        self.automation_manager = None
        
        # Initialize the email automation manager from reports.py
        try:
            # Use the connection string from the engine instead of session
            # as background threads don't have access to Flask session context
            conn_str = str(engine.url)
            print(f"📍 Database: {conn_str[:50]}...")
            sys.stdout.flush()
            
            from apps.reports import initialize_email_automation_manager
            self.automation_manager = initialize_email_automation_manager(conn_str)
            print("✅ EmailAutomationManager initialized successfully")
            sys.stdout.flush()
        except Exception as e:
            print(f"❌ Error initializing EmailAutomationManager: {e}")
            sys.stdout.flush()
            logger.error(f"Error initializing EmailAutomationManager: {e}")
    
    def start(self):
        """Start the background scheduler thread"""
        print("\n🚀 EmailAutomationScheduler.start() called")
        sys.stdout.flush()
        
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            self.thread.start()
            
            print("✅ Scheduler thread started successfully")
            print("="*80 + "\n")
            sys.stdout.flush()
            
            logger.info("✅ Email automation scheduler started")
    
    def stop(self):
        """Stop the background scheduler thread"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("Email automation scheduler stopped")
    
    def _scheduler_loop(self):
        """Main scheduler loop - checks every minute if emails should be sent"""
        print("\n" + "="*80)
        print("📧 EMAIL AUTOMATION SCHEDULER STARTED")
        print("="*80)
        logger.info("="*80)
        logger.info("📧 EMAIL AUTOMATION SCHEDULER STARTED")
        logger.info("="*80)
        
        # On first run, check for missed schedules (system was offline)
        if self.automation_manager:
            try:
                msg = "🔄 Checking for missed automation schedules..."
                print(f"\n{msg}")
                logger.info(msg)
                results = self.automation_manager.check_and_recover_missed_schedules(self.engine)
                msg = f"✅ Missed schedule recovery: {results['recovered']} recovered, {results['errors']} errors"
                print(msg)
                logger.info(msg)
            except Exception as e:
                msg = f"❌ Error in missed schedule recovery: {e}"
                print(msg)
                logger.error(msg)
        
        # Main loop
        iteration = 0
        while self.running:
            try:
                iteration += 1
                now = datetime.now()
                msg = f"\n[Iteration {iteration}] 🔍 SCHEDULER CHECK at {now.strftime('%Y-%m-%d %H:%M:%S')}"
                print(msg)
                logger.info(msg)
                
                sent_count = check_and_send_scheduled_emails(self.engine, self.automation_manager)
                
                if sent_count > 0:
                    msg = f"✅ {sent_count} email(s) sent in this iteration"
                    print(msg)
                    logger.info(msg)
                else:
                    msg = f"⏭️ No emails to send this cycle. Sleeping 60 seconds..."
                    print(msg)
                    logger.debug(msg)
                
                time.sleep(60)  # Check every minute
            except Exception as e:
                msg = f"💥 Error in scheduler loop: {e}"
                print(msg)
                logger.error(msg, exc_info=True)
                time.sleep(60)
                time.sleep(60)


# Initialize scheduler as None - will be started when database connection is established
email_automation_scheduler = None

# Initialize global report manager (legacy - kept for backward compatibility)
report_manager = EmailReportManager()

# ============= INITIALIZATION CALLBACK =============

@callback(
    Output("settings-container", "style", allow_duplicate=True),
    Input("email-collapse", "is_open"),
    prevent_initial_call=True,
    allow_duplicate=True
)
def initialize_scheduler(_):
    """Initialize the email automation scheduler when settings page is opened"""
    global email_automation_scheduler
    
    print("\n" + "="*80)
    print("🔧 INITIALIZE_SCHEDULER CALLBACK TRIGGERED")
    print("="*80)
    print(f"Session has db_connection_string: {'db_connection_string' in session}")
    print(f"email_automation_scheduler is None: {email_automation_scheduler is None}")
    sys.stdout.flush()
    
    try:
        if 'db_connection_string' in session and email_automation_scheduler is None:
            print("✓ Starting scheduler initialization...")
            engine = create_engine(session['db_connection_string'])
            print(f"✓ Database engine created")
            email_automation_scheduler = EmailAutomationScheduler(engine)
            print(f"✓ EmailAutomationScheduler instance created")
            email_automation_scheduler.start()
            print(f"✓ Scheduler started successfully!")
        else:
            if 'db_connection_string' not in session:
                print("✗ db_connection_string not in session")
            if email_automation_scheduler is not None:
                print("✗ Scheduler already initialized")
    except Exception as e:
        print(f"✗ ERROR initializing scheduler: {e}")
        import traceback
        print(traceback.format_exc())
        logger.error(f"Error initializing scheduler: {e}")
    
    sys.stdout.flush()
    print("="*80 + "\n")
    return no_update


# ============= CALLBACKS FOR EMAIL AUTOMATION =============

@callback(
    [Output("email-automation-status", "children"),
     Output("email-automation-list", "children", allow_duplicate=True),
     Output("email-automation-name", "value"),
     Output("email-automation-time", "value"),
     Output("email-automation-frequency", "value"),
     Output("email-automation-recipients", "value"),
     Output("email-automation-report-type", "value"),
     Output("email-automation-subject", "value"),
     Output("email-automation-message", "value"),
     Output("email-automation-active", "value")],
    Input("add-email-automation-btn", "n_clicks"),
    [State("email-automation-name", "value"),
     State("email-automation-time", "value"),
     State("email-automation-frequency", "value"),
     State("email-automation-recipients", "value"),
     State("email-automation-report-type", "value"),
     State("email-automation-subject", "value"),
     State("email-automation-message", "value"),
     State("email-automation-active", "value")],
    prevent_initial_call=True
)
def add_email_automation(n_clicks, name, schedule_time, frequency, recipients, report_type, subject, message, is_active):
    """Add new email automation"""
    if not n_clicks or not name or not schedule_time or not frequency or not recipients or not report_type:
        return (dbc.Alert([
            html.I(className="fas fa-exclamation-circle me-2"),
            "Please fill in all required fields"
        ], color="warning"), no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update)
    
    try:
        engine = create_engine(session['db_connection_string'])
        
        # Parse recipients - handle both comma and newline separated
        recipient_list = []
        for r in recipients.replace(',', '\n').split('\n'):
            r = r.strip()
            if r:
                recipient_list.append(r)
        
        recipients_str = ','.join(recipient_list)
        
        # Calculate next scheduled date with the schedule time
        next_scheduled_date = calculate_next_schedule_date(frequency, schedule_time)
        
        # Insert into database
        insert_query = """
        INSERT INTO aibes_analysis_email_automation 
        (automation_name, schedule_time, frequency, recipient_emails, report_type, 
         email_subject, email_message, is_active, next_scheduled_date) 
        VALUES (:name, :time, :frequency, :recipients, :report_type, :subject, :message, :active, :next_date)
        """
        
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                conn.execute(text(insert_query), {
                    'name': name,
                    'time': schedule_time,
                    'frequency': frequency,
                    'recipients': recipients_str,
                    'report_type': report_type,
                    'subject': subject or f"Automated Report - {name}",
                    'message': message or "",
                    'active': 1 if is_active else 0,
                    'next_date': next_scheduled_date
                })
                trans.commit()
            except Exception as e:
                trans.rollback()
                raise e
        
        # Refresh the list
        automation_list = get_email_automation_list(engine)
        
        return (
            dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                f"✅ Email automation '{name}' created successfully"
            ], color="success"),
            automation_list,
            "",  # Clear inputs
            "",
            None,
            "",
            None,
            "",
            "",
            [1]
        )
    
    except Exception as e:
        logger.error(f"Error adding email automation: {e}")
        return (dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error: {str(e)}"
        ], color="danger"), no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update, no_update)


@callback(
    [Output("email-automation-list", "children", allow_duplicate=True)],
    Input({"type": "delete-automation", "index": ALL}, "n_clicks"),
    [State({"type": "delete-automation", "index": ALL}, "id")],
    prevent_initial_call=True,
    allow_duplicate=True
)
def delete_email_automation(n_clicks, button_ids):
    """Delete email automation"""
    if not n_clicks or not any(n_clicks):
        return [no_update]
    
    try:
        engine = create_engine(session['db_connection_string'])
        
        # Find which button was clicked
        for i, clicks in enumerate(n_clicks):
            if clicks:
                automation_id = button_ids[i]["index"]
                
                # Delete from database
                delete_query = "DELETE FROM aibes_analysis_email_automation WHERE id = :id"
                
                with engine.connect() as conn:
                    trans = conn.begin()
                    try:
                        conn.execute(text(delete_query), {'id': automation_id})
                        trans.commit()
                    except Exception as e:
                        trans.rollback()
                        raise e
                
                break
        
        # Refresh the list
        automation_list = get_email_automation_list(engine)
        return [automation_list]
    
    except Exception as e:
        logger.error(f"Error deleting email automation: {e}")
        return [dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error: {str(e)}"
        ], color="danger")]


@callback(
    [Output("email-automation-list", "children", allow_duplicate=True)],
    Input({"type": "toggle-automation", "index": ALL}, "n_clicks"),
    [State({"type": "toggle-automation", "index": ALL}, "id")],
    prevent_initial_call=True,
    allow_duplicate=True
)
def toggle_email_automation(n_clicks, button_ids):
    """Toggle email automation active status"""
    if not n_clicks or not any(n_clicks):
        return [no_update]
    
    try:
        engine = create_engine(session['db_connection_string'])
        
        # Find which button was clicked
        for i, clicks in enumerate(n_clicks):
            if clicks:
                automation_id = button_ids[i]["index"]
                
                # Get current status
                select_query = "SELECT is_active FROM aibes_analysis_email_automation WHERE id = :id"
                
                with engine.connect() as conn:
                    result = conn.execute(text(select_query), {'id': automation_id}).fetchone()
                    current_status = result[0] if result else 0
                
                # Toggle status
                new_status = 1 - current_status
                update_query = "UPDATE aibes_analysis_email_automation SET is_active = :status WHERE id = :id"
                
                with engine.connect() as conn:
                    trans = conn.begin()
                    try:
                        conn.execute(text(update_query), {'status': new_status, 'id': automation_id})
                        trans.commit()
                    except Exception as e:
                        trans.rollback()
                        raise e
                
                break
        
        # Refresh the list
        automation_list = get_email_automation_list(engine)
        return [automation_list]
    
    except Exception as e:
        logger.error(f"Error toggling email automation: {e}")
        return [dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error: {str(e)}"
        ], color="danger")]


# Load automations on page load
@callback(
    Output("email-automation-list", "children", allow_duplicate=True),
    Input("email-collapse", "is_open"),
    prevent_initial_call=True
)
def load_email_automations(is_open):
    """Load email automations when the collapse section is opened"""
    if not is_open:
        return no_update
    
    try:
        if 'db_connection_string' not in session:
            return dbc.Alert([
                html.I(className="fas fa-exclamation-circle me-2"),
                "Database not connected"
            ], color="warning")
        
        engine = create_engine(session['db_connection_string'])
        return get_email_automation_list(engine)
    
    except Exception as e:
        logger.error(f"Error loading email automations: {e}")
        return dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error loading automations: {str(e)}"
        ], color="danger")


@callback(
    [Output("history-automation-select", "options"), Output("history-automation-select", "value")],
    Input("email-collapse", "is_open"),
    prevent_initial_call=True
)
def load_history_automation_options(is_open):
    """Load available automations for the history selector when the section is opened."""
    if not is_open:
        return no_update, no_update

    if 'db_connection_string' not in session:
        return no_update, no_update

    try:
        engine = create_engine(session['db_connection_string'])
        options = get_email_automation_options(engine)
        return options, None
    except Exception as e:
        logger.error(f"Error loading history automation options: {e}")
        return no_update, no_update


@callback(
    [Output("execution-history-table", "children"), Output("execution-stats-cards", "children")],
    [Input("history-automation-select", "value"), Input("history-status-filter", "value")],
    prevent_initial_call=True
)
def update_execution_history(automation_id, status_filter):
    """Update execution history and stats based on the selected automation and filter."""
    if not automation_id:
        return no_update, no_update

    if status_filter == 'all':
        status_filter = None

    history = get_execution_history_for_automation(automation_id, status_filter=status_filter, limit=50)
    stats = get_execution_stats_for_automation(automation_id)

    stats_cards = dbc.Row([
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H6("Success", className="text-success"),
            html.H4(stats.get('total_success', 0), className="mb-0")
        ])), md=4),
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H6("Failure", className="text-danger"),
            html.H4(stats.get('total_failure', 0), className="mb-0")
        ])), md=4),
        dbc.Col(dbc.Card(dbc.CardBody([
            html.H6("Avg Exec Time", className="text-primary"),
            html.H4(f"{stats.get('avg_execution_ms', 0)} ms", className="mb-0")
        ])), md=4)
    ], className="g-2 mb-3")

    if not history:
        history_table = dbc.Alert([
            html.I(className="fas fa-info-circle me-2"),
            "No execution history found for this automation."
        ], color="info")
        return history_table, stats_cards

    rows = []
    for record in history:
        run_time = record['run_time']
        if isinstance(run_time, str):
            display_time = run_time
        else:
            display_time = str(run_time)

        rows.append(html.Tr([
            html.Td(display_time),
            html.Td(record['status'].title()),
            html.Td(record.get('report_file') or "-"),
            html.Td(record.get('recipients_count') or 0),
            html.Td(record.get('error_message') or "-")
        ]))

    history_table = dbc.Table([
        html.Thead(html.Tr([
            html.Th("Run Time"),
            html.Th("Status"),
            html.Th("Report File"),
            html.Th("Recipients"),
            html.Th("Error Message")
        ])),
        html.Tbody(rows)
    ], bordered=True, striped=True, hover=True, size="sm", responsive=True)

    return history_table, stats_cards


# Helper functions for email automation

def calculate_next_schedule_date(frequency, schedule_time='00:00'):
    """Calculate next scheduled date based on frequency and scheduled time
    
    Args:
        frequency: Automation frequency (daily, weekly_monday, weekly_friday, monthly_1st, monthly_15th)
        schedule_time: Time in HH:MM format (e.g., '09:00')
        
    Returns:
        datetime: Next scheduled date with correct time
    """
    now = datetime.now()
    
    # Parse schedule_time
    try:
        # Handle both HH:MM and HH:MM:SS formats safely
        time_parts = str(schedule_time).split(':')
        hour, minute = int(time_parts[0]), int(time_parts[1])
    except (ValueError, AttributeError, TypeError, IndexError):
        hour, minute = 0, 0
    
    if frequency == 'daily':
        # Today at scheduled time if not yet passed, else tomorrow
        scheduled_time_today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if scheduled_time_today > now:
            # Time hasn't passed yet today
            return scheduled_time_today
        else:
            # Time already passed, schedule for tomorrow
            return (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            
    elif frequency == 'weekly_monday':
        # This Monday if today is Monday and time hasn't passed, else next Monday
        days_until_monday = (7 - now.weekday()) % 7
        if days_until_monday == 0:
            # Today is Monday
            scheduled_time_today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if scheduled_time_today > now:
                return scheduled_time_today
            else:
                days_until_monday = 7
        return (now + timedelta(days=days_until_monday)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        
    elif frequency == 'weekly_friday':
        # This Friday if today is Friday and time hasn't passed, else next Friday
        days_until_friday = (4 - now.weekday()) % 7
        if days_until_friday == 0:
            # Today is Friday
            scheduled_time_today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if scheduled_time_today > now:
                return scheduled_time_today
            else:
                days_until_friday = 7
        return (now + timedelta(days=days_until_friday)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        
    elif frequency == 'monthly_1st':
        # 1st of this month at scheduled time if hasn't passed, else next month
        scheduled_date = now.replace(day=1, hour=hour, minute=minute, second=0, microsecond=0)
        if scheduled_date > now:
            return scheduled_date
        else:
            # Move to 1st of next month
            if now.month == 12:
                return now.replace(year=now.year+1, month=1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
            else:
                return now.replace(month=now.month+1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
                
    elif frequency == 'monthly_15th':
        # 15th of this month at scheduled time if hasn't passed, else next month
        scheduled_date = now.replace(day=15, hour=hour, minute=minute, second=0, microsecond=0)
        if scheduled_date > now:
            return scheduled_date
        else:
            # Move to 15th of next month
            if now.month == 12:
                return now.replace(year=now.year+1, month=1, day=15, hour=hour, minute=minute, second=0, microsecond=0)
            else:
                return now.replace(month=now.month+1, day=15, hour=hour, minute=minute, second=0, microsecond=0)
    
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0)


def get_email_automation_list(engine):
    """Get all email automations from database"""
    try:
        query = """
        SELECT id, automation_name, schedule_time, frequency, recipient_emails, 
               report_type, email_subject, is_active, created_date, next_scheduled_date
        FROM aibes_analysis_email_automation 
        ORDER BY created_date DESC
        """
        
        with engine.connect() as conn:
            result = conn.execute(text(query)).fetchall()
        
        if not result:
            return dbc.Alert([
                html.I(className="fas fa-info-circle me-2"),
                "No email automations configured yet"
            ], color="info")
        
        rows = []
        for row in result:
            automation_id = row[0]
            name = row[1]
            schedule_time = str(row[2])
            frequency = row[3]
            recipient_count = len(row[4].split(',')) if row[4] else 0
            report_type = row[5]
            is_active = row[7]
            next_scheduled = row[9]
            
            # Format next scheduled date
            if next_scheduled:
                next_scheduled_str = next_scheduled.strftime('%b %d, %Y at %I:%M %p')
            else:
                next_scheduled_str = "Not calculated"
            
            frequency_label = frequency.replace('_', ' ').title()
            
            rows.append(
                dbc.Row([
                    dbc.Col([
                        html.Div([
                            html.H6(name, className="mb-1 text-black"),
                            html.Small([
                                html.Strong("Time: "), f"{schedule_time} | ",
                                html.Strong("Frequency: "), f"{frequency_label} | ",
                                html.Strong("Recipients: "), f"{recipient_count}"
                            ], className="text-muted d-block"),
                            html.Small([
                                html.Strong("Type: "), f"{report_type.replace('_', ' ').title()}"
                            ], className="text-muted d-block"),
                            html.Small([
                                html.Strong("Next Send: "), f"{next_scheduled_str}"
                            ], className="text-muted d-block mt-1", style={"color": "#666"})
                        ])
                    ], width=8),
                    dbc.Col([
                        dbc.Button([
                            html.I(className="fas fa-toggle-on me-1") if is_active else html.I(className="fas fa-toggle-off me-1"),
                            "Active" if is_active else "Inactive"
                        ], 
                        id={"type": "toggle-automation", "index": automation_id},
                        size="sm",
                        color="success" if is_active else "secondary",
                        className="me-2"),
                        dbc.Button([
                            html.I(className="fas fa-trash me-1"),
                            "Delete"
                        ], 
                        id={"type": "delete-automation", "index": automation_id},
                        size="sm",
                        color="danger")
                    ], width=4, className="d-flex justify-content-end")
                ], className="mb-2 p-3 border rounded bg-light")
            )
        
        return dbc.Container(rows, fluid=True)
    
    except Exception as e:
        logger.error(f"Error getting email automation list: {e}")
        return dbc.Alert([
            html.I(className="fas fa-exclamation-triangle me-2"),
            f"Error loading automations: {str(e)}"
        ], color="danger")


def get_email_automation_options(engine):
    """Return automation options for the history selector."""
    try:
        query = """
        SELECT id, automation_name
        FROM aibes_analysis_email_automation
        ORDER BY created_date DESC
        """
        with engine.connect() as conn:
            result = conn.execute(text(query)).fetchall()
        return [{"label": row[1], "value": row[0]} for row in result]
    except Exception as e:
        logger.error(f"Error retrieving automation options: {e}")
        return []


def get_execution_history_for_automation(automation_id, status_filter=None, limit=50):
    """Get execution history records from settings.db."""
    try:
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "settings.db")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        if status_filter:
            cursor.execute('''
                SELECT id, automation_id, run_time, status, report_file, recipients_count, error_message, execution_time_ms
                FROM email_automation_history
                WHERE automation_id = ? AND status = ?
                ORDER BY run_time DESC
                LIMIT ?
            ''', (automation_id, status_filter, limit))
        else:
            cursor.execute('''
                SELECT id, automation_id, run_time, status, report_file, recipients_count, error_message, execution_time_ms
                FROM email_automation_history
                WHERE automation_id = ?
                ORDER BY run_time DESC
                LIMIT ?
            ''', (automation_id, limit))
        rows = cursor.fetchall()
        conn.close()
        return [{
            'id': row[0],
            'automation_id': row[1],
            'run_time': row[2],
            'status': row[3],
            'report_file': row[4],
            'recipients_count': row[5],
            'error_message': row[6],
            'execution_time_ms': row[7]
        } for row in rows]
    except Exception as e:
        logger.error(f"Error retrieving execution history: {e}")
        return []


def get_execution_stats_for_automation(automation_id, days=30):
    """Return aggregated execution statistics for a given automation."""
    try:
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "settings.db")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()

        cursor.execute('''
            SELECT COUNT(*) FROM email_automation_history
            WHERE automation_id = ? AND status = 'success' AND run_time >= ?
        ''', (automation_id, cutoff_date))
        total_success = cursor.fetchone()[0] or 0

        cursor.execute('''
            SELECT COUNT(*) FROM email_automation_history
            WHERE automation_id = ? AND status = 'failure' AND run_time >= ?
        ''', (automation_id, cutoff_date))
        total_failure = cursor.fetchone()[0] or 0

        cursor.execute('''
            SELECT AVG(execution_time_ms), MAX(execution_time_ms), MIN(execution_time_ms)
            FROM email_automation_history
            WHERE automation_id = ? AND run_time >= ? AND execution_time_ms > 0
        ''', (automation_id, cutoff_date))
        agg = cursor.fetchone() or (0, 0, 0)

        cursor.execute('''
            SELECT run_time FROM email_automation_history
            WHERE automation_id = ?
            ORDER BY run_time DESC
            LIMIT 1
        ''', (automation_id,))
        last_run = cursor.fetchone()
        conn.close()

        return {
            'total_success': total_success,
            'total_failure': total_failure,
            'avg_execution_ms': int(agg[0]) if agg[0] else 0,
            'max_execution_ms': agg[1] or 0,
            'min_execution_ms': agg[2] or 0,
            'last_run': last_run[0] if last_run else None
        }
    except Exception as e:
        logger.error(f"Error retrieving execution stats: {e}")
        return {
            'total_success': 0,
            'total_failure': 0,
            'avg_execution_ms': 0,
            'max_execution_ms': 0,
            'min_execution_ms': 0,
            'last_run': None
        }


def send_automated_email(automation_id, engine):
    """Send email for a specific automation"""
    try:
        logger.info(f"📧 Starting send_automated_email for automation {automation_id}")
        
        # Get automation details
        query = """
        SELECT automation_name, recipient_emails, report_type, email_subject, email_message
        FROM aibes_analysis_email_automation WHERE id = :id AND is_active = 1
        """
        
        with engine.connect() as conn:
            result = conn.execute(text(query), {'id': automation_id}).fetchone()
        
        if not result:
            logger.warning(f"⚠️ Automation {automation_id} not found or inactive")
            return False
        
        name, recipients_str, report_type, subject, message = result
        logger.info(f"📋 Automation details: name={name}, report_type={report_type}, recipients={recipients_str}")
        
        recipients = [r.strip() for r in recipients_str.split(',') if r.strip()]
        if not recipients:
            logger.error(f"❌ No recipients configured for automation {automation_id}")
            return False
        
        # Get email settings
        email_settings = get_email_settings(engine)
        if not email_settings or not email_settings.get('smtp_server'):
            logger.error("❌ Email settings not configured - cannot send email")
            return False
        
        logger.info(f"📬 Email settings found: server={email_settings.get('smtp_server')}")
        
        # Send email to each recipient
        success_count = 0
        for recipient in recipients:
            try:
                logger.info(f"📤 Sending email to {recipient}...")
                
                msg = MIMEMultipart()
                msg['From'] = email_settings.get('sender_email', email_settings.get('email_username'))
                msg['To'] = recipient
                msg['Subject'] = subject or f"Automated {report_type} Report"
                
                logger.debug(f"Email subject: {msg['Subject']}")
                
                # Create email body
                body_html = f"""
                <html>
                    <body style="font-family: Arial, sans-serif; background-color: #f5f5f5;">
                        <div style="background-color: white; padding: 20px; border-radius: 10px; max-width: 600px; margin: 20px auto;">
                            <h2 style="color: #0F3559;">📊 {subject or name}</h2>
                            <p>Your automated {report_type.replace('_', ' ').title()} report is attached.</p>
                            {f'<p style="background-color: #f0f0f0; padding: 15px; border-radius: 5px;"><strong>Message:</strong> {message}</p>' if message else ''}
                            <p style="color: #666; font-size: 12px; margin-top: 20px;">
                                Sent on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}
                            </p>
                        </div>
                    </body>
                </html>
                """
                
                msg.attach(MIMEText(body_html, 'html'))
                
                # Send email
                logger.debug(f"🔌 Connecting to SMTP server: {email_settings.get('smtp_server')}:{email_settings.get('smtp_port', 587)}")
                with smtplib.SMTP(email_settings.get('smtp_server'), email_settings.get('smtp_port', 587)) as server:
                    server.starttls()
                    logger.debug("🔐 TLS enabled")
                    server.login(email_settings.get('email_username'), email_settings.get('email_password'))
                    logger.debug("✅ Logged in to SMTP")
                    server.send_message(msg)
                    logger.debug("📮 Message sent via SMTP")
                
                logger.info(f"✅ Automated email successfully sent to {recipient}")
                success_count += 1
            
            except Exception as e:
                logger.error(f"❌ Error sending email to {recipient}: {e}", exc_info=True)
        
        if success_count == 0:
            logger.error(f"❌ Failed to send email to any recipients for automation {automation_id}")
            return False
        
        # Update last sent date
        logger.info(f"🔄 Updating next schedule for automation {automation_id}")
        update_query = """
        UPDATE aibes_analysis_email_automation 
        SET last_sent_date = NOW(), next_scheduled_date = :next_date
        WHERE id = :id
        """
        
        frequency, schedule_time = get_automation_frequency_and_time(automation_id, engine)
        next_scheduled = calculate_next_schedule_date(frequency, schedule_time)
        logger.info(f"📅 Next scheduled: {next_scheduled.strftime('%Y-%m-%d %H:%M:%S')}")
        
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                conn.execute(text(update_query), {'id': automation_id, 'next_date': next_scheduled})
                trans.commit()
                logger.info(f"✅ Updated next_scheduled_date to {next_scheduled.strftime('%Y-%m-%d %H:%M:%S')}")
            except Exception as e:
                trans.rollback()
                logger.error(f"❌ Error updating sent date: {e}", exc_info=True)
        
        logger.info(f"✅ send_automated_email completed successfully for automation {automation_id}")
        return True
    
    except Exception as e:
        logger.error(f"💥 Error sending automated email for automation {automation_id}: {e}", exc_info=True)
        return False


def get_automation_frequency_and_time(automation_id, engine):
    """Get frequency and schedule time for an automation"""
    query = "SELECT frequency, schedule_time FROM aibes_analysis_email_automation WHERE id = :id"
    
    with engine.connect() as conn:
        result = conn.execute(text(query), {'id': automation_id}).fetchone()
    
    if result:
        return result[0], str(result[1]) if result[1] else '00:00'
    return 'daily', '00:00'


def get_automation_frequency(automation_id, engine):
    """Get frequency for an automation"""
    query = "SELECT frequency FROM aibes_analysis_email_automation WHERE id = :id"
    
    with engine.connect() as conn:
        result = conn.execute(text(query), {'id': automation_id}).fetchone()
    
    return result[0] if result else 'daily'


def check_and_send_scheduled_emails(engine, automation_manager=None):
    """Check if any automations need to be sent and send them with report generation
    
    Args:
        engine: SQLAlchemy engine for database operations
        automation_manager: EmailAutomationManager instance for report generation (optional)
    """
    try:
        now = datetime.now()
        current_time = now.strftime('%H:%M')
        current_date = now.date()
        
        timestamp_str = now.strftime('%Y-%m-%d %H:%M:%S')
        msg = f"🔍 Checking automations at {timestamp_str}"
        print(f"[{timestamp_str}] {msg}")
        sys.stdout.flush()
        logger.info(msg)
        
        # Get all active automations
        query = """
        SELECT id, automation_name, schedule_time, frequency, next_scheduled_date,
               report_type, recipient_emails, email_subject, email_message
        FROM aibes_analysis_email_automation 
        WHERE is_active = 1
        """
        
        with engine.connect() as conn:
            automations = conn.execute(text(query)).fetchall()
        
        auto_count = len(automations) if automations else 0
        msg = f"  Found {auto_count} active automations"
        print(f"[{timestamp_str}] {msg}")
        sys.stdout.flush()
        logger.info(msg)
        
        sent_count = 0
        for automation in automations:
            automation_id = automation[0]
            name = automation[1]
            schedule_time = str(automation[2])
            frequency = automation[3]
            next_scheduled = automation[4]
            report_type = automation[5]
            recipient_emails = automation[6]
            email_subject = automation[7]
            email_message = automation[8]
            
            msg = f"  → Automation: '{name}' (ID: {automation_id})"
            print(f"[{timestamp_str}] {msg}")
            logger.info(msg)
            
            # Check if it's time to send
            should_send = False
            next_scheduled_dt = None
            
            if next_scheduled:
                # Convert next_scheduled to datetime if it's not already
                if isinstance(next_scheduled, str):
                    try:
                        next_scheduled_dt = datetime.fromisoformat(next_scheduled)
                        msg = f"    Scheduled: {next_scheduled_dt.strftime('%Y-%m-%d %H:%M:%S')}"
                        print(f"[{timestamp_str}] {msg}")
                        logger.info(msg)
                    except Exception as parse_error:
                        msg = f"    ⚠️ Parse error: {parse_error}"
                        print(f"[{timestamp_str}] {msg}")
                        logger.warning(msg)
                        next_scheduled_dt = None
                else:
                    next_scheduled_dt = next_scheduled
                
                # Check if current time has reached or passed the scheduled time
                if next_scheduled_dt:
                    if now >= next_scheduled_dt:
                        should_send = True
                        msg = f"    🔴 TIME REACHED! Sending '{name}' now..."
                        print(f"[{timestamp_str}] {msg}")
                        sys.stdout.flush()
                        logger.info(msg)
                    else:
                        wait_secs = (next_scheduled_dt - now).total_seconds()
                        msg = f"    ⏳ Waiting... (in {wait_secs:.0f} seconds)"
                        logger.debug(msg)
            
            if should_send:
                msg = f"\n🚀 SENDING: '{name}' | Type: {report_type} | Recipients: {recipient_emails}"
                print(f"\n[{timestamp_str}] {msg}\n")
                sys.stdout.flush()
                logger.info(msg)
                
                # Use EmailAutomationManager if available (preferred method with report generation)
                if automation_manager:
                    try:
                        automation_data = {
                            'frequency': frequency,
                            'report_type': report_type,
                            'recipient_emails': recipient_emails,
                            'email_subject': email_subject,
                            'email_message': email_message,
                            'next_scheduled_date': next_scheduled
                        }
                        
                        msg = f"  📧 Generating report..."
                        print(f"[{timestamp_str}] {msg}")
                        sys.stdout.flush()
                        logger.info(msg)
                        
                        success, message = automation_manager.generate_and_send_automation_report(
                            automation_id, automation_data
                        )
                        
                        if success:
                            sent_count += 1
                            msg = f"  ✅ SUCCESS: {message}"
                            print(f"[{timestamp_str}] {msg}")
                            sys.stdout.flush()
                            logger.info(msg)
                            
                            # Update next schedule
                            logger.info("  📅 Updating schedule...")
                            automation_manager._calculate_and_update_next_schedule(
                                engine, automation_id, frequency, schedule_time
                            )
                        else:
                            msg = f"  ❌ FAILED: {message}"
                            print(f"[{timestamp_str}] {msg}")
                            sys.stdout.flush()
                            logger.error(msg)
                            
                    except Exception as e:
                        msg = f"  💥 ERROR: {e}"
                        print(f"[{timestamp_str}] {msg}")
                        sys.stdout.flush()
                        logger.error(msg, exc_info=True)
                        # Fall back to old method
                        if send_automated_email(automation_id, engine):
                            sent_count += 1
                        
                else:
                    if send_automated_email(automation_id, engine):
                        sent_count += 1
        
        if sent_count > 0:
            msg = f"\n✅ COMPLETE: {sent_count} email(s) sent"
            print(f"[{timestamp_str}] {msg}\n")
            sys.stdout.flush()
            logger.info(msg)
        
        return sent_count
        
    except Exception as e:
        msg = f"💥 ERROR in scheduler: {e}"
        print(f"\n[{now.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
        logger.error(msg, exc_info=True)
        sys.stdout.flush()
        return 0

@callback(
    [Output('agent-weekly-target', 'value'),
     Output('agent-yearly-target', 'value'),
     Output('agent-weekly-stands-target', 'value')],
    Input('calculate-agent-targets-btn', 'n_clicks'),
    State('agent-monthly-target', 'value'),
    State('agent-stands-target', 'value'),
    prevent_initial_call=True
)
def calculate_agent_targets(n_clicks, monthly_target, stands_target):
    """Calculate weekly and yearly sales and weekly stands targets from monthly values"""
    if not n_clicks:
        return "", "", ""
    
    weekly_sales = ""
    yearly_sales = ""
    weekly_stands = ""

    try:
        if monthly_target is not None and monthly_target != "":
            monthly = float(monthly_target)
            weekly_sales = f"{monthly / 4:.2f}"
            yearly_sales = f"{monthly * 12:.2f}"
    except (ValueError, TypeError):
        weekly_sales = ""
        yearly_sales = ""

    try:
        if stands_target is not None and stands_target != "":
            stands_monthly = float(stands_target)
            weekly_stands = f"{stands_monthly / 4:.2f}"
    except (ValueError, TypeError):
        weekly_stands = ""

    return weekly_sales, yearly_sales, weekly_stands

