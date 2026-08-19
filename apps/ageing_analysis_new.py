import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, State, ctx, dash_table
from flask import session
from sqlalchemy import create_engine, text
import pandas as pd
import datetime
import builtins
import dash
import io
import plotly.graph_objects as go
from dash import dcc


# Helper: get DB engine from session
def get_user_db_engine():
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            engine = create_engine(session['db_connection_string'])
            return engine
        except builtins.Exception as e:
            print(f"Database connection error: {e}")
            return None
    return None

layout = html.Div([
    dcc.Store(id='ageing-debtors-store', data=[]),
    dcc.Download(id='download-debtors'),
    dcc.Download(id='download-totals'),
    dcc.Download(id='download-brackets'),
    dcc.Download(id='download-deposit-analysis'),

    # Main container with a side filter column and content column
    dbc.Container([
        dbc.Row([
                # Content column first so filter appears on the right
                dbc.Col([
                     # Initial visuals shown when the page opens
                    html.Div(id='ageing-initial-visuals', className='mb-3'),
                    dcc.Loading(children=[
                        dash_table.DataTable(
                            id='debtors-list-table',
                            columns=[],
                            data=[],
                            page_size=25,
                            filter_action='native',
                            sort_action='native',
                            sort_mode='multi',
                            row_selectable='single',
                            style_table={'overflowX': 'auto', 'height': 'calc(100vh - 160px)', 'overflowY': 'auto'},
                            style_cell={'minWidth': '120px', 'whiteSpace': 'normal', 'textAlign': 'left'},
                            style_data_conditional=[
                                {
                                    'if': {'filter_query': '{customer_account_id} = "TOTALS"'},
                                    'fontWeight': 'bold',
                                    'backgroundColor': '#f8f9fa'
                                }
                            ]
                        )
                    ]),

                    html.Div(
                        dbc.Button('Download Debtor List CSV', id='download-debtors-btn', color='success', size='sm'),
                        className='d-flex justify-content-end mb-2'
                    ),
                    html.Div(id='debtors-list-totals-container', className='mt-3'),
                    html.Div(id='debtors-deposit-analysis-container', className='mt-3'),

                ], width=9, id='ageing-content-col', style={'height': '100vh', 'overflowY': 'auto', 'paddingLeft': '8px'}),

                # Side filter column (collapsible) on the right
                dbc.Col(
                    dbc.Collapse(
                        dbc.Card([
                            dbc.CardBody([
                                dbc.Row([
                                    dbc.Col([
                                        html.Small([html.I(className="fas fa-building me-1"), "Project"] , className='text-muted mb-1 d-block fw-bold'),
                                        dcc.Dropdown(
                                            id='ageing-new-project-dropdown',
                                            options=[{'label': 'All', 'value': 'All'}],
                                            value='All',
                                            clearable=False,
                                            className='modern-dropdown'
                                        )
                                    ], width=12, md=12),

                                    dbc.Col([
                                        html.Small([html.I(className="fas fa-calendar-alt me-1"), "Due Date Range"] , className='text-muted mb-1 d-block fw-bold'),
                                        dcc.DatePickerRange(
                                            id='ageing-debtors-due-range',
                                            start_date=None,
                                            end_date=None,
                                            min_date_allowed=datetime.datetime(2000,1,1),
                                            max_date_allowed=datetime.datetime.now(),
                                            display_format='YYYY-MM-DD',
                                            clearable=True
                                        )
                                    ], width=12, md=12),

                                ], className='g-3')
                            ])
                        ], className='h-100 shadow-sm', style={'height': '110vh', 'minHeight': '110vh'}),
                        id='ageing-filter-collapse',
                        is_open=False
                    ),
                    width=3,
                    id='ageing-filter-col',
                    style={'height': '110vh', 'overflowY': 'auto', 'paddingLeft': '8px', 'transition': 'width 300ms ease, opacity 300ms ease'}
                )
        ], className='g-0', align='start')
    ], fluid=True, style={'padding': '12px'})

    # Floating toggle button for the filter panel
    , html.Div(
        dbc.Button(html.I(className='fas fa-filter'), id='ageing-filter-toggle-btn', color='primary', size='sm',
                   style={'position': 'fixed', 'right': '18px', 'top': '18px', 'zIndex': '1050'}),
        style={'pointerEvents': 'auto'}
    )
])


@callback(
    Output('ageing-filter-col', 'style'),
    Output('ageing-filter-col', 'width'),
    Output('ageing-content-col', 'width'),
    Output('ageing-content-col', 'style'),
    Input('ageing-filter-collapse', 'is_open')
)
def _adjust_side_filter_layout(is_open):
    """Adjust the layout so the filter panel sits on the right and the content expands when closed.

    When is_open is True: show filter column at width=3 and content width=9.
    When is_open is False: hide filter column and set content width=12.
    """
    if is_open:
        filter_style = {'height': '110vh', 'overflowY': 'auto', 'paddingLeft': '8px', 'paddingRight': '8px', 'display': 'block', 'transition': 'width 300ms ease, opacity 300ms ease'}
        content_style = {'height': '100vh', 'overflowY': 'auto', 'paddingLeft': '8px', 'transition': 'width 300ms ease'}
        return filter_style, 3, 9, content_style
    else:
        # Hide filter column and let content take full width
        filter_style = {'display': 'none', 'transition': 'width 300ms ease, opacity 300ms ease'}
        content_style = {'height': '100vh', 'overflowY': 'auto', 'padding': '8px', 'transition': 'width 300ms ease'}
        return filter_style, None, 12, content_style


# Update floating toggle button appearance based on collapse state
@callback(
    Output('ageing-filter-toggle-btn', 'children'),
    Output('ageing-filter-toggle-btn', 'style'),
    Output('ageing-filter-toggle-btn', 'title'),
    Input('ageing-filter-collapse', 'is_open')
)
def _update_filter_toggle_icon(is_open):
    """Change floating toggle icon, label and add rotation animation when open/closed."""
    base_style = {'position': 'fixed', 'right': '0px', 'top': '40px', 'zIndex': '1050', 'transition': 'transform 300ms ease'}
    if is_open:
        # Show close icon rotated, and label title
        icon = html.I(className='fas fa-times')
        style = {**base_style, 'transform': 'rotate(90deg)', 'backgroundColor': None}
        title = 'Close filters'
        return icon, style, title
    else:
        icon = html.I(className='fas fa-filter')
        style = {**base_style, 'transform': 'rotate(0deg)'}
        title = 'Open filters'
        return icon, style, title


@callback(
    Output('ageing-initial-visuals', 'children'),
    Input('url', 'pathname'),
    Input('ageing-debtors-due-range', 'start_date'),
    Input('ageing-debtors-due-range', 'end_date'),
    Input('ageing-new-project-dropdown', 'value')
)
def populate_initial_visuals(pathname, start_date, end_date, project_value):
    """Show project debtor counts and ageing_analyses bracket totals for the selected period/project.

    This callback runs on page load and whenever the date range or project selection changes,
    keeping the visuals in sync with the filter panel.
    """
    if pathname is None or 'ageing_analysis' not in pathname:
        return dash.no_update
    engine = get_user_db_engine()
    if engine is None:
        return html.Div('No database connection available for visuals.', className='text-muted')
    try:
        # Determine date range: use provided start/end if available, otherwise default to last 30 days
        today = datetime.datetime.now().date()
        if start_date:
            try:
                s_date = pd.to_datetime(start_date).strftime('%Y-%m-%d')
            except Exception:
                s_date = (today - datetime.timedelta(days=29)).strftime('%Y-%m-%d')
        else:
            s_date = (today - datetime.timedelta(days=29)).strftime('%Y-%m-%d')
        if end_date:
            try:
                e_date = pd.to_datetime(end_date).strftime('%Y-%m-%d')
            except Exception:
                e_date = today.strftime('%Y-%m-%d')
        else:
            e_date = today.strftime('%Y-%m-%d')

        params = {'start_date': s_date, 'end_date': e_date}
        project_where = ''
        if project_value and project_value != 'All':
            try:
                params['proj_id'] = int(project_value)
                project_where = 'AND p.id = :proj_id'
            except Exception:
                params['proj_id'] = project_value
                project_where = 'AND p.id = :proj_id'

        # Projects: count unique debtors with due_date in selected period per project (optionally filtered by project)
        proj_q = text(f"""
            SELECT p.name AS project_name, COUNT(DISTINCT d.customer_account_id) AS debtor_count
            FROM debtors d
            JOIN projects p ON p.id = d.project_id
            WHERE d.due_date >= :start_date AND d.due_date <= :end_date
            {project_where}
            GROUP BY p.name
            ORDER BY debtor_count DESC
        """)
        with engine.connect() as conn:
            proj_df = pd.read_sql(proj_q, conn, params=params)
        proj_fig = None
        if proj_df is not None and not proj_df.empty:
            proj_fig = go.Figure(
                go.Pie(
                    labels=proj_df['project_name'].astype(str),
                    values=proj_df['debtor_count'],
                    hole=0.45,
                    pull=[0.08] * len(proj_df),
                    textinfo='label+percent',
                    hovertemplate='<b>%{label}</b><br>Debtors: %{value}<extra></extra>'
                )
            )
            proj_fig.update_layout(
                title=f'Debtors by Project ({s_date} to {e_date})',
                width=700,
                height=500,
                margin=dict(l=20, r=20, t=50, b=20)
            )
        else:
            proj_fig = go.Figure()
            proj_fig.update_layout(title=f'No debtor records for selected period ({s_date} to {e_date})')

        # Ageing analyses: sum bracket balances across titles limited to customers appearing in debtors in the selected period
        age_q = text(f"""
            SELECT 
                SUM(aa.bal_30) AS bal_30, SUM(aa.bal_60) AS bal_60, SUM(aa.bal_90) AS bal_90,
                SUM(aa.bal_120) AS bal_120, SUM(aa.bal_120_plus) AS bal_120_plus
            FROM ageing_analyses aa
            WHERE aa.customer_account_id IN (
                SELECT DISTINCT d.customer_account_id FROM debtors d
                WHERE d.due_date >= :start_date AND d.due_date <= :end_date
                {project_where.replace('p.id', 'd.project_id')}
            )
        """)
        with engine.connect() as conn:
            age_df = pd.read_sql(age_q, conn, params=params)
            if age_df is None or age_df.empty:
                age_row = {'bal_30': 0, 'bal_60': 0, 'bal_90': 0, 'bal_120': 0, 'bal_120_plus': 0}
            else:
                age_row = age_df.iloc[0]
        brackets = ['30', '60', '90', '120', '120+']
        bracket_vals = [float(age_row.get('bal_30') or 0), float(age_row.get('bal_60') or 0), float(age_row.get('bal_90') or 0), float(age_row.get('bal_120') or 0), float(age_row.get('bal_120_plus') or 0)]
        bracket_fig = go.Figure(go.Bar(x=brackets, y=bracket_vals))
        bracket_fig.update_layout(title=f'Ageing Analysis Bracket Totals ({s_date} to {e_date})', xaxis_title='Bracket', yaxis_title='Total')

        visuals = dbc.Row([
            dbc.Col(dcc.Graph(figure=proj_fig), md=6),
            dbc.Col(dcc.Graph(figure=bracket_fig), md=6)
        ], className='g-3')
        return visuals
    except Exception as e:
        print(f"Error building initial visuals: {e}")
        return html.Div('Error building initial visuals.', className='text-muted')


@callback(
    Output('ageing-new-project-dropdown', 'options'),
    Output('ageing-new-project-dropdown', 'value'),
    Input('url', 'pathname')
)
def populate_projects(pathname):
    if pathname is None:
        return dash.no_update, dash.no_update
    # Only populate when on this page
    if 'ageing_analysis' not in pathname:
        return dash.no_update, dash.no_update
    engine = get_user_db_engine()
    if engine is None:
        return [{'label': 'All', 'value': 'All'}], 'All'
    try:
        q = text("SELECT id, name FROM projects ORDER BY name")
        df = pd.read_sql(q, engine)
        options = [{'label': 'All', 'value': 'All'}] + [{'label': r['name'], 'value': str(r['id'])} for _, r in df.iterrows()]
        val = options[0]['value'] if options else 'All'
        return options, val
    except Exception as e:
        print(f"Error fetching projects: {e}")
        return [{'label': 'All', 'value': 'All'}], 'All'


@callback(
    Output('ageing-debtors-due-range', 'min_date_allowed'),
    Output('ageing-debtors-due-range', 'max_date_allowed'),
    Output('ageing-debtors-due-range', 'start_date'),
    Output('ageing-debtors-due-range', 'end_date'),
    Input('url', 'pathname')
)
def populate_due_date_range(pathname):
    # Populate min/max from debtors.due_date when page opened
    if pathname is None:
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update
    if 'ageing_analysis' not in pathname:
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update
    engine = get_user_db_engine()
    if engine is None:
        today = datetime.datetime.now().date()
        return datetime.date(2000,1,1), today, None, None
    try:
        q = text("SELECT MIN(due_date) AS min_due, MAX(due_date) AS max_due FROM debtors WHERE due_date IS NOT NULL")
        # Use a connection to execute (SQLAlchemy 1.4+/2.0 compatible)
        with engine.connect() as conn:
            res = conn.execute(q)
            # Use mappings() to get a dict-like row
            row = res.mappings().first()
        min_due = row['min_due'] if row and 'min_due' in row.keys() and row['min_due'] is not None else None
        max_due = row['max_due'] if row and 'max_due' in row.keys() and row['max_due'] is not None else None
        if isinstance(min_due, datetime.datetime):
            min_due = min_due.date()
        if isinstance(max_due, datetime.datetime):
            max_due = max_due.date()
        today = datetime.datetime.now().date()
        # Allow date picker to accept periods beyond the current max_due by using today's date as the upper bound
        max_allowed = max(max_due, today) if max_due is not None else today
        # Default start/end to last 30 days
        last_30_start = (today - datetime.timedelta(days=29))
        start = last_30_start
        end = today
        return min_due, max_allowed, start, end
    except Exception as e:
        print(f"Error fetching due date range: {e}")
        today = datetime.datetime.now().date()
        last_30_start = (today - datetime.timedelta(days=29))
        return datetime.date(2000,1,1), today, last_30_start, today


@callback(
    Output('debtors-list-table', 'data', allow_duplicate=True),
    Output('debtors-list-table', 'columns', allow_duplicate=True),
    Output('debtors-list-totals-container', 'children'),
    Output('debtors-deposit-analysis-container', 'children'),
    Output('ageing-debtors-store', 'data'),
    Input('url', 'pathname'),
    Input('ageing-debtors-due-range', 'start_date'),
    Input('ageing-debtors-due-range', 'end_date'),
    Input('ageing-new-project-dropdown', 'value'),
    prevent_initial_call=True
)
def refresh_debtors_list(pathname, start_date, end_date, project_value):
    if pathname is None or ('ageing_analysis' not in pathname):
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

    engine = get_user_db_engine()
    if engine is None:
        deposit_analysis_card = dbc.Card([
            dbc.CardHeader(html.H6('DEBTORS DEPOSIT ANALYSIS', className='mb-0')),
            dbc.CardBody(html.P('No database connection available.', className='text-muted'))
        ], className='shadow-sm mb-4')
        return [], [], html.Div('No database connection available.', className='text-muted'), deposit_analysis_card, {}

    # Validate dates
    try:
        if start_date:
            s_date = pd.to_datetime(start_date).strftime('%Y-%m-%d')
        else:
            s_date = '1900-01-01'
        if end_date:
            e_date = pd.to_datetime(end_date).strftime('%Y-%m-%d')
        else:
            e_date = datetime.datetime.now().strftime('%Y-%m-%d')
    except Exception:
        s_date = '1900-01-01'
        e_date = datetime.datetime.now().strftime('%Y-%m-%d')

    params = {'start_date': s_date, 'end_date': e_date}
    project_where = ''
    project_where_txn = ''
    project_where_ageing = ''
    project_where_debtors = ''
    project_name = 'All Projects'
    if project_value and project_value != 'All':
        project_where = 'AND d.project_id = :proj_id'
        project_where_txn = 'AND t.project_id = :proj_id'
        project_where_ageing = 'AND project_id = :proj_id'
        project_where_debtors = 'AND project_id = :proj_id'
        try:
            params['proj_id'] = int(project_value)
        except (TypeError, ValueError):
            params['proj_id'] = project_value
        try:
            with engine.connect() as conn:
                proj_q = text('SELECT name FROM projects WHERE id = :proj_id')
                proj_row = conn.execute(proj_q, {'proj_id': params['proj_id']}).mappings().first()
            if proj_row and proj_row['name']:
                project_name = proj_row['name']
            else:
                project_name = str(project_value)
        except Exception:
            project_name = str(project_value)

    sql = f"""
    WITH latest_entries AS (
        SELECT
            d.customer_account_id,
            d.project_id,
            p.name AS project_name,
            d.due_date,
            d.status,
            d.amount_due,
            d.property_number,
            d.debtors_balance,
            d.deposit_balance,
            d.contract_start_date,
            st.sale_value AS stand_value,
            ROW_NUMBER() OVER (
                PARTITION BY d.customer_account_id, d.project_id
                ORDER BY d.due_date DESC
            ) AS rn
        FROM debtors d
        INNER JOIN projects p ON p.id = d.project_id
        LEFT JOIN stands st ON st.stand_number = d.property_number
        WHERE d.due_date <= :end_date
          AND d.status != 'PAIDUP'
          AND d.due_date >= :start_date
          {project_where}
    ),
    instalments_balances AS (
        SELECT
            customer_account_id,
            project_id,
            SUM(CASE WHEN title = 'Instalments' THEN bal_30 ELSE 0 END) AS bal_30_instalments,
            SUM(CASE WHEN title = 'Instalments' THEN bal_60 ELSE 0 END) AS bal_60_instalments,
            SUM(CASE WHEN title = 'Instalments' THEN bal_90 ELSE 0 END) AS bal_90_instalments,
            SUM(CASE WHEN title = 'Instalments' THEN bal_120 ELSE 0 END) AS bal_120_instalments,
            SUM(CASE WHEN title = 'Instalments' THEN bal_120_plus ELSE 0 END) AS bal_120_plus_instalments
        FROM ageing_analyses
        GROUP BY customer_account_id, project_id
    ),
    deposit_balances AS (
        SELECT
            customer_account_id,
            project_id,
            SUM(CASE WHEN title = 'Deposit' THEN bal_30 ELSE 0 END) AS bal_30_deposit,
            SUM(CASE WHEN title = 'Deposit' THEN bal_60 ELSE 0 END) AS bal_60_deposit,
            SUM(CASE WHEN title = 'Deposit' THEN bal_90 ELSE 0 END) AS bal_90_deposit,
            SUM(CASE WHEN title = 'Deposit' THEN bal_120 ELSE 0 END) AS bal_120_deposit,
            SUM(CASE WHEN title = 'Deposit' THEN bal_120_plus ELSE 0 END) AS bal_120_plus_deposit
        FROM ageing_analyses
        GROUP BY customer_account_id, project_id
    )
    SELECT
        le.customer_account_id,
        le.project_id,
        le.project_name,
        le.due_date,
        le.status,
        le.amount_due,
        le.property_number,
        le.debtors_balance,
        le.deposit_balance,
        le.contract_start_date,
        le.stand_value,
        COALESCE(ib.bal_30_instalments, 0) AS bal_30_instalments,
        COALESCE(ib.bal_60_instalments, 0) AS bal_60_instalments,
        COALESCE(ib.bal_90_instalments, 0) AS bal_90_instalments,
        COALESCE(ib.bal_120_instalments, 0) AS bal_120_instalments,
        COALESCE(ib.bal_120_plus_instalments, 0) AS bal_120_plus_instalments,
        COALESCE(db.bal_30_deposit, 0) AS bal_30_deposit,
        COALESCE(db.bal_60_deposit, 0) AS bal_60_deposit,
        COALESCE(db.bal_90_deposit, 0) AS bal_90_deposit,
        COALESCE(db.bal_120_deposit, 0) AS bal_120_deposit,
        COALESCE(db.bal_120_plus_deposit, 0) AS bal_120_plus_deposit
    FROM latest_entries le
    LEFT JOIN instalments_balances ib ON ib.customer_account_id = le.customer_account_id AND ib.project_id = le.project_id
    LEFT JOIN deposit_balances db ON db.customer_account_id = le.customer_account_id AND db.project_id = le.project_id
    WHERE le.rn = 1
    ORDER BY le.project_name, le.due_date DESC
    """

    try:
        df = pd.read_sql(text(sql), engine, params=params)
    except Exception as e:
        print(f"Error running debtors latest_entries query: {e}")
        deposit_analysis_card = dbc.Card([
            dbc.CardHeader(html.H6('DEBTORS DEPOSIT ANALYSIS', className='mb-0')),
            dbc.CardBody(html.P('No data available for the selected range.', className='text-muted'))
        ], className='shadow-sm mb-4')
        return [], [], html.Div('No data available for the selected range.', className='text-muted'), deposit_analysis_card, {}

    # If no debtors for the selected period, keep df as empty DataFrame but continue
    if df is None or df.empty:
        df = pd.DataFrame()

    deposit_analysis_values = {
        'count': 0,
        'Paid': 0,
        'Value of Invoice': 0.0,
        'Amount': 0.0,
        'Total Outstanding': 0.0
    }
    new_part_deposit_analysis_values = {
        'count': 0,
        'Paid': 0,
        'Value of Invoice': 0.0,
        'Amount': 0.0,
        'Total Outstanding': 0.0
    }
    new_full_deposit_analysis_values = {
        'count': 0,
        'Paid': 0,
        'Value of Invoice': 0.0,
        'Amount': 0.0,
        'Total Outstanding': 0.0
    }

    def _load_deposit_analysis(payment_category_filter, target_values):
        try:
            deposit_sql = f"""
            WITH ranked_transactions AS (
                SELECT 
                    t.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY customer_account_id
                        ORDER BY transaction_date DESC
                    ) AS row_num
                FROM transactions t
                WHERE transaction_date > :start_date
                  AND transaction_date <= :end_date
                  AND deleted = 0
                  AND suspense = 1
                  AND posted = 0
                  AND loan_balance >= 0
                  AND payment_title_id = 1
                  AND transaction_type_id = 3
                  AND {payment_category_filter}
                  {project_where_txn}
            )
            SELECT 
                COUNT(*) AS count,
                COUNT(*) AS Paid,
                COALESCE(SUM(ca.stand_value), 0) AS `Value of Invoice`,
                COALESCE(SUM(rt.amount), 0) AS Amount,
                COALESCE(SUM(CASE WHEN rt.loan_balance < 0 THEN 0 ELSE rt.loan_balance END), 0) AS TotalOutstanding
            FROM ranked_transactions rt
            LEFT JOIN customer_accounts ca
                ON ca.id = rt.customer_account_id
            WHERE rt.row_num = 1;
            """
            deposit_df = pd.read_sql(text(deposit_sql), engine, params=params)
            if deposit_df is not None and not deposit_df.empty:
                deposit_row = deposit_df.iloc[0]
                target_values['count'] = int(deposit_row['count']) if 'count' in deposit_row and deposit_row['count'] is not None else 0
                target_values['Paid'] = int(deposit_row['Paid']) if 'Paid' in deposit_row and deposit_row['Paid'] is not None else 0
                target_values['Value of Invoice'] = float(deposit_row['Value of Invoice']) if 'Value of Invoice' in deposit_row and deposit_row['Value of Invoice'] is not None else 0.0
                target_values['Amount'] = float(deposit_row['Amount']) if 'Amount' in deposit_row and deposit_row['Amount'] is not None else 0.0
                target_values['Total Outstanding'] = float(deposit_row['TotalOutstanding']) if 'TotalOutstanding' in deposit_row and deposit_row['TotalOutstanding'] is not None else 0.0
        except Exception as e:
            print(f"Error running debtors deposit analysis query: {e}")

    _load_deposit_analysis('payment_category_id IN (3,4)', deposit_analysis_values)
    _load_deposit_analysis('payment_category_id = 2', new_part_deposit_analysis_values)
    _load_deposit_analysis('payment_category_id IN (9,10)', new_full_deposit_analysis_values)

    if df is None or df.empty:
        deposit_analysis_card = dbc.Card([
            dbc.CardHeader(html.H6('DEBTORS DEPOSIT ANALYSIS', className='mb-0')),
            dbc.CardBody(html.P('No records found for the selected range.', className='text-muted'))
        ], className='shadow-sm mb-4')
        return [], [], html.Div('No records found for the selected range.', className='text-muted'), deposit_analysis_card, {}

    # Count special instalments rows before converting date columns
    pending_instalments_mask = (
        pd.to_numeric(df['deposit_balance'], errors='coerce').fillna(0) == 0
        )
    if 'due_date' in df.columns and 'contract_start_date' in df.columns:
        due_dates = pd.to_datetime(df['due_date'], errors='coerce')
        contract_dates = pd.to_datetime(df['contract_start_date'], errors='coerce')
        pending_instalments_mask &= due_dates < contract_dates
    else:
        pending_instalments_mask &= False
    if 'customer_account_id' in df.columns:
        pending_customers_series = df.loc[pending_instalments_mask, 'customer_account_id'].dropna()
        full_deposit_pending_instalments_count = int(pending_customers_series.nunique())
        # Normalize and prepare list of unique customer ids for SQL filtering
        pending_customers = set()
        for v in pending_customers_series.unique():
            try:
                pending_customers.add(str(int(v)))
            except Exception:
                if v is not None and not (isinstance(v, float) and pd.isna(v)):
                    pending_customers.add(str(v).strip())
    else:
        full_deposit_pending_instalments_count = 0
        pending_customers = set()

    # Compute how many of the pending instalment customers have qualifying transactions
    full_deposit_paid_count = 0
    try:
        if pending_customers:
            # Build quoted list for IN clause
            quoted_ids = ','.join(f"'{cid}'" for cid in sorted(pending_customers))
            paid_sql = f"""
                SELECT DISTINCT customer_account_id
                FROM transactions
                WHERE transaction_type_id = 3
                  AND payment_title_id = 2
                  AND deleted = 0
                  AND suspense = 1
                  AND posted = 0
                  AND transaction_date > :start_date
                  AND transaction_date <= :end_date
                  AND customer_account_id IN ({quoted_ids})
                  {project_where_txn}
            """
            paid_df = pd.read_sql(text(paid_sql), engine, params=params)
            if paid_df is not None and not paid_df.empty:
                # Normalize returned ids similar to pending_customers
                paid_ids = set()
                for v in paid_df['customer_account_id'].dropna().unique():
                    try:
                        paid_ids.add(str(int(v)))
                    except Exception:
                        paid_ids.add(str(v).strip())
                full_deposit_paid_count = len(paid_ids & pending_customers)
    except Exception as e:
        print(f"Error computing full deposit paid count: {e}")
        full_deposit_paid_count = 0

    # Convert datetimes to strings for table
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime('%Y-%m-%d')

    data = df.to_dict('records')
    columns = [{'name': col, 'id': col} for col in df.columns]

    total_customers = int(df['customer_account_id'].nunique()) if 'customer_account_id' in df.columns else 0
    sum_amount_due = float(pd.to_numeric(df['amount_due'], errors='coerce').fillna(0).sum()) if 'amount_due' in df.columns else 0.0
    sum_debtors_balance = float(pd.to_numeric(df['debtors_balance'], errors='coerce').fillna(0).sum()) if 'debtors_balance' in df.columns else 0.0
    sum_deposit_balance = float(pd.to_numeric(df['deposit_balance'], errors='coerce').fillna(0).sum()) if 'deposit_balance' in df.columns else 0.0
    sum_stand_value = float(pd.to_numeric(df['stand_value'], errors='coerce').fillna(0).sum()) if 'stand_value' in df.columns else 0.0
    sum_bal_30_instalments = float(pd.to_numeric(df['bal_30_instalments'], errors='coerce').fillna(0).sum()) if 'bal_30_instalments' in df.columns else 0.0
    sum_bal_60_instalments = float(pd.to_numeric(df['bal_60_instalments'], errors='coerce').fillna(0).sum()) if 'bal_60_instalments' in df.columns else 0.0
    sum_bal_90_instalments = float(pd.to_numeric(df['bal_90_instalments'], errors='coerce').fillna(0).sum()) if 'bal_90_instalments' in df.columns else 0.0
    sum_bal_120_instalments = float(pd.to_numeric(df['bal_120_instalments'], errors='coerce').fillna(0).sum()) if 'bal_120_instalments' in df.columns else 0.0
    sum_bal_120_plus_instalments = float(pd.to_numeric(df['bal_120_plus_instalments'], errors='coerce').fillna(0).sum()) if 'bal_120_plus_instalments' in df.columns else 0.0
    sum_bal_30_deposit = float(pd.to_numeric(df['bal_30_deposit'], errors='coerce').fillna(0).sum()) if 'bal_30_deposit' in df.columns else 0.0
    sum_bal_60_deposit = float(pd.to_numeric(df['bal_60_deposit'], errors='coerce').fillna(0).sum()) if 'bal_60_deposit' in df.columns else 0.0
    sum_bal_90_deposit = float(pd.to_numeric(df['bal_90_deposit'], errors='coerce').fillna(0).sum()) if 'bal_90_deposit' in df.columns else 0.0
    sum_bal_120_deposit = float(pd.to_numeric(df['bal_120_deposit'], errors='coerce').fillna(0).sum()) if 'bal_120_deposit' in df.columns else 0.0
    sum_bal_120_plus_deposit = float(pd.to_numeric(df['bal_120_plus_deposit'], errors='coerce').fillna(0).sum()) if 'bal_120_plus_deposit' in df.columns else 0.0

    totals_row = {col: '' for col in df.columns}
    totals_row['customer_account_id'] = 'TOTALS'
    totals_row['project_name'] = 'Totals'
    totals_row['property_number'] = f'Clients: {total_customers:,}'
    if 'amount_due' in df.columns:
        totals_row['amount_due'] = sum_amount_due
    if 'debtors_balance' in df.columns:
        totals_row['debtors_balance'] = sum_debtors_balance
    if 'deposit_balance' in df.columns:
        totals_row['deposit_balance'] = sum_deposit_balance
    if 'bal_30_instalments' in df.columns:
        totals_row['bal_30_instalments'] = sum_bal_30_instalments
    if 'bal_60_instalments' in df.columns:
        totals_row['bal_60_instalments'] = sum_bal_60_instalments
    if 'bal_90_instalments' in df.columns:
        totals_row['bal_90_instalments'] = sum_bal_90_instalments
    if 'bal_120_instalments' in df.columns:
        totals_row['bal_120_instalments'] = sum_bal_120_instalments
    if 'bal_120_plus_instalments' in df.columns:
        totals_row['bal_120_plus_instalments'] = sum_bal_120_plus_instalments
    if 'bal_30_deposit' in df.columns:
        totals_row['bal_30_deposit'] = sum_bal_30_deposit
    if 'bal_60_deposit' in df.columns:
        totals_row['bal_60_deposit'] = sum_bal_60_deposit
    if 'bal_90_deposit' in df.columns:
        totals_row['bal_90_deposit'] = sum_bal_90_deposit
    if 'bal_120_deposit' in df.columns:
        totals_row['bal_120_deposit'] = sum_bal_120_deposit
    if 'bal_120_plus_deposit' in df.columns:
        totals_row['bal_120_plus_deposit'] = sum_bal_120_plus_deposit

    data.append(totals_row)

    def normalize_customer_id(value):
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        try:
            return str(int(value))
        except Exception:
            return str(value).strip()

    def count_highest_positive_brackets(frame, value_columns):
        counts = {'30': 0, '60': 0, '90': 0, '120': 0, '120+': 0}
        if frame.empty:
            return counts

        candidate_rows = frame
        if 'customer_account_id' in frame.columns:
            candidate_rows = frame.dropna(subset=['customer_account_id']).drop_duplicates(subset=['customer_account_id'])

        for _, row in candidate_rows.iterrows():
            assigned_bracket = None
            for bracket, column in value_columns.items():
                try:
                    value = float(pd.to_numeric(row[column], errors='coerce'))
                except Exception:
                    value = 0.0
                if value > 0:
                    assigned_bracket = bracket
            if assigned_bracket:
                counts[assigned_bracket] += 1

        return counts

    def fetch_paid_transaction_accounts(account_ids):
        if not account_ids:
            return set()

        sanitized_ids = []
        for account_id in account_ids:
            normalized = normalize_customer_id(account_id)
            if normalized is not None and normalized != 'nan' and normalized != 'None':
                sanitized_ids.append(normalized)

        if not sanitized_ids:
            return set()

        # Deduplicate and build a safe comma-separated list for the IN clause.
        sanitized_ids = sorted(set(sanitized_ids))
        quoted_ids = ','.join(f"'{id_}'" for id_ in sanitized_ids)
        transaction_sql = f'''
            SELECT DISTINCT customer_account_id
            FROM transactions
            WHERE posted = 0
              AND suspense = 1
              AND deleted = 0
              AND customer_account_id IN ({quoted_ids})
        '''
        try:
            paid_df = pd.read_sql(text(transaction_sql), engine)
            paid_ids = set()
            if 'customer_account_id' in paid_df.columns:
                for account_id in paid_df['customer_account_id'].dropna().unique():
                    normalized = normalize_customer_id(account_id)
                    if normalized is not None:
                        paid_ids.add(normalized)
            return paid_ids
        except Exception as e:
            print(f"Error fetching paid transaction accounts: {e}")
            return set()

    instalment_bracket_counts = count_highest_positive_brackets(
        df,
        {
            '30': 'bal_30_instalments',
            '60': 'bal_60_instalments',
            '90': 'bal_90_instalments',
            '120': 'bal_120_instalments',
            '120+': 'bal_120_plus_instalments',
        }
    )
    deposit_bracket_counts = count_highest_positive_brackets(
        df,
        {
            '30': 'bal_30_deposit',
            '60': 'bal_60_deposit',
            '90': 'bal_90_deposit',
            '120': 'bal_120_deposit',
            '120+': 'bal_120_plus_deposit',
        }
    )

    customer_brackets = {}
    if not df.empty and 'customer_account_id' in df.columns:
        bracket_columns = {
            '30': 'bal_30_instalments',
            '60': 'bal_60_instalments',
            '90': 'bal_90_instalments',
            '120': 'bal_120_instalments',
            '120+': 'bal_120_plus_instalments',
        }
        for _, row in df.dropna(subset=['customer_account_id']).drop_duplicates(subset=['customer_account_id']).iterrows():
            assigned_bracket = None
            for bracket, column in bracket_columns.items():
                try:
                    value = float(pd.to_numeric(row[column], errors='coerce'))
                except Exception:
                    value = 0.0
                if value > 0:
                    assigned_bracket = bracket
            if assigned_bracket:
                customer_brackets[normalize_customer_id(row['customer_account_id'])] = assigned_bracket

    paid_account_ids = fetch_paid_transaction_accounts(customer_brackets.keys())
    instalment_bracket_paid_counts = {key: 0 for key in instalment_bracket_counts.keys()}
    for account_id, bracket in customer_brackets.items():
        if account_id in paid_account_ids:
            instalment_bracket_paid_counts[bracket] += 1

    instalment_bracket_amounts = {key: 0.0 for key in instalment_bracket_counts.keys()}
    if not df.empty and 'customer_account_id' in df.columns and 'amount_due' in df.columns:
        for _, row in df.dropna(subset=['customer_account_id']).iterrows():
            account_id = normalize_customer_id(row['customer_account_id'])
            if account_id in paid_account_ids and account_id in customer_brackets:
                try:
                    amount_due = float(pd.to_numeric(row['amount_due'], errors='coerce'))
                except Exception:
                    amount_due = 0.0
                instalment_bracket_amounts[customer_brackets[account_id]] += max(amount_due, 0.0)

    ageing_totals_table = dbc.Table(
        [
            html.Thead(
                html.Tr([
                    html.Th('Category'),
                    html.Th('0-30 Days'),
                    html.Th('31-60 Days'),
                    html.Th('61-90 Days'),
                    html.Th('91-120 Days'),
                    html.Th('Over 120 Days'),
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Th('Instalments'),
                    html.Td(f"{sum_bal_30_instalments:,.2f}"),
                    html.Td(f"{sum_bal_60_instalments:,.2f}"),
                    html.Td(f"{sum_bal_90_instalments:,.2f}"),
                    html.Td(f"{sum_bal_120_instalments:,.2f}"),
                    html.Td(f"{sum_bal_120_plus_instalments:,.2f}"),
                ]),
                html.Tr([
                    html.Th('Instalments Debtor Count'),
                    html.Td(str(instalment_bracket_counts['30'])),
                    html.Td(str(instalment_bracket_counts['60'])),
                    html.Td(str(instalment_bracket_counts['90'])),
                    html.Td(str(instalment_bracket_counts['120'])),
                    html.Td(str(instalment_bracket_counts['120+'])),
                ]),
                html.Tr([
                    html.Th('Deposit'),
                    html.Td(f"{sum_bal_30_deposit:,.2f}"),
                    html.Td(f"{sum_bal_60_deposit:,.2f}"),
                    html.Td(f"{sum_bal_90_deposit:,.2f}"),
                    html.Td(f"{sum_bal_120_deposit:,.2f}"),
                    html.Td(f"{sum_bal_120_plus_deposit:,.2f}"),
                ]),
                html.Tr([
                    html.Th('Deposit Debtor Count'),
                    html.Td(str(deposit_bracket_counts['30'])),
                    html.Td(str(deposit_bracket_counts['60'])),
                    html.Td(str(deposit_bracket_counts['90'])),
                    html.Td(str(deposit_bracket_counts['120'])),
                    html.Td(str(deposit_bracket_counts['120+'])),
                ])
            ])
        ],
        bordered=True,
        hover=True,
        responsive=True,
        size='sm',
        className='mb-0'
    )

    # New Debtor Instalments Analysis table (bracket counts)
    debtor_instalments_bracket_table = dbc.Table(
        [
            html.Thead(
                html.Tr([
                    html.Th('Ageing Bracket'),
                    html.Th('Count'),
                    html.Th('Paid'),
                    html.Th('Amount Outstanding'),
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Th('Over 120 Days'),
                    html.Td(str(instalment_bracket_counts.get('120+', 0))),
                    html.Td(str(instalment_bracket_paid_counts.get('120+', 0))),
                    html.Td(f"{instalment_bracket_amounts.get('120+', 0.0):,.2f}"),
                ]),
                html.Tr([
                    html.Th('91-120 Days'),
                    html.Td(str(instalment_bracket_counts.get('120', 0))),
                    html.Td(str(instalment_bracket_paid_counts.get('120', 0))),
                    html.Td(f"{instalment_bracket_amounts.get('120', 0.0):,.2f}"),
                ]),
                html.Tr([
                    html.Th('61-90 Days'),
                    html.Td(str(instalment_bracket_counts.get('90', 0))),
                    html.Td(str(instalment_bracket_paid_counts.get('90', 0))),
                    html.Td(f"{instalment_bracket_amounts.get('90', 0.0):,.2f}"),
                ]),
                html.Tr([
                    html.Th('31-60 Days'),
                    html.Td(str(instalment_bracket_counts.get('60', 0))),
                    html.Td(str(instalment_bracket_paid_counts.get('60', 0))),
                    html.Td(f"{instalment_bracket_amounts.get('60', 0.0):,.2f}"),
                ]),
                html.Tr([
                    html.Th('0-30 Days'),
                    html.Td(str(instalment_bracket_counts.get('30', 0))),
                    html.Td(str(instalment_bracket_paid_counts.get('30', 0))),
                    html.Td(f"{instalment_bracket_amounts.get('30', 0.0):,.2f}"),
                ]),
            ])
        ],
        bordered=True,
        hover=True,
        responsive=True,
        size='sm',
        className='mb-3'
    )

    # Net debtor counts
    net_debtors_on_instalments = sum(instalment_bracket_counts.values()) if instalment_bracket_counts else 0
    # Net Debtors on Deposits: count of unique debtors in the debtors list with deposit_balance > 0
    # and where due_date < contract_start_date
    try:
        if 'deposit_balance' in df.columns and 'customer_account_id' in df.columns:
            deposit_mask = pd.to_numeric(df['deposit_balance'], errors='coerce') > 0
            due_mask = pd.to_datetime(df['due_date'], errors='coerce') < pd.to_datetime(df['contract_start_date'], errors='coerce')
            combined_mask = deposit_mask & due_mask
            net_debtors_on_deposits = int(df.loc[combined_mask, 'customer_account_id'].nunique())
            deposit_customers_series = df.loc[combined_mask, 'customer_account_id'].dropna()
            # Normalize deposit customers to a set of strings
            deposit_customers = set()
            for v in deposit_customers_series.unique():
                try:
                    deposit_customers.add(str(int(v)))
                except Exception:
                    if v is not None and not (isinstance(v, float) and pd.isna(v)):
                        deposit_customers.add(str(v).strip())
        else:
            net_debtors_on_deposits = 0
            deposit_customers = set()
    except Exception:
        net_debtors_on_deposits = 0
        deposit_customers = set()

    # Customers on instalments are the keys of customer_brackets (already normalized there)
    instalment_customers = set(customer_brackets.keys()) if customer_brackets else set()

    # Compute how many of these customers have qualifying transactions (same criteria as Full Deposit Paid)
    instalments_paid_count = 0
    deposit_paid_count = 0
    try:
        # Helper to query transactions for a given set of customer ids
        def _count_paid_for_customers(customer_id_set):
            if not customer_id_set:
                return 0
            quoted_ids = ','.join(f"'{cid}'" for cid in sorted(customer_id_set))
            paid_sql = f"""
                SELECT DISTINCT customer_account_id
                FROM transactions
                WHERE transaction_type_id = 3
                  AND payment_title_id = 2
                  AND deleted = 0
                  AND suspense = 1
                  AND posted = 0
                  AND transaction_date > :start_date
                  AND transaction_date <= :end_date
                  AND customer_account_id IN ({quoted_ids})
                  {project_where_txn}
            """
            try:
                paid_df = pd.read_sql(text(paid_sql), engine, params=params)
                if paid_df is None or paid_df.empty:
                    return 0
                paid_ids = set()
                for v in paid_df['customer_account_id'].dropna().unique():
                    try:
                        paid_ids.add(str(int(v)))
                    except Exception:
                        paid_ids.add(str(v).strip())
                # Intersection with the original set
                return len(paid_ids & set(customer_id_set))
            except Exception as e:
                print(f"Error counting paid transactions for customers: {e}")
                return 0

        instalments_paid_count = _count_paid_for_customers(instalment_customers)
        deposit_paid_count = _count_paid_for_customers(deposit_customers)
    except Exception as e:
        print(f"Error computing instalments/deposit paid counts: {e}")
        instalments_paid_count = 0
        deposit_paid_count = 0

    full_deposit_pending_instalments_amount = 0.0
    net_debtors_on_instalments_amount = float(sum(instalment_bracket_amounts.values())) if instalment_bracket_amounts else 0.0
    net_debtors_on_deposits_amount = 0.0

    try:
        if 'amount_due' in df.columns:
            full_deposit_pending_instalments_amount = float(
                pd.to_numeric(df.loc[pending_instalments_mask, 'amount_due'], errors='coerce')
                .fillna(0)
                .clip(lower=0)
                .sum()
            ) if not df.empty else 0.0

        if 'amount_due' in df.columns and 'customer_account_id' in df.columns and 'deposit_balance' in df.columns and 'due_date' in df.columns and 'contract_start_date' in df.columns:
            deposit_mask = pd.to_numeric(df['deposit_balance'], errors='coerce') > 0
            due_mask = pd.to_datetime(df['due_date'], errors='coerce') < pd.to_datetime(df['contract_start_date'], errors='coerce')
            net_debtors_on_deposits_amount = float(
                pd.to_numeric(df.loc[deposit_mask & due_mask, 'amount_due'], errors='coerce')
                .fillna(0)
                .clip(lower=0)
                .sum()
            ) if not df.empty else 0.0
    except Exception:
        full_deposit_pending_instalments_amount = 0.0
        net_debtors_on_deposits_amount = 0.0

    debtor_instalments_analysis_table = dbc.Table(
        [
            html.Thead(
                html.Tr([
                    html.Th('Analysis'),
                    html.Th('Count'),
                    html.Th('Paid'),
                    html.Th('Amount Outstanding'),
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Th('Full Deposit Pending Instalments'),
                    html.Td(f"{full_deposit_pending_instalments_count:,}"),
                    html.Td(f"{full_deposit_paid_count:,}"),
                    html.Td(f"{full_deposit_pending_instalments_amount:,.2f}"),
                ]),
                html.Tr([
                    html.Th('Net Debtors on Instalments'),
                    html.Td(f"{net_debtors_on_instalments:,}"),
                    html.Td(f"{instalments_paid_count:,}"),
                    html.Td(f"{net_debtors_on_instalments_amount:,.2f}"),
                ]),
                html.Tr([
                    html.Th('Net Debtors on Deposits'),
                    html.Td(f"{net_debtors_on_deposits:,}"),
                    html.Td(f"{deposit_paid_count:,}"),
                    html.Td(f"{net_debtors_on_deposits_amount:,.2f}"),
                ])
            ])
        ],
        bordered=True,
        hover=True,
        responsive=True,
        size='sm',
        className='mb-3'
    )

    bracket_rows = [
        {
            'Type': 'Bracket',
            'Label': bracket,
            'Count': instalment_bracket_counts.get(bracket, 0),
            'Paid': instalment_bracket_paid_counts.get(bracket, 0),
            'Amount Outstanding': instalment_bracket_amounts.get(bracket, 0.0)
        }
        for bracket in ['120+', '120', '90', '60', '30']
    ]
    analysis_rows = [
        {'Type': 'Analysis', 'Label': 'Full Deposit Pending Instalments', 'Count': full_deposit_pending_instalments_count, 'Paid': full_deposit_paid_count, 'Amount Outstanding': full_deposit_pending_instalments_amount},
        {'Type': 'Analysis', 'Label': 'Net Debtors on Instalments', 'Count': net_debtors_on_instalments, 'Paid': instalments_paid_count, 'Amount Outstanding': net_debtors_on_instalments_amount},
        {'Type': 'Analysis', 'Label': 'Net Debtors on Deposits', 'Count': net_debtors_on_deposits, 'Paid': deposit_paid_count, 'Amount Outstanding': net_debtors_on_deposits_amount},
    ]
    deposit_analysis_rows = [
        {
            'Analysis': 'Existing Deposit',
            'Count': deposit_analysis_values['count'],
            'Paid': deposit_analysis_values['Paid'],
            'Value of Invoice': deposit_analysis_values['Value of Invoice'],
            'Amount': deposit_analysis_values['Amount']
        },
        {
            'Analysis': 'New Part Deposit',
            'Count': new_part_deposit_analysis_values['count'],
            'Paid': new_part_deposit_analysis_values['Paid'],
            'Value of Invoice': new_part_deposit_analysis_values['Value of Invoice'],
            'Amount': new_part_deposit_analysis_values['Amount']
        },
        {
            'Analysis': 'New Full Deposit',
            'Count': new_full_deposit_analysis_values['count'],
            'Paid': new_full_deposit_analysis_values['Paid'],
            'Value of Invoice': new_full_deposit_analysis_values['Value of Invoice'],
            'Amount': new_full_deposit_analysis_values['Amount']
        }
    ]
    store_data = {
        'project_name': project_name,
        'start_date': s_date,
        'end_date': e_date,
        'debtors_data': data,
        'totals': {
            'Customer Count': total_customers,
            'Total Amount Due': sum_amount_due,
            'Total Debtors Balance': sum_debtors_balance,
            'Total Deposit Balance': sum_deposit_balance,
            'Total Stand Value': sum_stand_value
        },
        'bracket_rows': bracket_rows,
        'analysis_rows': analysis_rows,
        'deposit_analysis_rows': deposit_analysis_rows
    }

    totals_card = dbc.Card([
        dbc.CardHeader(
            dbc.Row([
                dbc.Col(html.H6('Totals', className='mb-0')),
                dbc.Col(dbc.Button('Download CSV', id='download-totals-btn', color='success', size='sm'), width='auto')
            ], align='center', className='g-0')
        ),
        dbc.CardBody([
            dbc.Row([
                dbc.Col(html.Div([html.H6('Customer Count', className='mb-1'), html.P(f"{total_customers:,}", className='mb-0')])),
                dbc.Col(html.Div([html.H6('Total Amount Due', className='mb-1'), html.P(f"{sum_amount_due:,.2f}", className='mb-0')])),
                dbc.Col(html.Div([html.H6('Total Debtors Balance', className='mb-1'), html.P(f"{sum_debtors_balance:,.2f}", className='mb-0')])),
                dbc.Col(html.Div([html.H6('Total Deposit Balance', className='mb-1'), html.P(f"{sum_deposit_balance:,.2f}", className='mb-0')])),
                dbc.Col(html.Div([html.H6('Total Stand Value', className='mb-1'), html.P(f"{sum_stand_value:,.2f}", className='mb-0')])),
            ], className='g-3 mb-3'),
            dbc.Row([
                dbc.Col(ageing_totals_table, width=12)
            ], className='g-3')
        ])
    ], className='shadow-sm')

    # Separate card for bracket counts with the small analysis table placed below the bracket table
    debtor_instalments_bracket_card = dbc.Card([
        dbc.CardHeader(
            dbc.Row([
                dbc.Col(html.H6('Debtor Instalments Analysis (Brackets)', className='mb-0')),
                dbc.Col(dbc.Button('Download CSV', id='download-brackets-btn', color='success', size='sm'), width='auto')
            ], align='center', className='g-0')
        ),
        dbc.CardBody([
            dbc.Row([
                dbc.Col(debtor_instalments_bracket_table, width=12)
            ], className='g-3'),
            html.Hr(),
            dbc.Row([
                dbc.Col(html.H6('Debtor Instalments Analysis', className='mt-2 mb-2'), width=12)
            ], className='g-3'),
            dbc.Row([
                dbc.Col(debtor_instalments_analysis_table, width=12)
            ], className='g-3')
        ])
    ], className='shadow-sm mb-4')

    # Container to render the totals card first then the bracket card below it with spacing
    totals_container = html.Div([
        totals_card,
        html.Div(style={'height': '16px'}),
        debtor_instalments_bracket_card
    ])

    deposit_analysis_card = dbc.Card([
        dbc.CardHeader(
            dbc.Row([
                dbc.Col(html.H6('DEBTORS DEPOSIT ANALYSIS', className='mb-0')),
                dbc.Col(dbc.Button('Download CSV', id='download-deposit-analysis-btn', color='success', size='sm'), width='auto')
            ], align='center', className='g-0')
        ),
        dbc.CardBody([
            dbc.Table(
                [
                    html.Thead(
                        html.Tr([
                            html.Th('Analysis'),
                            html.Th('Count'),
                            html.Th('Paid'),
                            html.Th('Value of Invoice'),
                            html.Th('Total Outstanding'),
                            html.Th('Amount'),
                        ])
                    ),
                    html.Tbody([
                        html.Tr([
                            html.Th('Existing Deposit'),
                            html.Td(f"{deposit_analysis_values['count']:,}"),
                            html.Td(f"{deposit_analysis_values['Paid']:,}"),
                            html.Td(f"{deposit_analysis_values['Value of Invoice']:,.2f}"),
                            html.Td(f"{deposit_analysis_values['Total Outstanding']:,.2f}"),
                            html.Td(f"{deposit_analysis_values['Amount']:,.2f}"),
                        ]),
                        html.Tr([
                            html.Th('New Part Deposit'),
                            html.Td(f"{new_part_deposit_analysis_values['count']:,}"),
                            html.Td(f"{new_part_deposit_analysis_values['Paid']:,}"),
                            html.Td(f"{new_part_deposit_analysis_values['Value of Invoice']:,.2f}"),
                            html.Td(f"{new_part_deposit_analysis_values['Total Outstanding']:,.2f}"),
                            html.Td(f"{new_part_deposit_analysis_values['Amount']:,.2f}"),
                        ]),
                        html.Tr([
                            html.Th('New Full Deposit'),
                            html.Td(f"{new_full_deposit_analysis_values['count']:,}"),
                            html.Td(f"{new_full_deposit_analysis_values['Paid']:,}"),
                            html.Td(f"{new_full_deposit_analysis_values['Value of Invoice']:,.2f}"),
                            html.Td(f"{new_full_deposit_analysis_values['Total Outstanding']:,.2f}"),
                            html.Td(f"{new_full_deposit_analysis_values['Amount']:,.2f}"),
                        ])
                    ])
                ],
                bordered=True,
                hover=True,
                responsive=True,
                size='sm',
                className='mb-0'
            )
        ])
    ], className='shadow-sm mb-4')

    return data, columns, totals_container, deposit_analysis_card, store_data


def _make_report_heading(report_type, store_data):
    project_name = store_data.get('project_name', 'All Projects') if store_data else 'All Projects'
    start_date = store_data.get('start_date', '') if store_data else ''
    end_date = store_data.get('end_date', '') if store_data else ''
    period = f"{start_date} to {end_date}" if start_date and end_date else ''
    heading = [
        f"Report: {report_type}",
        f"Project: {project_name}",
    ]
    if period:
        heading.append(f"Period: {period}")
    heading.append('')
    return heading


def _send_csv_with_heading(df, filename, heading_lines):
    buffer = io.StringIO()
    for line in heading_lines:
        buffer.write(line + '\n')
    df.to_csv(buffer, index=False)
    return dcc.send_string(buffer.getvalue(), filename)


@callback(
    Output('ageing-filter-collapse', 'is_open'),
    Input('filter-toggle-store', 'data'),
    Input('ageing-filter-toggle-btn', 'n_clicks'),
    State('ageing-filter-collapse', 'is_open'),
    prevent_initial_call=True
)
def toggle_ageing_filter_collapse(filter_data, n_clicks, is_open):
    # Toggle collapse when the global appbar filter icon updates the shared store or when the floating button is clicked
    triggered = dash.callback_context.triggered
    if not triggered:
        return is_open
    trigger_id = triggered[0]['prop_id'].split('.')[0]
    if trigger_id == 'filter-toggle-store':
        if not filter_data:
            return is_open
        return not is_open
    elif trigger_id == 'ageing-filter-toggle-btn':
        # Button clicked
        return not is_open
    return is_open


@callback(
    Output('download-debtors', 'data'),
    Input('download-debtors-btn', 'n_clicks'),
    State('ageing-debtors-store', 'data'),
    prevent_initial_call=True
)
def download_debtors_list(n_clicks, store_data):
    if not n_clicks or n_clicks < 1:
        return dash.no_update
    if not store_data or 'debtors_data' not in store_data:
        return dash.no_update
    df = pd.DataFrame(store_data.get('debtors_data', []))
    heading = _make_report_heading('Debtor List', store_data)
    return _send_csv_with_heading(df, 'debtors_list.csv', heading)


@callback(
    Output('download-totals', 'data'),
    Input('download-totals-btn', 'n_clicks'),
    State('ageing-debtors-store', 'data'),
    prevent_initial_call=True
)
def download_totals(n_clicks, store_data):
    if not n_clicks or n_clicks < 1:
        return dash.no_update
    if not store_data or 'totals' not in store_data:
        return dash.no_update
    totals = store_data.get('totals', {})
    df = pd.DataFrame(list(totals.items()), columns=['Metric', 'Value'])
    heading = _make_report_heading('Totals', store_data)
    return _send_csv_with_heading(df, 'debtors_totals.csv', heading)


@callback(
    Output('download-brackets', 'data'),
    Input('download-brackets-btn', 'n_clicks'),
    State('ageing-debtors-store', 'data'),
    prevent_initial_call=True
)
def download_brackets(n_clicks, store_data):
    if not n_clicks or n_clicks < 1:
        return dash.no_update
    if not store_data:
        return dash.no_update
    rows = []
    rows.extend(store_data.get('bracket_rows', []))
    rows.extend(store_data.get('analysis_rows', []))
    if not rows:
        return dash.no_update
    df = pd.DataFrame(rows)
    heading = _make_report_heading('Debtor Instalments Analysis (Brackets)', store_data)
    return _send_csv_with_heading(df, 'debtors_instalments_analysis_brackets.csv', heading)


@callback(
    Output('download-deposit-analysis', 'data'),
    Input('download-deposit-analysis-btn', 'n_clicks'),
    State('ageing-debtors-store', 'data'),
    prevent_initial_call=True
)
def download_deposit_analysis(n_clicks, store_data):
    if not n_clicks or n_clicks < 1:
        return dash.no_update
    if not store_data or 'deposit_analysis_rows' not in store_data:
        return dash.no_update
    df = pd.DataFrame(store_data.get('deposit_analysis_rows', []))
    heading = _make_report_heading('Debtors Deposit Analysis', store_data)
    return _send_csv_with_heading(df, 'debtors_deposit_analysis.csv', heading)
