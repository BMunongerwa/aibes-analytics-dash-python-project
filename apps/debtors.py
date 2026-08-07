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
from apps import leengate_downloads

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


def get_week_bounds(selected_date=None):
    """Return the Monday-Sunday week bounds for a selected date."""
    if selected_date is None:
        selected_date = datetime.date.today()

    if isinstance(selected_date, str):
        try:
            selected_date = datetime.datetime.fromisoformat(selected_date).date()
        except ValueError:
            try:
                selected_date = datetime.datetime.strptime(selected_date, "%Y-%m-%d").date()
            except ValueError:
                selected_date = datetime.date.today()
    elif isinstance(selected_date, datetime.datetime):
        selected_date = selected_date.date()
    elif not isinstance(selected_date, datetime.date):
        selected_date = datetime.date.today()

    start_of_week = selected_date - datetime.timedelta(days=selected_date.weekday())
    end_of_week = start_of_week + datetime.timedelta(days=6)
    return start_of_week, end_of_week


def parse_date_value(value):
    """Safely parse date-like values without relying on pandas nanosecond datetime."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime().date()
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, (int, float)):
        try:
            return datetime.datetime.fromtimestamp(int(value)).date()
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f"]:
            try:
                return datetime.datetime.strptime(text, fmt).date()
            except ValueError:
                continue
        try:
            return datetime.datetime.fromisoformat(text.replace('Z', '+00:00')).date()
        except ValueError:
            return None
    return None


def format_date_value(value):
    """Return a YYYY-MM-DD string for date-like values, or an empty string for invalid values."""
    parsed = parse_date_value(value)
    if parsed is None:
        return ""
    return parsed.strftime('%Y-%m-%d')


def month_first_last(year, month):
    first = datetime.date(year, month, 1)
    first_of_next = first + relativedelta(months=1)
    last = first_of_next - datetime.timedelta(days=1)
    return first, last


def get_period_picker_default_range(period_type, selected_year=None, selected_month=None):
    today = datetime.date.today()
    year_int = int(selected_year) if selected_year not in (None, '') else today.year

    if period_type == 'Yearly':
        start_date = datetime.date(year_int, 1, 1)
        end_date = datetime.date(year_int, 12, 31)
    elif period_type == 'Monthly':
        if selected_year and selected_month and selected_month != 'All':
            start_date, end_date = month_first_last(year_int, int(selected_month))
        else:
            start_date = datetime.date(year_int, 1, 1)
            end_date = datetime.date(year_int, 12, 31)
    else:
        return None, None

    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')


def get_selected_period_range(period_type, period_start, period_end, week_start, week_end, selected_year=None, selected_month=None, week_filter='All'):
    """Resolve the actual start/end date range for the requested period selection.

    - If Yearly: respect selected_year if provided (full year). If no explicit start/end provided, use full year.
    - If Monthly: respect selected_year and selected_month when provided. If month='All', use the full year.
    - If Weekly:
      * All Weeks: return the full selected month or full selected year when month='All'.
      * Custom Range: use week_start/week_end if provided, otherwise default to the first week within the selected month or current week.
    Returns (start_date, end_date) as date objects.
    """
    # Default today
    today = datetime.date.today()

    if period_type == 'Yearly':
        start_date = parse_date_value(period_start) or datetime.date(int(selected_year) if selected_year not in (None, '') else today.year, 1, 1)
        end_date = parse_date_value(period_end) or datetime.date(start_date.year, 12, 31)

    elif period_type == 'Monthly':
        if selected_year and selected_month and selected_month != 'All':
            month_first, month_last = month_first_last(int(selected_year), int(selected_month))
            start_date = parse_date_value(period_start) or month_first
            end_date = parse_date_value(period_end) or month_last
        elif selected_year and selected_month == 'All':
            year_int = int(selected_year)
            start_date = parse_date_value(period_start) or datetime.date(year_int, 1, 1)
            end_date = parse_date_value(period_end) or datetime.date(year_int, 12, 31)
        else:
            start_date = parse_date_value(period_start)
            if start_date is None:
                start_date = today.replace(day=1)
            end_date = parse_date_value(period_end) or ((start_date.replace(day=1) + relativedelta(months=1)) - datetime.timedelta(days=1))

    else:  # Weekly
        if week_filter == 'All':
            if selected_year and selected_month == 'All':
                year_int = int(selected_year)
                start_date = datetime.date(year_int, 1, 1)
                end_date = datetime.date(year_int, 12, 31)
            elif selected_year and selected_month:
                month_first, month_last = month_first_last(int(selected_year), int(selected_month))
                start_date = month_first
                end_date = month_last
            elif selected_month == 'All' and selected_year not in (None, ''):
                year_int = int(selected_year)
                start_date = datetime.date(year_int, 1, 1)
                end_date = datetime.date(year_int, 12, 31)
            elif selected_month and selected_month != 'All':
                month_first, month_last = month_first_last(today.year, int(selected_month))
                start_date = month_first
                end_date = month_last
            else:
                # Fall back to current week when no month/year context is available
                start_date, end_date = get_week_bounds(today)
        else:
            # Custom week range
            if week_start or week_end:
                start_date = parse_date_value(week_start) or parse_date_value(week_end) or today
                end_date = parse_date_value(week_end) or parse_date_value(week_start) or (start_date + datetime.timedelta(days=6))
            elif selected_year and selected_month and selected_month != 'All':
                month_first, month_last = month_first_last(int(selected_year), int(selected_month))
                first_monday = month_first - datetime.timedelta(days=month_first.weekday())
                if first_monday < month_first:
                    first_monday = month_first + datetime.timedelta(days=(7 - month_first.weekday())) if month_first.weekday() != 0 else month_first
                start_date = first_monday
                if start_date < month_first:
                    start_date = month_first
                end_date = start_date + datetime.timedelta(days=6)
                if end_date > month_last:
                    end_date = month_last
            else:
                start_date, end_date = get_week_bounds(today)

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    return start_date, end_date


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


def build_logo_html(logo_path, height=40):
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
                    elif col in ('instalment', 'status', 'stand_id', 'stand_size', 'months_behind', 'due_date'):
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
                        if str(row[0]).strip().lower() == 'totals' and headers[i] in ('account_name', 'amount_due', 'debtors_balance', 'account_balance', 'amount_paid', 'deposit_paid', 'deposit_balance'):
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
                numeric_cols = [i for i, c in enumerate(headers) if c in ('amount_due', 'debtors_balance', 'account_balance', 'amount_paid', 'deposit_paid', 'deposit_balance', 'bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30')]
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
    dcc.Download(id="leengate-spitzkop-csv-download"),
    dcc.Download(id="leengate-stapleford-csv-download"),
    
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
            "maxWidth": "450px",
            "display": "none"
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
                                    date=datetime.datetime(2016, 1, 1),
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

        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-piggy-bank me-2"),
                                "Debtors Deposit Details"
                            ], className="fw-bold me-2"),
                        ], className="d-flex align-items-center w-100 justify-content-between"),
                        html.Div([
                            dbc.ButtonGroup([
                                html.A(
                                    dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm"),
                                    id="debtors-deposit-details-csv-btn",
                                    href="",
                                    download="debtors_deposit_details.csv",
                                ),
                            ], size="sm"),
                        ], className="ms-auto d-flex align-items-center mt-2")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-filter me-1"), "Period Type"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.Dropdown(
                                        id="debtors-deposit-period-type",
                                        options=[
                                            {"label": "Year", "value": "Yearly"},
                                            {"label": "Monthly", "value": "Monthly"},
                                            {"label": "Weekly", "value": "Weekly"},
                                        ],
                                        value="Monthly",
                                        clearable=False,
                                        className="form-select",
                                        style={"width": "100%"}
                                    ),
                                    html.Div([
                                        dcc.Dropdown(
                                            id="debtors-deposit-year",
                                            options=[{"label": str(y), "value": str(y)} for y in range(2016, datetime.date.today().year + 2)],
                                            value=str(datetime.date.today().year),
                                            clearable=False,
                                            className="form-select mt-2",
                                            style={"width": "100%"}
                                        ),
                                        dcc.Dropdown(
                                            id="debtors-deposit-month",
                                                                                    options=[{"label": "All", "value": "All"}] + [{"label": datetime.date(2000, m, 1).strftime('%B'), "value": str(m)} for m in range(1, 13)],
                                            value=str(datetime.date.today().month),
                                            clearable=False,
                                            className="form-select mt-2",
                                            style={"width": "100%"}
                                        )
                                    ], style={"marginTop": "6px"})
                                ], className="mb-3")
                            ], width=12, md=4)
                        ]),
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Weekly Filter"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.Dropdown(
                                        id="debtors-deposit-week-filter",
                                        options=[
                                            {"label": "All Weeks", "value": "All"},
                                            {"label": "Custom Range", "value": "Custom"},
                                        ],
                                        value="All",
                                        clearable=False,
                                        className="form-select",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=4)
                        ], id="debtors-deposit-week-filter-container", style={"display": "none"}),
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Period Start"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-deposit-period-start",
                                        date=datetime.datetime.now().strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=4),
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Period End"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-deposit-period-end",
                                        date=datetime.datetime.now().strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=4),
                        ], id="debtors-deposit-range-picker-container"),
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Week Start"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-deposit-week-start",
                                        date=get_week_bounds(datetime.date.today())[0].strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=4),
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Week End"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-deposit-week-end",
                                        date=get_week_bounds(datetime.date.today())[1].strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=4),
                        ], id="debtors-deposit-week-picker-container", style={"display": "none"}),
                        dbc.Row([
                            dbc.Col([
                                dcc.Loading(
                                    type="default",
                                    color="#0F3559",
                                    children=[
                                        html.Div(id="debtors-deposit-details-container", children=[html.Div("No data available", className="text-muted")])
                                    ],
                                    style={"height": "100%"}
                                )
                            ], width=12)
                        ])
                    ])
                ], className="shadow-sm h-100 border mb-4", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12)
        ]),

        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-list me-2"),
                                "Debtor Details Activities"
                            ], className="fw-bold me-2")
                        ], className="d-flex align-items-center w-100 justify-content-between"),
                        html.Div([
                            dbc.ButtonGroup([
                                html.A(
                                    dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm"),
                                    id="debtors-activities-csv-btn",
                                    href="",
                                    download="debtors_activities.csv",
                                ),
                            ], size="sm"),
                        ], className="ms-auto d-flex align-items-center mt-2")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-info-circle me-1"), "Instalments Details"], className="text-muted mb-1 d-block fw-bold")
                                ], className="mb-3")
                            ], width=12),
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-filter me-1"), "Period Type"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.Dropdown(
                                        id="debtors-activities-period-type",
                                        options=[
                                            {"label": "Year", "value": "Yearly"},
                                            {"label": "Monthly", "value": "Monthly"},
                                            {"label": "Weekly", "value": "Weekly"},
                                        ],
                                        value="Monthly",
                                        clearable=False,
                                        className="form-select",
                                        style={"width": "100%"}
                                    ),
                                    html.Div([
                                        dcc.Dropdown(
                                            id="debtors-activities-year",
                                            options=[{"label": str(y), "value": str(y)} for y in range(2016, datetime.date.today().year + 2)],
                                            value=str(datetime.date.today().year),
                                            clearable=False,
                                            className="form-select mt-2",
                                            style={"width": "100%"}
                                        ),
                                        dcc.Dropdown(
                                            id="debtors-activities-month",
                                            options=[{"label": "All", "value": "All"}] + [{"label": datetime.date(2000, m, 1).strftime('%B'), "value": str(m)} for m in range(1, 13)],
                                            value=str(datetime.date.today().month),
                                            clearable=False,
                                            className="form-select mt-2",
                                            style={"width": "100%"}
                                        )
                                    ], style={"marginTop": "6px"})
                                ], className="mb-3")
                            ], width=12, md=6)
                        ]),
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Weekly Filter"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.Dropdown(
                                        id="debtors-activities-week-filter",
                                        options=[
                                            {"label": "All Weeks", "value": "All"},
                                            {"label": "Custom Range", "value": "Custom"},
                                        ],
                                        value="All",
                                        clearable=False,
                                        className="form-select",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=6)
                        ], id="debtors-activities-week-filter-container", style={"display": "none"}),
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Start Date"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-activities-start-date",
                                        date=datetime.datetime.now().strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=6),
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "End Date"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-activities-end-date",
                                        date=datetime.datetime.now().strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=6),
                        ], id="debtors-activities-range-picker-container"),
                        dbc.Row([
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Week Start"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-activities-week-start",
                                        date=get_week_bounds(datetime.date.today())[0].strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=6),
                            dbc.Col([
                                html.Div([
                                    html.Small([html.I(className="fas fa-calendar-alt me-1"), "Week End"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="debtors-activities-week-end",
                                        date=get_week_bounds(datetime.date.today())[1].strftime('%Y-%m-%d'),
                                        display_format='YYYY-MM-DD',
                                        className="modern-date-picker",
                                        style={"width": "100%"}
                                    )
                                ], className="mb-3")
                            ], width=12, md=6),
                        ], id="debtors-activities-week-picker-container", style={"display": "none"}),
                        dbc.Row([
                            dbc.Col([
                                dcc.Loading(
                                    type="default",
                                    color="#0F3559",
                                    children=[html.Div(id="debtors-activities-instalments-container")],
                                    style={"height": "100%"}
                                )
                            ], width=12)
                        ])
                    ])
                ], className="shadow-sm h-100 border mb-4", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12)
        ]),
        
        # Debtors Distribution Chart
        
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
                        dbc.Row([
                            dbc.Col([
                                dcc.Loading(
                                    type="default",
                                    color="#0F3559",
                                    children=[dcc.Graph(id="amount-distribution-chart", style={"height": "350px"})],
                                    style={"height": "100%"}
                                )
                            ], width=12, lg=6),
                            dbc.Col([
                                dcc.Loading(
                                    type="default",
                                    color="#0F3559",
                                    children=[
                                        dash_table.DataTable(
                                            id="amount-distribution-table",
                                            columns=[
                                                {"name": "Status", "id": "status"},
                                                {"name": "Count", "id": "count"},
                                                {"name": "Percentage", "id": "percentage"}
                                            ],
                                            data=[],
                                            style_table={"maxHeight": "350px", "overflowY": "auto"},
                                            style_cell={"textAlign": "left", "padding": "8px", "fontSize": "0.85rem"},
                                            style_header={"backgroundColor": "#092f53", "color": "white", "fontWeight": "bold", "border": "1px solid #ddd", "textAlign": "left"},
                                            style_data_conditional=[
                                                {"if": {"row_index": "odd"}, "backgroundColor": "rgb(248, 248, 248)"}
                                            ]
                                        )
                                    ],
                                    style={"height": "100%"}
                                )
                            ], width=12, lg=6)
                        ])
                    ])
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, className="mb-4"),
        ]),
        
        # Debtors List Card
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-list me-2"),
                                "Debtors List"
                            ], className="fw-bold me-2"),
                            html.Div([
                                dbc.ButtonGroup([
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm"),
                                        id="debtors-list-csv-btn",
                                        href="",
                                        download="debtors_list.csv",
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
                                    id='debtors-list-table',
                                    columns=[],
                                    data=[],
                                    virtualization=True,
                                    fixed_rows={'headers': True},
                                                                    filter_action='native',
                                                                    sort_action='native',
                                                                    page_action='native',
                                                                    page_size=20,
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
                                                                            'if': {'column_id': 'status'},
                                                                            'maxWidth': '100px',
                                                                            'whiteSpace': 'normal',
                                                                        },
                                                                    ],
                                                                    style_header={
                                                                        'backgroundColor': '#0F3559',
                                                                        'color': 'white',
                                                                        'fontWeight': 'bold',
                                                                        'fontSize': '0.95rem',
                                                                        'textAlign': 'left',
                                                                        'padding': '12px 10px',
                                                                        'borderRadius': '0px'
                                                                    },
                                                                    style_data_conditional=[
                                                                        {
                                                                            'if': {'row_index': 'odd'},
                                                                            'backgroundColor': '#F8F9FA'
                                                                        },
                                                                    ],
                                                                )
                            ]
                        )
                    ], className="p-3")
                ], className="mb-3")
            ], width=12),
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
                    ])
                ], className="shadow-sm h-100 border", style={"display": "none"})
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
        ]),

        # ========== AGEING SUMMARY TABLES SECTION ==========
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-table me-2"),
                                "Ageing Summary by Project"
                            ], className="fw-bold me-2"),
                            html.Div([
                                dbc.ButtonGroup([
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-download me-1"), "CSV"], size="sm", color="primary", className="btn-sm"),
                                        id="ageing-summary-csv-btn",
                                        href="",
                                        download="ageing_summary.csv",
                                    ),
                                    html.A(
                                        dbc.Button([html.I(className="fas fa-file-pdf me-1"), "PDF"], size="sm", color="danger", className="btn-sm"),
                                        id="ageing-summary-pdf-btn",
                                        href="",
                                        download="ageing_summary.pdf",
                                    ),
                                    dbc.Button([html.I(className="fas fa-eye me-1"), "View"], id="ageing-summary-view-btn", color="secondary", size="sm", className="btn-sm"),
                                ], size="sm"),
                            ], className="ms-auto d-flex align-items-center")
                        ], className="d-flex align-items-center w-100 justify-content-between")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        dcc.Store(id="ageing-summary-store", data={}),
                        
                        # Deposits Table
                        dbc.Row([
                            dbc.Col([
                                html.H6([
                                    html.I(className="fas fa-coins me-2", style={"color": "#28a745"}),
                                    "Deposits - Ageing Summary"
                                ], className="fw-bold mb-3"),
                                html.Div(id="ageing-summary-deposits-table-container", children=[
                                    html.P("Loading deposits data...", className="text-muted")
                                ])
                            ], width=12, className="mb-4")
                        ]),
                        
                        # Instalments Table
                        dbc.Row([
                            dbc.Col([
                                html.H6([
                                    html.I(className="fas fa-calendar-alt me-2", style={"color": "#007bff"}),
                                    "Instalments - Ageing Summary"
                                ], className="fw-bold mb-3"),
                                html.Div(id="ageing-summary-instalments-table-container", children=[
                                    html.P("Loading instalments data...", className="text-muted")
                                ])
                            ], width=12, className="mb-4")
                        ])
                    ], style={"padding": "15px"})
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, className="mb-4")
        ]),

        # LEENGATE Mortgage Protection Submission Schedules
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span([
                                html.I(className="fas fa-calendar-alt me-2"),
                                "MORTGAGE PROTECTION SUBMISSION SCHEDULES"
                            ], className="fw-bold"),
                            html.Div([
                                dbc.ButtonGroup([
                                    dbc.Button([html.I(className="fas fa-download me-1"), "SPITZKOP CSV"], id="leengate-spitzkop-csv-btn", color="primary", size="sm", className="btn-sm"),
                                    dbc.Button([html.I(className="fas fa-download me-1"), "STAPLEFORD CSV"], id="leengate-stapleford-csv-btn", color="primary", size="sm", className="btn-sm")
                                ], size="sm")
                            ], className="ms-auto d-flex align-items-center")
                        ], className="d-flex align-items-center w-100")
                    ], className="fw-bold bg-white border-bottom", style={"color": "#212529", "borderRadius": "0px"}),
                    dbc.CardBody([
                        html.H6("Project SPITZKOP", className="fw-bold mb-3"),
                        dash_table.DataTable(
                            id="leengate-spitzkop-table",
                            columns=[
                                {"name": "Customer Name", "id": "customer_name"},
                                {"name": "Phone Number", "id": "phonenumber"},
                                {"name": "DOB", "id": "dob"},
                                {"name": "ID Number", "id": "idnumber"},
                                {"name": "Stand Number", "id": "stand_number"},
                                {"name": "TOTAL PRICE", "id": "total_price"},
                                {"name": "Price/ m2 USD", "id": "price_per_m2_usd"},
                                {"name": "Size", "id": "size"},
                                {"name": "Deposit Paid", "id": "deposit_paid"},
                                {"name": "Assured Amount", "id": "assured_amount"},
                                {"name": "Monthly Premium", "id": "monthly_premium"},
                                {"name": "Annual Premium", "id": "annual_premium"},
                            ],
                            data=[],
                            virtualization=True,
                            fixed_rows={"headers": True},
                            page_size=10,
                            sort_action="native",
                            filter_action="native",
                            page_action="native",
                            style_table={"maxHeight": "320px", "overflowY": "auto", "overflowX": "auto"},
                            style_cell={"textAlign": "left", "padding": "8px", "backgroundColor": "white", "color": "#212529", "fontSize": "0.85rem", "minWidth": "120px", "whiteSpace": "normal", "height": "auto"},
                            style_header={"backgroundColor": "#092f53", "color": "white", "fontWeight": "bold", "border": "1px solid #ddd", "textAlign": "left"},
                            style_data_conditional=[
                                {"if": {"row_index": "odd"}, "backgroundColor": "rgb(248, 248, 248)"}
                            ],
                            css=[{"selector": ".dash-table-container", "rule": "max-height: 320px;"}]
                        ),
                        html.H6("Project STAPLEFORD GARDENS", className="fw-bold mb-3 mt-4"),
                        dash_table.DataTable(
                            id="leengate-stapleford-table",
                            columns=[
                                {"name": "Customer Name", "id": "customer_name"},
                                {"name": "Phone Number", "id": "phonenumber"},
                                {"name": "DOB", "id": "dob"},
                                {"name": "ID Number", "id": "idnumber"},
                                {"name": "Stand Number", "id": "stand_number"},
                                {"name": "TOTAL PRICE", "id": "total_price"},
                                {"name": "Price/ m2 USD", "id": "price_per_m2_usd"},
                                {"name": "Size", "id": "size"},
                                {"name": "Deposit Paid", "id": "deposit_paid"},
                                {"name": "Assured Amount", "id": "assured_amount"},
                                {"name": "Monthly Premium", "id": "monthly_premium"},
                                {"name": "Annual Premium", "id": "annual_premium"},
                            ],
                            data=[],
                            virtualization=True,
                            fixed_rows={"headers": True},
                            page_size=10,
                            sort_action="native",
                            filter_action="native",
                            page_action="native",
                            style_table={"maxHeight": "320px", "overflowY": "auto", "overflowX": "auto"},
                            style_cell={"textAlign": "left", "padding": "8px", "backgroundColor": "white", "color": "#212529", "fontSize": "0.85rem", "minWidth": "120px", "whiteSpace": "normal", "height": "auto"},
                            style_header={"backgroundColor": "#092f53", "color": "white", "fontWeight": "bold", "border": "1px solid #ddd", "textAlign": "left"},
                            style_data_conditional=[
                                {"if": {"row_index": "odd"}, "backgroundColor": "rgb(248, 248, 248)"}
                            ],
                            css=[{"selector": ".dash-table-container", "rule": "max-height: 320px;"}]
                        )
                    ], style={"padding": "15px"})
                ], className="shadow-sm h-100 border", style={"borderRadius": "0px", "backgroundColor": "white", "overflow": "hidden"})
            ], width=12, className="mb-4")
        ]),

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
     Output("amount-distribution-chart", "figure"),
     Output("amount-distribution-table", "data"),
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
        return ["0", "$0.00", "$0.00", "N/A", empty_fig, [], [], [], {}, "", "", "", "", [{'label':'All','value':'All'}], 'All', [], [], empty_alert, new_view_store]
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
        
        # Optimized query - get latest record per customer_account_id based on due_date
        query = """
        SELECT * FROM (
            SELECT 
                d.id,
                d.customer_account_id,
                COALESCE(d.instalment, '') AS instalment,
                COALESCE(d.amount_paid, 0) AS amount_paid,
                COALESCE(d.months_behind, 0) AS months_behind,
                COALESCE(d.deposit_paid, 0) AS deposit_paid,
                COALESCE(d.deposit_balance, 0) AS deposit_balance,
                COALESCE(d.amount_due, 0) AS amount_due,
                COALESCE(d.status, '') AS status,
                COALESCE(d.debtors_balance, 0) AS debtors_balance,
                d.due_date,
                ca.customer_id,
                ca.account_name,
                ca.contract_start_date,
                ca.contract_end_date,
                ca.stand_id,
                ca.stand_size,
                ca.registration_date,
                COALESCE(ca.account_number, '') AS account_number,
                p.name AS project_name,
                ROW_NUMBER() OVER (PARTITION BY d.customer_account_id ORDER BY d.due_date DESC) as rn
            FROM debtors d
            INNER JOIN customer_accounts ca ON d.customer_account_id = ca.id
            LEFT JOIN projects p ON d.project_id = p.id
            WHERE ca.registration_date >= %s 
            AND ca.registration_date <= %s
            AND d.amount_due >= %s
            AND ca.account_number NOT LIKE '%%_void%%'
        ) ranked
        WHERE rn = 1
        ORDER BY amount_due DESC
        """
        
        # Determine cache key strategy - use longer timeout for base debtors data
        user_id = session.get('user_id')
        try:
            is_default_params = (str(start_date).startswith('1900') or start_date in (None, '')) and (min_amount == 0) and (not project_filter or project_filter == 'All') and (not balance_filter or balance_filter == 'All')
        except Exception:
            is_default_params = False

        # Use longer cache timeout (2400s = 40min) for default params to avoid frequent DB hits
        # Use shorter timeout (600s = 10min) for filtered params
        cache_timeout = 2400 if is_default_params else 600
        cache_key = f'debtors_base_{start_date}_{end_date}_{min_amount}' if user_id else None
        df = cache_utils.cached_read_sql(session.get('user_id'), engine, query, params=(start_date, end_date, min_amount), cache_key=cache_key, timeout=cache_timeout)

        # Fetch ageing data separately with optimized caching
        ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
        
        try:
            # Only fetch ageing if we have customer data
            if 'customer_id' in df.columns and not df.empty:
                ids = list(pd.unique(df['customer_id'].dropna()))
                if ids:
                    # Use optimized batch ageing fetch with longer timeout (2 hours for base data)
                    ageing_timeout = 7200 if is_default_params else 1800
                    ageing_df = cache_utils.cached_batch_ageing_fetch(session.get('user_id'), engine, ids, timeout=ageing_timeout)
                    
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

        # Use cached project options instead of extracting from data each time (faster)
        try:
            project_options = cache_utils.get_project_options(session.get('user_id'), engine, timeout=7200)
        except Exception:
            # Fallback: build from data if cache lookup fails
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

        if df.empty:
            # Return empty values
            empty_fig = go.Figure()
            empty_fig.update_layout(title="No Debtors Found for Selected Period")
            empty_alert = html.Div([html.P("No debtors found for the selected period", className="mb-0")])
            return ["0", "$0.00", "$0.00", "N/A", empty_fig, [], [], [], {}, "", "", "", "", [{'label':'All','value':'All'}], 'All', [], [], empty_alert, new_view_store]
        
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
        
        # Create status distribution table data
        status_distribution_table = []
        total_count = sum(status_values)
        for label, count in zip(status_labels, status_values):
            percentage = (count / total_count * 100) if total_count > 0 else 0
            status_distribution_table.append({
                'status': label,
                'count': count,
                'percentage': f"{percentage:.1f}%"
            })
        status_table_data = status_distribution_table
        df_table = df.copy()

        # Reduce multiple rows per customer account to a single row per account
        # Keep the row with the latest `due_date` for each `customer_account_id` to avoid repeating
        # Fallback to other id-like columns if `customer_account_id` is not present
        id_col = None
        for candidate in ('customer_account_id', 'account_id', 'account_number'):
            if candidate in df_table.columns:
                id_col = candidate
                break

        if id_col:
            if 'due_date' in df_table.columns:
                try:
                    df_table['_due_date_sort'] = df_table['due_date'].apply(parse_date_value)
                    df_table = df_table.sort_values([id_col, '_due_date_sort'], ascending=[True, False], kind='mergesort')
                    df_table = df_table.drop_duplicates(subset=[id_col], keep='first').copy()
                    df_table.drop(columns=['_due_date_sort'], inplace=True, errors='ignore')
                except Exception:
                    # If parsing/sorting fails, fall back to last occurrence per id
                    df_table = df_table.drop_duplicates(subset=[id_col], keep='last').copy()
            else:
                df_table = df_table.drop_duplicates(subset=[id_col], keep='last').copy()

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
        if 'deposit_paid' in df_table.columns:
            df_table['deposit_paid'] = df_table['deposit_paid'].apply(lambda x: f"${x:,.2f}")
        if 'deposit_balance' in df_table.columns:
            df_table['deposit_balance'] = df_table['deposit_balance'].apply(lambda x: f"${x:,.2f}")
        if 'created_at' in df_table.columns:
            df_table['created_at'] = df_table['created_at'].apply(format_date_value)
        if 'due_date' in df_table.columns:
            # keep a formatted due_date string for display after dedup
            df_table['due_date'] = df_table['due_date'].apply(format_date_value)

        # Format ageing analysis balance columns
        for col in ageing_cols:
            if col in df_table.columns:
                df_table[col] = df_table[col].apply(lambda x: f"${x:,.2f}")

        if 'registration_date' in df_table.columns:
            df_table['registration_date'] = df_table['registration_date'].apply(format_date_value)
        if 'contract_start_date' in df_table.columns:
            df_table['contract_start_date'] = df_table['contract_start_date'].apply(format_date_value)
        if 'contract_end_date' in df_table.columns:
            df_table['contract_end_date'] = df_table['contract_end_date'].apply(format_date_value)

        # Build the debtors details table with the requested fields, selecting
        # one row per customer account (latest due_date already applied above).
        display_columns = [
            'customer_account_id', 'deposit_paid', 'amount_due', 'debtors_balance',
            'amount_paid', 'instalment', 'due_date', 'months_behind', 'status'
        ]
        # Fallback: if `customer_account_id` isn't present, allow `account_number` or `account_id`
        if 'customer_account_id' not in df_table.columns:
            for alt in ('account_number', 'account_id'):
                if alt in df_table.columns:
                    display_columns[0] = alt
                    break

        display_columns = [col for col in display_columns if col in df_table.columns]
        df_display = df_table[display_columns].copy()

        # Compute totals BEFORE formatting - use original df for raw numeric values
        try:
            sum_amount_due = df['amount_due'].sum() if 'amount_due' in df.columns else 0
            sum_debtors_balance = df['debtors_balance'].sum() if 'debtors_balance' in df.columns else 0
            sum_amount_paid = df['amount_paid'].sum() if 'amount_paid' in df.columns else 0
            sum_deposit_paid = df['deposit_paid'].sum() if 'deposit_paid' in df.columns else 0
            sum_deposit_balance = df['deposit_balance'].sum() if 'deposit_balance' in df.columns else 0

            totals_row = {col: '' for col in display_columns}
            # Label totals using whichever name is available
            if 'customer_account_id' in totals_row:
                totals_row['customer_account_id'] = 'Totals'
            elif 'account_number' in totals_row:
                totals_row['account_number'] = 'Totals'
            if 'amount_due' in totals_row:
                totals_row['amount_due'] = f"${sum_amount_due:,.2f}"
            if 'amount_paid' in totals_row:
                totals_row['amount_paid'] = f"${sum_amount_paid:,.2f}"
            if 'deposit_paid' in totals_row:
                totals_row['deposit_paid'] = f"${sum_deposit_paid:,.2f}"
            if 'deposit_balance' in totals_row:
                totals_row['deposit_balance'] = f"${sum_deposit_balance:,.2f}"
            if 'debtors_balance' in totals_row:
                totals_row['debtors_balance'] = f"${sum_debtors_balance:,.2f}"

            df_display = pd.concat([df_display, pd.DataFrame([totals_row])], ignore_index=True)
        except Exception as e:
            print(f"Error computing totals: {e}")
            pass
        
        # Create column definitions for DataTable (updated with new fields)
        columns = [
            {"name": "Debtor Name", "id": "account_name"},
            {"name": "Stand ID", "id": "stand_id"},
            {"name": "Account Number", "id": "account_number"},
            {"name": "Project", "id": "project_name"},
            {"name": "Instalment", "id": "instalment"},
            {"name": "Months Behind", "id": "months_behind"},
            {"name": "Status", "id": "status"},
            {"name": "Amount Due", "id": "amount_due"},
            {"name": "Amount Paid", "id": "amount_paid"},
            {"name": "Deposit Paid", "id": "deposit_paid"},
            {"name": "Deposit Balance", "id": "deposit_balance"},
            {"name": "Debtor Balance", "id": "debtors_balance"},
            {"name": "Due Date", "id": "due_date"},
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

        ageing_columns = []
        ageing_data = []
        ageing_csv_href = ""
        age_query_error = False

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
                    COALESCE(aa.title, '') AS title,
                    COALESCE(p.name, 'Unknown') AS project_name,
                    COALESCE(aa.amount_due, 0) AS amount_due,
                    COALESCE(aa.created_at, ca.registration_date) AS created_at,
                    COALESCE(aa.payment_status, d.status, '') AS payment_status,
                    COALESCE(aa.tenure, '') AS tenure,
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
                LEFT JOIN projects p ON aa.project_id = p.id
                LEFT JOIN debtors d ON d.customer_account_id = ca.customer_id
                WHERE aa.debtors_balance IS NOT NULL

                ORDER BY aa.debtors_balance DESC
                """
                    # Use longer cache timeout (2 hours) for ageing analyses since it rarely changes
                    ageing_df = cache_utils.cached_read_sql(session.get('user_id'), engine, ageing_query, cache_key='ageing_analyses_default', timeout=7200)

                if not ageing_df.empty:
                    ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
                    for col in ageing_cols:
                        ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                    ageing_df['ageing_total'] = ageing_df[ageing_cols].sum(axis=1)
                    ageing_df = ageing_df.sort_values(['customer_id', 'debtors_balance', 'ageing_total'], ascending=[True, False, False])
                    ageing_df = ageing_df.drop_duplicates(subset=['id'], keep='first')
                    ageing_df = ageing_df.drop(columns=['ageing_total']).reset_index(drop=True)

                if 'registration_date' in ageing_df.columns:
                    ageing_df['registration_date'] = ageing_df['registration_date'].apply(format_date_value)
                if 'created_at' in ageing_df.columns:
                    ageing_df['created_at'] = ageing_df['created_at'].apply(format_date_value)

                numeric_ageing_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30', 'debtors_balance', 'amount_due']
                for col in numeric_ageing_cols:
                    if col in ageing_df.columns:
                        ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)
                        ageing_df[col] = ageing_df[col].apply(lambda x: f"${x:,.2f}")

                ageing_columns = [
                    {"name": "ID", "id": "id"},
                    {"name": "Customer ID", "id": "customer_id"},
                    {"name": "Account Name", "id": "account_name"},
                    {"name": "Title", "id": "title"},
                    {"name": "Project", "id": "project_name"},
                    {"name": "Amount Due", "id": "amount_due"},
                    {"name": "Payment Status", "id": "payment_status"},
                    {"name": "Tenure", "id": "tenure"},
                    {"name": "Created At", "id": "created_at"},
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
                        'title': '',
                        'project_name': '',
                        'amount_due': ageing_df['amount_due'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'amount_due' in ageing_df.columns else 0,
                        'payment_status': '',
                        'tenure': '',
                        'created_at': '',
                        'registration_date': '',
                        'stand_id': '',
                        'bal_120_plus': ageing_df['bal_120_plus'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_120_plus' in ageing_df.columns else 0,
                        'bal_120': ageing_df['bal_120'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_120' in ageing_df.columns else 0,
                        'bal_90': ageing_df['bal_90'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_90' in ageing_df.columns else 0,
                        'bal_60': ageing_df['bal_60'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_60' in ageing_df.columns else 0,
                        'bal_30': ageing_df['bal_30'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'bal_30' in ageing_df.columns else 0,
                        'debtors_balance': ageing_df['debtors_balance'].replace(r'[\$,]', '', regex=True).astype(float).sum() if 'debtors_balance' in ageing_df.columns else 0,
                    }
                except Exception as e:
                    print(f"Error computing ageing totals row: {e}")
                    totals_row = None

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
            amount_fig,
            status_table_data,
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
            alert_content,
            new_view_store]
        
    except Exception as e:
        print(f"Error updating debtors data: {e}")
        empty_fig = go.Figure()
        empty_fig.update_layout(title=f"Error: {str(e)}")
        empty_alert = html.Div([html.P("Error loading data", className="mb-0")])
        return ["0", "$0.00", "$0.00", "N/A", empty_fig, [], [], [], [], {}, "", "", [{'label':'All','value':'All'}], 'All', [], [], empty_alert, new_view_store]
    finally:
        if engine:
            engine.dispose()

def build_debtors_deposit_details_query(period_start, period_end):
    if period_start:
        start_date = pd.to_datetime(period_start, errors='coerce')
        if pd.notna(start_date):
            start_date = start_date.to_pydatetime().date()
        else:
            start_date = datetime.date.today()
    else:
        start_date = datetime.date.today()

    if period_end:
        end_date = pd.to_datetime(period_end, errors='coerce')
        if pd.notna(end_date):
            end_date = end_date.to_pydatetime().date()
        else:
            end_date = datetime.date.today()
    else:
        end_date = datetime.date.today()

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')

    return f"""
    WITH filtered_transactions AS (
        SELECT
            t.project_id,
            t.customer_account_id,
            COUNT(*) AS transaction_count
        FROM transactions t
        WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
          AND t.deleted = 0
          AND t.posted = 0
          AND t.suspense = 1
          AND t.payment_title_id = 1
        GROUP BY t.project_id, t.customer_account_id
    ),
   paid_deposit_transactions AS (
       SELECT DISTINCT
           t.project_id,
           t.customer_account_id
       FROM transactions t
       WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
         AND t.deleted = 0
         AND t.posted = 0
         AND t.suspense = 1
         AND t.payment_title_id = 1
         AND t.transaction_type_id = 3
   ),
   existing_deposit_accounts AS (
       SELECT t.project_id, t.customer_account_id
       FROM transactions t
       WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
         AND t.deleted = 0
         AND t.posted = 0
         AND t.suspense = 1
         AND t.payment_title_id = 1
         AND t.payment_category_id IN (3, 4)
       GROUP BY t.project_id, t.customer_account_id
   ),
   new_part_deposit_accounts AS (
       SELECT t.project_id, t.customer_account_id
       FROM transactions t
       WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
         AND t.deleted = 0
         AND t.posted = 0
         AND t.suspense = 1
         AND t.payment_title_id = 1
         AND t.payment_category_id = 2
       GROUP BY t.project_id, t.customer_account_id
       
   ),
   new_full_deposit_accounts AS (
       SELECT t.project_id, t.customer_account_id
       FROM transactions t
       WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
         AND t.deleted = 0
         AND t.posted = 0
         AND t.suspense = 1
         AND t.payment_title_id = 1
         AND t.payment_category_id IN (9, 10)
       GROUP BY t.project_id, t.customer_account_id
       
   ),
   existing_deposit_summary AS (
       SELECT
           e.project_id,
           COUNT(*) AS existing_deposit_count,
           COALESCE(SUM(ca.stand_value), 0) AS existing_deposit_value_of_invoice,
           GROUP_CONCAT(DISTINCT e.customer_account_id SEPARATOR ',') AS existing_deposit_customer_ids
       FROM existing_deposit_accounts e
       LEFT JOIN customer_accounts ca ON ca.id = e.customer_account_id
       GROUP BY e.project_id
   ),
   existing_deposit_paid_summary AS (
       SELECT
           e.project_id,
           COUNT(DISTINCT e.customer_account_id) AS existing_deposit_paid_customers,
           COALESCE(SUM(t.amount), 0) AS existing_deposit_amount,
           GROUP_CONCAT(DISTINCT e.customer_account_id SEPARATOR ',') AS existing_deposit_paid_customer_ids
       FROM existing_deposit_accounts e
       INNER JOIN paid_deposit_transactions p
           ON p.project_id = e.project_id
          AND p.customer_account_id = e.customer_account_id
       INNER JOIN transactions t
           ON t.project_id = p.project_id
          AND t.customer_account_id = p.customer_account_id
          AND CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
          AND t.deleted = 0
          AND t.posted = 0
          AND t.suspense = 1
          AND t.payment_title_id = 1
          AND t.transaction_type_id = 3
       GROUP BY e.project_id
   ),
   new_part_deposit_summary AS (
       SELECT
           np.project_id,
           COUNT(*) AS new_part_deposit_count,
           COALESCE(SUM(ca.stand_value), 0) AS new_part_deposit_value_of_invoice,
           GROUP_CONCAT(DISTINCT np.customer_account_id SEPARATOR ',') AS new_part_deposit_customer_ids
       FROM new_part_deposit_accounts np
       LEFT JOIN customer_accounts ca ON ca.id = np.customer_account_id
       GROUP BY np.project_id
   ),
   new_part_deposit_paid_summary AS (
       SELECT
           np.project_id,
           COUNT(DISTINCT np.customer_account_id) AS new_part_deposit_paid_customers,
           COALESCE(SUM(t.amount), 0) AS new_part_deposit_amount,
           GROUP_CONCAT(DISTINCT np.customer_account_id SEPARATOR ',') AS new_part_deposit_paid_customer_ids
       FROM new_part_deposit_accounts np
       INNER JOIN paid_deposit_transactions p
           ON p.project_id = np.project_id
          AND p.customer_account_id = np.customer_account_id
       INNER JOIN transactions t
           ON t.project_id = p.project_id
          AND t.customer_account_id = p.customer_account_id
          AND CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
          AND t.deleted = 0
          AND t.posted = 0
          AND t.suspense = 1
          AND t.payment_title_id = 1
          AND t.transaction_type_id = 3
       GROUP BY np.project_id
   ),
   new_full_deposit_summary AS (
       SELECT
           nf.project_id,
           COUNT(*) AS new_full_deposit_count,
           COALESCE(SUM(ca.stand_value), 0) AS new_full_deposit_value_of_invoice,
           GROUP_CONCAT(DISTINCT nf.customer_account_id SEPARATOR ',') AS new_full_deposit_customer_ids
       FROM new_full_deposit_accounts nf
       LEFT JOIN customer_accounts ca ON ca.id = nf.customer_account_id
       GROUP BY nf.project_id
   ),
   new_full_deposit_paid_summary AS (
       SELECT
           nf.project_id,
           COUNT(DISTINCT nf.customer_account_id) AS new_full_deposit_paid_customers,
           COALESCE(SUM(t.amount), 0) AS new_full_deposit_amount,
           GROUP_CONCAT(DISTINCT nf.customer_account_id SEPARATOR ',') AS new_full_deposit_paid_customer_ids
       FROM new_full_deposit_accounts nf
       INNER JOIN paid_deposit_transactions p
           ON p.project_id = nf.project_id
          AND p.customer_account_id = nf.customer_account_id
       INNER JOIN transactions t
           ON t.project_id = p.project_id
          AND t.customer_account_id = p.customer_account_id
          AND CAST(t.transaction_date AS DATE) BETWEEN '{start_date_str}' AND '{end_date_str}'
          AND t.deleted = 0
          AND t.posted = 0
          AND t.suspense = 1
          AND t.payment_title_id = 1
          AND t.transaction_type_id = 3
       GROUP BY nf.project_id
   )
   SELECT
       COALESCE(p.name, 'Unknown') AS project_name,
       COALESCE(ed.existing_deposit_count, 0) AS existing_deposit_count,
       COALESCE(ep.existing_deposit_paid_customers, 0) AS existing_deposit_paid_customers,
       COALESCE(ed.existing_deposit_value_of_invoice, 0) AS existing_deposit_value_of_invoice,
       COALESCE(ep.existing_deposit_amount, 0) AS existing_deposit_amount,
       COALESCE(np.new_part_deposit_count, 0) AS new_part_deposit_count,
       COALESCE(npp.new_part_deposit_paid_customers, 0) AS new_part_deposit_paid_customers,
       COALESCE(np.new_part_deposit_value_of_invoice, 0) AS new_part_deposit_value_of_invoice,
       COALESCE(npp.new_part_deposit_amount, 0) AS new_part_deposit_amount,
       COALESCE(nf.new_full_deposit_count, 0) AS new_full_deposit_count,
       COALESCE(nfp.new_full_deposit_paid_customers, 0) AS new_full_deposit_paid_customers,
       COALESCE(nf.new_full_deposit_value_of_invoice, 0) AS new_full_deposit_value_of_invoice,
       COALESCE(nfp.new_full_deposit_amount, 0) AS new_full_deposit_amount,
       COALESCE(ed.existing_deposit_customer_ids, '') AS existing_deposit_customer_ids,
       COALESCE(ep.existing_deposit_paid_customer_ids, '') AS existing_deposit_paid_customer_ids,
       COALESCE(np.new_part_deposit_customer_ids, '') AS new_part_deposit_customer_ids,
       COALESCE(npp.new_part_deposit_paid_customer_ids, '') AS new_part_deposit_paid_customer_ids,
       COALESCE(nf.new_full_deposit_customer_ids, '') AS new_full_deposit_customer_ids,
       COALESCE(nfp.new_full_deposit_paid_customer_ids, '') AS new_full_deposit_paid_customer_ids
   FROM projects p
   LEFT JOIN existing_deposit_summary ed ON ed.project_id = p.id
   LEFT JOIN existing_deposit_paid_summary ep ON ep.project_id = p.id
   LEFT JOIN new_part_deposit_summary np ON np.project_id = p.id
   LEFT JOIN new_part_deposit_paid_summary npp ON npp.project_id = p.id
   LEFT JOIN new_full_deposit_summary nf ON nf.project_id = p.id
   LEFT JOIN new_full_deposit_paid_summary nfp ON nfp.project_id = p.id
   ORDER BY COALESCE(p.name, 'Unknown')
   """


def build_debtors_deposit_details_table_segments(rows):
   """Build per-project tables for deposit detail rows."""
   grouped_rows = {}
   for row in rows:
       project_name = row[0] or "Unknown"
       # Expecting the SELECT to return the base counts/amounts followed by the GROUP_CONCAT id lists
       # Column mapping (zero-based):
       # 0 project_name
       # 1 existing_deposit_count
       # 2 existing_deposit_paid_customers
       # 3 existing_deposit_value_of_invoice
       # 4 existing_deposit_amount
       # 5 new_part_deposit_count
       # 6 new_part_deposit_paid_customers
       # 7 new_part_deposit_value_of_invoice
       # 8 new_part_deposit_amount
       # 9 new_full_deposit_count
       # 10 new_full_deposit_paid_customers
       # 11 new_full_deposit_value_of_invoice
       # 12 new_full_deposit_amount
       # 13 existing_deposit_customer_ids
       # 14 existing_deposit_paid_customer_ids
       # 15 new_part_deposit_customer_ids
       # 16 new_part_deposit_paid_customer_ids
       # 17 new_full_deposit_customer_ids
       # 18 new_full_deposit_paid_customer_ids
       if len(row) >= 19:
           existing_count = row[1]
           existing_paid = row[2]
           existing_value = row[3]
           existing_amount = row[4]
           new_part_count = row[5]
           new_part_paid = row[6]
           new_part_value = row[7]
           new_part_amount = row[8]
           new_full_count = row[9]
           new_full_paid = row[10]
           new_full_value = row[11]
           new_full_amount = row[12]
           existing_customer_ids = row[13]
           existing_paid_customer_ids = row[14]
           new_part_customer_ids = row[15]
           new_part_paid_customer_ids = row[16]
           new_full_customer_ids = row[17]
           new_full_paid_customer_ids = row[18]
       else:
           existing_count = row[1] if len(row) > 1 else 0
           existing_paid = row[2] if len(row) > 2 else existing_count
           existing_value = row[3] if len(row) > 3 else 0
           existing_amount = row[4] if len(row) > 4 else existing_value
           new_part_count = row[5] if len(row) > 5 else 0
           new_part_paid = row[6] if len(row) > 6 else new_part_count
           new_part_value = row[7] if len(row) > 7 else 0
           new_part_amount = row[8] if len(row) > 8 else new_part_value
           new_full_count = row[9] if len(row) > 9 else 0
           new_full_paid = row[10] if len(row) > 10 else new_full_count
           new_full_value = row[11] if len(row) > 11 else 0
           new_full_amount = row[12] if len(row) > 12 else new_full_value
           existing_customer_ids = row[13] if len(row) > 13 else ''
           existing_paid_customer_ids = row[14] if len(row) > 14 else ''
           new_part_customer_ids = row[15] if len(row) > 15 else ''
           new_part_paid_customer_ids = row[16] if len(row) > 16 else ''
           new_full_customer_ids = row[17] if len(row) > 17 else ''
           new_full_paid_customer_ids = row[18] if len(row) > 18 else ''
           new_full_value = row[11] if len(row) > 11 else 0
           new_full_amount = row[12] if len(row) > 12 else new_full_value

       grouped_rows.setdefault(project_name, []).extend([
           {
               "deposit_type": "Existing Deposit",
               "customer_count": int(existing_count) if existing_count is not None else 0,
               "paid": int(existing_paid) if existing_paid is not None else 0,
               "value_of_invoice": float(existing_value) if existing_value is not None else 0.0,
               "amount": float(existing_amount) if existing_amount is not None else 0.0,
               # include comma-separated customer ids from SQL if present
               "customer_account_ids": str(existing_customer_ids) if existing_customer_ids is not None else '',
               "paid_customer_account_ids": str(existing_paid_customer_ids) if existing_paid_customer_ids is not None else '',
           },
           {
               "deposit_type": "New Part Deposit",
               "customer_count": int(new_part_count) if new_part_count is not None else 0,
               "paid": int(new_part_paid) if new_part_paid is not None else 0,
               "value_of_invoice": float(new_part_value) if new_part_value is not None else 0.0,
               "amount": float(new_part_amount) if new_part_amount is not None else 0.0,
               "customer_account_ids": str(new_part_customer_ids) if new_part_customer_ids is not None else '',
               "paid_customer_account_ids": str(new_part_paid_customer_ids) if new_part_paid_customer_ids is not None else '',
           },
           {
               "deposit_type": "New Full Deposit",
               "customer_count": int(new_full_count) if new_full_count is not None else 0,
               "paid": int(new_full_paid) if new_full_paid is not None else 0,
               "value_of_invoice": float(new_full_value) if new_full_value is not None else 0.0,
               "amount": float(new_full_amount) if new_full_amount is not None else 0.0,
               "customer_account_ids": str(new_full_customer_ids) if new_full_customer_ids is not None else '',
               "paid_customer_account_ids": str(new_full_paid_customer_ids) if new_full_paid_customer_ids is not None else '',
           },
       ])

   return [
       {
           "project_name": project_name,
           "rows": grouped_rows[project_name],
       }
       for project_name in sorted(grouped_rows)
   ]


@callback(
   [Output("debtors-deposit-details-container", "children"),
    Output("debtors-deposit-details-csv-btn", "href")],
   [Input("debtors-deposit-period-type", "value"),
    Input("debtors-deposit-year", "value"),
    Input("debtors-deposit-month", "value"),
    Input("debtors-deposit-week-filter", "value"),
    Input("debtors-deposit-period-start", "date"),
    Input("debtors-deposit-period-end", "date"),
    Input("debtors-deposit-week-start", "date"),
    Input("debtors-deposit-week-end", "date"),
    Input("debtors-refresh-btn", "n_clicks"),
    Input("debtors-preload-store", "data")],
   prevent_initial_call=False
)
def update_debtors_deposit_details(period_type, deposit_year, deposit_month, deposit_week_filter, period_start, period_end, week_start, week_end, n_clicks, preload_data):
    engine = get_user_db_engine()
    if not engine:
        return [html.Div("Unable to connect to database", className="text-danger")], ""

    try:
        # resolve current period using selected year/month as context
        start_date_value, end_date_value = get_selected_period_range(
            period_type,
            period_start,
            period_end,
            week_start,
            week_end,
            selected_year=deposit_year,
            selected_month=deposit_month,
            week_filter=deposit_week_filter
        )

        # derive previous period (same length immediately before current period)
        period_days = (end_date_value - start_date_value).days + 1
        prev_end = start_date_value - datetime.timedelta(days=1)
        prev_start = prev_end - datetime.timedelta(days=period_days - 1)

        # build queries for current and previous ranges
        query = build_debtors_deposit_details_query(start_date_value, end_date_value)
        prev_query = build_debtors_deposit_details_query(prev_start, prev_end)

        with engine.connect() as conn:
            # current
            result = conn.execute(text(query))
            rows = result.fetchall()
            table_segments = build_debtors_deposit_details_table_segments(rows)

            # previous
            prev_rows = conn.execute(text(prev_query)).fetchall()
            prev_segments = build_debtors_deposit_details_table_segments(prev_rows)

            if not table_segments:
                return [html.Div("No deposit data available", className="text-muted")], ""

            # build a map for previous values keyed by (project_name, deposit_type)
            prev_map = {}
            for seg in prev_segments:
                proj = seg.get('project_name')
                for r in seg.get('rows', []):
                    prev_map[(proj, r.get('deposit_type'))] = r

            # define columns including previous/compare columns
            table_columns = [
                {"name": "Deposit Type", "id": "deposit_type"},
                {"name": "Customer Count", "id": "customer_count"},
                {"name": "Customer Account IDs", "id": "customer_account_ids"},
                {"name": "Customer Count (Prev)", "id": "customer_count_prev"},
                {"name": "Count Diff", "id": "customer_count_diff"},
                {"name": "Paid", "id": "paid"},
                {"name": "Paid (Prev)", "id": "paid_prev"},
                {"name": "Paid Diff", "id": "paid_diff"},
                {"name": "Value of Invoice", "id": "value_of_invoice"},
                {"name": "Value of Invoice (Prev)", "id": "value_of_invoice_prev"},
                {"name": "Amount", "id": "amount"},
                {"name": "Amount (Prev)", "id": "amount_prev"},
                {"name": "Amount Diff", "id": "amount_diff"},
                {"name": "% Change", "id": "amount_pct_change"}
            ]

            children = []
            flat_rows = []
            for index, segment in enumerate(table_segments):
                proj_name = segment.get('project_name')
                merged_rows = []
                for r in segment.get('rows', []):
                    key = (proj_name, r.get('deposit_type'))
                    prev = prev_map.get(key, {})
                    cust_curr = int(r.get('customer_count') or 0)
                    cust_prev = int(prev.get('customer_count') or 0)
                    paid_curr = int(r.get('paid') or 0)
                    paid_prev = int(prev.get('paid') or 0)
                    val_curr = float(r.get('value_of_invoice') or 0.0)
                    val_prev = float(prev.get('value_of_invoice') or 0.0)
                    amt_curr = float(r.get('amount') or 0.0)
                    amt_prev = float(prev.get('amount') or 0.0)
                    amt_diff = amt_curr - amt_prev
                    amt_pct = (amt_diff / amt_prev * 100) if amt_prev not in (0, None) else (100.0 if amt_curr != 0 and amt_prev == 0 else 0.0)

                    merged = {
                        'deposit_type': r.get('deposit_type'),
                        'customer_count': cust_curr,
                        'customer_account_ids': r.get('customer_account_ids', ''),
                        'customer_count_prev': cust_prev,
                        'customer_count_diff': cust_curr - cust_prev,
                        'paid': paid_curr,
                        'paid_prev': paid_prev,
                        'paid_diff': paid_curr - paid_prev,
                        'value_of_invoice': val_curr,
                        'value_of_invoice_prev': val_prev,
                        'amount': amt_curr,
                        'amount_prev': amt_prev,
                        'amount_diff': amt_diff,
                        'amount_pct_change': f"{amt_pct:.1f}%"
                    }
                    merged_rows.append(merged)
                    flat = dict(project_name=proj_name, **merged)
                    flat_rows.append(flat)

                # add per-project table
                children.append(html.Div([
                    html.H6(proj_name, className="fw-bold mb-2"),
                    dash_table.DataTable(
                        data=merged_rows,
                        columns=table_columns,
                        virtualization=True,
                        fixed_rows={"headers": True},
                        style_table={"width": "100%", "minWidth": "100%", "maxWidth": "100%", "maxHeight": "240px", "overflowY": "auto", "overflowX": "auto", "marginBottom": "16px"},
                        style_cell={"whiteSpace": "normal", "height": "auto", "textAlign": "left", "padding": "8px", "backgroundColor": "white", "color": "#212529", "fontSize": "0.85rem"},
                        style_header={"whiteSpace": "normal", "height": "auto", "backgroundColor": "#092f53", "color": "white", "fontWeight": "bold", "border": "1px solid #ddd", "textAlign": "left"},
                        style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "rgb(248, 248, 248)"}],
                        css=[{"selector": ".dash-table-container", "rule": "width: 100%;"}]
                    )
                ], className="mb-3"))

            csv_href = generate_csv_download(pd.DataFrame(flat_rows)) if flat_rows else ""
            return children, csv_href

    except Exception as e:
        print(f"Error updating debtors deposit details: {e}")
        return [html.Div("Error loading deposit details", className="text-danger")], ""
    finally:
        if engine:
            engine.dispose()


@callback(
    [Output("debtors-deposit-range-picker-container", "style"),
     Output("debtors-deposit-week-filter-container", "style"),
     Output("debtors-deposit-week-picker-container", "style")],
    [Input("debtors-deposit-period-type", "value"), Input("debtors-deposit-week-filter", "value")],
    prevent_initial_call=False
)
def toggle_debtors_deposit_weekly_picker(period_type, week_filter):
    if period_type == "Weekly":
        if week_filter == "Custom":
            return {"display": "none"}, {}, {}
        return {"display": "none"}, {}, {"display": "none"}
    return {}, {"display": "none"}, {"display": "none"}


@callback(
   [Output("debtors-activities-range-picker-container", "style"),
    Output("debtors-activities-week-filter-container", "style"),
    Output("debtors-activities-week-picker-container", "style")],
   [Input("debtors-activities-period-type", "value"), Input("debtors-activities-week-filter", "value")],
   prevent_initial_call=False
)
def toggle_debtors_activities_weekly_picker(period_type, week_filter):
   if period_type == "Weekly":
       if week_filter == "Custom":
           return {"display": "none"}, {}, {}
       return {"display": "none"}, {}, {"display": "none"}
   return {}, {"display": "none"}, {"display": "none"}


@callback(
    [Output("debtors-activities-week-start", "date"), Output("debtors-activities-week-end", "date")],
    [Input("debtors-activities-year", "value"), Input("debtors-activities-month", "value"), Input("debtors-activities-period-type", "value"), Input("debtors-activities-week-filter", "value")],
    prevent_initial_call=False
)
def adjust_debtors_activities_week_picker(selected_year, selected_month, period_type, week_filter):
    """Set sensible defaults for the activities week pickers constrained to the selected month/year.
    If month is 'All' or not provided, default to current week."""
    try:
        today = datetime.date.today()
        # determine year
        try:
            year_int = int(selected_year) if selected_year not in (None, "") else today.year
        except Exception:
            year_int = today.year

        if selected_month in (None, "All", ""):
            start, end = get_week_bounds(today)
        else:
            try:
                month_int = int(selected_month)
                month_first = datetime.date(year_int, month_int, 1)
                # last day of month
                month_last = (month_first.replace(day=1) + relativedelta(months=1)) - datetime.timedelta(days=1)
                # first Monday on or after month_first
                offset = (0 - month_first.weekday()) % 7
                start_candidate = month_first + datetime.timedelta(days=offset)
                if start_candidate > month_last:
                    # fallback to first of month
                    start_candidate = month_first
                end_candidate = start_candidate + datetime.timedelta(days=6)
                if end_candidate > month_last:
                    end_candidate = month_last
                start, end = start_candidate, end_candidate
            except Exception:
                start, end = get_week_bounds(today)

        return start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d')
    except Exception:
        s, e = get_week_bounds(datetime.date.today())
        return s.strftime('%Y-%m-%d'), e.strftime('%Y-%m-%d')


@callback(
    [Output("debtors-deposit-week-start", "date"), Output("debtors-deposit-week-end", "date")],
    [Input("debtors-deposit-year", "value"), Input("debtors-deposit-month", "value"), Input("debtors-deposit-period-type", "value"), Input("debtors-deposit-week-filter", "value")],
    prevent_initial_call=False
)
def adjust_debtors_deposit_week_picker(selected_year, selected_month, period_type, week_filter):
    """Set sensible defaults for the deposit week pickers constrained to the selected month/year.
    If month is 'All' or not provided, default to current week."""
    try:
        today = datetime.date.today()
        try:
            year_int = int(selected_year) if selected_year not in (None, "") else today.year
        except Exception:
            year_int = today.year

        if selected_month in (None, "All", ""):
            start, end = get_week_bounds(today)
        else:
            try:
                month_int = int(selected_month)
                month_first = datetime.date(year_int, month_int, 1)
                month_last = (month_first.replace(day=1) + relativedelta(months=1)) - datetime.timedelta(days=1)
                offset = (0 - month_first.weekday()) % 7
                start_candidate = month_first + datetime.timedelta(days=offset)
                if start_candidate > month_last:
                    start_candidate = month_first
                end_candidate = start_candidate + datetime.timedelta(days=6)
                if end_candidate > month_last:
                    end_candidate = month_last
                start, end = start_candidate, end_candidate
            except Exception:
                start, end = get_week_bounds(today)

        return start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d')
    except Exception:
        s, e = get_week_bounds(datetime.date.today())
        return s.strftime('%Y-%m-%d'), e.strftime('%Y-%m-%d')


@callback(
        [Output("debtors-deposit-period-start", "date"), Output("debtors-deposit-period-end", "date")],
        [Input("debtors-deposit-period-type", "value"),
         Input("debtors-deposit-year", "value"),
         Input("debtors-deposit-month", "value")],
        prevent_initial_call=False
)
def update_debtors_deposit_period_range(period_type, deposit_year, deposit_month):
        start_date, end_date = get_period_picker_default_range(period_type, deposit_year, deposit_month)
        if start_date is None or end_date is None:
            today = datetime.date.today().strftime('%Y-%m-%d')
            return today, today
        return start_date, end_date


@callback(
        [Output("debtors-activities-start-date", "date"), Output("debtors-activities-end-date", "date")],
        [Input("debtors-activities-period-type", "value"),
         Input("debtors-activities-year", "value"),
         Input("debtors-activities-month", "value")],
        prevent_initial_call=False
)
def update_debtors_activities_period_range(period_type, selected_year, selected_month):
        start_date, end_date = get_period_picker_default_range(period_type, selected_year, selected_month)
        if start_date is None or end_date is None:
            today = datetime.date.today().strftime('%Y-%m-%d')
            return today, today
        return start_date, end_date


def build_instalments_activity_query(start_date, end_date, project_id=1):
    start_date_value = parse_date_value(start_date) or datetime.date.today()
    end_date_value = parse_date_value(end_date) or datetime.date.today()

    if start_date_value > end_date_value:
        start_date_value, end_date_value = end_date_value, start_date_value

    return """
    WITH paid_transactions AS (
        SELECT DISTINCT t.customer_account_id
        FROM transactions t
        WHERE CAST(t.transaction_date AS DATE) BETWEEN :start_date AND :end_date
          AND t.transaction_type_id = 3
          AND t.deleted = 0
          AND t.suspense = 1
          AND t.posted = 0
          AND t.payment_title_id = 2
    ),
    bracket_rows AS (
        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'bal_30' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND aa.bal_30 != 0
        GROUP BY COALESCE(p.name, 'Unknown')

        UNION ALL

        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'bal_60' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND aa.bal_60 > 0
        GROUP BY COALESCE(p.name, 'Unknown')

        UNION ALL

        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'bal_90' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND aa.bal_90 > 0
         
        GROUP BY COALESCE(p.name, 'Unknown')

        UNION ALL

        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'bal_120' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND aa.bal_120 > 0
        GROUP BY COALESCE(p.name, 'Unknown')

        UNION ALL

        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'bal_120_plus' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND aa.bal_120_plus > 0
        GROUP BY COALESCE(p.name, 'Unknown')
    ),
    summary_rows AS (
        SELECT project_name, bracket, customer_count, paid_count FROM bracket_rows

        UNION ALL

        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'Full deposits pending instalments' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND COALESCE(aa.debtors_balance, 0) > 0
          AND COALESCE(aa.deposit_balance, 0) = 0
        GROUP BY COALESCE(p.name, 'Unknown')

        UNION ALL

        SELECT
            COALESCE(p.name, 'Unknown') AS project_name,
            'Net debtors on deposit' AS bracket,
            COUNT(*) AS customer_count,
            SUM(CASE WHEN pt.customer_account_id IS NOT NULL THEN 1 ELSE 0 END) AS paid_count
        FROM ageing_analyses aa
        LEFT JOIN projects p ON p.id = aa.project_id
        LEFT JOIN paid_transactions pt ON pt.customer_account_id = aa.customer_account_id
        WHERE COALESCE(aa.title, '') = 'Instalments'
          AND COALESCE(aa.deposit_balance, 0) > 0
        GROUP BY COALESCE(p.name, 'Unknown')

        UNION ALL

        SELECT
            project_name,
            'Net Debtors on Instalments' AS bracket,
            SUM(customer_count) AS customer_count,
            SUM(paid_count) AS paid_count
        FROM bracket_rows
        GROUP BY project_name
    )
    SELECT project_name, bracket, customer_count, paid_count
    FROM summary_rows
    ORDER BY project_name, bracket
    """


def build_instalments_activity_groups(rows):
    grouped = {}
    for row in rows:
        project_name = row.get('project_name') or 'Unknown'
        bracket = row.get('bracket')
        count = int(row.get('customer_count') or 0)
        paid_count = int(row.get('paid_count') or 0)
        if count == 0 and bracket not in {'Full deposits pending instalments', 'Net debtors on deposit', 'Net Debtors on Instalments'}:
            continue
        grouped.setdefault(project_name, []).append({
            'bracket': bracket,
            'customer_count': count,
            'paid_count': paid_count
        })
    return grouped


@callback(
    [Output("debtors-activities-instalments-container", "children"),
     Output("debtors-activities-csv-btn", "href")],
    [Input("debtors-refresh-btn", "n_clicks"),
     Input("debtors-preload-store", "data"),
     Input("debtors-activities-period-type", "value"),
     Input("debtors-activities-week-filter", "value"),
     Input("debtors-activities-start-date", "date"),
     Input("debtors-activities-end-date", "date"),
     Input("debtors-activities-week-start", "date"),
     Input("debtors-activities-week-end", "date"),
     Input("debtors-activities-year", "value"),
     Input("debtors-activities-month", "value")],
    prevent_initial_call=False
)
def update_debtors_activities_instalments(n_clicks, preload_data, period_type, activities_week_filter, period_start, period_end, week_start, week_end, selected_year, selected_month):
    engine = get_user_db_engine()
    if not engine:
        return [], ""

    try:
        # Resolve the selected period (supports Yearly/Monthly/Weekly with optional year/month context)
        start_date_value, end_date_value = get_selected_period_range(
            period_type,
            period_start,
            period_end,
            week_start,
            week_end,
            selected_year,
            selected_month,
            week_filter=activities_week_filter
        )

        # compute previous contiguous period of same length
        period_days = (end_date_value - start_date_value).days + 1
        prev_end = start_date_value - datetime.timedelta(days=1)
        prev_start = prev_end - datetime.timedelta(days=period_days - 1)

        # Build queries for current and previous ranges
        query = build_instalments_activity_query(start_date_value, end_date_value, project_id=1)
        prev_query = build_instalments_activity_query(prev_start, prev_end, project_id=1)

        with engine.connect() as conn:
            # current
            result = conn.execute(
                text(query),
                {
                    "start_date": start_date_value.strftime('%Y-%m-%d'),
                    "end_date": end_date_value.strftime('%Y-%m-%d'),
                    "project_id": 1
                }
            )
            rows = [
                {
                    'project_name': row[0] or 'Unknown',
                    'bracket': row[1],
                    'customer_count': int(row[2]) if row[2] is not None else 0,
                    'paid_count': int(row[3]) if row[3] is not None else 0
                }
                for row in result.fetchall()
            ]

            # previous
            prev_result = conn.execute(
                text(prev_query),
                {
                    "start_date": prev_start.strftime('%Y-%m-%d'),
                    "end_date": prev_end.strftime('%Y-%m-%d'),
                    "project_id": 1
                }
            )
            prev_rows = [
                {
                    'project_name': row[0] or 'Unknown',
                    'bracket': row[1],
                    'customer_count': int(row[2]) if row[2] is not None else 0,
                    'paid_count': int(row[3]) if row[3] is not None else 0
                }
                for row in prev_result.fetchall()
            ]

            # build prev map keyed by (project_name, bracket)
            prev_map = {}
            for pr in prev_rows:
                prev_map[(pr['project_name'], pr['bracket'])] = pr

            grouped = build_instalments_activity_groups(rows)

            # Build a detailed per-stand CSV containing balance buckets so the CSV shows stands with bal_30..bal_120_plus
            flat_rows = []
            try:
                stand_query = text(
                    """
                    SELECT
                      COALESCE(p.name, 'Unknown') AS project_name,
                      COALESCE(ca.account_number, '') AS account_number,
                      COALESCE(aa.bal_30, 0) AS bal_30,
                      COALESCE(aa.bal_60, 0) AS bal_60,
                      COALESCE(aa.bal_90, 0) AS bal_90,
                      COALESCE(aa.bal_120, 0) AS bal_120,
                      COALESCE(aa.bal_120_plus, 0) AS bal_120_plus
                    FROM ageing_analyses aa
                    LEFT JOIN projects p ON p.id = aa.project_id
                    LEFT JOIN customer_accounts ca ON ca.id = aa.customer_account_id
                    WHERE COALESCE(aa.title, '') = 'Instalments'
                    AND (
                      COALESCE(aa.bal_30, 0) <> 0 OR
                      COALESCE(aa.bal_60, 0) <> 0 OR
                      COALESCE(aa.bal_90, 0) <> 0 OR
                      COALESCE(aa.bal_120, 0) <> 0 OR
                      COALESCE(aa.bal_120_plus, 0) <> 0
                    )
                    AND (:project_id IS NULL OR aa.project_id = :project_id)
                    """
                )
                stand_rows = conn.execute(stand_query, {"project_id": 1}).mappings().all()
                df_stands = pd.DataFrame(stand_rows)
                if not df_stands.empty:
                    # Ensure numeric columns are numeric (no currency formatting in CSV)
                    for c in ['bal_30', 'bal_60', 'bal_90', 'bal_120', 'bal_120_plus']:
                      if c in df_stands.columns:
                          df_stands[c] = pd.to_numeric(df_stands[c], errors='coerce').fillna(0)
                    csv_href = generate_csv_download(df_stands)
                else:
                    csv_href = ""
            except Exception:
                # Fallback to aggregated rows CSV (include previous period columns when available)
                # Build flat_rows from grouped + prev_map
                for proj, proj_rows in grouped.items():
                    for r in proj_rows:
                      key = (proj, r.get('bracket'))
                      prev = prev_map.get(key, {})
                      cust_curr = int(r.get('customer_count') or 0)
                      cust_prev = int(prev.get('customer_count') or 0)
                      paid_curr = int(r.get('paid_count') or 0)
                      paid_prev = int(prev.get('paid_count') or 0)
                      merged = {
                          'project_name': proj,
                          'bracket': r.get('bracket'),
                          'customer_count': cust_curr,
                          'customer_count_prev': cust_prev,
                          'customer_count_diff': cust_curr - cust_prev,
                          'paid_count': paid_curr,
                          'paid_count_prev': paid_prev,
                          'paid_count_diff': paid_curr - paid_prev
                      }
                      flat_rows.append(merged)
                csv_href = generate_csv_download(pd.DataFrame(flat_rows)) if flat_rows else ""

            if not grouped:
                return [html.Div([html.P("No instalment activity found", className="text-muted mb-0")])], csv_href

            children = []
            for project_name in sorted(grouped):
                project_rows = grouped[project_name]
                merged_project_rows = []
                for r in project_rows:
                    key = (project_name, r.get('bracket'))
                    prev = prev_map.get(key, {})
                    cust_curr = int(r.get('customer_count') or 0)
                    cust_prev = int(prev.get('customer_count') or 0)
                    paid_curr = int(r.get('paid_count') or 0)
                    paid_prev = int(prev.get('paid_count') or 0)

                    merged = {
                      'bracket': r.get('bracket'),
                      'customer_count': cust_curr,
                      'customer_count_prev': cust_prev,
                      'customer_count_diff': cust_curr - cust_prev,
                      'paid_count': paid_curr,
                      'paid_count_prev': paid_prev,
                      'paid_count_diff': paid_curr - paid_prev
                    }
                    merged_project_rows.append(merged)
                    flat_rows.append(dict(project_name=project_name, **merged))

                # sort per existing order
                merged_project_rows = sorted(merged_project_rows, key=lambda row: {
                    'bal_30': 0,
                    'bal_60': 1,
                    'bal_90': 2,
                    'bal_120': 3,
                    'bal_120_plus': 4,
                    'Full deposits pending instalments': 5,
                    'Net debtors on deposit': 6,
                    'Net Debtors on Instalments': 7,
                }.get(row.get('bracket'), 99))

                children.append(
                    html.Div([
                      html.H6(project_name, className="fw-bold mt-3 mb-2"),
                      dash_table.DataTable(
                          columns=[
                              {"name": "Ageing Bracket", "id": "bracket"},
                              {"name": "Customer Count", "id": "customer_count"},
                              {"name": "Customer Count (Prev)", "id": "customer_count_prev"},
                              {"name": "Count Diff", "id": "customer_count_diff"},
                              {"name": "Paid", "id": "paid_count"},
                              {"name": "Paid (Prev)", "id": "paid_count_prev"},
                              {"name": "Paid Diff", "id": "paid_count_diff"}
                          ],
                          data=merged_project_rows,
                          virtualization=True,
                          fixed_rows={"headers": True},
                          style_table={"maxHeight": "250px", "overflowY": "auto", "overflowX": "auto"},
                          style_cell={"textAlign": "left", "padding": "8px", "backgroundColor": "white", "color": "#212529", "fontSize": "0.85rem"},
                          style_header={"backgroundColor": "#092f53", "color": "white", "fontWeight": "bold", "border": "1px solid #ddd", "textAlign": "left"},
                          style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "rgb(248, 248, 248)"}]
                      )
                    ], className="mb-3")
                )

            # if we built flat_rows above, ensure csv_href uses it (overrides previous detailed csv result)
            if flat_rows:
                csv_href = generate_csv_download(pd.DataFrame(flat_rows))

            return children, csv_href

    except Exception as e:
        print(f"Error updating debtors activities instalments: {e}")
        return [html.Div([html.P("Unable to load instalments details", className="text-muted mb-0")])], ""
    finally:
        if engine:
            engine.dispose()


# LEENGATE Mortgage Protection Submission Tables
@callback(
    [Output("debtors-list-table", "columns"),
     Output("debtors-list-table", "data")],
    [Input("debtors-refresh-btn", "n_clicks"),
     Input("debtors-start-date", "date"),
     Input("debtors-end-date", "date"),
     Input("debtors-min-amount", "value"),
     Input("debtors-project-filter", "value"),
     Input("debtors-balance-filter", "value"),
     Input("debtors-preload-store", "data")],
    prevent_initial_call=False
)
def update_debtors_list_table(n_clicks, start_date, end_date, min_amount, project_filter, balance_filter, preload_data):

    engine = get_user_db_engine()
    if not engine:
        return [], [], ""
    
    try:
        # Convert dates to proper format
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
        
        # Query to get latest record per customer_account_id
        query = """
        SELECT * FROM (
            SELECT 
                d.id,
                d.customer_account_id,
                ca.account_name,
                ca.stand_id,
                COALESCE(ca.account_number, '') AS account_number,
                p.name AS project_name,
                COALESCE(d.amount_due, 0) AS amount_due,
                COALESCE(d.amount_paid, 0) AS amount_paid,
                COALESCE(d.deposit_paid, 0) AS deposit_paid,
                COALESCE(d.debtors_balance, 0) AS debtors_balance,
                COALESCE(d.status, '') AS status,
                COALESCE(d.instalment, '') AS instalment,
                COALESCE(d.months_behind, 0) AS months_behind,
                d.due_date,
                ROW_NUMBER() OVER (PARTITION BY d.customer_account_id ORDER BY d.due_date DESC) as rn
            FROM debtors d
            INNER JOIN customer_accounts ca ON d.customer_account_id = ca.id
            LEFT JOIN projects p ON d.project_id = p.id
            WHERE ca.registration_date >= %s 
            AND ca.registration_date <= %s
            AND d.amount_due >= %s
            AND ca.account_number NOT LIKE '%%_void%%'
        ) ranked
        WHERE rn = 1
        ORDER BY amount_due DESC
        """
        
        user_id = session.get('user_id')
        try:
            is_default_params = (str(start_date).startswith('1900') or start_date in (None, '')) and (min_amount == 0) and (not project_filter or project_filter == 'All') and (not balance_filter or balance_filter == 'All')
        except Exception:
            is_default_params = False
        
        cache_timeout = 2400 if is_default_params else 600
        cache_key = f'debtors_list_{start_date}_{end_date}_{min_amount}' if user_id else None
        df = cache_utils.cached_read_sql(user_id, engine, query, params=(start_date, end_date, min_amount), cache_key=cache_key, timeout=cache_timeout)
        
        if df.empty:
            return [], [], ""
        
        # Apply project filter if selected
        if project_filter and project_filter != 'All' and 'project_name' in df.columns:
            try:
                df = df[df['project_name'] == project_filter].reset_index(drop=True)
            except Exception:
                pass
        
        # Apply balance bucket filter from ageing_analyses (if selected)
        if balance_filter and balance_filter != 'All':
            bal_col = balance_filter
            if bal_col in df.columns:
                try:
                    df = df[[col for col in df.columns if col not in ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']]].copy()
                except Exception:
                    pass
        
        if df.empty:
            return [], [], ""
        
        # Select display columns
        display_columns = [
            'account_name', 'account_number', 'project_name', 
            'amount_due', 'amount_paid', 'deposit_paid', 'debtors_balance',
            'status', 'instalment', 'months_behind', 'due_date'
        ]
        
        display_columns = [col for col in display_columns if col in df.columns]
        df_display = df[display_columns].copy()
        
        # Format numeric columns
        for col in ['amount_due', 'amount_paid', 'deposit_paid', 'debtors_balance']:
            if col in df_display.columns:
                df_display[col] = pd.to_numeric(df_display[col], errors='coerce').fillna(0)
                df_display[col] = df_display[col].apply(lambda x: f"${x:,.2f}")
        
        # Format date column
        if 'due_date' in df_display.columns:
            df_display['due_date'] = df_display['due_date'].apply(format_date_value)
        
        # Create columns definition
        columns = [
            {"name": "Debtor Name", "id": "account_name"},
            {"name": "Stand Number", "id": "account_number"},
            {"name": "Project", "id": "project_name"},
            {"name": "Amount Due", "id": "amount_due"},
            {"name": "Amount Paid", "id": "amount_paid"},
            {"name": "Deposit Paid", "id": "deposit_paid"},
            {"name": "Debtor Balance", "id": "debtors_balance"},
            {"name": "Status", "id": "status"},
            {"name": "Instalment", "id": "instalment"},
            {"name": "Months Behind", "id": "months_behind"},
            {"name": "Due Date", "id": "due_date"},
        ]
        
        data = df_display.to_dict('records')
        return columns, data
        
    except Exception as e:
        print(f"Error updating debtors list table: {e}")
        return [], []
    finally:
        if engine:
            engine.dispose()


@callback(
    Output("debtors-list-csv-btn", "href"),
    [Input("debtors-list-table", "derived_virtual_data"),
     Input("debtors-list-table", "data")],
    [State("debtors-list-table", "columns")]
)
def update_debtors_list_csv_href(derived_virtual_data, table_data, columns):
    """Update the debtors list CSV download to reflect the current filtered/sorted view."""
    current_data = derived_virtual_data if derived_virtual_data is not None else table_data
    if not current_data:
        return ""

    try:
        df = pd.DataFrame(current_data)
        if df.empty:
            return ""

        # Preserve the display column order if available
        if columns:
            column_ids = [col.get("id") for col in columns if col.get("id") in df.columns]
            if column_ids:
                df = df[column_ids]

        return generate_csv_download(df)
    except Exception as e:
        print(f"Error generating filtered debtors list CSV: {e}")
        return ""


# Helper function to safely format DOBs (handles comma-separated multiple DOBs)
def format_dob_safe(val):
    """Safely format DOB, handling comma-separated multiple DOBs for joint customers."""
    if pd.isna(val) or str(val).strip() == '':
        return ''
    val_str = str(val).strip()
    if ',' in val_str:
        parts = []
        for p in val_str.split(','):
            p = p.strip()
            if p:
                try:
                    parts.append(pd.to_datetime(p).strftime('%Y-%m-%d'))
                except Exception:
                    parts.append(p) # Fallback to original string if parsing fails
        return ', '.join(parts)
    else:
        try:
            return pd.to_datetime(val_str).strftime('%Y-%m-%d')
        except Exception:
            return val_str

# LEENGATE Mortgage Protection Submission Tables
@callback(
    Output("leengate-spitzkop-table", "data"),
    Output("leengate-stapleford-table", "data"),
    Input("debtors-refresh-btn", "n_clicks"),
    Input("debtors-preload-store", "data"),
    prevent_initial_call=False
)
def update_leengate_mortgage_schedules(n_clicks, preload_data):
    engine = get_user_db_engine()
    if not engine:
        return [], []
    try:
        # Updated Query: Added idnumbers and mobiles to the subquery and CASE statements
        query = text(
            """
            SELECT
            c.customer_type_id ,
            COALESCE(c.customer_name, '') AS customer_name,
            CASE 
                WHEN c.customer_name LIKE '%&%' OR c.customer_name LIKE '% AND %' OR c.customer_name LIKE '% and %' THEN COALESCE(ad.mobiles, COALESCE(c.mobile_1, ''))
                ELSE COALESCE(c.mobile_1, '')
            END AS phonenumber,
            CASE
                WHEN c.customer_name LIKE '%&%' OR c.customer_name LIKE '% AND %' OR c.customer_name LIKE '% and %' THEN COALESCE(ad.dobs, COALESCE(c.dob, ''))
                WHEN c.customer_type_id = 2 THEN COALESCE(ad.dobs, '')
                ELSE COALESCE(c.dob, '')
            END AS dob,
            CASE 
                WHEN c.customer_name LIKE '%&%' OR c.customer_name LIKE '% AND %' OR c.customer_name LIKE '% and %' THEN COALESCE(ad.idnumbers, COALESCE(c.idnumber, ''))
                ELSE COALESCE(c.idnumber, '')
            END AS idnumber,
            COALESCE(ca.account_number, '') AS stand_number,
            COALESCE(ca.stand_value, 0) AS total_price,
            COALESCE(ca.stand_value_psm, 0) AS price_per_m2_usd,
            COALESCE(ca.stand_size, 0) AS size,
            COALESCE(ca.total_deposit_paid, 0) AS deposit_paid,
            COALESCE(ca.stand_value, 0) - COALESCE(ca.total_deposit_paid, 0) AS assured_amount,
            COALESCE(p.name, '') AS project_name,
            COALESCE(p.id, ca.project_id) AS project_id
            FROM customer_accounts ca
            LEFT JOIN customers c ON ca.customer_id = c.id
            LEFT JOIN projects p ON ca.project_id = p.id
            LEFT JOIN (
                SELECT
                    ca2a.customer_id,
                    GROUP_CONCAT(CASE WHEN ca2a.dob IS NOT NULL AND TRIM(CAST(ca2a.dob AS CHAR)) <> '' THEN ca2a.dob END ORDER BY ca2a.dob SEPARATOR ',') AS dobs,
                    GROUP_CONCAT(CASE WHEN ca2a.idnumber IS NOT NULL AND TRIM(CAST(ca2a.idnumber AS CHAR)) <> '' THEN ca2a.idnumber END ORDER BY ca2a.idnumber SEPARATOR ',') AS idnumbers,
                    GROUP_CONCAT(CASE WHEN ca2a.mobile_1 IS NOT NULL AND TRIM(CAST(ca2a.mobile_1 AS CHAR)) <> '' THEN ca2a.mobile_1 END ORDER BY ca2a.mobile_1 SEPARATOR ',') AS mobiles
                FROM customer_additionals ca2a
                GROUP BY ca2a.customer_id
            ) ad ON ad.customer_id = ca.customer_id
            WHERE COALESCE(p.id, ca.project_id) IN (4, 9)
            AND COALESCE(ca.deleted, 0) = 0
            """
        )
        
        # Use longer cache timeout (10800s = 3 hours) for LEENGATE mortgage data
        user_id = session.get('user_id')
        cache_key = 'leengate_mortgage_schedules' if user_id else None
        df = cache_utils.cached_read_sql(user_id, engine, query, cache_key=cache_key, timeout=10800)
        
        if df.empty:
            return [], []
            
        df['phonenumber'] = df['phonenumber'].fillna('')
        df['customer_name'] = df['customer_name'].fillna('')
        
        # Apply the safe DOB formatter so it doesn't break on comma-separated joint DOBs
        df['dob'] = df['dob'].apply(format_dob_safe)
        
        # ID Number and Phone Number are strings, so we just fill NaNs. 
        # Commas will naturally display as "12345, 67890" for joint accounts.
        df['idnumber'] = df['idnumber'].fillna('')
        df['stand_number'] = df['stand_number'].fillna('')
        
        # Calculate premiums before formatting
        df['assured_amount_numeric'] = pd.to_numeric(df['assured_amount'], errors='coerce').fillna(0.0)
        df['monthly_premium'] = df['assured_amount_numeric'] * 0.0008
        df['annual_premium'] = df['monthly_premium'] * 12
        
        for col in ['total_price', 'price_per_m2_usd', 'deposit_paid', 'assured_amount']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)
                df[col] = df[col].apply(lambda x: f"${x:,.2f}")
                
        # Format premium columns
        if 'monthly_premium' in df.columns:
            df['monthly_premium'] = df['monthly_premium'].apply(lambda x: f"${x:,.2f}")
        if 'annual_premium' in df.columns:
            df['annual_premium'] = df['annual_premium'].apply(lambda x: f"${x:,.2f}")
            
        if 'size' in df.columns:
            df['size'] = pd.to_numeric(df['size'], errors='coerce').fillna(0.0)
            df['size'] = df['size'].apply(lambda x: f"{x:,.2f}")
            
        # Prefer splitting by project_id (4=Spitzkop, 9=Stapleford Gardens)
        if 'project_id' in df.columns:
            spitzkop_df = df[df['project_id'] == 4].copy()
            stapleford_df = df[df['project_id'] == 9].copy()
        else:
            # Fallback to name-based matching if id not available
            if 'project_name' in df.columns:
                project_name_lower = df['project_name'].astype(str).str.strip().str.lower()
                spitzkop_df = df[project_name_lower.str.contains('spitzkop', na=False)].copy()
                stapleford_df = df[project_name_lower.str.contains('stapleford', na=False)].copy()
            else:
                spitzkop_df = df.iloc[0:0].copy()
                stapleford_df = df.iloc[0:0].copy()
                
        return spitzkop_df.to_dict('records'), stapleford_df.to_dict('records')
    except Exception as e:
        print(f"Error updating LEENGATE mortgage schedules: {e}")
        return [], []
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
                    elif col in ('instalment', 'status', 'stand_id', 'stand_size', 'months_behind', 'due_date'):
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
                        if str(row[0]).strip().lower() == 'totals' and headers[i] in ('account_name', 'amount_due', 'debtors_balance', 'account_balance', 'amount_paid', 'deposit_paid', 'deposit_balance'):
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
                numeric_cols = [i for i, c in enumerate(headers) if c in ('amount_due', 'debtors_balance', 'account_balance', 'amount_paid', 'deposit_paid', 'deposit_balance', 'bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30')]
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
    # Use derived_virtual_data so downloads match client-side filters/sorting
    State("ageing-analyses-table", "derived_virtual_data"),
    prevent_initial_call=True
)
def download_ageing_csv(n_clicks, ageing_visible_data):
    # `ageing_visible_data` contains the rows currently visible after filtering/sorting
    if not n_clicks or not ageing_visible_data:
        return None
    try:
        df = pd.DataFrame(ageing_visible_data)
        csv_string = df.to_csv(index=False)
        return dict(content=csv_string, filename="ageing_analyses.csv")
    except Exception as e:
        print(f"Error downloading Ageing CSV: {e}")
        return None


# Ageing PDF Download callback
@callback(
    Output("ageing-pdf-download", "data"),
    Input("ageing-pdf-btn", "n_clicks"),
    # Use derived_virtual_data so downloads match client-side filters/sorting
    State("ageing-analyses-table", "derived_virtual_data"),
    prevent_initial_call=True
)
def download_ageing_pdf(n_clicks, ageing_visible_data):
    # `ageing_visible_data` contains the rows currently visible after filtering/sorting
    if not n_clicks or not ageing_visible_data:
        return None
    try:
        df = pd.DataFrame(ageing_visible_data)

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




# ============================================================================
# AGEING SUMMARY HELPER FUNCTIONS
# ============================================================================

def get_ageing_summary_data(engine, description_type='Deposit'):
    """
    Fetch ageing summary data grouped by project.
    
    Args:
        engine: Database engine connection
        description_type: 'Deposit' or 'Instalment'
    
    Returns:
        DataFrame with project ageing totals
    """
    if not engine:
        return pd.DataFrame()
    
    try:
        clean_title = str(description_type).strip()
        title_filter = ""
        params = {}
        if clean_title:
            # Use MySQL/pymysql named param style and match title case exactly
            title_filter = "aa.title = %(title)s"
            params['title'] = clean_title

        query = f"""
        SELECT 
            p.name AS project_name,
            COALESCE(SUM(aa.bal_120_plus), 0) AS bal_120_plus,
            COALESCE(SUM(aa.bal_120), 0) AS bal_120,
            COALESCE(SUM(aa.bal_90), 0) AS bal_90,
            COALESCE(SUM(aa.bal_60), 0) AS bal_60,
            COALESCE(SUM(aa.bal_30), 0) AS bal_30,
            COALESCE(SUM(aa.bal_120_plus + aa.bal_120 + aa.bal_90 + aa.bal_60 + aa.bal_30), 0) AS total
        FROM ageing_analyses aa
        LEFT JOIN projects p ON aa.project_id = p.id
        WHERE {title_filter}
        GROUP BY p.id, p.name
        ORDER BY p.name
        """
        
        df = pd.read_sql(query, engine, params=params if params else None)

        # If we got no results or all totals are zero, try common singular/plural variants
        total_sum = 0
        if not df.empty and 'total' in df.columns:
            try:
                total_sum = df['total'].sum()
            except Exception:
                total_sum = 0

        if df.empty or total_sum == 0:
            # Diagnostic: fetch a small sample of raw rows to help debugging
            try:
                diag_q = f"""
                SELECT p.name AS project_name, aa.title, aa.bal_120_plus, aa.bal_120, aa.bal_90, aa.bal_60, aa.bal_30
                FROM ageing_analyses aa
                LEFT JOIN projects p ON aa.project_id = p.id
                WHERE aa.title = %(title)s
                """
                try:
                    df_diag = pd.read_sql(diag_q, engine, params={'title': clean_title})
                    print(f"Ageing summary diagnostic rows for title='{clean_title}':\n", df_diag.head(20).to_dict(orient='records'))
                except Exception as e:
                    print(f"Diagnostic query failed: {e}")
            except Exception:
                pass

            # Try variants: original, singular (remove trailing s), plural (add s)
            variants = [clean_title]
            if clean_title.lower().endswith('s'):
                variants.append(clean_title[:-1])
            else:
                variants.append(clean_title + 's')

            for var in variants:
                try:
                    params_try = {'title': var}
                    df_try = pd.read_sql(query, engine, params=params_try)
                    if not df_try.empty and 'total' in df_try.columns and df_try['total'].sum() > 0:
                        print(f"Using title variant '{var}' for ageing summary (matched rows).")
                        return df_try
                except Exception:
                    continue

        return df if not df.empty else pd.DataFrame()
    except Exception as e:
        print(f"Error fetching ageing summary data: {e}")
        return pd.DataFrame()


def format_currency(value):
    """Format value as currency"""
    try:
        num = float(value)
        return f"${num:,.2f}"
    except Exception:
        return "$0.00"


def create_ageing_summary_table(df, title_column_value):
    """
    Create a Dash DataTable for ageing summary.
    
    Args:
        df: DataFrame with ageing summary data
        title_column_value: Value for the title column (e.g., 'Deposit' or 'Instalments')
    
    Returns:
        Tuple of (table_html, data_for_export)
    """
    if df.empty:
        return dash_table.DataTable(
            data=[],
            columns=[],
            style_cell={'textAlign': 'left'},
            style_data_conditional=[]
        ), pd.DataFrame()
    
    # Format currency columns
    df_display = df.copy()
    currency_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30', 'total']
    
    for col in currency_cols:
        if col in df_display.columns:
            df_display[col] = df_display[col].apply(format_currency)
    
    # Add title column
    df_display.insert(0, 'Type', title_column_value)
    
    # Rename columns for display
    df_display = df_display.rename(columns={
        'project_name': 'Project',
        'bal_120_plus': '120+ Days',
        'bal_120': '120 Days',
        'bal_90': '90 Days',
        'bal_60': '60 Days',
        'bal_30': '30 Days',
        'total': 'Total'
    })
    
    columns = [{'name': i, 'id': i, 'type': 'text'} for i in df_display.columns]
    
    table = dash_table.DataTable(
        data=df_display.to_dict('records'),
        columns=columns,
        style_cell={
            'textAlign': 'center',
            'padding': '10px',
            'fontFamily': 'Arial, sans-serif',
            'fontSize': '13px'
        },
        style_header={
            'backgroundColor': '#092f53',
            'color': 'white',
            'fontWeight': 'bold',
            'textAlign': 'center',
            'padding': '12px',
            'borderBottom': '2px solid #092f53'
        },
        style_data_conditional=[
            {
                'if': {'row_index': 'odd'},
                'backgroundColor': '#f8f9fa'
            },
            {
                'if': {'column_id': 'Project'},
                'fontWeight': 'bold',
                'textAlign': 'left'
            }
        ],
        style_table={'overflowX': 'auto'}
    )
    
    return table, df_display


def get_ageing_summary_customer_count_data(engine, description_type='Deposit'):
    """
    Fetch ageing summary customer counts grouped by project.
    """
    if not engine:
        return pd.DataFrame()

    try:
        clean_title = str(description_type).strip()
        title_filter = ""
        params = {}
        if clean_title:
            title_filter = "WHERE title = %(title)s"
            params['title'] = clean_title

        query = f"""
        SELECT
            p.name AS project_name,
            COALESCE(SUM(IF(agg.bal_120_plus > 0, 1, 0)), 0) AS cust_120_plus,
            COALESCE(SUM(IF(agg.bal_120 > 0, 1, 0)), 0) AS cust_120,
            COALESCE(SUM(IF(agg.bal_90 > 0, 1, 0)), 0) AS cust_90,
            COALESCE(SUM(IF(agg.bal_60 > 0, 1, 0)), 0) AS cust_60,
            COALESCE(SUM(IF(agg.bal_30 > 0, 1, 0)), 0) AS cust_30,
            COALESCE(SUM(IF(agg.bal_120_plus > 0 OR agg.bal_120 > 0 OR agg.bal_90 > 0 OR agg.bal_60 > 0 OR agg.bal_30 > 0, 1, 0)), 0) AS total_customers
        FROM (
            SELECT
                project_id,
                customer_account_id,
                MAX(bal_120_plus) AS bal_120_plus,
                MAX(bal_120) AS bal_120,
                MAX(bal_90) AS bal_90,
                MAX(bal_60) AS bal_60,
                MAX(bal_30) AS bal_30
            FROM ageing_analyses
            {title_filter}
            GROUP BY project_id, customer_account_id
        ) agg
        LEFT JOIN projects p ON agg.project_id = p.id
        GROUP BY p.id, p.name
        ORDER BY p.name
        """

        df = pd.read_sql(query, engine, params=params if params else None)
        return df if not df.empty else pd.DataFrame()
    except Exception as e:
        print(f"Error fetching ageing summary customer count data: {e}")
        return pd.DataFrame()


def create_ageing_summary_count_table(df, title_column_value):
    """
    Create a Dash DataTable for ageing summary customer counts.
    """
    if df.empty:
        return dash_table.DataTable(
            data=[],
            columns=[],
            style_cell={'textAlign': 'left'},
            style_data_conditional=[]
        ), pd.DataFrame()

    df_display = df.copy()
    df_display.insert(0, 'Type', title_column_value)
    df_display = df_display.rename(columns={
        'project_name': 'Project',
        'cust_120_plus': '120+ Days',
        'cust_120': '120 Days',
        'cust_90': '90 Days',
        'cust_60': '60 Days',
        'cust_30': '30 Days',
        'total_customers': 'Total Customers'
    })

    columns = [{'name': i, 'id': i, 'type': 'numeric' if i not in ('Type', 'Project') else 'text'} for i in df_display.columns]

    table = dash_table.DataTable(
        data=df_display.to_dict('records'),
        columns=columns,
        style_cell={
            'textAlign': 'center',
            'padding': '10px',
            'fontFamily': 'Arial, sans-serif',
            'fontSize': '13px'
        },
        style_header={
            'backgroundColor': '#0d6efd',
            'color': 'white',
            'fontWeight': 'bold',
            'textAlign': 'center',
            'padding': '12px',
            'borderBottom': '2px solid #0d6efd'
        },
        style_data_conditional=[
            {
                'if': {'row_index': 'odd'},
                'backgroundColor': '#f8f9fa'
            },
            {
                'if': {'column_id': 'Project'},
                'fontWeight': 'bold',
                'textAlign': 'left'
            }
        ],
        style_table={'overflowX': 'auto'}
    )

    return table, df_display


def generate_combined_pdf_report(deposits_table_data, deposits_count_data, instalments_table_data, instalments_count_data, company_info):
    """
    Generate a PDF report with both Deposits and Instalments ageing summary tables.
    
    Args:
        deposits_table_data: DataFrame for deposits table
        instalments_table_data: DataFrame for instalments table
        company_info: Dictionary with company info
    
    Returns:
        Base64 encoded PDF or None if generation fails
    """
    try:
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.units import mm, inch
        from datetime import datetime
        import os

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15*mm, rightMargin=15*mm, topMargin=15*mm, bottomMargin=15*mm)
        elements = []
        styles = getSampleStyleSheet()
        
        # Add logo if available
        try:
            logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
            if os.path.exists(logo_path):
                logo_img = Image(logo_path, width=4.2*inch, height=1.0*inch)
                elements.append(logo_img)
                elements.append(Spacer(1, 0.1*inch))
        except Exception as e:
            print(f"Error adding logo to PDF: {e}")

        # Title
        title_style = ParagraphStyle('title', parent=styles['Heading1'], fontSize=16, textColor=colors.HexColor('#092f53'), spaceAfter=6, alignment=1)
        company_style = ParagraphStyle('company', parent=styles['Normal'], fontSize=12, fontName='Helvetica-Bold', spaceAfter=4)
        subtitle_style = ParagraphStyle('subtitle', parent=styles['Normal'], fontSize=10, spaceAfter=12, alignment=1)
        
        elements.append(Paragraph(company_info.get('company_name', 'AIBES Real Estate'), company_style))
        elements.append(Paragraph('Ageing Summary Report', title_style))
        elements.append(Paragraph(f'Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', subtitle_style))
        elements.append(Spacer(1, 0.2*inch))

        # Helper function to create table
        def create_table_from_df(df, title):
            elements.append(Paragraph(title, ParagraphStyle('section_title', parent=styles['Heading2'], fontSize=12, textColor=colors.white, backColor=colors.HexColor('#092f53'), spaceAfter=12)))
            elements.append(Spacer(1, 0.1*inch))
            
            records = df.fillna('').values.tolist()
            headers = list(df.columns)
            
            # Calculate column widths
            page_w, page_h = landscape(A4)
            left_margin = right_margin = 15 * mm
            avail_width = page_w - (left_margin + right_margin)
            
            weights = []
            for col in headers:
                if col in ('Project',):
                    weights.append(2.5)
                else:
                    weights.append(1.2)
            total_w = sum(weights)
            col_widths = [(w / total_w) * avail_width for w in weights]
            
            # Styles
            header_style = ParagraphStyle('header', parent=styles['Normal'], fontSize=9, textColor=colors.white, fontName='Helvetica-Bold')
            normal_style = ParagraphStyle('normal', parent=styles['Normal'], fontSize=8)
            
            table_data = []
            table_data.append([Paragraph(str(h), header_style) for h in headers])
            
            for row in records:
                row_cells = []
                for cell in row:
                    text = str(cell)
                    row_cells.append(Paragraph(text, normal_style))
                table_data.append(row_cells)
            
            tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
            tbl_style = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#092f53')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f2f2f2')]),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
            ])
            tbl.setStyle(tbl_style)
            elements.append(tbl)
            elements.append(Spacer(1, 0.3*inch))

        # Add tables
        if not deposits_table_data.empty:
            create_table_from_df(deposits_table_data, 'Deposits - Ageing Summary by Project')
        if not deposits_count_data.empty:
            create_table_from_df(deposits_count_data, 'Deposits - Customer Counts by Ageing Bracket')
        if not instalments_table_data.empty:
            create_table_from_df(instalments_table_data, 'Instalments - Ageing Summary by Project')
        if not instalments_count_data.empty:
            create_table_from_df(instalments_count_data, 'Instalments - Customer Counts by Ageing Bracket')

        # Build PDF
        doc.build(elements)
        pdf_bytes = buf.getvalue()
        buf.close()
        
        encoded = base64.b64encode(pdf_bytes).decode()
        return f"data:application/pdf;base64,{encoded}"
    except Exception as e:
        print(f"Error generating combined PDF report: {e}")
        return None


def generate_combined_csv_export(deposits_table_data, deposits_count_data, instalments_table_data, instalments_count_data):
    """
    Generate combined CSV export with both tables.
    
    Args:
        deposits_table_data: DataFrame for deposits amount summary
        deposits_count_data: DataFrame for deposits customer counts
        instalments_table_data: DataFrame for instalments amount summary
        instalments_count_data: DataFrame for instalments customer counts
    
    Returns:
        Base64 encoded CSV or None if generation fails
    """
    try:
        output = io.StringIO()
        
        # Write Deposits amount summary
        if not deposits_table_data.empty:
            output.write('DEPOSITS - AGEING SUMMARY BY PROJECT\n')
            output.write(deposits_table_data.to_csv(index=False))
            output.write('\n\n')

        # Write Deposits customer count summary
        if not deposits_count_data.empty:
            output.write('DEPOSITS - CUSTOMER COUNTS BY AGEING BRACKET\n')
            output.write(deposits_count_data.to_csv(index=False))
            output.write('\n\n')
        
        # Write Instalments amount summary
        if not instalments_table_data.empty:
            output.write('INSTALMENTS - AGEING SUMMARY BY PROJECT\n')
            output.write(instalments_table_data.to_csv(index=False))
            output.write('\n\n')

        # Write Instalments customer count summary
        if not instalments_count_data.empty:
            output.write('INSTALMENTS - CUSTOMER COUNTS BY AGEING BRACKET\n')
            output.write(instalments_count_data.to_csv(index=False))
            output.write('\n\n')
        
        csv_content = output.getvalue()
        output.close()
        
        encoded = base64.b64encode(csv_content.encode()).decode()
        return f"data:text/csv;base64,{encoded}"
    except Exception as e:
        print(f"Error generating combined CSV export: {e}")
        return None


# ============================================================================
# AGEING SUMMARY CALLBACKS
# ============================================================================

@callback(
    [Output("ageing-summary-store", "data"),
     Output("ageing-summary-deposits-table-container", "children"),
     Output("ageing-summary-instalments-table-container", "children"),
     Output("ageing-summary-csv-btn", "href"),
     Output("ageing-summary-pdf-btn", "href")],
    [Input("ageing-summary-view-btn", "n_clicks"),
     Input("debtors-refresh-btn", "n_clicks")],
    prevent_initial_call=False
)
def update_ageing_summary(view_clicks, refresh_clicks):
    """Update ageing summary tables and download links"""
    engine = get_user_db_engine()
    
    if not engine:
        empty_message = html.Div([
            html.P("Unable to connect to database", className="text-danger")
        ])
        return {}, empty_message, empty_message, "", ""
    
    try:
        # Fetch data for both Deposits and Instalments
        deposits_df = get_ageing_summary_data(engine, 'Deposit')
        instalments_df = get_ageing_summary_data(engine, 'Instalments')
        deposits_count_df = get_ageing_summary_customer_count_data(engine, 'Deposit')
        instalments_count_df = get_ageing_summary_customer_count_data(engine, 'Instalments')
        
        # Create tables
        deposits_table, deposits_display = create_ageing_summary_table(deposits_df, 'Deposits')
        deposits_count_table, deposits_count_display = create_ageing_summary_count_table(deposits_count_df, 'Deposits')
        instalments_table, instalments_display = create_ageing_summary_table(instalments_df, 'Instalments')
        instalments_count_table, instalments_count_display = create_ageing_summary_count_table(instalments_count_df, 'Instalments')
        
        deposits_container = html.Div([
            html.Div(deposits_table),
            html.H6('Customer Counts by Aging Bracket', className='fw-semibold mt-3'),
            html.Div(deposits_count_table)
        ])
        instalments_container = html.Div([
            html.Div(instalments_table),
            html.H6('Customer Counts by Aging Bracket', className='fw-semibold mt-3'),
            html.Div(instalments_count_table)
        ])
        
        # Generate download links
        pdf_link = generate_combined_pdf_report(deposits_display, deposits_count_display, instalments_display, instalments_count_display, get_company_info(engine))
        csv_link = generate_combined_csv_export(deposits_display, deposits_count_display, instalments_display, instalments_count_display)
        
        # Store data
        store_data = {
            'deposits': deposits_display.to_json(),
            'deposits_counts': deposits_count_display.to_json(),
            'instalments': instalments_display.to_json(),
            'instalments_counts': instalments_count_display.to_json()
        }
        
        return store_data, deposits_container, instalments_container, csv_link or "", pdf_link or ""
    
    except Exception as e:
        print(f"Error updating ageing summary: {e}")
        error_message = html.Div([
            html.P(f"Error loading data: {str(e)}", className="text-danger")
        ])
        return {}, error_message, error_message, "", ""