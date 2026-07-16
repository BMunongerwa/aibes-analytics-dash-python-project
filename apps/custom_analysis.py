import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, ctx, State, dash_table, MATCH, ALL
from flask import session
from sqlalchemy import create_engine, text, inspect
import pandas as pd
import plotly.graph_objs as go
import datetime
import dash
import io
import base64
import json
import os

# Import helper functions
try:
    from dashboard_helpers import get_lottie_animation_component
except ImportError:
    def get_lottie_animation_component():
        return dbc.Col(width=0)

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

# Function to get configured company info and logo
def get_company_info(engine):
    default_info = {
        'company_name': 'AIBES Real Estate',
        'logo_path': None
    }

    if not engine:
        return default_info

    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT company_name, logo_path FROM aibesinsights_company_settings WHERE id = 1"))
            row = result.mappings().first()
            if row is not None:
                company_name = row.get('company_name') if row.get('company_name') and str(row.get('company_name')).strip() else default_info['company_name']
                logo_path = row.get('logo_path')
                if logo_path and os.path.exists(logo_path):
                    return {'company_name': company_name, 'logo_path': logo_path}
                return {'company_name': company_name, 'logo_path': None}
    except Exception as e:
        print(f"Error fetching company info: {e}")

    asset_logo_path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'logo.png')
    if os.path.exists(asset_logo_path):
        default_info['logo_path'] = asset_logo_path

    return default_info

# Function to get database tables and columns
def get_database_schema(engine):
    """Get all tables and their columns from the database"""
    if not engine:
        return {}, []

    try:
        inspector = inspect(engine)
        tables = {}

        # Get all table names
        table_names = inspector.get_table_names()

        for table_name in table_names:
            try:
                # Get columns for each table
                columns = inspector.get_columns(table_name)
                column_info = []

                for col in columns:
                    col_info = {
                        'name': col['name'],
                        'type': str(col['type']),
                        'nullable': col.get('nullable', True),
                        'default': col.get('default'),
                        'primary_key': False
                    }

                    # Check if column is primary key
                    try:
                        pk_constraint = inspector.get_pk_constraint(table_name)
                        if pk_constraint and col['name'] in pk_constraint.get('constrained_columns', []):
                            col_info['primary_key'] = True
                    except:
                        pass

                    column_info.append(col_info)

                tables[table_name] = column_info

            except Exception as e:
                print(f"Error getting columns for table {table_name}: {e}")
                continue

        return tables, table_names

    except Exception as e:
        print(f"Error getting database schema: {e}")
        return {}, []

# Function to execute custom query safely
def execute_custom_query(engine, query_data):
    """Execute custom query with proper validation"""
    if not engine or not query_data:
        return None, "No database connection or query data provided"

    try:
        # Build the SQL query from the query_data
        sql_query = build_sql_query(query_data)

        if not sql_query:
            return None, "Failed to build SQL query"

        # Execute the query
        with engine.connect() as conn:
            result = conn.execute(text(sql_query))
            # Convert to DataFrame
            df = pd.DataFrame(result.fetchall(), columns=result.keys())

        return df, None

    except Exception as e:
        return None, f"Query execution error: {str(e)}"

# Function to build SQL query from query data
def build_sql_query(query_data):
    """Build SQL query from the query configuration"""
    try:
        selected_tables = query_data.get('tables', [])
        selected_columns = query_data.get('columns', [])
        joins = query_data.get('joins', [])
        conditions = query_data.get('conditions', [])
        group_by = query_data.get('group_by', [])
        order_by = query_data.get('order_by', [])
        aggregations = query_data.get('aggregations', [])
        limit = query_data.get('limit', None)

        if not selected_tables:
            return None

        # Build SELECT clause
        select_parts = []
        
        # Add regular columns
        for col in selected_columns:
            table_name = col.get('table')
            column_name = col.get('column')
            alias = col.get('alias', '')

            if table_name and column_name:
                col_str = f"{table_name}.{column_name}"
                if alias:
                    col_str += f" AS {alias}"
                select_parts.append(col_str)

        # Add aggregation functions
        for agg in aggregations:
            func_type = agg.get('function', '').upper()
            table_name = agg.get('table')
            column_name = agg.get('column')
            alias = agg.get('alias', '')

            if func_type and table_name and column_name:
                agg_str = f"{func_type}({table_name}.{column_name})"
                if alias:
                    agg_str += f" AS {alias}"
                else:
                    agg_str += f" AS {func_type}_{column_name}"
                select_parts.append(agg_str)

        if not select_parts:
            return None

        select_clause = "SELECT " + ", ".join(select_parts)

        # Build FROM clause
        from_clause = f"FROM {selected_tables[0]}"

        # Build JOIN clauses
        join_clauses = []
        for join in joins:
            join_type = join.get('type', 'INNER')
            left_table = join.get('left_table')
            right_table = join.get('right_table')
            left_column = join.get('left_column')
            right_column = join.get('right_column')

            if left_table and right_table and left_column and right_column:
                join_clause = f"{join_type} JOIN {right_table} ON {left_table}.{left_column} = {right_table}.{right_column}"
                join_clauses.append(join_clause)

        # Build WHERE clause
        where_clauses = []
        for condition in conditions:
            table_name = condition.get('table')
            column_name = condition.get('column')
            operator = condition.get('operator')
            value = condition.get('value')

            if table_name and column_name and operator and value is not None:
                # Handle different data types
                if isinstance(value, str):
                    # Escape single quotes and wrap in quotes
                    value = f"'{value.replace(chr(39), chr(39) + chr(39))}'"
                elif isinstance(value, (int, float)):
                    value = str(value)
                else:
                    value = str(value)

                where_clause = f"{table_name}.{column_name} {operator} {value}"
                where_clauses.append(where_clause)

        # Combine all clauses
        sql_parts = [select_clause, from_clause]

        if join_clauses:
            sql_parts.extend(join_clauses)

        if where_clauses:
            sql_parts.append("WHERE " + " AND ".join(where_clauses))

        # If aggregations exist but no GROUP BY, automatically group by all regular columns
        if aggregations and not group_by:
            group_parts = []
            for col in selected_columns:
                table_name = col.get('table')
                column_name = col.get('column')
                if table_name and column_name:
                    group_parts.append(f"{table_name}.{column_name}")
            if group_parts:
                sql_parts.append("GROUP BY " + ", ".join(group_parts))
        elif group_by:
            group_parts = []
            for gb in group_by:
                table_name = gb.get('table')
                column_name = gb.get('column')
                if table_name and column_name:
                    group_parts.append(f"{table_name}.{column_name}")
            if group_parts:
                sql_parts.append("GROUP BY " + ", ".join(group_parts))

        if order_by:
            order_parts = []
            for ob in order_by:
                table_name = ob.get('table')
                column_name = ob.get('column')
                direction = ob.get('direction', 'ASC')
                if table_name and column_name:
                    order_parts.append(f"{table_name}.{column_name} {direction}")
            if order_parts:
                sql_parts.append("ORDER BY " + ", ".join(order_parts))

        if limit and isinstance(limit, int) and limit > 0:
            sql_parts.append(f"LIMIT {limit}")

        return " ".join(sql_parts)

    except Exception as e:
        print(f"Error building SQL query: {e}")
        return None

# Function to generate CSV download

def build_totals_row(df):
    if df is None or df.empty:
        return None

    numeric_cols = df.select_dtypes(include=['number']).columns
    totals = {}
    for idx, col in enumerate(df.columns):
        if col in numeric_cols:
            totals[col] = df[col].sum()
        else:
            totals[col] = 'TOTAL' if idx == 0 else ''

    return totals


def generate_csv_download(df, filename="custom_analysis.csv"):
    """Generate CSV download content"""
    if df is None or df.empty:
        return None

    totals_row = build_totals_row(df)
    if totals_row:
        df_with_totals = pd.concat([df, pd.DataFrame([totals_row])], ignore_index=True)
    else:
        df_with_totals = df

    csv_string = df_with_totals.to_csv(index=False)
    return csv_string

# Function to generate PDF download
def generate_pdf_download(df, query_info, engine=None, filename="custom_analysis.pdf"):
    """Generate PDF download content"""
    if df is None or df.empty:
        return None

    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib import colors

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            leftMargin=0.3 * inch,
            rightMargin=0.3 * inch,
            topMargin=0.3 * inch,
            bottomMargin=0.3 * inch
        )

        styles = getSampleStyleSheet()
        title_style = styles['Title']
        title_style.fontSize = 16
        title_style.leading = 20

        normal_style = styles['Normal']
        normal_style.fontSize = 8
        normal_style.leading = 10

        heading_style = styles['Heading3']
        heading_style.fontSize = 12
        heading_style.leading = 14

        elements = []
        company_info = get_company_info(engine)

        if company_info['logo_path'] and os.path.exists(company_info['logo_path']):
            try:
                logo_img = Image(company_info['logo_path'], width=1.5 * inch, height=0.75 * inch)
                logo_img.hAlign = 'LEFT'
                elements.append(logo_img)
                elements.append(Spacer(1, 6))
            except Exception as e:
                print(f"Warning: Could not add company logo to PDF: {e}")

        title_text = None
        if query_info and isinstance(query_info, dict):
            title_text = query_info.get('title')

        if title_text and str(title_text).strip():
            elements.append(Paragraph(str(title_text).strip(), title_style))
        else:
            elements.append(Paragraph("Custom Analysis Report", title_style))

        if company_info.get('company_name'):
            elements.append(Paragraph(company_info['company_name'], heading_style))
        elements.append(Spacer(1, 10))

        if query_info:
            info_parts = [f"Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>"]
            if 'tables' in query_info and query_info['tables']:
                info_parts.append(f"Tables: {', '.join(query_info['tables'])}<br/>")
            if 'columns' in query_info and query_info['columns']:
                selected_cols = [col.get('alias') or col.get('column') for col in query_info['columns'] if col]
                if selected_cols:
                    info_parts.append(f"Columns: {', '.join(selected_cols)}<br/>")
            elements.append(Paragraph(''.join(info_parts), normal_style))
            elements.append(Spacer(1, 8))

        table_header_style = ParagraphStyle(
            name='TableHeader',
            parent=styles['BodyText'],
            fontName='Helvetica-Bold',
            fontSize=9,
            leading=11,
            textColor=colors.white,
            wordWrap='CJK'
        )

        table_cell_style = ParagraphStyle(
            name='TableCell',
            parent=styles['BodyText'],
            fontName='Helvetica',
            fontSize=7,
            leading=9,
            wordWrap='CJK'
        )

        table_data = [[Paragraph(str(col), table_header_style) for col in df.columns]]
        for _, row in df.iterrows():
            table_data.append([Paragraph(str(val), table_cell_style) for val in row])

        totals_row = build_totals_row(df)
        totals_row_index = None
        if totals_row:
            table_data.append([Paragraph(str(totals_row.get(col, '')), table_cell_style) for col in df.columns])
            totals_row_index = len(table_data) - 1

        column_count = len(df.columns) if df.columns is not None else 1
        column_widths = [doc.width / max(column_count, 1)] * max(column_count, 1)
        table = Table(table_data, repeatRows=1, colWidths=column_widths, hAlign='LEFT')

        style_commands = [
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#092f53')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('FONTSIZE', (0, 1), (-1, -1), 7),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.black),
            ('BACKGROUND', (0, 1), (-1, -1), colors.whitesmoke)
        ]

        if totals_row_index is not None:
            style_commands.extend([
                ('BACKGROUND', (0, totals_row_index), (-1, totals_row_index), colors.lightgrey),
                ('FONTNAME', (0, totals_row_index), (-1, totals_row_index), 'Helvetica-Bold'),
                ('FONTSIZE', (0, totals_row_index), (-1, totals_row_index), 8)
            ])

        style_commands.extend([
            ('WORDWRAP', (0, 0), (-1, -1), 'CJK'),
            ('ROWHEIGHT', (0, 0), (-1, -1), None)
        ])

        table.setStyle(TableStyle(style_commands))

        elements.append(table)

        doc.build(elements)
        pdf_content = buffer.getvalue()
        buffer.close()
        return pdf_content

    except Exception as e:
        print(f"Error generating PDF: {e}")
        return None

# Main layout
layout = html.Div([
    # Hidden divs for storing state
    dcc.Store(id='custom-analysis-schema', storage_type='session'),
    dcc.Store(id='custom-analysis-query-data', storage_type='session'),
    dcc.Store(id='custom-analysis-results', storage_type='session'),
    dcc.Store(id='custom-analysis-column-order', storage_type='session'),
    dcc.Store(id='custom-analysis-selected-column', storage_type='session'),
    dcc.Store(id='custom-analysis-order-checkbox-state', storage_type='session'),
    dcc.Store(id='custom-analysis-aggregations', storage_type='session'),
    dcc.Store(id='pdf-generation-status', storage_type='memory'),
    dcc.Interval(id='pdf-progress-interval', interval=100, disabled=True),

    # Toast notifications container
    html.Div(id='pdf-toast-container', style={'position': 'fixed', 'top': '20px', 'right': '20px', 'zIndex': 9999}),

    # Loading modal for PDF generation
    dbc.Modal([
        dbc.ModalBody([
            dbc.Row([
                dbc.Col([
                    html.Div([
                        html.Div(className='spinner-border text-primary me-3', role='status', style={'display': 'inline-block', 'width': '2rem', 'height': '2rem'}),
                        html.Span('Generating PDF Report...', style={'display': 'inline-block', 'verticalAlign': 'middle', 'fontSize': '16px'})
                    ], style={'textAlign': 'center'})
                ])
            ], className='mb-3'),
            dbc.Row([
                dbc.Col([
                    dbc.Progress(id='pdf-progress-bar', value=0, className='mb-2'),
                    html.P(id='pdf-progress-text', className='text-center text-muted small')
                ])
            ])
        ])
    ], id='pdf-loading-modal', centered=True, backdrop='static', keyboard=False, is_open=False),

    dbc.Container([
        # Header
        dbc.Row([
            dbc.Col([
                html.H2([
                    html.I(className="fas fa-search me-2"),
                    "Custom Analysis"
                ], className="text-primary mb-4"),
                html.P("Build custom queries by selecting tables, columns, and conditions", className="text-muted"),
                dbc.Row([
                    dbc.Col([
                        html.Label("Custom Report Title", className="fw-bold"),
                        dbc.Input(
                            id="custom-report-title",
                            type="text",
                            placeholder="Enter a custom report title",
                            className="mb-3"
                        )
                    ], width=12)
                ])
            ], width=12)
        ]),

        # Database Schema Section
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.H5([
                            html.I(className="fas fa-database me-2"),
                            "Database Schema"
                        ], className="mb-0")
                    ]),
                    dbc.CardBody([
                        dbc.Button([
                            html.I(className="fas fa-sync me-2"),
                            "Load Database Schema"
                        ], id="load-schema-btn", color="primary", className="mb-3"),

                        html.Div(id="schema-loading", children=[
                            html.P("Click 'Load Database Schema' to get started", className="text-muted")
                        ], className="mb-3"),

                        # Tables dropdown
                        dbc.Row([
                            dbc.Col([
                                html.Label("Available Tables:", className="fw-bold"),
                                dcc.Dropdown(
                                    id="tables-dropdown",
                                    multi=True,
                                    placeholder="Select tables...",
                                    className="mb-3"
                                ),
                                html.Div(id="columns-order-container", className="mb-3")
                            ], width=12)
                        ])
                    ], style= {"minHeight": "450px"})
                ], className="mb-4")
            ], width=12)
        ]),

        # Query Builder Section
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.H5([
                            html.I(className="fas fa-cogs me-2"),
                            "Query Builder"
                        ], className="mb-0")
                    ]),
                    dbc.CardBody([
                        dbc.Tabs([
                            # Columns Tab
                            dbc.Tab([
                                html.Div([
                                    html.H6("Select Columns", className="mb-3"),
                                    html.Div(id="columns-selection-container")
                                ])
                            ], label="Columns", tab_id="columns-tab"),

                            # Joins Tab
                            dbc.Tab([
                                html.Div([
                                    html.H6("Define Table Joins", className="mb-3"),
                                    html.Div(id="joins-container"),
                                    dbc.Button([
                                        html.I(className="fas fa-plus me-2"),
                                        "Add Join"
                                    ], id="add-join-btn", color="success", size="sm", className="mt-3")
                                ])
                            ], label="Joins", tab_id="joins-tab"),

                            # Conditions Tab
                            dbc.Tab([
                                html.Div([
                                    html.H6("Add Conditions/Filters", className="mb-3"),
                                    html.Div(id="conditions-container"),
                                    dbc.Button([
                                        html.I(className="fas fa-plus me-2"),
                                        "Add Condition"
                                    ], id="add-condition-btn", color="success", size="sm", className="mt-3")
                                ])
                            ], label="Conditions", tab_id="conditions-tab"),

                            # Group By & Order By Tab
                            dbc.Tab([
                                html.Div([
                                    html.H6("Group By", className="mb-3"),
                                    html.Div(id="groupby-container"),
                                    dbc.Button([
                                        html.I(className="fas fa-plus me-2"),
                                        "Add Group By"
                                    ], id="add-groupby-btn", color="success", size="sm", className="mt-3"),

                                    html.Hr(),

                                    html.H6("Order By", className="mb-3"),
                                    html.Div(id="orderby-container"),
                                    dbc.Button([
                                        html.I(className="fas fa-plus me-2"),
                                        "Add Order By"
                                    ], id="add-orderby-btn", color="success", size="sm", className="mt-3"),

                                    html.Hr(),

                                    dbc.Row([
                                        dbc.Col([
                                            html.Label("Limit Results:", className="fw-bold"),
                                            dbc.Input(
                                                id="query-limit",
                                                type="number",
                                                placeholder="Enter limit (optional)",
                                                min=1,
                                                className="mb-3"
                                            )
                                        ], width=6)
                                    ])
                                ])
                            ], label="Advanced", tab_id="advanced-tab"),

                            # Aggregations Tab
                            dbc.Tab([
                                html.Div([
                                    html.H6("Add Aggregation Functions", className="mb-3"),
                                    html.P("Use aggregation functions like COUNT, SUM, AVG, MIN, MAX to summarize your data", className="text-muted small"),
                                    html.Div(id="aggregations-container"),
                                    dbc.Button([
                                        html.I(className="fas fa-plus me-2"),
                                        "Add Aggregation"
                                    ], id="add-aggregation-btn", color="success", size="sm", className="mt-3")
                                ])
                            ], label="Aggregations", tab_id="aggregations-tab")
                        ], id="query-builder-tabs", active_tab="columns-tab")
                    ])
                ], className="mb-4")
            ], width=12)
        ]),

        # Execute Query Section
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        dbc.Row([
                            dbc.Col([
                                dbc.Button([
                                    html.I(className="fas fa-play me-2"),
                                    "Execute Query"
                                ], id="execute-query-btn", color="primary", size="lg", className="me-2"),

                                dbc.Button([
                                    html.I(className="fas fa-undo me-2"),
                                    "Reset Query"
                                ], id="reset-query-btn", color="secondary", size="lg")
                            ], width="auto"),

                            dbc.Col([
                                html.Div([
                                    html.Label("Query Preview:", className="fw-bold mb-2"),
                                    html.Pre(id="query-preview", className="bg-light p-2 rounded small")
                                ])
                            ], width=12)
                        ])
                    ])
                ], className="mb-4")
            ], width=12)
        ]),

        # Results Section
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.H5([
                            html.I(className="fas fa-table me-2"),
                            "Query Results"
                        ], className="mb-0"),
                        dbc.Button([
                            html.I(className="fas fa-download me-2"),
                            "Download CSV"
                        ], id="download-csv-btn", color="success", size="sm", className="ms-2"),

                        dbc.Button([
                            html.I(className="fas fa-file-pdf me-2"),
                            "Download PDF"
                        ], id="download-pdf-btn", color="danger", size="sm", className="ms-2")
                    ]),
                    dbc.CardBody([
                        html.Div(id="results-container", children=[
                            html.P("Execute a query to see results here", className="text-muted text-center")
                        ])
                    ])
                ])
            ], width=12)
        ]),

        # Hidden download components
        dcc.Download(id="csv-download"),
        dcc.Download(id="pdf-download")

    ], fluid=True, className="p-4")
])

# Callbacks

# Load database schema
@callback(
    [Output('custom-analysis-schema', 'data'),
     Output('schema-loading', 'children'),
     Output('tables-dropdown', 'options')],
    Input('load-schema-btn', 'n_clicks'),
    prevent_initial_call=True
)
def load_database_schema(n_clicks):
    if not n_clicks:
        return dash.no_update, dash.no_update, dash.no_update

    engine = get_user_db_engine()
    if not engine:
        return {}, "Database connection failed", []

    schema, table_names = get_database_schema(engine)

    if not schema:
        return {}, "Failed to load database schema", []

    # Create dropdown options
    table_options = [{'label': table, 'value': table} for table in table_names]

    success_message = dbc.Alert([
        html.I(className="fas fa-check-circle me-2"),
        f"Successfully loaded {len(table_names)} tables from database"
    ], color="success")

    return schema, success_message, table_options

# Update columns selection when tables change
@callback(
    Output('columns-selection-container', 'children'),
    [Input('tables-dropdown', 'value'),
     Input('custom-analysis-schema', 'data')],
    prevent_initial_call=True
)
def update_columns_selection(selected_tables, schema):
    if not selected_tables or not schema:
        return html.P("Select tables first to see available columns", className="text-muted")

    columns_components = []

    for table in selected_tables:
        if table in schema:
            table_columns = schema[table]

            # Create column rows for this table as a vertical list
            column_checkboxes = []
            for col in table_columns:
                column_checkboxes.append(
                    html.Div([
                        dbc.Row([
                            dbc.Col(
                                dbc.Checkbox(
                                    id={'type': 'column-checkbox', 'table': table, 'column': col['name']},
                                    label=f"{col['name']} ({col['type']})",
                                    value=False,
                                    className="mb-0"
                                ),
                                width=8,
                                md=8,
                                lg=8,
                                className="pe-2"
                            ),
                            dbc.Col(
                                dbc.InputGroup([
                                    dbc.InputGroupText("Alias"),
                                    dbc.Input(
                                        id={'type': 'column-alias-input', 'table': table, 'column': col['name']},
                                        placeholder='Optional',
                                        type='text',
                                        value='',
                                        className='form-control-sm'
                                    )
                                ], className="mb-0"),
                                width=4,
                                md=4,
                                lg=4
                            )
                        ], className="align-items-center mb-2 g-2")
                    ], className="border-bottom py-1")
                )

            table_card = dbc.Card([
                dbc.CardHeader([
                    html.H6(f"Table: {table}", className="mb-0"),
                    dbc.Button([
                        html.I(className="fas fa-check-square me-1"),
                        "Select All"
                    ], id={'type': 'select-all-table', 'table': table}, color="link", size="sm", className="ms-2")
                ]),
                dbc.CardBody([
                    html.Div(column_checkboxes)
                ])
            ], className="mb-3")

            columns_components.append(table_card)

    if not columns_components:
        return html.P("No columns found for selected tables", className="text-muted")

    return columns_components

# Sync selected column order store when tables or selected columns change
@callback(
    Output('custom-analysis-column-order', 'data', allow_duplicate=True),
    [Input('tables-dropdown', 'value'),
     Input({'type': 'column-checkbox', 'table': ALL, 'column': ALL}, 'value')],
    [State({'type': 'column-checkbox', 'table': ALL, 'column': ALL}, 'id'),
     State('custom-analysis-column-order', 'data')],
    prevent_initial_call=True
)
def sync_column_order_store(selected_tables, checkbox_values, checkbox_ids, current_order):
    if not selected_tables or not checkbox_values or not checkbox_ids:
        return []

    selected_columns = []
    for checked, col_id in zip(checkbox_values, checkbox_ids):
        if checked:
            selected_columns.append({'table': col_id['table'], 'column': col_id['column']})

    ordered_columns = []
    if isinstance(current_order, list):
        for item in current_order:
            if item in selected_columns and item not in ordered_columns:
                ordered_columns.append(item)

    for item in selected_columns:
        if item not in ordered_columns:
            ordered_columns.append(item)

    return ordered_columns

# Render the column order control UI with checkboxes
@callback(
    Output('columns-order-container', 'children'),
    [Input('tables-dropdown', 'value'),
     Input({'type': 'column-checkbox', 'table': ALL, 'column': ALL}, 'value'),
     Input('custom-analysis-column-order', 'data'),
     Input('custom-analysis-order-checkbox-state', 'data')],
    State({'type': 'column-checkbox', 'table': ALL, 'column': ALL}, 'id'),
    prevent_initial_call=True
)
def render_columns_order_controls(selected_tables, checkbox_values, column_order, checkbox_state, checkbox_ids):
    if not selected_tables or not checkbox_values or not checkbox_ids:
        return html.P("Select columns to enable ordering.", className="text-muted")

    selected_columns = []
    for checked, col_id in zip(checkbox_values, checkbox_ids):
        if checked:
            selected_columns.append({'table': col_id['table'], 'column': col_id['column']})

    if not selected_columns:
        return html.P("Select columns to enable ordering.", className="text-muted")

    ordered_columns = []
    if isinstance(column_order, list):
        for item in column_order:
            if item in selected_columns and item not in ordered_columns:
                ordered_columns.append(item)

    for item in selected_columns:
        if item not in ordered_columns:
            ordered_columns.append(item)

    # Load stored checkbox state
    order_checkbox_state = checkbox_state or {}

    order_control = dbc.Row([
        dbc.Col(
            dbc.Button([html.I(className='fas fa-arrow-up me-2'), 'Move Up'],
                       id='move-column-up', color='secondary', size='sm', className='me-2'),
            width='auto'
        ),
        dbc.Col(
            dbc.Button([html.I(className='fas fa-arrow-down me-2'), 'Move Down'],
                       id='move-column-down', color='secondary', size='sm'),
            width='auto'
        ),
        dbc.Col(html.Div('Check a column and use the buttons to reorder it.', className='text-muted'), width=True)
    ], className='align-items-center mb-3')

    order_items = []
    for idx, col in enumerate(ordered_columns):
        col_key = f"{col['table']}.{col['column']}"
        col_key_str = f"{col['table']}.{col['column']}"
        is_checked = order_checkbox_state.get(col_key_str, False)
        order_items.append(
            dbc.Row([
                dbc.Col(
                    dbc.Checkbox(
                        id={'type': 'column-order-checkbox', 'table': col['table'], 'column': col['column']},
                        value=is_checked,
                        className="mb-0"
                    ),
                    width=1
                ),
                dbc.Col(
                    html.Div(f"{idx + 1}. {col_key}", className='fw-semibold'),
                    width=11
                )
            ], className='align-items-center border rounded p-2 mb-2')
        )

    return [
        order_control,
        html.Div(order_items, id='column-order-list', className='mb-3')
    ]

# Save column-order checkbox state to store
@callback(
    Output('custom-analysis-order-checkbox-state', 'data'),
    Input({'type': 'column-order-checkbox', 'table': ALL, 'column': ALL}, 'value'),
    State({'type': 'column-order-checkbox', 'table': ALL, 'column': ALL}, 'id'),
    prevent_initial_call=True
)
def save_order_checkbox_state(checkbox_values, checkbox_ids):
    if not checkbox_values or not checkbox_ids:
        return {}
    
    state = {}
    for is_checked, col_id in zip(checkbox_values, checkbox_ids):
        col_key = f"{col_id['table']}.{col_id['column']}"
        state[col_key] = is_checked
    
    return state

# Move selected column up or down based on checked checkbox
@callback(
    Output('custom-analysis-column-order', 'data'),
    [Input('move-column-up', 'n_clicks'),
     Input('move-column-down', 'n_clicks')],
    [State({'type': 'column-order-checkbox', 'table': ALL, 'column': ALL}, 'value'),
     State({'type': 'column-order-checkbox', 'table': ALL, 'column': ALL}, 'id'),
     State('custom-analysis-column-order', 'data')],
    prevent_initial_call=True
)
def move_selected_column(up_clicks, down_clicks, checkbox_values, checkbox_ids, column_order):
    if not checkbox_values or not checkbox_ids or not column_order:
        return dash.no_update

    triggered = ctx.triggered_id
    if not triggered:
        return dash.no_update

    # Find which checkbox is selected
    selected_col = None
    for is_checked, col_id in zip(checkbox_values, checkbox_ids):
        if is_checked:
            selected_col = {'table': col_id['table'], 'column': col_id['column']}
            break

    if not selected_col or selected_col not in column_order:
        return dash.no_update

    direction = 'up' if triggered == 'move-column-up' else 'down'
    reordered = list(column_order)
    index = reordered.index(selected_col)

    if direction == 'up' and index > 0:
        reordered[index - 1], reordered[index] = reordered[index], reordered[index - 1]
    elif direction == 'down' and index < len(reordered) - 1:
        reordered[index + 1], reordered[index] = reordered[index], reordered[index + 1]
    else:
        return dash.no_update

    return reordered

# Add join functionality
@callback(
    [Output('joins-container', 'children'),
     Output('custom-analysis-query-data', 'data', allow_duplicate=True)],
    [Input('add-join-btn', 'n_clicks'),
     Input({'type': 'remove-join-btn', 'index': ALL}, 'n_clicks'),
     Input('tables-dropdown', 'value'),
     Input('custom-analysis-query-data', 'data')],
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def manage_joins(add_clicks, remove_clicks, selected_tables, query_data, schema):
    if not query_data:
        query_data = {}

    joins = query_data.get('joins', [])

    ctx_triggered = ctx.triggered_id

    if ctx_triggered == 'add-join-btn' and add_clicks and selected_tables and len(selected_tables) >= 2:
        # Add new join
        new_join = {
            'id': f"join-{len(joins)}",
            'type': 'INNER',
            'left_table': selected_tables[0],
            'right_table': selected_tables[1] if len(selected_tables) > 1 else '',
            'left_column': '',
            'right_column': ''
        }
        joins.append(new_join)
    elif isinstance(ctx_triggered, dict) and ctx_triggered.get('type') == 'remove-join-btn':
        idx = ctx_triggered.get('index')
        if isinstance(idx, int) and 0 <= idx < len(joins):
            joins.pop(idx)

    # Create join components
    join_components = []
    for i, join in enumerate(joins):
        left_table = join.get('left_table', '')
        right_table = join.get('right_table', '')
        left_options = []
        right_options = []

        if schema:
            if left_table and left_table in schema:
                left_options = [{'label': col['name'], 'value': col['name']} for col in schema[left_table]]
            if right_table and right_table in schema:
                right_options = [{'label': col['name'], 'value': col['name']} for col in schema[right_table]]

        join_component = dbc.Row([
            dbc.Col([
                dbc.Select(
                    id={'type': 'join-type-select', 'index': i},
                    options=[
                        {'label': 'INNER JOIN', 'value': 'INNER'},
                        {'label': 'LEFT JOIN', 'value': 'LEFT'},
                        {'label': 'RIGHT JOIN', 'value': 'RIGHT'},
                        {'label': 'FULL OUTER JOIN', 'value': 'FULL OUTER'}
                    ],
                    value=join.get('type', 'INNER'),
                    className="mb-2"
                )
            ], width=3),

            dbc.Col([
                dbc.Select(
                    id={'type': 'join-left-table-select', 'index': i},
                    options=[{'label': t, 'value': t} for t in selected_tables] if selected_tables else [],
                    value=left_table,
                    placeholder="Left table",
                    className="mb-2"
                )
            ], width=2),

            dbc.Col([
                dcc.Dropdown(
                    id={'type': 'join-left-column-dropdown', 'index': i},
                    options=left_options,
                    value=join.get('left_column', ''),
                    placeholder="Left column",
                    clearable=True,
                    searchable=True,
                    className="mb-2"
                )
            ], width=2),

            dbc.Col([
                html.Div("=", className="text-center mt-2", style={"padding": "0"})
            ], width=1),

            dbc.Col([
                dbc.Select(
                    id={'type': 'join-right-table-select', 'index': i},
                    options=[{'label': t, 'value': t} for t in selected_tables] if selected_tables else [],
                    value=right_table,
                    placeholder="Right table",
                    className="mb-2"
                )
            ], width=2),

            dbc.Col([
                dcc.Dropdown(
                    id={'type': 'join-right-column-dropdown', 'index': i},
                    options=right_options,
                    value=join.get('right_column', ''),
                    placeholder="Right column",
                    clearable=True,
                    searchable=True,
                    className="mb-2"
                )
            ], width=2),

            dbc.Col([
                dbc.Button([
                    html.I(className="fas fa-trash")
                ], id={'type': 'remove-join-btn', 'index': i}, color="danger", size="sm", className="mb-2")
            ], width=1)
        ], className="mb-3 align-items-end")

        join_components.append(join_component)

    query_data['joins'] = joins
    return join_components, query_data

# Add condition functionality
@callback(
    [Output('conditions-container', 'children'),
     Output('custom-analysis-query-data', 'data', allow_duplicate=True)],
    [Input('add-condition-btn', 'n_clicks'),
     Input({'type': 'remove-condition-btn', 'index': ALL}, 'n_clicks'),
     Input('tables-dropdown', 'value'),
     Input('custom-analysis-query-data', 'data')],
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def manage_conditions(add_clicks, remove_clicks, selected_tables, query_data, schema):
    if not query_data:
        query_data = {}

    conditions = query_data.get('conditions', [])

    ctx_triggered = ctx.triggered_id

    if ctx_triggered == 'add-condition-btn' and add_clicks and selected_tables:
        # Add new condition
        new_condition = {
            'id': f"condition-{len(conditions)}",
            'table': selected_tables[0],
            'column': '',
            'operator': '=',
            'value': ''
        }
        conditions.append(new_condition)
    elif isinstance(ctx_triggered, dict) and ctx_triggered.get('type') == 'remove-condition-btn':
        idx = ctx_triggered.get('index')
        if isinstance(idx, int) and 0 <= idx < len(conditions):
            conditions.pop(idx)

    # Create condition components
    condition_components = []
    for i, condition in enumerate(conditions):
        table_name = condition.get('table', '')
        column_options = []
        if schema and table_name and table_name in schema:
            column_options = [{'label': col['name'], 'value': col['name']} for col in schema[table_name]]

        condition_component = dbc.Row([
            dbc.Col([
                dbc.Select(
                    id={'type': 'condition-table-select', 'index': i},
                    options=[{'label': t, 'value': t} for t in selected_tables] if selected_tables else [],
                    value=table_name,
                    placeholder="Table",
                    className="mb-2"
                )
            ], width=3),

            dbc.Col([
                dcc.Dropdown(
                    id={'type': 'condition-column-dropdown', 'index': i},
                    options=column_options,
                    value=condition.get('column', ''),
                    placeholder="Column",
                    clearable=True,
                    searchable=True,
                    className="mb-2"
                )
            ], width=3),

            dbc.Col([
                dbc.Select(
                    id={'type': 'condition-operator-select', 'index': i},
                    options=[
                        {'label': '=', 'value': '='},
                        {'label': '!=', 'value': '!='},
                        {'label': '>', 'value': '>'},
                        {'label': '<', 'value': '<'},
                        {'label': '>=', 'value': '>='},
                        {'label': '<=', 'value': '<='},
                        {'label': 'LIKE', 'value': 'LIKE'},
                        {'label': 'IN', 'value': 'IN'},
                        {'label': 'IS NULL', 'value': 'IS NULL'},
                        {'label': 'IS NOT NULL', 'value': 'IS NOT NULL'}
                    ],
                    value=condition.get('operator', '='),
                    className="mb-2"
                )
            ], width=2),

            dbc.Col([
                dbc.Input(
                    id={'type': 'condition-value-input', 'index': i},
                    type="text",
                    placeholder="Value",
                    value=condition.get('value', ''),
                    className="mb-2"
                )
            ], width=3),

            dbc.Col([
                dbc.Button([
                    html.I(className="fas fa-trash")
                ], id={'type': 'remove-condition-btn', 'index': i}, color="danger", size="sm", className="mb-2")
            ], width=1)
        ], className="mb-3 align-items-end")

        condition_components.append(condition_component)

    query_data['conditions'] = conditions
    return condition_components, query_data

# Populate join left column dropdown based on selected left table
@callback(
    Output({'type': 'join-left-column-dropdown', 'index': MATCH}, 'options'),
    Input({'type': 'join-left-table-select', 'index': MATCH}, 'value'),
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def populate_join_left_columns(left_table, schema):
    if not schema or not left_table or left_table not in schema:
        return []
    
    return [{'label': col['name'], 'value': col['name']} for col in schema[left_table]]

# Populate join right column dropdown based on selected right table
@callback(
    Output({'type': 'join-right-column-dropdown', 'index': MATCH}, 'options'),
    Input({'type': 'join-right-table-select', 'index': MATCH}, 'value'),
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def populate_join_right_columns(right_table, schema):
    if not schema or not right_table or right_table not in schema:
        return []
    
    return [{'label': col['name'], 'value': col['name']} for col in schema[right_table]]

# Populate condition column dropdowns based on selected table
@callback(
    Output({'type': 'condition-column-dropdown', 'index': MATCH}, 'options'),
    Input({'type': 'condition-table-select', 'index': MATCH}, 'value'),
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def populate_condition_columns(table, schema):
    if not schema or not table or table not in schema:
        return []
    
    return [{'label': col['name'], 'value': col['name']} for col in schema[table]]

# Update join data when join dropdowns change
@callback(
    Output('custom-analysis-query-data', 'data', allow_duplicate=True),
    [Input({'type': 'join-type-select', 'index': ALL}, 'value'),
     Input({'type': 'join-left-table-select', 'index': ALL}, 'value'),
     Input({'type': 'join-left-column-dropdown', 'index': ALL}, 'value'),
     Input({'type': 'join-right-table-select', 'index': ALL}, 'value'),
     Input({'type': 'join-right-column-dropdown', 'index': ALL}, 'value')],
    State('custom-analysis-query-data', 'data'),
    prevent_initial_call=True
)
def update_joins_from_ui(join_types, left_tables, left_columns, right_tables, right_columns, query_data):
    if not query_data:
        query_data = {}
    
    # Rebuild joins list from current form values
    joins = []
    for i in range(max(len(join_types) if join_types else 0,
                       len(left_tables) if left_tables else 0,
                       len(left_columns) if left_columns else 0,
                       len(right_tables) if right_tables else 0,
                       len(right_columns) if right_columns else 0)):
        join = {
            'id': f"join-{i}",
            'type': join_types[i] if join_types and i < len(join_types) else 'INNER',
            'left_table': left_tables[i] if left_tables and i < len(left_tables) else '',
            'left_column': left_columns[i] if left_columns and i < len(left_columns) else '',
            'right_table': right_tables[i] if right_tables and i < len(right_tables) else '',
            'right_column': right_columns[i] if right_columns and i < len(right_columns) else ''
        }
        joins.append(join)
    
    query_data['joins'] = joins
    return query_data

# Update condition data when condition dropdowns change
@callback(
    Output('custom-analysis-query-data', 'data', allow_duplicate=True),
    [Input({'type': 'condition-table-select', 'index': ALL}, 'value'),
     Input({'type': 'condition-column-dropdown', 'index': ALL}, 'value'),
     Input({'type': 'condition-operator-select', 'index': ALL}, 'value'),
     Input({'type': 'condition-value-input', 'index': ALL}, 'value')],
    State('custom-analysis-query-data', 'data'),
    prevent_initial_call=True
)
def update_conditions_from_ui(tables, columns, operators, values, query_data):
    if not query_data:
        query_data = {}
    
    # Rebuild conditions list from current form values
    conditions = []
    for i in range(max(len(tables) if tables else 0,
                       len(columns) if columns else 0,
                       len(operators) if operators else 0,
                       len(values) if values else 0)):
        condition = {
            'id': f"condition-{i}",
            'table': tables[i] if tables and i < len(tables) else '',
            'column': columns[i] if columns and i < len(columns) else '',
            'operator': operators[i] if operators and i < len(operators) else '=',
            'value': values[i] if values and i < len(values) else ''
        }
        conditions.append(condition)
    
    query_data['conditions'] = conditions
    return query_data

# Manage Group By rows and persist configuration
@callback(
    [Output('groupby-container', 'children'),
     Output('custom-analysis-query-data', 'data', allow_duplicate=True)],
    [Input('add-groupby-btn', 'n_clicks'),
     Input({'type': 'remove-groupby-btn', 'index': ALL}, 'n_clicks'),
     Input('tables-dropdown', 'value'),
     Input('custom-analysis-query-data', 'data')],
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def manage_groupby(add_clicks, remove_clicks, selected_tables, query_data, schema):
    if not query_data:
        query_data = {}

    group_by = query_data.get('group_by', [])
    ctx_triggered = ctx.triggered_id

    if ctx_triggered == 'add-groupby-btn' and add_clicks and selected_tables:
        group_by.append({
            'id': f'groupby-{len(group_by)}',
            'table': selected_tables[0],
            'column': ''
        })
    elif isinstance(ctx_triggered, dict) and ctx_triggered.get('type') == 'remove-groupby-btn':
        idx = ctx_triggered.get('index')
        if isinstance(idx, int) and 0 <= idx < len(group_by):
            group_by.pop(idx)

    groupby_components = []
    for i, row in enumerate(group_by):
        table_name = row.get('table', '')
        column_options = []
        if schema and table_name and table_name in schema:
            column_options = [{'label': col['name'], 'value': col['name']} for col in schema[table_name]]

        groupby_components.append(
            dbc.Row([
                dbc.Col([
                    dbc.Select(
                        id={'type': 'groupby-table-select', 'index': i},
                        options=[{'label': t, 'value': t} for t in selected_tables] if selected_tables else [],
                        value=table_name,
                        placeholder='Table',
                        className='mb-2'
                    )
                ], width=4),
                dbc.Col([
                    dcc.Dropdown(
                        id={'type': 'groupby-column-dropdown', 'index': i},
                        options=column_options,
                        value=row.get('column', ''),
                        placeholder='Column',
                        clearable=True,
                        searchable=True,
                        className='mb-2'
                    )
                ], width=6),
                dbc.Col([
                    dbc.Button([
                        html.I(className='fas fa-trash')
                    ], id={'type': 'remove-groupby-btn', 'index': i}, color='danger', size='sm', className='mb-2')
                ], width=2)
            ], className='mb-3 align-items-end')
        )

    query_data['group_by'] = group_by
    return groupby_components, query_data

# Manage Order By rows and persist configuration
@callback(
    [Output('orderby-container', 'children'),
     Output('custom-analysis-query-data', 'data', allow_duplicate=True)],
    [Input('add-orderby-btn', 'n_clicks'),
     Input({'type': 'remove-orderby-btn', 'index': ALL}, 'n_clicks'),
     Input('tables-dropdown', 'value'),
     Input('custom-analysis-query-data', 'data')],
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def manage_orderby(add_clicks, remove_clicks, selected_tables, query_data, schema):
    if not query_data:
        query_data = {}

    order_by = query_data.get('order_by', [])
    ctx_triggered = ctx.triggered_id

    if ctx_triggered == 'add-orderby-btn' and add_clicks and selected_tables:
        order_by.append({
            'id': f'orderby-{len(order_by)}',
            'table': selected_tables[0],
            'column': '',
            'direction': 'ASC'
        })
    elif isinstance(ctx_triggered, dict) and ctx_triggered.get('type') == 'remove-orderby-btn':
        idx = ctx_triggered.get('index')
        if isinstance(idx, int) and 0 <= idx < len(order_by):
            order_by.pop(idx)

    orderby_components = []
    for i, row in enumerate(order_by):
        table_name = row.get('table', '')
        column_options = []
        if schema and table_name and table_name in schema:
            column_options = [{'label': col['name'], 'value': col['name']} for col in schema[table_name]]

        orderby_components.append(
            dbc.Row([
                dbc.Col([
                    dbc.Select(
                        id={'type': 'orderby-table-select', 'index': i},
                        options=[{'label': t, 'value': t} for t in selected_tables] if selected_tables else [],
                        value=table_name,
                        placeholder='Table',
                        className='mb-2'
                    )
                ], width=3),
                dbc.Col([
                    dcc.Dropdown(
                        id={'type': 'orderby-column-dropdown', 'index': i},
                        options=column_options,
                        value=row.get('column', ''),
                        placeholder='Column',
                        clearable=True,
                        searchable=True,
                        className='mb-2'
                    )
                ], width=4),
                dbc.Col([
                    dbc.Select(
                        id={'type': 'orderby-direction-select', 'index': i},
                        options=[
                            {'label': 'ASC', 'value': 'ASC'},
                            {'label': 'DESC', 'value': 'DESC'}
                        ],
                        value=row.get('direction', 'ASC'),
                        className='mb-2'
                    )
                ], width=3),
                dbc.Col([
                    dbc.Button([
                        html.I(className='fas fa-trash')
                    ], id={'type': 'remove-orderby-btn', 'index': i}, color='danger', size='sm', className='mb-2')
                ], width=2)
            ], className='mb-3 align-items-end')
        )

    query_data['order_by'] = order_by
    return orderby_components, query_data

# Persist Group By changes from form inputs
@callback(
    Output('custom-analysis-query-data', 'data', allow_duplicate=True),
    [Input({'type': 'groupby-table-select', 'index': ALL}, 'value'),
     Input({'type': 'groupby-column-dropdown', 'index': ALL}, 'value')],
    State('custom-analysis-query-data', 'data'),
    prevent_initial_call=True
)
def update_groupby_from_ui(tables, columns, query_data):
    if not query_data:
        query_data = {}

    group_by = []
    for i in range(max(len(tables) if tables else 0, len(columns) if columns else 0)):
        group_by.append({
            'id': f'groupby-{i}',
            'table': tables[i] if tables and i < len(tables) else '',
            'column': columns[i] if columns and i < len(columns) else ''
        })

    query_data['group_by'] = group_by
    return query_data

# Persist Order By changes from form inputs
@callback(
    Output('custom-analysis-query-data', 'data', allow_duplicate=True),
    [Input({'type': 'orderby-table-select', 'index': ALL}, 'value'),
     Input({'type': 'orderby-column-dropdown', 'index': ALL}, 'value'),
     Input({'type': 'orderby-direction-select', 'index': ALL}, 'value')],
    State('custom-analysis-query-data', 'data'),
    prevent_initial_call=True
)
def update_orderby_from_ui(tables, columns, directions, query_data):
    if not query_data:
        query_data = {}

    order_by = []
    for i in range(max(
            len(tables) if tables else 0,
            len(columns) if columns else 0,
            len(directions) if directions else 0)):
        order_by.append({
            'id': f'orderby-{i}',
            'table': tables[i] if tables and i < len(tables) else '',
            'column': columns[i] if columns and i < len(columns) else '',
            'direction': directions[i] if directions and i < len(directions) else 'ASC'
        })

    query_data['order_by'] = order_by
    return query_data

# Persist query limit to query data
@callback(
    Output('custom-analysis-query-data', 'data', allow_duplicate=True),
    Input('query-limit', 'value'),
    State('custom-analysis-query-data', 'data'),
    prevent_initial_call=True
)
def update_query_limit(limit_value, query_data):
    if not query_data:
        query_data = {}

    if isinstance(limit_value, (int, float)) and limit_value > 0:
        query_data['limit'] = int(limit_value)
    else:
        query_data['limit'] = None

    return query_data

# Manage Aggregations rows
@callback(
    [Output('aggregations-container', 'children'),
     Output('custom-analysis-aggregations', 'data', allow_duplicate=True)],
    [Input('add-aggregation-btn', 'n_clicks'),
     Input('tables-dropdown', 'value'),
     Input('custom-analysis-aggregations', 'data')],
    State('custom-analysis-schema', 'data'),
    prevent_initial_call=True
)
def manage_aggregations(add_clicks, selected_tables, aggregations_data, schema):
    if not selected_tables or not schema:
        return html.P("Select tables first to add aggregations", className="text-muted"), []

    # Initialize aggregations list
    aggregations = aggregations_data if aggregations_data else []

    # If add button was clicked, add a new aggregation row
    if ctx.triggered_id == 'add-aggregation-btn':
        aggregations.append({
            'table': selected_tables[0] if selected_tables else None,
            'column': None,
            'function': 'COUNT',
            'alias': ''
        })

    # Build aggregation rows
    agg_rows = []
    for i, agg in enumerate(aggregations):
        table_name = agg.get('table', selected_tables[0] if selected_tables else None)
        
        # Get columns for the selected table
        table_columns = []
        if table_name and table_name in schema:
            # Filter for numeric columns for SUM, AVG, MIN, MAX
            table_columns = [
                {'label': col['name'], 'value': col['name'], 'type': col['type']}
                for col in schema[table_name]
                if col['type'].lower() in ['int', 'float', 'decimal', 'double', 'numeric', 'bigint', 'smallint', 'tinyint']
            ]
            # Add all columns for COUNT
            all_cols = [{'label': col['name'], 'value': col['name']} for col in schema[table_name]]

        agg_row = dbc.Row([
            dbc.Col([
                dcc.Dropdown(
                    id={'type': 'agg-table-select', 'index': i},
                    options=[{'label': t, 'value': t} for t in selected_tables],
                    value=table_name,
                    className='mb-2'
                )
            ], width=3, md=3, lg=3),
            dbc.Col([
                dcc.Dropdown(
                    id={'type': 'agg-column-dropdown', 'index': i},
                    options=[{'label': col['name'], 'value': col['name']} for col in schema.get(table_name, [])],
                    value=agg.get('column'),
                    className='mb-2'
                )
            ], width=3, md=3, lg=3),
            dbc.Col([
                dcc.Dropdown(
                    id={'type': 'agg-function-select', 'index': i},
                    options=[
                        {'label': 'COUNT', 'value': 'COUNT'},
                        {'label': 'SUM', 'value': 'SUM'},
                        {'label': 'AVG', 'value': 'AVG'},
                        {'label': 'MIN', 'value': 'MIN'},
                        {'label': 'MAX', 'value': 'MAX'}
                    ],
                    value=agg.get('function', 'COUNT'),
                    className='mb-2'
                )
            ], width=2, md=2, lg=2),
            dbc.Col([
                dbc.Input(
                    id={'type': 'agg-alias-input', 'index': i},
                    placeholder='Alias (optional)',
                    type='text',
                    value=agg.get('alias', ''),
                    className='mb-2'
                )
            ], width=3, md=3, lg=3),
            dbc.Col([
                dbc.Button([
                    html.I(className="fas fa-trash")
                ], id={'type': 'remove-agg-btn', 'index': i}, color="danger", size="sm", outline=True)
            ], width=1, md=1, lg=1)
        ], className="border-bottom py-2 mb-2 align-items-center")

        agg_rows.append(agg_row)

    if not agg_rows:
        agg_rows = [html.P("No aggregations added yet", className="text-muted")]

    return agg_rows, aggregations

# Update aggregations data when aggregation inputs change
@callback(
    Output('custom-analysis-aggregations', 'data', allow_duplicate=True),
    [Input({'type': 'agg-table-select', 'index': ALL}, 'value'),
     Input({'type': 'agg-column-dropdown', 'index': ALL}, 'value'),
     Input({'type': 'agg-function-select', 'index': ALL}, 'value'),
     Input({'type': 'agg-alias-input', 'index': ALL}, 'value'),
     Input({'type': 'remove-agg-btn', 'index': ALL}, 'n_clicks')],
    State('custom-analysis-aggregations', 'data'),
    prevent_initial_call=True
)
def update_aggregations_from_ui(tables, columns, functions, aliases, remove_clicks, aggregations_data):
    if not aggregations_data:
        aggregations_data = []

    # Handle removal of aggregation rows
    triggered = ctx.triggered_id
    if isinstance(triggered, dict) and triggered.get('type') == 'remove-agg-btn':
        remove_index = triggered.get('index')
        if isinstance(remove_index, int) and 0 <= remove_index < len(aggregations_data):
            aggregations_data = [agg for idx, agg in enumerate(aggregations_data) if idx != remove_index]

    aggregations = []
    max_rows = max(
        len(tables) if tables else 0,
        len(columns) if columns else 0,
        len(functions) if functions else 0,
        len(aliases) if aliases else 0,
        len(aggregations_data) if aggregations_data else 0
    )

    for i in range(max_rows):
        table_val = tables[i] if tables and i < len(tables) else (aggregations_data[i]['table'] if aggregations_data and i < len(aggregations_data) else None)
        col_val = columns[i] if columns and i < len(columns) else (aggregations_data[i]['column'] if aggregations_data and i < len(aggregations_data) else None)
        func_val = functions[i] if functions and i < len(functions) else (aggregations_data[i]['function'] if aggregations_data and i < len(aggregations_data) else 'COUNT')
        alias_val = aliases[i] if aliases and i < len(aliases) else (aggregations_data[i]['alias'] if aggregations_data and i < len(aggregations_data) else '')

        if table_val and col_val:
            aggregations.append({
                'table': table_val,
                'column': col_val,
                'function': func_val or 'COUNT',
                'alias': alias_val
            })

    return aggregations

# Persist aggregations to query data
@callback(
    Output('custom-analysis-query-data', 'data', allow_duplicate=True),
    Input('custom-analysis-aggregations', 'data'),
    State('custom-analysis-query-data', 'data'),
    prevent_initial_call=True
)
def persist_aggregations_to_query(aggregations, query_data):
    if not query_data:
        query_data = {}

    query_data['aggregations'] = aggregations if aggregations else []
    return query_data

# Execute query
@callback(
    [Output('custom-analysis-results', 'data'),
     Output('results-container', 'children'),
     Output('query-preview', 'children')],
    Input('execute-query-btn', 'n_clicks'),
    [State('tables-dropdown', 'value'),
     State('custom-analysis-schema', 'data'),
     State({'type': 'column-checkbox', 'table': ALL, 'column': ALL}, 'value'),
     State({'type': 'column-checkbox', 'table': ALL, 'column': ALL}, 'id'),
     State({'type': 'column-alias-input', 'table': ALL, 'column': ALL}, 'value'),
     State('custom-analysis-column-order', 'data'),
     State('custom-analysis-query-data', 'data')],
    prevent_initial_call=True
)
def execute_query(n_clicks, selected_tables, schema, column_values, column_ids, alias_values, column_order, persisted_query_data):
    if not n_clicks or not selected_tables:
        return None, html.P("Select tables and columns first", className="text-muted text-center"), ""

    # Build the query data from current selections and persisted join/condition state
    query_data = build_query_data_from_ui(selected_tables, schema, column_values, column_ids, alias_values, column_order)

    if persisted_query_data:
        for key in ['joins', 'conditions', 'group_by', 'order_by', 'limit', 'aggregations']:
            if key in persisted_query_data and persisted_query_data[key] is not None:
                query_data[key] = persisted_query_data[key]

    # Generate SQL preview
    sql_query = build_sql_query(query_data)
    sql_preview = sql_query if sql_query else "Invalid query configuration"

    if not sql_query:
        return None, dbc.Alert("Invalid query configuration", color="danger"), sql_preview

    # Execute query
    engine = get_user_db_engine()
    if not engine:
        return None, dbc.Alert("Database connection failed", color="danger"), sql_preview

    df, error = execute_custom_query(engine, query_data)

    if error:
        return None, dbc.Alert(f"Query execution failed: {error}", color="danger"), sql_preview

    if df is None or df.empty:
        return None, dbc.Alert("Query executed successfully but returned no results", color="warning"), sql_preview

    # Create results table
    results_table = dash_table.DataTable(
        id='results-table',
        columns=[{"name": col, "id": col} for col in df.columns],
        data=df.to_dict('records'),
        page_size=10,
        style_table={'overflowX': 'auto'},
        style_cell={
            'textAlign': 'left',
            'padding': '5px',
            'minWidth': '100px'
        },
        style_header={
            'backgroundColor': 'rgb(230, 230, 230)',
            'fontWeight': 'bold'
        }
    )

    results_info = dbc.Alert([
        html.I(className="fas fa-check-circle me-2"),
        f"Query executed successfully! Found {len(df)} rows with {len(df.columns)} columns."
    ], color="success", className="mb-3")

    return df.to_dict('records'), [results_info, results_table], sql_preview

# Handle select all for tables
@callback(
    Output({'type': 'column-checkbox', 'table': MATCH, 'column': ALL}, 'value'),
    Input({'type': 'select-all-table', 'table': MATCH}, 'n_clicks'),
    [State({'type': 'column-checkbox', 'table': MATCH, 'column': ALL}, 'id'),
     State({'type': 'column-checkbox', 'table': MATCH, 'column': ALL}, 'value')],
    prevent_initial_call=True
)
def select_all_columns_table(n_clicks, column_ids, column_values):
    if not n_clicks:
        return dash.no_update

    # Toggle: if all are selected, unselect all; otherwise select all
    if column_values and all(column_values):
        return [False] * len(column_ids)
    else:
        return [True] * len(column_ids)

# Function to build query data from UI state
def build_query_data_from_ui(tables, schema, column_values=None, column_ids=None, alias_values=None, column_order=None):
    """Build complete query data from current UI state"""
    query_data = {
        'tables': tables or [],
        'columns': [],
        'joins': [],
        'conditions': [],
        'group_by': [],
        'order_by': [],
        'aggregations': [],
        'limit': None
    }

    if not tables or not schema:
        return query_data

    selected_columns = []
    if column_values and column_ids:
        alias_values = alias_values or []
        for idx, (value, col_id) in enumerate(zip(column_values, column_ids)):
            if value:  # Only include checked columns
                table = col_id['table']
                column = col_id['column']
                alias = ''
                if idx < len(alias_values) and alias_values[idx] is not None:
                    alias = str(alias_values[idx]).strip()
                selected_columns.append({
                    'table': table,
                    'column': column,
                    'alias': alias
                })
    else:
        for table in tables:
            if table in schema:
                table_columns = schema[table]
                for col in table_columns:
                    selected_columns.append({
                        'table': table,
                        'column': col['name'],
                        'alias': ''
                    })

    ordered_columns = []
    if isinstance(column_order, list):
        for order_entry in column_order:
            for col in selected_columns:
                if col['table'] == order_entry.get('table') and col['column'] == order_entry.get('column') and col not in ordered_columns:
                    ordered_columns.append(col)
    for col in selected_columns:
        if col not in ordered_columns:
            ordered_columns.append(col)

    query_data['columns'] = ordered_columns
    return query_data

# Download CSV
@callback(
    Output('csv-download', 'data'),
    Input('download-csv-btn', 'n_clicks'),
    State('custom-analysis-results', 'data'),
    prevent_initial_call=True
)
def download_csv(n_clicks, results_data):
    if not n_clicks or not results_data:
        return dash.no_update

    df = pd.DataFrame(results_data)
    csv_content = generate_csv_download(df)

    if csv_content:
        # For text content, encode to base64
        csv_base64 = base64.b64encode(csv_content.encode('utf-8')).decode('utf-8')
        return dict(content=csv_base64, filename="custom_analysis.csv", base64=True, type="text/csv")
    return dash.no_update

# Download PDF
@callback(
    [Output('pdf-download', 'data'),
     Output('pdf-loading-modal', 'is_open'),
     Output('pdf-generation-status', 'data')],
    Input('download-pdf-btn', 'n_clicks'),
    [State('custom-analysis-results', 'data'),
     State('custom-analysis-query-data', 'data'),
     State('custom-report-title', 'value')],
    prevent_initial_call=True
)
def download_pdf(n_clicks, results_data, query_data, report_title):
    if not n_clicks or not results_data:
        return dash.no_update, False, {'status': 'idle'}

    try:
        df = pd.DataFrame(results_data)
        engine = get_user_db_engine()
        if query_data is None:
            query_data = {}
        query_data['title'] = report_title if report_title else 'Custom Analysis Report'

        # Generate PDF
        pdf_content = generate_pdf_download(df, query_data, engine=engine)

        if pdf_content:
            pdf_base64 = base64.b64encode(pdf_content).decode('utf-8')
            download_data = dict(content=pdf_base64, filename="custom_analysis.pdf", base64=True, type="application/pdf")
            return download_data, False, {'status': 'success', 'message': 'PDF generated successfully!'}
        else:
            return dash.no_update, False, {'status': 'error', 'message': 'Failed to generate PDF'}
    except Exception as e:
        return dash.no_update, False, {'status': 'error', 'message': f'Error: {str(e)}'}

# Show loading modal when PDF download button is clicked
@callback(
    Output('pdf-loading-modal', 'is_open', allow_duplicate=True),
    Input('download-pdf-btn', 'n_clicks'),
    State('pdf-loading-modal', 'is_open'),
    prevent_initial_call=True
)
def show_pdf_loading_modal(n_clicks, is_open):
    if not n_clicks:
        return False
    return True

# Display toast notification based on PDF generation status
@callback(
    Output('pdf-toast-container', 'children'),
    Input('pdf-generation-status', 'data'),
    prevent_initial_call=True
)
def show_pdf_notification(status_data):
    if not status_data or status_data.get('status') == 'idle':
        return []

    status = status_data.get('status', 'idle')
    message = status_data.get('message', 'PDF generated')

    if status == 'success':
        toast = dbc.Toast(
            [
                dbc.Row([
                    dbc.Col([
                        html.I(className="fas fa-check-circle me-2 text-success", style={'fontSize': '20px'}),
                        html.Span(message, style={'fontSize': '14px', 'verticalAlign': 'middle'})
                    ])
                ])
            ],
            id='pdf-success-toast',
            header='Success',
            is_open=True,
            dismissable=True,
            className='bg-light border-success',
            style={'minWidth': '300px', 'boxShadow': '0 4px 6px rgba(0, 0, 0, 0.1)'}
        )
    elif status == 'error':
        toast = dbc.Toast(
            [
                dbc.Row([
                    dbc.Col([
                        html.I(className="fas fa-exclamation-circle me-2 text-danger", style={'fontSize': '20px'}),
                        html.Span(message, style={'fontSize': '14px', 'verticalAlign': 'middle'})
                    ])
                ])
            ],
            id='pdf-error-toast',
            header='Error',
            is_open=True,
            dismissable=True,
            className='bg-light border-danger',
            style={'minWidth': '300px', 'boxShadow': '0 4px 6px rgba(0, 0, 0, 0.1)'}
        )
    else:
        return []

    return [toast]

# Reset query
@callback(
    [Output('custom-analysis-query-data', 'data', allow_duplicate=True),
     Output('results-container', 'children', allow_duplicate=True),
     Output('query-preview', 'children', allow_duplicate=True),
     Output('custom-analysis-results', 'data', allow_duplicate=True)],
    Input('reset-query-btn', 'n_clicks'),
    prevent_initial_call=True
)
def reset_query(n_clicks):
    if not n_clicks:
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update

    return {}, html.P("Execute a query to see results here", className="text-muted text-center"), "", None