import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, State, dash_table
from flask import session
from sqlalchemy import create_engine, text
import os
import shutil
import pandas as pd
import plotly.graph_objs as go
from plotly.subplots import make_subplots
import datetime
import dash
import io
import base64
from dateutil.relativedelta import relativedelta
from apps import cache_utils

# Function to get user-specific database engine
def get_user_db_engine():
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            engine = create_engine(session['db_connection_string'])
            return engine
        except Exception as e:
            print(f"Database connection error: {e}")
            return None
    return None


from pathlib import Path


def resolve_logo_path(logo_path):
    """Resolve logo path from DB or fallback to assets/logo.png"""
    
    # First try assets/logo.png as default
    app_root = Path(__file__).resolve().parent.parent
    default_logo = app_root / 'assets' / 'logo.png'
    
    if not logo_path:
        return str(default_logo) if default_logo.exists() else None

    try:
        logo_file = Path(str(logo_path))
        
        # If absolute path exists, use it
        if logo_file.is_absolute() and logo_file.exists():
            return str(logo_file)

        # If relative, check common locations
        candidates = [
            logo_file,
            app_root / logo_path,
            app_root / 'logos' / logo_file.name,
            app_root / 'assets' / logo_file.name,
        ]

        for candidate in candidates:
            try:
                candidate = candidate.resolve()
                if candidate.exists():
                    return str(candidate)
            except Exception:
                pass
    except Exception:
        pass

    # Fallback to assets/logo.png
    return str(default_logo) if default_logo.exists() else None


def get_company_info(engine):
    default_info = {
        'company_name': 'AIBES Real Estate',
        'logo_path': None
    }

    # Default to assets/logo.png
    asset_logo_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png'))
    if os.path.exists(asset_logo_path):
        default_info['logo_path'] = asset_logo_path

    if not engine:
        return default_info

    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT company_name, logo_path FROM aibesinsights_company_settings WHERE id = 1"))
            row = result.mappings().first()
            if row is not None:
                company_name = row.get('company_name') if row.get('company_name') and str(row.get('company_name')).strip() else default_info['company_name']
                db_logo_path = row.get('logo_path')
                
                # Try to resolve DB logo path
                resolved_logo_path = resolve_logo_path(db_logo_path)
                if resolved_logo_path:
                    return {'company_name': company_name, 'logo_path': resolved_logo_path}
                    
                # Fallback to default asset logo
                return {'company_name': company_name, 'logo_path': default_info['logo_path']}
    except Exception as e:
        print(f"Error fetching company info: {e}")

    return default_info


def build_logo_html(logo_path, height=60):
    """Return base64 HTML image tag for the logo if available."""
    if not logo_path:
        return ''
    try:
        logo_file_path = resolve_logo_path(logo_path)
        if logo_file_path and os.path.exists(logo_file_path):
            with open(logo_file_path, 'rb') as f:
                logo_base64 = base64.b64encode(f.read()).decode('utf-8')
            return f'<div style="text-align:left; margin-bottom:8px;"><img src="data:image/png;base64,{logo_base64}" style="height:{height}px;"/></div>'
    except Exception as e:
        print(f"Error building logo HTML: {e}")
    return ''

# Function to download CSV file
def generate_csv_download(df):
    """Generate CSV file content for download"""
    try:
        csv_content = df.to_csv(index=False)
        encoded = base64.b64encode(csv_content.encode()).decode()
        return f"data:text/csv;base64,{encoded}"
    except Exception as e:
        print(f"Error generating CSV: {e}")
        return None


def build_pdf_bytes_from_html(html_content, orientation='Landscape'):
    """Render PDF bytes from HTML using wkhtmltopdf if available."""
    try:
        import pdfkit
        wkhtmltopdf_path = shutil.which("wkhtmltopdf")
        if not wkhtmltopdf_path:
            raise RuntimeError("wkhtmltopdf executable not found on PATH.")

        config = pdfkit.configuration(wkhtmltopdf=wkhtmltopdf_path)
        options = {
            'page-size': 'A4',
            'orientation': orientation,
            'margin-top': '0.75in',
            'margin-right': '0.75in',
            'margin-bottom': '0.75in',
            'margin-left': '0.75in',
            'encoding': 'UTF-8',
            'enable-local-file-access': None
        }
        return pdfkit.from_string(html_content, False, options=options, configuration=config)
    except Exception as e:
        print(f"PDFKit generation unavailable: {e}")
        return None

# Function to download PDF file
def generate_pdf_download(df):
    """Generate PDF file content for download"""
    try:
        import io
        from datetime import datetime

        # Prepare PDF DataFrame
        try:
            df_pdf = df.copy()
        except Exception:
            df_pdf = df.copy()

        engine = get_user_db_engine()
        company_info = get_company_info(engine)
        logo_html = build_logo_html(company_info['logo_path'])
        html_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                h2 {{ text-align: center; color: #092f53; }}
                table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
                th {{ background-color: #092f53; color: white; padding: 10px; text-align: left; border: 1px solid #ddd; }}
                td {{ padding: 10px; border: 1px solid #ddd; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            {logo_html}
            <div style="font-size:18px; font-weight:bold; margin-bottom:4px;">{company_info['company_name']}</div>
            <h2>Debtors Report</h2>
            <p>Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            {df_pdf.to_html(index=False)}
        </body>
        </html>
        """

        # Try pdfkit (wkhtmltopdf) first with landscape orientation and logo if available
        try:
            html_with_logo = html_content
            pdf_bytes = build_pdf_bytes_from_html(html_with_logo, orientation='Landscape')
            if pdf_bytes is not None:
                encoded = base64.b64encode(pdf_bytes).decode()
                return f"data:application/pdf;base64,{encoded}"
            raise RuntimeError("PDFKit failed to generate PDF bytes.")
        except Exception:
            # Try reportlab as a pure-Python fallback (landscape, include logo)
            try:
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.units import mm, inch
                from pathlib import Path

                buf = io.BytesIO()
                doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
                elements = []
                styles = getSampleStyleSheet()
                # smaller font for wide tables
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8)
                heading = ParagraphStyle('heading', parent=styles['Heading2'], fontSize=14)

                # Add logo if available (same method as sales_analysis.py)
                try:
                    logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
                    if os.path.exists(logo_path):
                        logo_img = Image(logo_path, width=4.2*inch, height=1.0*inch)
                        elements.append(logo_img)
                        elements.append(Spacer(1, 0.1*inch))
                except Exception as e:
                    print(f"Error adding logo to PDF: {e}")

                elements.append(Paragraph(company_info.get('company_name', ''), ParagraphStyle('company_name', parent=styles['Normal'], fontSize=12, leading=14, fontName='Helvetica-Bold')))
                elements.append(Spacer(1, 4))
                elements.append(Paragraph('Debtors Report', heading))
                elements.append(Paragraph(f'Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', normal_small))
                elements.append(Spacer(1, 8))

                # Table data: header + rows with wrapping and calculated column widths
                records = df_pdf.fillna('').values.tolist()
                headers = list(df_pdf.columns)

                # Compute available width (page width minus margins)
                page_w, page_h = landscape(A4)
                left_margin = right_margin = 15 * mm
                avail_width = page_w - (left_margin + right_margin)

                # Assign relative weights to columns for widths
                weights = []
                for col in headers:
                    if col in ('account_name', 'project_name'):
                        weights.append(2.0)
                    elif col in ('status', 'stand_id', 'stand_size', 'months_behind'):
                        weights.append(1.0)
                    elif col in ('registration_date', 'contract_start_date', 'contract_end_date'):
                        weights.append(1.0)
                    else:
                        weights.append(1.2)
                total_w = sum(weights)
                col_widths = [(w / total_w) * avail_width for w in weights]

                # Styles
                header_style = ParagraphStyle('header', parent=styles['Normal'], fontSize=9, textColor=colors.white)
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8, leading=9)
                bold_small = ParagraphStyle('bold_small', parent=styles['Normal'], fontSize=8, leading=9, fontName='Helvetica-Bold')

                table_data = []
                # header row as Paragraphs
                table_data.append([Paragraph(str(h), header_style) for h in headers])

                # body rows
                for row in records:
                    row_cells = []
                    for i, cell in enumerate(row):
                        text = str(cell)
                        # detect totals row (account_name == 'Totals') and apply bold
                        if str(row[0]).strip().lower() == 'totals' and headers[i] in ('account_name', 'amount_due', 'debtors_balance', 'account_balance', 'amount_paid'):
                            row_cells.append(Paragraph(text, bold_small))
                        else:
                            row_cells.append(Paragraph(text, normal_small))
                    table_data.append(row_cells)

                tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
                # Table styling
                tbl_style = TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#092f53')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f2f2f2')])
                ])

                # Right-align numeric columns (include ageing columns)
                numeric_cols = [i for i, c in enumerate(headers) if c in ('amount_due', 'debtors_balance', 'account_balance', 'amount_paid', 'bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30')]
                for nc in numeric_cols:
                    tbl_style.add('ALIGN', (nc, 1), (nc, -1), 'RIGHT')

                tbl.setStyle(tbl_style)
                elements.append(tbl)
                doc.build(elements)
                pdf_bytes = buf.getvalue()
                buf.close()
                encoded = base64.b64encode(pdf_bytes).decode()
                return f"data:application/pdf;base64,{encoded}"
            except Exception as e:
                print('PDF generation fallback failed:', e)
                return None
    except Exception as e:
        print(f"Error generating PDF: {e}")
        return None

# Page layout
layout = html.Div([
    # Store components
    dcc.Store(id='debtors-data-store', data={}),
    dcc.Store(id='debtors-preload-store', data={'loaded': False}),
    # Track view toggle state for Debtors and Ageing tables
    dcc.Store(id='debtors-view-store', data={'show_debtors_table': False, 'show_ageing_table': False, 'debtors_view_clicks': 0, 'ageing_view_clicks': 0}),
    dcc.Download(id="debtors-csv-download"),
    dcc.Download(id="debtors-pdf-download"),
    dcc.Download(id="ageing-csv-download"),
    dcc.Download(id="ageing-pdf-download"),
    
    # Alert toast for clients behind
    dbc.Toast(
        id="debtors-behind-alert",
        header=[
            html.I(className="fas fa-exclamation-circle me-2 text-warning"),
            "Clients Behind on Payments"
        ],
        is_open=True,
        dismissable=True,
        icon="warning",
        style={
            "position": "fixed",
            "top": "80px",
            "right": "20px",
            "zIndex": "1050",
            "minWidth": "350px",
            "maxWidth": "450px"
        },
        className="shadow-lg"
    ),
    
    dbc.Container([

        # Filter Section
        dbc.Collapse([
            dbc.Card([
                dbc.CardBody([
                    dbc.Row([
                        # Start Date Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-calendar-alt me-1"),
                                    "Start Date"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.DatePickerSingle(
                                    id="debtors-start-date",
                                    date=datetime.datetime(1900, 1, 1),
                                    display_format='YYYY-MM-DD',
                                    className="modern-date-picker",
                                    style={"width": "100%"}
                                )
                            ])
                        ], width=12, md=3, className="mb-3 mb-md-0"),
                        
                        # End Date Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-calendar me-1"),
                                    "End Date"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.DatePickerSingle(
                                    id="debtors-end-date",
                                    date=datetime.datetime.now(),
                                    display_format='YYYY-MM-DD',
                                    className="modern-date-picker",
                                    style={"width": "100%"}
                                )
                            ])
                        ], width=12, md=3, className="mb-3 mb-md-0"),
                        
                        # Minimum Due Amount Filter
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-coins me-1"),
                                    "Min. Amount Due (Optional)"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Input(
                                    id="debtors-min-amount",
                                    type="number",
                                    placeholder="0",
                                    min=0,
                                    value=0,
                                    className="form-control",
                                    style={"width": "100%"}
                                )
                            ])
                        ], width=12, md=2, className="mb-3 mb-md-0"),

                        # Balance Bucket Filter (from ageing_analyses)
                        dbc.Col([
                            html.Div([
                                html.Small([
                                    html.I(className="fas fa-balance-scale me-1"),
                                    "Balance Bucket"
                                ], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id="debtors-balance-filter",
                                    options=[
                                        {"label": "All (120+, 120, 90, 60, 30)", "value": "All"},
                                        {"label": "120+", "value": "bal_120_plus"},
                                        {"label": "120", "value": "bal_120"},
                                        {"label": "90", "value": "bal_90"},
                                        {"label": "60", "value": "bal_60"},
                                        {"label": "30", "value": "bal_30"},
                                    ],
                                    value="All",
                                    clearable=False,
                                    className="form-select",
                                    style={"width": "100%"}
                                )
                            ])
                        ], width=12, md=2, className="mb-3 mb-md-0"),

                            # Project Filter
                            dbc.Col([
                                html.Div([
                                    html.Small([
                                        html.I(className="fas fa-project-diagram me-1"),
                                        "Project"
                                    ], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.Dropdown(
                                        id="debtors-project-filter",
                                        options=[{"label": "All", "value": "All"}],
                                        value="All",
                                        clearable=False,
                                        className="form-select",
                                        style={"width": "100%"}
                                    )
                                ])
                            ], width=12, md=2, className="mb-3 mb-md-0"),
                        
                        # Refresh Button
                        dbc.Col([
                            html.Div([
                                dbc.Button([
                                    html.I(className="fas fa-sync-alt me-1"),
                                    "Refresh"
                                ], id="debtors-refresh-btn", color="success", size="sm", className="btn-sm w-100 mt-4")
                            ])
                        ], width=12, md=3, className="mb-3 mb-md-0")
                    ])
                ], className="p-3", style={"minHeight": "430px"})
            ], className="border", style={"borderRadius": "0px"})
        ], id="debtors-filter-collapse", is_open=False, className="mb-4"),
        
        # Metric Cards Row
        dbc.Row([
            # Number of Debtors Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Total Debtors", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="total-debtors", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "10px"}),
                                html.Div([
                                    html.Small("Number of debtors", className="text-muted me-2", style={"fontSize": "7px"}),
                                ], className="d-flex align-items-center mt-2")
                            ]),
                            dbc.Col([
                                html.Div([
                                    dbc.Button(html.I(className="fas fa-info-circle"), id="total-debtors-info", color="link", size="sm", className="p-0 mt-1"),
                                ], className="d-flex justify-content-center")
                            ], width="auto")
                        ], align="center", className="no-gutters")
                    ])
                    ],
                    className="shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "3px", "border-left": "12px solid #4facfe"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
            
            # Total Amount Due Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Total Amount Due", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="total-amount-due", children="$0.00", className="fw-bold text-dark mb-0", style={"fontSize": "10px"}),
                                html.Div([
                                    html.Small("Outstanding balance", className="text-muted me-2", style={"fontSize": "7px"}),
                                ], className="d-flex align-items-center mt-2")
                            ]),
                            dbc.Col([
                                html.Div([
                                    dbc.Button(html.I(className="fas fa-info-circle"), id="total-amount-info", color="link", size="sm", className="p-0 mt-1"),
                                ], className="d-flex justify-content-center")
                            ], width="auto")
                        ], align="center", className="no-gutters")
                    ])
                    ],
                    className="shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "3px", "border-left": "12px solid #4facfe"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
            
            # Average Amount Due Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Average Amount Due", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="average-amount-due", children="$0.00", className="fw-bold text-dark mb-0", style={"fontSize": "10px"}),
                                html.Div([
                                    html.Small("Per debtor average", className="text-muted me-2", style={"fontSize": "7pxrem"}),
                                ], className="d-flex align-items-center mt-2")
                            ]),
                            dbc.Col([
                                html.Div([
                                    dbc.Button(html.I(className="fas fa-info-circle"), id="average-amount-info", color="link", size="sm", className="p-0 mt-1"),
                                ], className="d-flex justify-content-center")
                            ], width="auto")
                        ], align="center", className="no-gutters")
                    ])
                    ],
                    className="shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "3px", "border-left": "12px solid #4facfe"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
            
            # Top Debtor Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Top Debtor", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.5rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="top-debtor", children="N/A", className="fw-bold text-dark mb-0", style={"fontSize": "10px"}),
                                html.Div([
                                    html.Small("Highest outstanding", className="text-muted me-2", style={"fontSize": "7px"}),
                                ], className="d-flex align-items-center mt-2")
                            ]),
                            dbc.Col([
                                html.Div([
                                    dbc.Button(html.I(className="fas fa-info-circle"), id="top-debtor-info", color="link", size="sm", className="p-0 mt-1"),
                                ], className="d-flex justify-content-center")
                            ], width="auto")
                        ], align="center", className="no-gutters")
                    ])
                    ],
                    className="shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "3px", "border-left": "12px solid #4facfe"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
        ], className="mb-4"),

        # Insights Modals for Metric Cards
        dbc.Modal([
            dbc.ModalHeader("Total Debtors Insights"),
            dbc.ModalBody(id="modal-total-debtors-body"),
            dbc.ModalFooter(dbc.Button("Close", id="modal-total-debtors-close", className="ms-auto"))
        ], id="modal-total-debtors", is_open=False, size="lg"),

        dbc.Modal([
            dbc.ModalHeader("Total Amount Due Insights"),
            dbc.ModalBody(id="modal-total-amount-body"),
            dbc.ModalFooter(dbc.Button("Close", id="modal-total-amount-close", className="ms-auto"))
        ], id="modal-total-amount", is_open=False, size="lg"),

        dbc.Modal([
            dbc.ModalHeader("Average Amount Due Insights"),
            dbc.ModalBody(id="modal-average-amount-body"),
            dbc.ModalFooter(dbc.Button("Close", id="modal-average-amount-close", className="ms-auto"))
        ], id="modal-average-amount", is_open=False, size="lg"),

        dbc.Modal([
            dbc.ModalHeader("Top Debtor Insights"),
            dbc.ModalBody(id="modal-top-debtor-body"),
            dbc.ModalFooter(dbc.Button("Close", id="modal-top-debtor-close", className="ms-auto"))
        ], id="modal-top-debtor", is_open=False, size="lg"),

        dbc.Row([
            dbc.Col([
                html.Div(id='debtors-high-risk-alert')
            ], width=12)
        ], className="mb-3"),
        
        # Debtors Distribution Chart
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.H5([
                            html.I(className="fas fa-chart-bar me-2"),
                            "Debtors Distribution by Ageing"
                        ], className="mb-0")
                    ]),
                    dbc.CardBody([
                        dcc.Graph(id="debtors-distribution-chart", style={"height": "400px"})
                    ])
                ])
            ], width=12)
        ]),
        
        # Chart Row
        dbc.Row([
            # Amount Due Distribution Chart
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Span([
                            html.I(className="fas fa-chart-pie me-2"),
                            "Amount Due Distribution"
                        ], className="fw-bold")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Loading(
                            type="default",
                            color="#0F3559",
                            children=[dcc.Graph(id="amount-distribution-chart", style={"height": "350px"})],
                            style={"height": "100%"}
                        )
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, className="mb-4"),
        ]),
        
        # Debtors Table Section
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-table me-2"),
                                "Debtors Details"
                            ], className="fw-bold me-2"),
                            html.Div([
                                dbc.ButtonGroup([
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm"),
                                        id="debtors-csv-btn",
                                        href="",
                                        download="debtors_data.csv",
                                    ),
                                    dbc.Button([html.I(className="fas fa-file-pdf me-1"), "PDF"], size="sm", color="danger", className="btn-sm", id="debtors-pdf-btn"),
                                    dbc.Button([html.I(className="fas fa-eye me-1"), "View"], id="debtors-view-btn", color="secondary", size="sm", className="btn-sm"),
                                ], size="sm"),
                            ], className="ms-auto d-flex align-items-center")
                        ], className="d-flex align-items-center w-100 justify-content-between")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Loading(
                            type="default",
                            color="#0F3559",
                            children=[
                                # Container that will hold one or more tables (one per balance bucket when 'All' is selected)
                                html.Div(id='debtors-tables-container'),

                                # Keep single table as fallback for specific bucket selection
                                html.Div([
                            dash_table.DataTable(
                                id='debtors-table',
                                columns=[],
                                data=[],
                                virtualization=True,
                                fixed_rows={'headers': True},
                                style_table={
                                    'maxHeight': '600px',
                                    'overflowY': 'auto',
                                    'overflowX': 'auto'
                                },
                                style_cell={
                                    'textAlign': 'left',
                                    'padding': '10px',
                                    'backgroundColor': 'white',
                                    'color': '#212529',
                                    'fontSize': '0.9rem'
                                },
                                style_cell_conditional=[
                                    {
                                        'if': {'column_id': 'project_name'},
                                        'maxWidth': '140px',
                                        'whiteSpace': 'normal',
                                        'overflow': 'hidden',
                                        'textOverflow': 'ellipsis'
                                    }
                                ],
                                style_header={
                                    'backgroundColor': '#092f53',
                                    'color': 'white',
                                    'fontWeight': 'bold',
                                    'border': '1px solid #ddd',
                                    'textAlign': 'left'
                                },
                                style_data_conditional=[
                                    {
                                        'if': {'row_index': 'odd'},
                                        'backgroundColor': 'rgb(248, 248, 248)'
                                    }
                                ],
                                page_size=15,
                                sort_action="native",
                                filter_action="native",
                                page_action="native",
                                css=[{
                                    'selector': '.dash-table-container',
                                    'rule': 'max-height: 600px;'
                                }]
                            )
                        ], style={"overflowX": "auto"})
                            ],
                            style={"height": "100%"}
                        )
                    ], style={"padding": "0"})
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, className="mb-4")
        ]),

        # Ageing Analyses Table Section - Independent from Filters
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-list me-2"),
                                "Ageing Analyses (All Non-Zero Debtors Balance)"
                            ], className="fw-bold me-2"),
                            html.Div([
                                dbc.ButtonGroup([
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm"),
                                        id="ageing-csv-btn",
                                        href="",
                                        download="ageing_analyses.csv",
                                    ),
                                    dbc.Button([html.I(className="fas fa-file-pdf me-1"), "PDF"], size="sm", color="danger", className="btn-sm", id="ageing-pdf-btn"),
                                    dbc.Button([html.I(className="fas fa-eye me-1"), "View"], id="ageing-view-btn", color="secondary", size="sm", className="btn-sm"),
                                ], size="sm"),
                            ], className="ms-auto d-flex align-items-center")
                        ], className="d-flex align-items-center w-100 justify-content-between")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Loading(
                            type="default",
                            color="#0F3559",
                            children=[
                                dash_table.DataTable(
                                    id='ageing-analyses-table',
                                    columns=[],
                                    data=[],
                                    virtualization=True,
                                    fixed_rows={'headers': True},
                                    style_table={
                                        'maxHeight': '600px',
                                        'overflowY': 'auto',
                                        'overflowX': 'auto'
                                    },
                                    style_cell={
                                        'textAlign': 'left',
                                        'padding': '10px',
                                        'backgroundColor': 'white',
                                        'color': '#212529',
                                        'fontSize': '0.9rem'
                                    },
                                    style_header={
                                        'backgroundColor': '#17A2B8',
                                        'color': 'white',
                                        'fontWeight': 'bold',
                                        'border': '1px solid #ddd',
                                        'textAlign': 'left'
                                    },
                                    style_data_conditional=[
                                        {
                                            'if': {'row_index': 'odd'},
                                            'backgroundColor': 'rgb(248, 248, 248)'
                                        }
                                    ],
                                    page_size=15,
                                    sort_action="native",
                                    filter_action="native",
                                    page_action="native",
                                    css=[{
                                        'selector': '.dash-table-container',
                                        'rule': 'max-height: 600px;'
                                    }]
                                )
                            ],
                            style={"height": "100%"}
                        )
                    ], style={"padding": "0"})
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, className="mb-4")
        ])
    ], className="mt-1", fluid=True, style={"paddingTop": "20px"}),
])

# Toggle filter section callback
@callback(
    Output("debtors-filter-collapse", "is_open"),
    Input("filter-toggle-store", "data"),
    State("debtors-filter-collapse", "is_open"),
    prevent_initial_call=True
)
def toggle_debtors_filter(filter_data, is_open):
    if not filter_data:
        return is_open
    return not is_open

# Main callback to update all debtors data
@callback(
    [Output("total-debtors", "children"),
     Output("total-amount-due", "children"),
     Output("average-amount-due", "children"),
     Output("top-debtor", "children"),
     Output("debtors-distribution-chart", "figure"),
     Output("amount-distribution-chart", "figure"),
     Output("debtors-tables-container", "children"),
     Output("debtors-table", "columns"),
     Output("debtors-table", "data"),
     Output("debtors-data-store", "data"),
     Output("debtors-csv-btn", "href"),
     Output("ageing-csv-btn", "href"),
     Output("debtors-project-filter", "options"),
     Output("debtors-project-filter", "value"),
     Output("ageing-analyses-table", "columns"),
     Output("ageing-analyses-table", "data"),
    Output("debtors-behind-alert", "children"),
    Output("debtors-view-store", "data")],
    [Input("debtors-refresh-btn", "n_clicks"),
     Input("debtors-view-btn", "n_clicks"),
     Input("ageing-view-btn", "n_clicks"),
     Input("debtors-start-date", "date"),
     Input("debtors-end-date", "date"),
     Input("debtors-min-amount", "value"),
     Input("debtors-project-filter", "value"),
     Input("debtors-balance-filter", "value"),
     Input("debtors-preload-store", "data"),
     State("debtors-view-store", "data")],
    prevent_initial_call=False
)
def update_debtors_data(n_clicks, debtors_view_clicks, ageing_view_clicks, start_date, end_date, min_amount, project_filter, balance_filter, preload_data, view_store_data):
    engine = get_user_db_engine()
    # Initialize view store defaults if missing
    if not view_store_data or not isinstance(view_store_data, dict):
        view_store_data = {'show_debtors_table': False, 'show_ageing_table': False, 'debtors_view_clicks': 0, 'ageing_view_clicks': 0}

    prev_debtors_clicks = int(view_store_data.get('debtors_view_clicks', 0) or 0)
    prev_ageing_clicks = int(view_store_data.get('ageing_view_clicks', 0) or 0)
    show_debtors_table = bool(view_store_data.get('show_debtors_table', False))
    show_ageing_table = bool(view_store_data.get('show_ageing_table', False))

    # Normalize incoming click counts
    debtors_view_clicks = int(debtors_view_clicks or 0)
    ageing_view_clicks = int(ageing_view_clicks or 0)

    # Toggle view state when the button click count changes
    if debtors_view_clicks != prev_debtors_clicks:
        show_debtors_table = not show_debtors_table
        prev_debtors_clicks = debtors_view_clicks

    if ageing_view_clicks != prev_ageing_clicks:
        show_ageing_table = not show_ageing_table
        prev_ageing_clicks = ageing_view_clicks

    # Prepare store data to persist the view toggles
    new_view_store = {
        'show_debtors_table': bool(show_debtors_table),
        'show_ageing_table': bool(show_ageing_table),
        'debtors_view_clicks': int(prev_debtors_clicks or 0),
        'ageing_view_clicks': int(prev_ageing_clicks or 0)
    }
    
    if not engine:
        # Return empty figures and data
        empty_fig = go.Figure()
        empty_fig.update_layout(title="No Data - Please Connect to Database")
        empty_alert = html.Div([html.P("No data available", className="mb-0")])
        return ["0", "$0.00", "$0.00", "N/A", empty_fig, empty_fig, [], [], [], {}, "", "", "", "", [{'label':'All','value':'All'}], 'All', [], [], empty_alert, new_view_store]
    
    try:
        # Convert dates to proper format - default to all-time records
        if not start_date:
            start_date = datetime.datetime(1900, 1, 1).strftime('%Y-%m-%d')
        else:
            start_date = pd.to_datetime(start_date).strftime('%Y-%m-%d') if isinstance(start_date, str) else start_date.strftime('%Y-%m-%d') if hasattr(start_date, 'strftime') else start_date
        if not end_date:
            end_date = datetime.datetime.now().strftime('%Y-%m-%d')
        else:
            end_date = pd.to_datetime(end_date).strftime('%Y-%m-%d') if isinstance(end_date, str) else end_date.strftime('%Y-%m-%d') if hasattr(end_date, 'strftime') else end_date
        if not min_amount:
            min_amount = 0
        
        # Optimized query with better indexing strategy - separate debtors from ageing for faster retrieval
        query = """
        SELECT 
            d.id,
            d.debtors_balance,
            d.amount_due,
            d.account_balance,
            d.amount_paid,
            d.months_behind,
            d.status,
            d.project_id,
            ca.customer_id,
            ca.account_name,
            ca.contract_start_date,
            ca.contract_end_date,
            ca.stand_id,
            ca.stand_size,
            ca.registration_date,
            p.name AS project_name
        FROM debtors d
        INNER JOIN customer_accounts ca ON d.customer_account_id = ca.customer_id
        LEFT JOIN projects p ON d.project_id = p.id
        WHERE ca.registration_date >= %s 
        AND ca.registration_date <= %s
        AND d.amount_due >= %s
        ORDER BY d.amount_due DESC
        """
        
        # Determine cache key strategy - use longer timeout for base debtors data
        user_id = session.get('user_id')
        try:
            is_default_params = (str(start_date).startswith('1900') or start_date in (None, '')) and (min_amount == 0) and (not project_filter or project_filter == 'All') and (not balance_filter or balance_filter == 'All')
        except Exception:
            is_default_params = False

        # Use longer cache timeout (1800s = 30min) for default params to avoid frequent DB hits
        cache_timeout = 1800 if is_default_params else 900
        cache_key = f'debtors_base_{start_date}_{end_date}_{min_amount}' if user_id else None
        df = cache_utils.cached_read_sql(session.get('user_id'), engine, query, params=(start_date, end_date, min_amount), cache_key=cache_key, timeout=cache_timeout)

        # Fetch ageing data separately with optimized caching
        ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
        
        try:
            # Only fetch ageing if we have customer data
            if 'customer_id' in df.columns and not df.empty:
                ids = list(pd.unique(df['customer_id'].dropna()))
                if ids:
                    # Use optimized batch ageing fetch with longer timeout
                    ageing_df = cache_utils.cached_batch_ageing_fetch(session.get('user_id'), engine, ids, timeout=2400)
                    
                    if not ageing_df.empty:
                        # Ensure ageing values are numeric
                        for col in ageing_cols:
                            if col in ageing_df.columns:
                                ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                        
                        # Merge ageing data into main dataframe
                        df = df.merge(ageing_df, left_on='customer_id', right_on='customer_account_id', how='left', suffixes=('', '_ageing'))
                        
                        # Preserve ageing columns (rename if necessary)
                        for col in ageing_cols:
                            if f"{col}_ageing" in df.columns and col not in df.columns:
                                df[col] = df[f"{col}_ageing"]
                                df.drop(columns=[f"{col}_ageing"], inplace=True)
                            elif col not in df.columns:
                                df[col] = 0
                        
                        # Clean up merge artifacts
                        df.drop(columns=[c for c in df.columns if c.endswith('_ageing')], inplace=True, errors='ignore')
                        if 'customer_account_id' in df.columns and list(df.columns).count('customer_account_id') > 1:
                            df.drop(columns=['customer_account_id'], inplace=True, errors='ignore')
                    else:
                        # No ageing data found, add zero columns
                        for col in ageing_cols:
                            if col not in df.columns:
                                df[col] = 0
        except Exception as e:
            print(f"Exception in ageing data fetch: {e}")
            # Ensure ageing columns exist with zero values
            for col in ageing_cols:
                if col not in df.columns:
                    df[col] = 0

        # Build project options from returned data (for the project filter)
        try:
            proj_names = df['project_name'].fillna('Unknown').unique().tolist() if 'project_name' in df.columns else []
            proj_names = sorted([p for p in proj_names if p is not None])
            project_options = [{'label': 'All', 'value': 'All'}] + [{'label': p, 'value': p} for p in proj_names]
        except Exception:
            project_options = [{'label': 'All', 'value': 'All'}]

        # Apply project filter if selected
        if project_filter and project_filter != 'All' and 'project_name' in df.columns:
            try:
                df = df[df['project_name'] == project_filter].reset_index(drop=True)
            except Exception:
                pass

        # Apply balance bucket filter from ageing_analyses (if selected)
        # If 'All' is selected, keep all records; otherwise filter by the specific balance bucket
        if balance_filter and balance_filter != 'All':
            bal_col = balance_filter
            if bal_col in df.columns:
                try:
                    df[bal_col] = pd.to_numeric(df[bal_col], errors='coerce').fillna(0)
                    df = df[df[bal_col] > 0].reset_index(drop=True)
                except Exception:
                    pass
        # When 'All' is selected, no filtering is applied; all debtors and their full balance data are shown

        # Remove duplicate records where stand_id and account_name are the same
        if 'stand_id' in df.columns and 'account_name' in df.columns:
            try:
                df = df.drop_duplicates(subset=['stand_id', 'account_name'], keep='first').reset_index(drop=True)
            except Exception:
                pass
        
        if df.empty:
            # Return empty values
            empty_fig = go.Figure()
            empty_fig.update_layout(title="No Debtors Found for Selected Period")
            empty_alert = html.Div([html.P("No debtors found for the selected period", className="mb-0")])
            return ["0", "$0.00", "$0.00", "N/A", empty_fig, empty_fig, [], [], [], {}, "", "", "", "", [{'label':'All','value':'All'}], 'All', [], [], empty_alert, new_view_store]
        
        # Calculate metrics
        total_debtors = len(df)
        total_amount_due = df['amount_due'].sum()
        average_amount_due = total_amount_due / total_debtors if total_debtors > 0 else 0
        top_debtor_name = df.iloc[0]['account_name'] if not df.empty else "N/A"
        top_debtor_amount = df.iloc[0]['amount_due'] if not df.empty else 0
        
        # Create status distribution chart (pie) for debtors in selected period
        status_counts = df['status'].fillna('Unknown').value_counts()
        status_labels = status_counts.index.tolist()
        status_values = status_counts.values.tolist()
        status_colors = ["#EE243F", "#3A55EE", "#EBC015", "#17E113", "#B011F5", "#18EEE3"]
        amount_fig = go.Figure(data=[
            go.Pie(
                labels=status_labels,
                values=status_values,
                hole=0.7,
                pull=[0.05] * len(status_labels),
                marker=dict(colors=status_colors[:len(status_labels)]),
                textposition='auto',
                hovertemplate='<b>%{label}</b><br>Count: %{value}<br>Percentage: %{percent}<extra></extra>'
            )
        ])
        amount_fig.update_layout(
            title="Debtors by Status",
            margin=dict(l=40, r=40, t=40, b=40),
            font=dict(size=11)
        )
        
        # Prepare table data with formatted values
        df_table = df.copy()
        
        # First, ensure all ageing columns are numeric before formatting
        ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
        for col in ageing_cols:
            if col in df_table.columns:
                df_table[col] = pd.to_numeric(df_table[col], errors='coerce').fillna(0)
        
        # Format numeric and date columns when present
        if 'amount_due' in df_table.columns:
            df_table['amount_due'] = df_table['amount_due'].apply(lambda x: f"${x:,.2f}")
        if 'debtors_balance' in df_table.columns:
            df_table['debtors_balance'] = df_table['debtors_balance'].apply(lambda x: f"${x:,.2f}")
        if 'account_balance' in df_table.columns:
            df_table['account_balance'] = df_table['account_balance'].apply(lambda x: f"${x:,.2f}")
        if 'amount_paid' in df_table.columns:
            df_table['amount_paid'] = df_table['amount_paid'].apply(lambda x: f"${x:,.2f}")

        # Format ageing analysis balance columns
        for col in ageing_cols:
            if col in df_table.columns:
                df_table[col] = df_table[col].apply(lambda x: f"${x:,.2f}")

        if 'registration_date' in df_table.columns:
            df_table['registration_date'] = pd.to_datetime(df_table['registration_date']).dt.strftime('%Y-%m-%d')
        if 'contract_start_date' in df_table.columns:
            df_table['contract_start_date'] = pd.to_datetime(df_table['contract_start_date']).dt.strftime('%Y-%m-%d')
        if 'contract_end_date' in df_table.columns:
            df_table['contract_end_date'] = pd.to_datetime(df_table['contract_end_date']).dt.strftime('%Y-%m-%d')
        
        # Select only the requested columns for display (including project)
        display_columns = [
            'account_name', 'stand_id', 'project_name', 'months_behind', 'status', 'amount_due', 'debtors_balance'
        ]
        display_columns = [col for col in display_columns if col in df_table.columns]
        
        df_display = df_table[display_columns].copy()

        # Compute totals BEFORE formatting - use original df for raw numeric values
        try:
            sum_amount_due = df['amount_due'].sum() if 'amount_due' in df.columns else 0
            sum_debtors_balance = df['debtors_balance'].sum() if 'debtors_balance' in df.columns else 0

            totals_row = {col: '' for col in display_columns}
            if 'account_name' in totals_row:
                totals_row['account_name'] = 'Totals'
            if 'amount_due' in totals_row:
                totals_row['amount_due'] = f"${sum_amount_due:,.2f}"
            if 'debtors_balance' in totals_row:
                totals_row['debtors_balance'] = f"${sum_debtors_balance:,.2f}"

            df_display = pd.concat([df_display, pd.DataFrame([totals_row])], ignore_index=True)
        except Exception as e:
            print(f"Error computing totals: {e}")
            pass
        
        # Create column definitions for DataTable
        columns = [
            {"name": "Debtor Name", "id": "account_name"},
            {"name": "Stand ID", "id": "stand_id"},
            {"name": "Project", "id": "project_name"},
            {"name": "Months Behind", "id": "months_behind"},
            {"name": "Status", "id": "status"},
            {"name": "Amount Due", "id": "amount_due"},
            {"name": "Debtor Balance", "id": "debtors_balance"},
        ]

        # No per-bucket split here — show filtered dataset in the single table.
        container_children = []

        data = df_display.to_dict('records')

        if show_debtors_table:
            # Generate download links (CSV generated now; PDF generation is expensive so defer to on-demand download)
            csv_href = generate_csv_download(df_display)
            # Avoid generating PDF here to prevent blocking the main callback (generate on-demand in download callback)
            pdf_href = ""
            
            # Store original data for downloads
            store_data = {
                'csv': df_display.to_json(),
                'pdf': df_display.to_json(),
                'timestamp': datetime.datetime.now().isoformat()
            }
            
            # Return single table (filtered by project & balance if selected)
            columns_for_table = columns
            data_for_table = data
        else:
            csv_href = ""
            pdf_href = ""
            store_data = {}
            columns_for_table = []
            data_for_table = []

        # Create debtors distribution chart by ageing categories
        categories = ['120+', '120', '90', '60', '30']
        debtors_counts = []
        balance_amounts = []
        
        ageing_columns = []
        ageing_data = []
        ageing_csv_href = ""
        age_query_error = False
        
        for cat in categories:
            if cat == '120+':
                # Months behind > 4 (more than 120 days)
                mask = df['months_behind'] > 4
            elif cat == '120':
                # Months behind = 4 (exactly 120 days)
                mask = df['months_behind'] == 4
            elif cat == '90':
                # Months behind = 3 (exactly 90 days)
                mask = df['months_behind'] == 3
            elif cat == '60':
                # Months behind = 2 (exactly 60 days)
                mask = df['months_behind'] == 2
            elif cat == '30':
                # Months behind = 1 (exactly 30 days)
                mask = df['months_behind'] == 1
            
            # Count debtors in this category
            count = mask.sum() if 'months_behind' in df.columns else 0
            debtors_counts.append(count)
            
            # Sum balances for debtors in this category
            balance_sum = df.loc[mask, 'debtors_balance'].sum() if 'debtors_balance' in df.columns and 'months_behind' in df.columns else 0.0
            balance_amounts.append(balance_sum)
        
        distribution_fig = make_subplots(
            rows=1,
            cols=2,
            shared_yaxes=False,
            horizontal_spacing=0.1,
            subplot_titles=(
                "Number of Debtors",
                "Debtors Balance"
            )
        )

        # Add debtor count bars
        distribution_fig.add_trace(go.Bar(
            x=categories,
            y=debtors_counts,
            name='Number of Debtors',
            marker_color='lightblue',
            showlegend=False
        ), row=1, col=1)

        # Add balance amount bars
        distribution_fig.add_trace(go.Bar(
            x=categories,
            y=balance_amounts,
            name='Debtors Balance',
            marker_color='darkblue',
            showlegend=False
        ), row=1, col=2)

        distribution_fig.update_layout(
            title_text="Debtors Distribution by Ageing Category",
            margin=dict(l=40, r=40, t=70, b=40),
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='white',
            font=dict(size=11)
        )

        distribution_fig.update_xaxes(title_text="Ageing Category (Days)", row=1, col=1)
        distribution_fig.update_xaxes(title_text="Ageing Category (Days)", row=1, col=2)
        distribution_fig.update_yaxes(title_text="Count", row=1, col=1)
        distribution_fig.update_yaxes(title_text="Amount ($)", row=1, col=2)

        # Fetch ageing_analyses data independently (not filtered)
        ageing_csv_href = ""
        ageing_pdf_href = ""
        if show_ageing_table:
            try:
                # Prefer cached ageing_analyses when available
                ageing_df = None
                try:
                    if session.get('user_id'):
                        cached_ageing = cache_utils.get_cache(session.get('user_id'), 'ageing_analyses')
                        if cached_ageing is not None and isinstance(cached_ageing, pd.DataFrame):
                            ageing_df = cached_ageing.copy()
                except Exception:
                    ageing_df = None

                if ageing_df is None:
                    ageing_query = """
                SELECT 
                    aa.id,
                    aa.customer_account_id AS customer_id,
                    ca.account_name,
                    ca.registration_date,
                    aa.bal_120_plus,
                    aa.bal_120,
                    aa.bal_90,
                    aa.bal_60,
                    aa.bal_30,
                    ca.stand_id,
                    aa.debtors_balance
                FROM ageing_analyses aa
                LEFT JOIN customer_accounts ca ON aa.customer_account_id = ca.id
                WHERE aa.debtors_balance != 0 AND aa.debtors_balance IS NOT NULL

                ORDER BY aa.debtors_balance DESC
                """
                    ageing_df = cache_utils.cached_read_sql(session.get('user_id'), engine, ageing_query, cache_key='ageing_analyses_default')

                if not ageing_df.empty:
                    ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
                    for col in ageing_cols:
                        ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                    ageing_df['ageing_total'] = ageing_df[ageing_cols].sum(axis=1)
                    ageing_df = ageing_df.sort_values(['customer_id', 'debtors_balance', 'ageing_total'], ascending=[True, False, False])
                    ageing_df = ageing_df.drop_duplicates(subset=['customer_id', 'debtors_balance'], keep='first')
                    ageing_df = ageing_df.drop(columns=['ageing_total']).reset_index(drop=True)

                if 'registration_date' in ageing_df.columns:
                    ageing_df['registration_date'] = pd.to_datetime(ageing_df['registration_date']).dt.strftime('%Y-%m-%d')

                numeric_ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30', 'debtors_balance']
                for col in numeric_ageing_cols:
                    if col in ageing_df.columns:
                        ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                        ageing_df[col] = ageing_df[col].apply(lambda x: f"${x:,.2f}")

                ageing_columns = [
                    {"name": "ID", "id": "id"},
                    {"name": "Customer ID", "id": "customer_id"},
                    {"name": "Account Name", "id": "account_name"},
                    {"name": "Reg. Date", "id": "registration_date"},
                    {"name": "Stand ID", "id": "stand_id"},
                    {"name": "120+ Days", "id": "bal_120_plus"},
                    {"name": "120 Days", "id": "bal_120"},
                    {"name": "90 Days", "id": "bal_90"},
                    {"name": "60 Days", "id": "bal_60"},
                    {"name": "30 Days", "id": "bal_30"},
                    {"name": "Debtors Balance", "id": "debtors_balance"},
                ]

                try:
                    totals_row = {
                        'id': '',
                        'customer_id': '',
                        'account_name': 'Totals',
                        'registration_date': '',
                        'stand_id': '',
                        'bal_120_plus': ageing_df['bal_120_plus'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_120_plus' in ageing_df.columns else 0,
                        'bal_120': ageing_df['bal_120'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_120' in ageing_df.columns else 0,
                        'bal_90': ageing_df['bal_90'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_90' in ageing_df.columns else 0,
                        'bal_60': ageing_df['bal_60'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_60' in ageing_df.columns else 0,
                        'bal_30': ageing_df['bal_30'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_30' in ageing_df.columns else 0,
                        'debtors_balance': ageing_df['debtors_balance'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'debtors_balance' in ageing_df.columns else 0,
                    }
                    for col in ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30', 'debtors_balance']:
                        if col in totals_row:
                            totals_row[col] = f"${totals_row[col]:,.2f}"
                    ageing_df = pd.concat([ageing_df, pd.DataFrame([totals_row])], ignore_index=True)
                except Exception as e:
                    print(f"Error computing ageing totals row: {e}")

                ageing_data = ageing_df.to_dict('records')
                try:
                    if isinstance(ageing_df, pd.DataFrame) and not ageing_df.empty:
                        ageing_csv_href = generate_csv_download(ageing_df)
                        ageing_pdf_href = ""
                except Exception:
                    ageing_csv_href = ""
                    ageing_pdf_href = ""
            except Exception as e:
                print(f"Error fetching ageing_analyses data: {e}")
                ageing_columns = []
                ageing_data = []
                ageing_csv_href = ""
                ageing_pdf_href = ""
        else:
            ageing_columns = []
            ageing_data = []
            ageing_csv_href = ""
            ageing_pdf_href = ""

        # Calculate count of clients more than 0 months behind
        clients_behind_count = 0
        if 'months_behind' in df.columns and len(df) > 0:
            clients_behind_count = (df['months_behind'] > 0).sum()
        
        # Create alert content
        alert_content = html.Div([
            html.P(
                [
                    html.Strong(f"{clients_behind_count} client(s)"),
                    f" {'is' if clients_behind_count == 1 else 'are'} behind on payments"
                ],
                className="mb-1"
            ),
            html.Small(
                f"Total outstanding: ${total_amount_due:,.2f}",
                className="text-muted"
            )
        ])

        return [
            str(total_debtors),
            f"${total_amount_due:,.2f}",
            f"${average_amount_due:,.2f}",
            f"{top_debtor_name} (${top_debtor_amount:,.2f})",
            distribution_fig,
            amount_fig,
            container_children,
            columns_for_table,
            data_for_table,
            store_data,
            csv_href if csv_href else "",
            ageing_csv_href if ageing_csv_href else "",
            project_options,
            project_filter if project_filter else 'All',
            ageing_columns,
            ageing_data,
            alert_content
        , new_view_store]
        
    except Exception as e:
        print(f"Error updating debtors data: {e}")
        empty_fig = go.Figure()
        empty_fig.update_layout(title=f"Error: {str(e)}")
        return ["0", "$0.00", "$0.00", "N/A", empty_fig, empty_fig, [], [], [], {}, "", "", [{'label':'All','value':'All'}], 'All', [], [], new_view_store]
    finally:
        if engine:
            engine.dispose()

# CSV Download callback
@callback(
    Output("debtors-csv-download", "data"),
    Input("debtors-csv-btn", "n_clicks"),
    State("debtors-data-store", "data"),
    prevent_initial_call=True
)
def download_csv(n_clicks, store_data):
    if not n_clicks or not store_data or not store_data.get('csv'):
        return None
    
    try:
        df = pd.read_json(io.StringIO(store_data['csv']))
        csv_string = df.to_csv(index=False)
        return dict(content=csv_string, filename="debtors_data.csv")
    except Exception as e:
        print(f"Error downloading CSV: {e}")
        return None

# PDF Download callback
@callback(
    Output("debtors-pdf-download", "data"),
    Input("debtors-pdf-btn", "n_clicks"),
    State("debtors-data-store", "data"),
    prevent_initial_call=True
)
def download_pdf(n_clicks, store_data):
    if not n_clicks or not store_data or not store_data.get('pdf'):
        return None
    
    try:
        df = pd.read_json(io.StringIO(store_data['pdf']))

        # Remove status column from PDF output but keep it in CSV/table
        try:
            df_pdf = df.copy()
            if 'status' in df_pdf.columns:
                df_pdf = df_pdf.drop(columns=['status'])
        except Exception:
            df_pdf = df.copy()

        engine = get_user_db_engine()
        company_info = get_company_info(engine)
        logo_html = build_logo_html(company_info['logo_path'])

        # Create HTML content for PDF
        html_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                h2 {{ text-align: center; color: #092f53; }}
                .timestamp {{ text-align: center; color: #666; font-size: 12px; margin-bottom: 20px; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th {{ background-color: #092f53; color: white; padding: 10px; text-align: left; border: 1px solid #ddd; }}
                td {{ padding: 10px; border: 1px solid #ddd; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
                .footer {{ margin-top: 30px; text-align: center; font-size: 12px; color: #999; }}
            </style>
        </head>
        <body>
            {logo_html}
            <div style="font-size:18px; font-weight:bold; margin-bottom:4px;">{company_info['company_name']}</div>
            <h2>Debtors Report</h2>
            <div class="timestamp">Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
            {df_pdf.to_html(index=False, border=0)}
            <div class="footer">This is an automated report generated by AIBES Dashboard</div>
        </body>

        </html>
        """
        
        try:
            pdf_bytes = build_pdf_bytes_from_html(html_content, orientation='Portrait')
            if pdf_bytes is not None:
                pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                return dict(content=pdf_base64, filename="debtors_data.pdf", base64=True)
            raise RuntimeError("PDFKit failed to generate PDF bytes.")
        except Exception:
            # If pdfkit fails, fall back to reportlab PDF generation with logo.
            try:
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.units import mm, inch
                from pathlib import Path

                buf = io.BytesIO()
                doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
                elements = []
                styles = getSampleStyleSheet()
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8)
                heading = ParagraphStyle('heading', parent=styles['Heading2'], fontSize=14)

                # Add logo if available (same method as sales_analysis.py)
                try:
                    logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
                    if os.path.exists(logo_path):
                        logo_img = Image(logo_path, width=4.2*inch, height=1.0*inch)
                        elements.append(logo_img)
                        elements.append(Spacer(1, 0.1*inch))
                except Exception as e:
                    print(f"Error adding logo to PDF: {e}")

                elements.append(Paragraph(company_info.get('company_name', ''), ParagraphStyle('company_name', parent=styles['Normal'], fontSize=12, leading=14, fontName='Helvetica-Bold')))
                elements.append(Spacer(1, 4))
                elements.append(Paragraph('Debtors Report', heading))
                elements.append(Paragraph(f'Generated on: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', normal_small))
                elements.append(Spacer(1, 8))


                records = df_pdf.fillna('').values.tolist()
                headers = list(df_pdf.columns)

                page_w, page_h = landscape(A4)
                left_margin = right_margin = 15 * mm
                avail_width = page_w - (left_margin + right_margin)

                weights = []
                for col in headers:
                    if col in ('account_name', 'project_name'):
                        weights.append(2.0)
                    elif col in ('status', 'stand_id', 'stand_size', 'months_behind'):
                        weights.append(1.0)
                    elif col in ('registration_date', 'contract_start_date', 'contract_end_date'):
                        weights.append(1.0)
                    else:
                        weights.append(1.2)
                total_w = sum(weights)
                col_widths = [(w / total_w) * avail_width for w in weights]

                header_style = ParagraphStyle('header', parent=styles['Normal'], fontSize=9, textColor=colors.white)
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8, leading=9)
                bold_small = ParagraphStyle('bold_small', parent=styles['Normal'], fontSize=8, leading=9, fontName='Helvetica-Bold')

                table_data = [ [Paragraph(str(h), header_style) for h in headers] ]
                for row in records:
                    row_cells = []
                    for i, cell in enumerate(row):
                        text = str(cell)
                        if str(row[0]).strip().lower() == 'totals' and headers[i] in ('account_name', 'amount_due', 'debtors_balance', 'account_balance', 'amount_paid'):
                            row_cells.append(Paragraph(text, bold_small))
                        else:
                            row_cells.append(Paragraph(text, normal_small))
                    table_data.append(row_cells)

                tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
                tbl_style = TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#092f53')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f2f2f2')])
                ])
                numeric_cols = [i for i, c in enumerate(headers) if c in ('amount_due', 'debtors_balance', 'account_balance', 'amount_paid', 'bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30')]
                for nc in numeric_cols:
                    tbl_style.add('ALIGN', (nc, 1), (nc, -1), 'RIGHT')
                tbl.setStyle(tbl_style)

                elements.append(tbl)
                doc.build(elements)
                pdf_bytes = buf.getvalue()
                buf.close()
                pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                return dict(content=pdf_base64, filename='debtors_data.pdf', base64=True)
            except Exception as e:
                print(f'ReportLab PDF fallback failed: {e}')
                return dict(content=html_content, filename='debtors_data.html')
            
    except Exception as e:
        print(f"Error downloading PDF: {e}")
        return None


# Ageing CSV Download callback
@callback(
    Output("ageing-csv-download", "data"),
    Input("ageing-csv-btn", "n_clicks"),
    State("ageing-analyses-table", "data"),
    prevent_initial_call=True
)
def download_ageing_csv(n_clicks, ageing_data):
    if not n_clicks or not ageing_data:
        return None
    try:
        df = pd.DataFrame(ageing_data)
        csv_string = df.to_csv(index=False)
        return dict(content=csv_string, filename="ageing_analyses.csv")
    except Exception as e:
        print(f"Error downloading Ageing CSV: {e}")
        return None


# Ageing PDF Download callback
@callback(
    Output("ageing-pdf-download", "data"),
    Input("ageing-pdf-btn", "n_clicks"),
    State("ageing-analyses-table", "data"),
    prevent_initial_call=True
)
def download_ageing_pdf(n_clicks, ageing_data):
    if not n_clicks or not ageing_data:
        return None
    try:
        df = pd.DataFrame(ageing_data)

        # Create HTML content for PDF
        engine = get_user_db_engine()
        company_info = get_company_info(engine)
        logo_html = build_logo_html(company_info['logo_path'])

        html_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                h2 {{ text-align: center; color: #092f53; }}
                .timestamp {{ text-align: center; color: #666; font-size: 12px; margin-bottom: 20px; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th {{ background-color: #092f53; color: white; padding: 10px; text-align: left; border: 1px solid #ddd; }}
                td {{ padding: 10px; border: 1px solid #ddd; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
                .footer {{ margin-top: 30px; text-align: center; font-size: 12px; color: #999; }}
            </style>
        </head>
        <body>
            {logo_html}
            <div style="font-size:18px; font-weight:bold; margin-bottom:4px;">{company_info['company_name']}</div>
            <h2>Ageing Analyses</h2>
            <div class="timestamp">Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
            {df.to_html(index=False, border=0)}
            <div class="footer">This is an automated report generated by AIBES Dashboard</div>
        </body>
        </html>
        """

        try:
            pdf_bytes = build_pdf_bytes_from_html(html_content, orientation='Portrait')
            if pdf_bytes is not None:
                pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                return dict(content=pdf_base64, filename="ageing_analyses.pdf", base64=True)
            raise RuntimeError("PDFKit failed to generate PDF bytes.")
        except Exception:
            # Fall back to reportlab
            try:
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.units import mm, inch

                buf = io.BytesIO()
                doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
                elements = []
                styles = getSampleStyleSheet()
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8)
                heading = ParagraphStyle('heading', parent=styles['Heading2'], fontSize=14)

                # Add logo if available (same method as sales_analysis.py)
                try:
                    logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
                    if os.path.exists(logo_path):
                        logo_img = Image(logo_path, width=4.2*inch, height=1.0*inch)
                        elements.append(logo_img)
                        elements.append(Spacer(1, 0.1*inch))
                except Exception as e:
                    print(f"Error adding logo to PDF: {e}")

                elements.append(Paragraph(company_info.get('company_name', ''), ParagraphStyle('company_name', parent=styles['Normal'], fontSize=12, leading=14, fontName='Helvetica-Bold')))
                elements.append(Spacer(1, 4))
                elements.append(Paragraph('Ageing Analyses', heading))
                elements.append(Paragraph(f'Generated on: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', normal_small))
                elements.append(Spacer(1, 8))

                records = df.fillna('').values.tolist()
                headers = list(df.columns)

                page_w, page_h = landscape(A4)
                left_margin = right_margin = 15 * mm
                avail_width = page_w - (left_margin + right_margin)

                weights = []
                for col in headers:
                    if col in ('account_name', 'project_name'):
                        weights.append(2.0)
                    else:
                        weights.append(1.0)
                total_w = sum(weights)
                col_widths = [(w / total_w) * avail_width for w in weights]

                header_style = ParagraphStyle('header', parent=styles['Normal'], fontSize=9, textColor=colors.white)
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8, leading=9)
                bold_small = ParagraphStyle('bold_small', parent=styles['Normal'], fontSize=8, leading=9, fontName='Helvetica-Bold')

                table_data = [ [Paragraph(str(h), header_style) for h in headers] ]
                for row in records:
                    row_cells = []
                    for i, cell in enumerate(row):
                        text = str(cell)
                        row_cells.append(Paragraph(text, normal_small))
                    table_data.append(row_cells)

                tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
                tbl_style = TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#092f53')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f2f2f2')])
                ])
                tbl.setStyle(tbl_style)

                elements.append(tbl)
                doc.build(elements)
                pdf_bytes = buf.getvalue()
                buf.close()
                pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                return dict(content=pdf_base64, filename='ageing_analyses.pdf', base64=True)
            except Exception as e:
                print(f'Ageing PDF fallback failed: {e}')
                return dict(content=html_content, filename='ageing_analyses.html')
    except Exception as e:
        print(f"Error downloading Ageing PDF: {e}")
        return None


# --- Insights modals callbacks ---
@callback(
    Output("modal-total-debtors", "is_open"),
    [Input("total-debtors-info", "n_clicks"), Input("modal-total-debtors-close", "n_clicks")],
    [State("modal-total-debtors", "is_open")]
)
def toggle_modal_total_debtors(n_info, n_close, is_open):
    if not n_info and not n_close:
        return is_open
    return not is_open


@callback(
    Output("modal-total-amount", "is_open"),
    [Input("total-amount-info", "n_clicks"), Input("modal-total-amount-close", "n_clicks")],
    [State("modal-total-amount", "is_open")]
)
def toggle_modal_total_amount(n_info, n_close, is_open):
    if not n_info and not n_close:
        return is_open
    return not is_open


@callback(
    Output("modal-average-amount", "is_open"),
    [Input("average-amount-info", "n_clicks"), Input("modal-average-amount-close", "n_clicks")],
    [State("modal-average-amount", "is_open")]
)
def toggle_modal_average_amount(n_info, n_close, is_open):
    if not n_info and not n_close:
        return is_open
    return not is_open


@callback(
    Output("modal-top-debtor", "is_open"),
    [Input("top-debtor-info", "n_clicks"), Input("modal-top-debtor-close", "n_clicks")],
    [State("modal-top-debtor", "is_open")]
)
def toggle_modal_top_debtor(n_info, n_close, is_open):
    if not n_info and not n_close:
        return is_open
    return not is_open


@callback(
    Output("modal-total-debtors-body", "children"),
    Input("modal-total-debtors", "is_open"),
    State("debtors-data-store", "data")
)
def fill_total_debtors_body(is_open, store_data):
    if not is_open or not store_data or not store_data.get('csv'):
        return ""
    try:
        df = pd.read_json(io.StringIO(store_data.get('csv')))
    except Exception:
        return "No data available"
    total = len(df)
    top_projects = []
    if 'project_name' in df.columns:
        top_projects = df['project_name'].fillna('Unknown').value_counts().head(5).items()

    return html.Div([
        html.P(f"Total debtors: {total}", className="mb-2"),
        html.P("Top projects by debtor count:", className="mb-1"),
        html.Ul([html.Li(f"{p}: {c}") for p, c in top_projects])
    ])


@callback(
    Output("modal-total-amount-body", "children"),
    Input("modal-total-amount", "is_open"),
    State("debtors-data-store", "data")
)
def fill_total_amount_body(is_open, store_data):
    if not is_open or not store_data or not store_data.get('csv'):
        return ""
    import re
    try:
        df = pd.read_json(io.StringIO(store_data.get('csv')))
    except Exception:
        return "No data available"

    amt = 0.0
    if 'amount_due' in df.columns:
        def parse_amt(s):
            try:
                return float(re.sub(r"[^0-9.-]", "", str(s)))
            except Exception:
                return 0.0
        amt = df['amount_due'].apply(parse_amt).sum()

    top_debtors = []
    if 'account_name' in df.columns and 'amount_due' in df.columns:
        def parse_amt(s):
            try:
                return float(re.sub(r"[^0-9.-]", "", str(s)))
            except Exception:
                return 0.0
        tmp = df[['account_name', 'amount_due']].copy()
        tmp['amt_num'] = tmp['amount_due'].apply(parse_amt)
        top_debtors = tmp.sort_values('amt_num', ascending=False).head(5).values.tolist()

    return html.Div([
        html.P(f"Total outstanding amount: ${amt:,.2f}", className="mb-2"),
        html.P("Top debtors by amount:", className="mb-1"),
        html.Ul([html.Li(f"{row[0]}: ${float(row[2]):,.2f}") for row in top_debtors])
    ])


@callback(
    Output("modal-average-amount-body", "children"),
    Input("modal-average-amount", "is_open"),
    State("debtors-data-store", "data")
)
def fill_average_amount_body(is_open, store_data):
    if not is_open or not store_data or not store_data.get('csv'):
        return ""
    import re
    try:
        df = pd.read_json(io.StringIO(store_data.get('csv')))
    except Exception:
        return "No data available"

    avg = 0.0
    if 'amount_due' in df.columns and len(df) > 0:
        def parse_amt(s):
            try:
                return float(re.sub(r"[^0-9.-]", "", str(s)))
            except Exception:
                return 0.0
        nums = df['amount_due'].apply(parse_amt)
        avg = nums.mean() if len(nums) > 0 else 0.0

    return html.Div([
        html.P(f"Average amount due per debtor: ${avg:,.2f}", className="mb-2"),
        html.P("Distribution: see charts for full breakdown.")
    ])


@callback(
    Output("modal-top-debtor-body", "children"),
    Input("modal-top-debtor", "is_open"),
    State("debtors-data-store", "data")
)
def fill_top_debtor_body(is_open, store_data):
    if not is_open or not store_data or not store_data.get('csv'):
        return ""
    import re
    try:
        df = pd.read_json(io.StringIO(store_data.get('csv')))
    except Exception:
        return "No data available"

    if 'account_name' in df.columns and 'amount_due' in df.columns:
        def parse_amt(s):
            try:
                return float(re.sub(r"[^0-9.-]", "", str(s)))
            except Exception:
                return 0.0
        tmp = df[['account_name', 'amount_due']].copy()
        tmp['amt_num'] = tmp['amount_due'].apply(parse_amt)
        top = tmp.sort_values('amt_num', ascending=False).head(10)
        items = [html.Li(f"{r['account_name']}: ${r['amt_num']:,.2f}") for _, r in top.iterrows()]
        return html.Div([
            html.P("Top debtors (by amount):", className="mb-1"),
            html.Ul(items)
        ])
    return "No debtor data"

