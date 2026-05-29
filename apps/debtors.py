import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, State, dash_table
from flask import session
from sqlalchemy import create_engine, text
import os
import pandas as pd
import plotly.graph_objs as go
from plotly.subplots import make_subplots
import datetime
import dash
import io
import base64
from dateutil.relativedelta import relativedelta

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


def get_company_info(engine):
    default_info = {
        'company_name': 'AIBES Real Estate',
        'logo_path': None
    }

    if not engine:
        return default_info

    try:
        from pathlib import Path
        with engine.connect() as conn:
            result = conn.execute(text("SELECT company_name, logo_path FROM aibesinsights_company_settings WHERE id = 1"))
            row = result.mappings().first()
            if row is not None:
                company_name = row.get('company_name') if row.get('company_name') and str(row.get('company_name')).strip() else default_info['company_name']
                logo_path = row.get('logo_path')
                if logo_path:
                    logo_file = Path(str(logo_path))
                    if not logo_file.exists() and not logo_file.is_absolute():
                        alternate = Path(__file__).resolve().parent.parent / logo_path
                        if alternate.exists():
                            logo_file = alternate
                    if logo_file.exists():
                        return {'company_name': company_name, 'logo_path': str(logo_file)}
                return {'company_name': company_name, 'logo_path': None}
    except Exception as e:
        print(f"Error fetching company info: {e}")

    asset_logo_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png')
    if os.path.exists(asset_logo_path):
        default_info['logo_path'] = asset_logo_path

    return default_info


def build_logo_html(logo_path, height=60):
    """Return base64 HTML image tag for the logo if available."""
    if not logo_path:
        return ''
    try:
        from pathlib import Path
        logo_file = Path(str(logo_path))
        if not logo_file.exists() and not logo_file.is_absolute():
            alternate = Path(__file__).resolve().parent.parent / logo_path
            if alternate.exists():
                logo_file = alternate
        if logo_file.exists():
            with open(logo_file, 'rb') as f:
                logo_base64 = base64.b64encode(f.read()).decode('utf-8')
            return f'<div style="text-align:left; margin-bottom:8px;"><img src="data:image/png;base64,{logo_base64}" style="height:{height}px;"/></div>'
    except Exception:
        pass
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
            import pdfkit
            html_with_logo = html_content

            options = {
                'page-size': 'A4',
                'orientation': 'Landscape',
                'margin-top': '0.5in',
                'margin-right': '0.5in',
                'margin-bottom': '0.5in',
                'margin-left': '0.5in',
                'encoding': 'UTF-8'
            }
            pdf_bytes = pdfkit.from_string(html_with_logo, False, options=options)
            encoded = base64.b64encode(pdf_bytes).decode()
            return f"data:application/pdf;base64,{encoded}"
        except Exception:
            # Try reportlab as a pure-Python fallback (landscape, include logo)
            try:
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.units import mm
                from pathlib import Path

                buf = io.BytesIO()
                doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
                elements = []
                styles = getSampleStyleSheet()
                # smaller font for wide tables
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8)
                heading = ParagraphStyle('heading', parent=styles['Heading2'], fontSize=14)

                # add logo if exists
                logo_path = company_info.get('logo_path')
                try:
                    if logo_path:
                        img = Image(str(logo_path), width=80, preserveAspectRatio=True)
                        elements.append(img)
                except Exception:
                    pass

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
    dcc.Download(id="debtors-csv-download"),
    dcc.Download(id="debtors-pdf-download"),
    dcc.Download(id="ageing-csv-download"),
    dcc.Download(id="ageing-pdf-download"),
    
    dbc.Container([
        # Header Section
        dbc.Row([
            dbc.Col([
                html.Div([
                    html.H2([
                        html.I(className="fas fa-money-bill-wave me-2"),
                        "Debtors Management"
                    ], className="fw-bold text-dark mb-0"),
                    html.P("Track and manage outstanding debts from customers", className="text-muted mt-2 mb-0")
                ], className="mb-4")
            ], width=12)
        ]),
        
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
                                html.Div("Total Debtors", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="total-debtors", children="0", className="fw-bold text-dark mb-0", style={"fontSize": "18px"}),
                                html.Div([
                                    html.Small("Number of debtors", className="text-muted me-2", style={"fontSize": "0.7rem"}),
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
                    className="border shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "0px"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
            
            # Total Amount Due Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Total Amount Due", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="total-amount-due", children="$0.00", className="fw-bold text-dark mb-0", style={"fontSize": "18px"}),
                                html.Div([
                                    html.Small("Outstanding balance", className="text-muted me-2", style={"fontSize": "0.7rem"}),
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
                    className="border shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "0px"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
            
            # Average Amount Due Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Average Amount Due", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="average-amount-due", children="$0.00", className="fw-bold text-dark mb-0", style={"fontSize": "18px"}),
                                html.Div([
                                    html.Small("Per debtor average", className="text-muted me-2", style={"fontSize": "0.7rem"}),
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
                    className="border shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "0px"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
            
            # Top Debtor Card
            dbc.Col([
                dbc.Card(
                    [
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div("Top Debtor", className="text-muted text-uppercase fw-bold mb-1", style={"fontSize": "0.7rem", "letterSpacing": "0.05rem"}),
                                html.H3(id="top-debtor", children="N/A", className="fw-bold text-dark mb-0", style={"fontSize": "15px"}),
                                html.Div([
                                    html.Small("Highest outstanding", className="text-muted me-2", style={"fontSize": "0.7rem"}),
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
                    className="border shadow-lg h-100 py-2 bg-white",
                    style={"borderRadius": "0px"}
                )
            ], width=12, md=6, lg=3, className="mb-4"),
        ], className="mb-4"),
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
        
        # Charts Row
        dbc.Row([
            # Months Behind Distribution Chart
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Span([
                            html.I(className="fas fa-chart-bar me-2"),
                            "Debtors by Months Behind"
                        ], className="fw-bold")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Loading(
                            type="default",
                            color="#0F3559",
                            children=[dcc.Graph(id="months-behind-chart", style={"height": "350px"})],
                            style={"height": "100%"}
                        )
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, lg=6, className="mb-4"),
            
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
            ], width=12, lg=6, className="mb-4"),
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
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-file-pdf me-1"), "PDF"], size="sm", color="danger", className="btn-sm"),
                                        id="debtors-pdf-btn",
                                        href="",
                                        download="debtors_data.pdf",
                                    ),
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
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-file-pdf me-1"), "PDF"], size="sm", color="danger", className="btn-sm"),
                                        id="ageing-pdf-btn",
                                        href="",
                                        download="ageing_analyses.pdf",
                                    ),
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
    ], className="mt-4", fluid=True, style={"paddingTop": "20px"}),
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
     Output("months-behind-chart", "figure"),
     Output("amount-distribution-chart", "figure"),
     Output("debtors-tables-container", "children"),
     Output("debtors-table", "columns"),
     Output("debtors-table", "data"),
     Output("debtors-data-store", "data"),
     Output("debtors-csv-btn", "href"),
     Output("debtors-pdf-btn", "href"),
     Output("ageing-csv-btn", "href"),
     Output("ageing-pdf-btn", "href"),
     Output("debtors-project-filter", "options"),
     Output("debtors-project-filter", "value"),
     Output("ageing-analyses-table", "columns"),
     Output("ageing-analyses-table", "data")],
    [Input("debtors-refresh-btn", "n_clicks"),
     Input("debtors-start-date", "date"),
     Input("debtors-end-date", "date"),
     Input("debtors-min-amount", "value"),
     Input("debtors-project-filter", "value"),
     Input("debtors-balance-filter", "value"),
     Input("debtors-preload-store", "data")],
    prevent_initial_call=False
)
def update_debtors_data(n_clicks, start_date, end_date, min_amount, project_filter, balance_filter, preload_data):
    engine = get_user_db_engine()
    
    if not engine:
        # Return empty figures and data
        empty_fig = go.Figure()
        empty_fig.update_layout(title="No Data - Please Connect to Database")
        return ["0", "$0.00", "$0.00", "N/A", empty_fig, empty_fig, empty_fig, [], [], [], {}, "", "", [{'label':'All','value':'All'}], 'All']
    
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
        
        # Query to get debtors data joined with customer_accounts and projects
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
            p.name AS project_name,
            aa.bal_120_plus,
            aa.bal_120,
            aa.bal_90,
            aa.bal_60,
            aa.bal_30
        FROM debtors d
        INNER JOIN customer_accounts ca ON d.customer_account_id = ca.customer_id
        LEFT JOIN projects p ON d.project_id = p.id
        LEFT JOIN ageing_analyses aa ON d.customer_account_id = aa.customer_account_id
        WHERE ca.registration_date >= %s 
        AND ca.registration_date <= %s
        AND d.amount_due >= %s
        ORDER BY d.amount_due DESC
        """
        
        df = pd.read_sql(query, engine, params=(start_date, end_date, min_amount))

        # Ensure ageing balances are present — if all zero/missing, try fetching from ageing_analyses separately
        try:
            ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
            # compute total of ageing cols in df (if present)
            present_cols = [c for c in ageing_cols if c in df.columns]
            total_ageing = 0
            if present_cols:
                # Convert each column to numeric and sum them up
                for col in present_cols:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
                total_ageing = df[present_cols].sum().sum()

            # If the ageing totals are missing OR the user selected 'All',
            # fetch authoritative ageing_analyses rows for the returned customer ids
            # and merge them in so the table shows ageing data as-is (no bucket filtering).
            try:
                if 'customer_id' in df.columns and (total_ageing == 0 or (balance_filter and balance_filter == 'All')):
                    ids = list(pd.unique(df['customer_id'].dropna()))
                    if ids:
                        placeholders = ','.join(['%s'] * len(ids))
                        aa_query = f"SELECT customer_account_id, bal_120_plus, bal_120, bal_90, bal_60, bal_30 FROM ageing_analyses WHERE customer_account_id IN ({placeholders})"
                        try:
                            aa_df = pd.read_sql(aa_query, engine, params=tuple(ids))
                            if not aa_df.empty:
                                # Ensure ageing values are numeric
                                for col in ageing_cols:
                                    if col in aa_df.columns:
                                        aa_df[col] = pd.to_numeric(aa_df[col], errors='coerce').fillna(0)
                                # merge into main df on customer_id -> customer_account_id
                                df = df.merge(aa_df, left_on='customer_id', right_on='customer_account_id', how='left', suffixes=('', '_aa'))
                                # coalesce columns: when "All" is selected, prefer fresh data from _aa
                                for col in ageing_cols:
                                    if f"{col}_aa" in df.columns:
                                        # Use _aa (fresh fetch) if available and non-zero, otherwise use original
                                        mask = (df[f"{col}_aa"].notna()) & (df[f"{col}_aa"] != 0)
                                        df.loc[mask, col] = df.loc[mask, f"{col}_aa"]
                                # drop helper columns used for merging
                                drop_cols = [c for c in df.columns if c.endswith('_aa') or c == 'customer_account_id']
                                df.drop(columns=[c for c in drop_cols if c in df.columns], inplace=True)
                        except Exception as e:
                            print(f"Error fetching ageing analyses: {e}")
                            pass
            except Exception as e:
                print(f"Error processing ageing data: {e}")
                pass
        except Exception as e:
            print(f"Exception in ageing balance check: {e}")
            pass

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
            return ["0", "$0.00", "$0.00", "N/A", empty_fig, empty_fig, empty_fig, [], [], [], {}, "", "", [{'label':'All','value':'All'}], 'All']
        
        # Calculate metrics
        total_debtors = len(df)
        total_amount_due = df['amount_due'].sum()
        average_amount_due = total_amount_due / total_debtors if total_debtors > 0 else 0
        top_debtor_name = df.iloc[0]['account_name'] if not df.empty else "N/A"
        top_debtor_amount = df.iloc[0]['amount_due'] if not df.empty else 0
        
        # Create months behind distribution chart
        months_behind_counts = df['months_behind'].value_counts().sort_index()
        months_fig = go.Figure(data=[
            go.Bar(
                x=months_behind_counts.index,
                y=months_behind_counts.values,
                marker_color="#0CBF3C",
                text=months_behind_counts.values,
                textposition='auto'
            )
        ])
        months_fig.update_layout(
            title="Distribution of Debtors by Months Behind",
            xaxis_title="Months Behind",
            yaxis_title="Number of Debtors",
            hovermode='x unified',
            margin=dict(l=40, r=40, t=40, b=40),
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='white',
            font=dict(size=11)
        )
        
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

        # Generate download links
        csv_href = generate_csv_download(df_display)
        pdf_href = generate_pdf_download(df_display)
        
        # Store original data for downloads
        store_data = {
            'csv': df_display.to_json(),
            'pdf': df_display.to_json(),
            'timestamp': datetime.datetime.now().isoformat()
        }
        
        # Return single table (filtered by project & balance if selected)
        columns_for_table = columns
        data_for_table = data

        # Create debtors distribution chart by ageing categories
        categories = ['120+', '120', '90', '60', '30']
        debtors_counts = []
        balance_amounts = []
        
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
        try:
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
            ageing_df = pd.read_sql(ageing_query, engine)
            
            # Deduplicate: for rows with same customer_id and debtors_balance, keep the one with most ageing balance data
            if not ageing_df.empty:
                ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
                # Convert ageing columns to numeric first for comparison
                for col in ageing_cols:
                    ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                
                # Calculate total ageing value for each row
                ageing_df['ageing_total'] = ageing_df[ageing_cols].sum(axis=1)
                
                # Sort by customer_id, debtors_balance, and ageing_total (descending) to get best row first
                ageing_df = ageing_df.sort_values(['customer_id', 'debtors_balance', 'ageing_total'], ascending=[True, False, False])
                
                # Keep only first occurrence (row with highest ageing_total) for each customer_id + debtors_balance combo
                ageing_df = ageing_df.drop_duplicates(subset=['customer_id', 'debtors_balance'], keep='first')
                
                # Drop the helper column
                ageing_df = ageing_df.drop(columns=['ageing_total']).reset_index(drop=True)
            
            # Format date column
            if 'registration_date' in ageing_df.columns:
                ageing_df['registration_date'] = pd.to_datetime(ageing_df['registration_date']).dt.strftime('%Y-%m-%d')

            # Format numeric columns
            numeric_ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30', 'debtors_balance']
            for col in numeric_ageing_cols:
                if col in ageing_df.columns:
                    ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                    ageing_df[col] = ageing_df[col].apply(lambda x: f"${x:,.2f}")
            
            # Create ageing columns definitions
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
                    'bal_120_plus': ageing_df['bal_120_plus'].replace('[\$,]', '', regex=True).astype(float).sum() if 'bal_120_plus' in ageing_df.columns else 0,
                    'bal_120': ageing_df['bal_120'].replace('[\$,]', '', regex=True).astype(float).sum() if 'bal_120' in ageing_df.columns else 0,
                    'bal_90': ageing_df['bal_90'].replace('[\$,]', '', regex=True).astype(float).sum() if 'bal_90' in ageing_df.columns else 0,
                    'bal_60': ageing_df['bal_60'].replace('[\$,]', '', regex=True).astype(float).sum() if 'bal_60' in ageing_df.columns else 0,
                    'bal_30': ageing_df['bal_30'].replace('[\$,]', '', regex=True).astype(float).sum() if 'bal_30' in ageing_df.columns else 0,
                    'debtors_balance': ageing_df['debtors_balance'].replace('[\$,]', '', regex=True).astype(float).sum() if 'debtors_balance' in ageing_df.columns else 0,
                }
                # Format the totals row values to match the rest of the table
                for col in ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30', 'debtors_balance']:
                    if col in totals_row:
                        totals_row[col] = f"${totals_row[col]:,.2f}"
                ageing_df = pd.concat([ageing_df, pd.DataFrame([totals_row])], ignore_index=True)
            except Exception as e:
                print(f"Error computing ageing totals row: {e}")
            
            ageing_data = ageing_df.to_dict('records')
        except Exception as e:
            print(f"Error fetching ageing_analyses data: {e}")
            ageing_data = []

        # Generate ageing export links (CSV + PDF) if ageing_df exists
        try:
            ageing_csv_href = ""
            ageing_pdf_href = ""
            if 'ageing_df' in locals() and isinstance(ageing_df, pd.DataFrame) and not ageing_df.empty:
                # Use the formatted ageing_df (which has currency strings) for CSV/PDF exports
                try:
                    ageing_csv_href = generate_csv_download(ageing_df)
                except Exception:
                    ageing_csv_href = ""
                try:
                    ageing_pdf_href = generate_pdf_download(ageing_df)
                except Exception:
                    
                    ageing_pdf_href = ""
        except Exception:
            ageing_csv_href = ""
            ageing_pdf_href = ""

        return [
            str(total_debtors),
            f"${total_amount_due:,.2f}",
            f"${average_amount_due:,.2f}",
            f"{top_debtor_name} (${top_debtor_amount:,.2f})",
            distribution_fig,
            months_fig,
            amount_fig,
            container_children,
            columns_for_table,
            data_for_table,
            store_data,
            csv_href if csv_href else "",
            pdf_href if pdf_href else "",
            ageing_csv_href if ageing_csv_href else "",
            ageing_pdf_href if ageing_pdf_href else "",
            project_options,
            project_filter if project_filter else 'All',
            ageing_columns,
            ageing_data
        ]
        
    except Exception as e:
        print(f"Error updating debtors data: {e}")
        empty_fig = go.Figure()
        empty_fig.update_layout(title=f"Error: {str(e)}")
        return ["0", "$0.00", "$0.00", "N/A", empty_fig, empty_fig, empty_fig, [], [], [], {}, "", "", [{'label':'All','value':'All'}], 'All', [], []]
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
            <h2>Debtors Report</h2>
            <div class="timestamp">Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
            {df_pdf.to_html(index=False, border=0)}
            <div class="footer">This is an automated report generated by AIBES Dashboard</div>
        </body>
        </html>
        """
        
        try:
            import pdfkit
            options = {
                'page-size': 'A4',
                'margin-top': '0.75in',
                'margin-right': '0.75in',
                'margin-bottom': '0.75in',
                'margin-left': '0.75in',
            }
            pdf_bytes = pdfkit.from_string(html_content, False, options=options)
            pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
            return dict(content=pdf_base64, filename="debtors_data.pdf", base64=True)
        except Exception:
            # If pdfkit fails, fall back to reportlab PDF generation with logo.
            try:
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.units import mm
                from pathlib import Path

                buf = io.BytesIO()
                doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
                elements = []
                styles = getSampleStyleSheet()
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8)
                heading = ParagraphStyle('heading', parent=styles['Heading2'], fontSize=14)

                logo_path = company_info.get('logo_path')
                try:
                    if logo_path:
                        img = Image(str(logo_path), width=80, preserveAspectRatio=True)
                        elements.append(img)
                except Exception:
                    pass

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
            import pdfkit
            options = {
                'page-size': 'A4',
                'margin-top': '0.75in',
                'margin-right': '0.75in',
                'margin-bottom': '0.75in',
                'margin-left': '0.75in',
            }
            pdf_bytes = pdfkit.from_string(html_content, False, options=options)
            pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
            return dict(content=pdf_base64, filename="ageing_analyses.pdf", base64=True)
        except Exception:
            # Fall back to reportlab
            try:
                from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.lib.units import mm

                buf = io.BytesIO()
                doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
                elements = []
                styles = getSampleStyleSheet()
                normal_small = ParagraphStyle('normal_small', parent=styles['Normal'], fontSize=8)
                heading = ParagraphStyle('heading', parent=styles['Heading2'], fontSize=14)

                logo_path = company_info.get('logo_path')
                try:
                    if logo_path:
                        img = Image(str(logo_path), width=80, preserveAspectRatio=True)
                        elements.append(img)
                except Exception:
                    pass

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

# Preload callback to trigger data loading when page loads
# Preload callback to trigger data loading when page loads
@callback(
    Output("debtors-preload-store", "data"),
    Input("debtors-start-date", "id"),
    prevent_initial_call=False
)
def preload_debtors_data(_):
    """Preload all-time debtors and ageing data when the page first loads"""
    try:
        # Get the engine and preload data
        engine = get_user_db_engine()
        if engine:
            # Preload debtors data for all time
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
                p.name AS project_name,
                aa.bal_120_plus,
                aa.bal_120,
                aa.bal_90,
                aa.bal_60,
                aa.bal_30
            FROM debtors d
            INNER JOIN customer_accounts ca ON d.customer_account_id = ca.customer_id
            LEFT JOIN projects p ON d.project_id = p.id
            LEFT JOIN ageing_analyses aa ON d.customer_account_id = aa.customer_account_id
            WHERE d.amount_due > 0
            ORDER BY d.amount_due DESC
            LIMIT 10000
            """
            df = pd.read_sql(query, engine)
            print(f"[PRELOAD] Loaded {len(df)} debtors records into memory")
            
            # Also preload ageing data
            ageing_query = """
            SELECT 
                aa.id,
                aa.customer_account_id,
                ca.account_name,
                aa.debtors_balance
            FROM ageing_analyses aa
            LEFT JOIN customer_accounts ca ON aa.customer_account_id = ca.id
            WHERE aa.debtors_balance != 0 AND aa.debtors_balance IS NOT NULL
            LIMIT 10000
            """
            aa_df = pd.read_sql(ageing_query, engine)
            print(f"[PRELOAD] Loaded {len(aa_df)} ageing records into memory")
    except Exception as e:
        print(f"[PRELOAD] Error preloading data: {e}")
    
    return {'loaded': True}