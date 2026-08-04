import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, State, ctx
from dash.dependencies import ALL
from flask import session
from sqlalchemy import create_engine, text
import pandas as pd
import plotly.graph_objs as go
import datetime
import calendar
import dash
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


# Page layout
layout = html.Div([
    dcc.Store(id='ageing-analysis-store', data=[]),
    dcc.Download(id='ageing-download'),
    dbc.Container([
        dbc.Collapse([
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            dbc.Row([
                                dbc.Col([
                                    html.Small([html.I(className="fas fa-building me-1"), "Project"], className="text-muted mb-1 d-block fw-bold"),
                                    dcc.Dropdown(
                                        id='ageing-project-dropdown',
                                        options=[{'label': 'All', 'value': 'All'}],
                                        value='All',
                                        clearable=False,
                                        className='modern-dropdown'
                                    )
                                ], width=12, md=3),

                            dbc.Col([
                                html.Small([html.I(className="fas fa-layer-group me-1"), "Phase Grouping"], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id='ageing-phase-dropdown',
                                    options=[
                                        {'label': 'Class Category', 'value': 'class_category'},
                                        {'label': 'General Plan', 'value': 'general_plan'}
                                    ],
                                    value='class_category',
                                    clearable=False,
                                    className='modern-dropdown'
                                )
                            ], width=12, md=3),

                            dbc.Col([
                                html.Small([html.I(className="fas fa-calendar-alt me-1"), "Period Type"], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id='ageing-period-type',
                                    options=[
                                        {'label': 'Yearly', 'value': 'Yearly'},
                                        {'label': 'Monthly', 'value': 'Monthly'},
                                        {'label': 'Weekly', 'value': 'Weekly'}
                                    ],
                                    value='Monthly',
                                    clearable=False,
                                    className='modern-dropdown'
                                )
                            ], width=12, md=2),

                            dbc.Col([
                                html.Small([html.I(className="fas fa-calendar me-1"), "Year"], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id='ageing-year-dropdown',
                                    options=[{'label': str(y), 'value': y} for y in range(datetime.datetime.now().year, datetime.datetime.now().year - 6, -1)],
                                    value=datetime.datetime.now().year,
                                    clearable=False,
                                    className='modern-dropdown'
                                )
                            ], width=12, md=2),

                            dbc.Col([
                                html.Small([html.I(className="fas fa-calendar-week me-1"), "Month"], className="text-muted mb-1 d-block fw-bold"),
                                dcc.Dropdown(
                                    id='ageing-month-dropdown',
                                    options=[{'label': 'All', 'value': 'All'}] + [
                                        {'label': m, 'value': i} for i, m in enumerate([
                                            'January', 'February', 'March', 'April', 'May', 'June',
                                            'July', 'August', 'September', 'October', 'November', 'December'
                                        ], start=1)
                                    ],
                                    value='All',
                                    clearable=False,
                                    className='modern-dropdown'
                                )
                            ], width=12, md=2),

                            # Week range picker for Weekly period type - allows user to set start and end of the week
                            dbc.Col([
                                html.Small([html.I(className="fas fa-calendar-day me-1"), "Week Range"], className="text-muted mb-1 d-block fw-bold"),
                                dcc.DatePickerRange(
                                    id='ageing-week-range',
                                    start_date=None,
                                    end_date=None,
                                    min_date_allowed=datetime.datetime(2000,1,1),
                                    max_date_allowed=datetime.datetime.now(),
                                    display_format='YYYY-MM-DD',
                                    clearable=True
                                )
                            ], id='ageing-week-range-col', width=12, md=6, style={'display': 'none'}),

                            dbc.Col([
                                dbc.Button([html.I(className='fas fa-sync-alt me-2'), 'Refresh'], id='ageing-refresh-btn', color='primary', className='w-100')
                            ], width=12, md=2)
                        ], className='g-3')
                    ])
                ], className='shadow-sm mb-4', style={'minWidth': '920px', 'overflow': 'visible', "minHeight": "450px"})
            ], width=12)
        ])
        ], id='ageing-filter-collapse', is_open=False),

        dbc.Row([
            dbc.Col([
                dcc.Loading(id='ageing-loading', children=[dcc.Graph(id='ageing-bracket-graph', figure={})])
            ], width=12)
        ]),

        dbc.Row([
            dbc.Col([
                dcc.Loading(id='ageing-title-loading', children=[dcc.Graph(id='ageing-title-distribution-graph', figure={})])
            ], width=12, lg=6),
            dbc.Col([
                dcc.Loading(id='ageing-amount-loading', children=[dcc.Graph(id='ageing-amount-distribution-graph', figure={})])
            ], width=12, lg=6)
        ]),

        dbc.Row([
            dbc.Col([
                html.Div(id='ageing-tables-container')
            ], width=12)
        ])
    ], fluid=True)
], style={"paddingTop": "20px", "paddingBottom": "40px"})


@callback(
    Output('ageing-project-dropdown', 'options'),
    Output('ageing-project-dropdown', 'value'),
    Input('url', 'pathname')
)
def populate_project_options(pathname):
    if pathname != '/apps/ageing_analysis':
        return dash.no_update, dash.no_update

    engine = get_user_db_engine()
    try:
        options = cache_utils.get_project_options(session.get('user_id'), engine)
        value = options[0]['value'] if options and len(options) > 0 else 'All'
        return options, value
    except Exception as e:
        print(f"Error loading project options: {e}")
        return [{'label': 'All', 'value': 'All'}], 'All'


@callback(
    Output('ageing-week-range-col', 'style'),
    Input('ageing-period-type', 'value')
)
def toggle_week_range(period_type):
    try:
        if period_type == 'Weekly':
            return {'display': 'block'}
        return {'display': 'none'}
    except Exception:
        return {'display': 'none'}


@callback(
    Output('ageing-week-range', 'start_date'),
    Output('ageing-week-range', 'end_date'),
    Input('ageing-period-type', 'value'),
    Input('ageing-year-dropdown', 'value'),
    Input('ageing-month-dropdown', 'value'),
    State('ageing-week-range', 'start_date'),
    State('ageing-week-range', 'end_date')
)
def set_week_defaults(period_type, year_value, month_value, cur_start, cur_end):
    """Set default start/end for the week picker based on selected month/year when Weekly is selected.
    Do not override if the user already set both start and end.
    """
    try:
        if period_type != 'Weekly':
            return dash.no_update, dash.no_update

        # If both dates already set by user, don't override
        if cur_start and cur_end:
            return dash.no_update, dash.no_update

        # Use selected month & year when available
        if year_value and month_value and month_value != 'All':
            y = int(year_value)
            m = int(month_value)
            last_day = calendar.monthrange(y, m)[1]
            start = f"{y}-{m:02d}-01"
            end = f"{y}-{m:02d}-{last_day:02d}"
            return start, end

        # If only year selected, default to full year
        if year_value:
            y = int(year_value)
            return f"{y}-01-01", f"{y}-12-31"

        # Fallback to last 7 days if nothing else is selected
        end_dt = datetime.datetime.now()
        start_dt = end_dt - datetime.timedelta(days=7)
        return start_dt.strftime('%Y-%m-%d'), end_dt.strftime('%Y-%m-%d')
    except Exception:
        return dash.no_update, dash.no_update


@callback(
    Output('ageing-bracket-graph', 'figure'),
    Output('ageing-title-distribution-graph', 'figure'),
    Output('ageing-amount-distribution-graph', 'figure'),
    Output('ageing-tables-container', 'children'),
    Output('ageing-analysis-store', 'data'),
    Input('ageing-refresh-btn', 'n_clicks'),
    State('ageing-project-dropdown', 'value'),
    State('ageing-phase-dropdown', 'value'),
    State('ageing-period-type', 'value'),
    State('ageing-year-dropdown', 'value'),
    State('ageing-month-dropdown', 'value'),
    State('ageing-week-range', 'start_date'),
    State('ageing-week-range', 'end_date'),
    State('url', 'pathname'),
    prevent_initial_call=False
)
def refresh_ageing(n_clicks, project_value, phase_grouping, period_type, year_value, month_value, week_start, week_end, pathname):
    if pathname != '/apps/ageing_analysis':
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

    engine = get_user_db_engine()
    if engine is None:
        fig = go.Figure()
        title_fig = go.Figure()
        amount_fig = go.Figure()
        return fig, title_fig, amount_fig, [], []

    project_filter_sql = ""
    params = {}
    if project_value and project_value != 'All':
        project_filter_sql = "WHERE p.name = :project_name OR aa.project_id = :project_name"
        params['project_name'] = project_value

    sql = f"""
    SELECT
        aa.customer_account_id,
        aa.title,
        COALESCE(p.name, aa.project_id) AS project_name,
        aa.bal_120_plus,
        aa.bal_120,
        aa.bal_90,
        aa.bal_60,
        aa.bal_30,
        aa.due_date,
        aa.deposit_balance,
        aa.debtors_balance,
        aa.amount_due,
        ca.contract_start_date,
        ca.stand_value
    FROM ageing_analyses aa
    LEFT JOIN Projects p ON p.id = aa.project_id
    LEFT JOIN customer_accounts ca ON ca.id = aa.customer_account_id
    {project_filter_sql}
    """

    try:
        df = cache_utils.cached_read_sql(session.get('user_id'), engine, text(sql), params=params)
    except Exception:
        try:
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, sql)
        except Exception as ex:
            print(f"Error fetching ageing_analyses: {ex}")
            fig = go.Figure()
            title_fig = go.Figure()
            amount_fig = go.Figure()
            return fig, title_fig, amount_fig, [], []

    if df is None or df.empty:
        fig = go.Figure()
        title_fig = go.Figure()
        amount_fig = go.Figure()
        return fig, title_fig, amount_fig, [], []

    bracket_cols = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']
    for c in bracket_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)
        else:
            df[c] = 0

    if 'amount_due' in df.columns:
        df['amount_due'] = pd.to_numeric(df['amount_due'], errors='coerce').fillna(0)
    if 'deposit_balance' in df.columns:
        df['deposit_balance'] = pd.to_numeric(df['deposit_balance'], errors='coerce').fillna(0)
    if 'debtors_balance' in df.columns:
        df['debtors_balance'] = pd.to_numeric(df['debtors_balance'], errors='coerce').fillna(0)
    if 'stand_value' in df.columns:
        df['stand_value'] = pd.to_numeric(df['stand_value'], errors='coerce').fillna(0)
    if 'contract_start_date' in df.columns:
        df['contract_start_date'] = pd.to_datetime(df['contract_start_date'], errors='coerce')

    try:
        if 'due_date' in df.columns:
            df['due_date'] = pd.to_datetime(df['due_date'], errors='coerce')

        if 'due_date' in df.columns and period_type in ('Yearly', 'Monthly'):
            if period_type == 'Yearly' and year_value:
                df = df[df['due_date'].dt.year == int(year_value)]
            elif period_type == 'Monthly' and year_value:
                if month_value and month_value != 'All':
                    df = df[(df['due_date'].dt.year == int(year_value)) & (df['due_date'].dt.month == int(month_value))]
                else:
                    df = df[df['due_date'].dt.year == int(year_value)]
    except Exception:
        pass

    bracket_order = ['bal_120_plus', 'bal_120', 'bal_90', 'bal_60', 'bal_30']

    def pick_largest_bracket(row):
        for b in bracket_order:
            try:
                if row.get(b, 0) and float(row.get(b, 0)) > 0:
                    return b
            except Exception:
                continue
        return None

    df['largest_bracket'] = df.apply(pick_largest_bracket, axis=1)
    df = df[df['largest_bracket'].notnull() & df['title'].notnull()]
    df['title_norm'] = df['title'].astype(str).str.strip().str.title()
    df['title_norm'] = df['title_norm'].replace({'Instalment': 'Instalments'})
    df = df[df['title_norm'].isin(['Deposit', 'Instalments'])]

    priority_map = {b: i for i, b in enumerate(bracket_order)}
    df['bracket_priority'] = df['largest_bracket'].map(priority_map).fillna(999)
    df_sorted = df.sort_values(['customer_account_id', 'title_norm', 'bracket_priority'])
    df_unique = df_sorted.drop_duplicates(subset=['customer_account_id', 'title_norm'], keep='first')

    title_counts = df_unique['title_norm'].value_counts().reindex(['Deposit', 'Instalments'], fill_value=0)
    title_fig = go.Figure(
        data=[go.Pie(
            labels=title_counts.index.tolist(),
            values=title_counts.values.tolist(),
            hole=0.4,
            marker=dict(colors=['#2b7cff', '#ff7f0e'])
        )]
    )
    title_fig.update_layout(
        title='Deposit vs Instalments Customer Distribution',
        legend_title='Title'
    )

    bracket_labels = {
        'bal_120_plus': '>120 days',
        'bal_120': '90-120 days',
        'bal_90': '61-90 days',
        'bal_60': '31-60 days',
        'bal_30': '0-30 days'
    }
    bracket_amounts = df_unique.groupby('largest_bracket')['amount_due'].sum().reindex(bracket_order, fill_value=0)
    amount_fig = go.Figure(
        data=[go.Bar(
            x=[bracket_labels[b] for b in bracket_order],
            y=bracket_amounts.tolist(),
            marker_color='#2b7cff'
        )]
    )
    amount_fig.update_layout(
        title='Outstanding Amount by Ageing Bracket',
        xaxis_title='Ageing Bracket',
        yaxis_title='Total Amount Due'
    )

    try:
        # Build date filter for transactions based on selected period
        trans_params = {}
        date_filter = ""
        try:
            if period_type == 'Yearly' and year_value:
                y = int(year_value)
                date_filter = "AND DATE(transaction_date) BETWEEN :trans_start AND :trans_end"
                trans_params['trans_start'] = f"{y}-01-01"
                trans_params['trans_end'] = f"{y}-12-31"
            elif period_type == 'Monthly' and year_value:
                y = int(year_value)
                if month_value and month_value != 'All':
                    m = int(month_value)
                    last_day = calendar.monthrange(y, m)[1]
                    date_filter = "AND DATE(transaction_date) BETWEEN :trans_start AND :trans_end"
                    trans_params['trans_start'] = f"{y}-{m:02d}-01"
                    trans_params['trans_end'] = f"{y}-{m:02d}-{last_day}"
                else:
                    # whole year when month is 'All'
                    date_filter = "AND DATE(transaction_date) BETWEEN :trans_start AND :trans_end"
                    trans_params['trans_start'] = f"{y}-01-01"
                    trans_params['trans_end'] = f"{y}-12-31"
            elif period_type == 'Weekly':
                # If Weekly, allow user-specified start/end via ageing-week-range; if provided use them, else default to last 7 days
                try:
                    if week_start and week_end:
                        # week_start and week_end are ISO date strings (YYYY-MM-DD)
                        start_dt = datetime.datetime.fromisoformat(week_start)
                        end_dt = datetime.datetime.fromisoformat(week_end)
                        # Ensure start is not after end
                        if start_dt > end_dt:
                            start_dt, end_dt = end_dt, start_dt
                    else:
                        end_dt = datetime.datetime.now()
                        start_dt = end_dt - datetime.timedelta(days=7)
                    date_filter = "AND DATE(transaction_date) BETWEEN :trans_start AND :trans_end"
                    trans_params['trans_start'] = start_dt.strftime('%Y-%m-%d')
                    trans_params['trans_end'] = end_dt.strftime('%Y-%m-%d')
                except Exception:
                    end_dt = datetime.datetime.now()
                    start_dt = end_dt - datetime.timedelta(days=7)
                    date_filter = "AND DATE(transaction_date) BETWEEN :trans_start AND :trans_end"
                    trans_params['trans_start'] = start_dt.strftime('%Y-%m-%d')
                    trans_params['trans_end'] = end_dt.strftime('%Y-%m-%d')
        except Exception:
            date_filter = ""
            trans_params = {}

        trans_sql = f"""
        SELECT
            customer_account_id,
            SUM(amount) AS amount_received
        FROM transactions
        WHERE transaction_type_id = 2
          AND deleted = 0
          AND suspense = 1
          AND posted = 0
          AND payment_title_id = 2
          {date_filter}
        GROUP BY customer_account_id
        """

        trans_df = cache_utils.cached_read_sql(session.get('user_id'), engine, text(trans_sql), params=trans_params)
    except Exception:
        trans_df = None

    paid_customers = set()
    paid_amount_by_customer = {}
    if trans_df is not None and not trans_df.empty:
        trans_df['customer_account_id'] = trans_df['customer_account_id'].astype(str)
        paid_customers = set(trans_df['customer_account_id'].dropna().unique())
        if 'amount_received' in trans_df.columns:
            paid_amount_by_customer = trans_df.set_index('customer_account_id')['amount_received'].to_dict()
        else:
            paid_amount_by_customer = {cid: 0.0 for cid in paid_customers}

    deposit_summary_df = pd.DataFrame()
    try:
        start_date = trans_params.get('trans_start')
        end_date = trans_params.get('trans_end')
        if start_date and end_date:
            deposit_summary_query = f"""
            WITH filtered_transactions AS (
                SELECT
                    t.project_id,
                    t.customer_account_id,
                    COUNT(*) AS transaction_count
                FROM transactions t
                WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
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
                WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
                  AND t.deleted = 0
                  AND t.posted = 0
                  AND t.suspense = 1
                  AND t.payment_title_id = 1
                  AND t.transaction_type_id = 3
            ),
            existing_deposit_accounts AS (
                SELECT t.project_id, t.customer_account_id
                FROM transactions t
                WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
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
                WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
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
                WHERE CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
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
                    COALESCE(SUM(ca.stand_value), 0) AS existing_deposit_value_of_invoice
                FROM existing_deposit_accounts e
                LEFT JOIN customer_accounts ca ON ca.id = e.customer_account_id
                GROUP BY e.project_id
            ),
            existing_deposit_paid_summary AS (
                SELECT
                    e.project_id,
                    COUNT(DISTINCT e.customer_account_id) AS existing_deposit_paid_customers,
                    COALESCE(SUM(t.amount), 0) AS existing_deposit_amount
                FROM existing_deposit_accounts e
                INNER JOIN paid_deposit_transactions p
                    ON p.project_id = e.project_id
                   AND p.customer_account_id = e.customer_account_id
                INNER JOIN transactions t
                    ON t.project_id = p.project_id
                   AND t.customer_account_id = p.customer_account_id
                   AND CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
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
                    COALESCE(SUM(ca.stand_value), 0) AS new_part_deposit_value_of_invoice
                FROM new_part_deposit_accounts np
                LEFT JOIN customer_accounts ca ON ca.id = np.customer_account_id
                GROUP BY np.project_id
            ),
            new_part_deposit_paid_summary AS (
                SELECT
                    np.project_id,
                    COUNT(DISTINCT np.customer_account_id) AS new_part_deposit_paid_customers,
                    COALESCE(SUM(t.amount), 0) AS new_part_deposit_amount
                FROM new_part_deposit_accounts np
                INNER JOIN paid_deposit_transactions p
                    ON p.project_id = np.project_id
                   AND p.customer_account_id = np.customer_account_id
                INNER JOIN transactions t
                    ON t.project_id = p.project_id
                   AND t.customer_account_id = p.customer_account_id
                   AND CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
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
                    COALESCE(SUM(ca.stand_value), 0) AS new_full_deposit_value_of_invoice
                FROM new_full_deposit_accounts nf
                LEFT JOIN customer_accounts ca ON ca.id = nf.customer_account_id
                GROUP BY nf.project_id
            ),
            new_full_deposit_paid_summary AS (
                SELECT
                    nf.project_id,
                    COUNT(DISTINCT nf.customer_account_id) AS new_full_deposit_paid_customers,
                    COALESCE(SUM(t.amount), 0) AS new_full_deposit_amount
                FROM new_full_deposit_accounts nf
                INNER JOIN paid_deposit_transactions p
                    ON p.project_id = nf.project_id
                   AND p.customer_account_id = nf.customer_account_id
                INNER JOIN transactions t
                    ON t.project_id = p.project_id
                   AND t.customer_account_id = p.customer_account_id
                   AND CAST(t.transaction_date AS DATE) BETWEEN '{start_date}' AND '{end_date}'
                   AND t.deleted = 0
                   AND t.posted = 0
                   AND t.suspense = 1
                   AND t.payment_title_id = 1
                   AND t.transaction_type_id = 3
                GROUP BY nf.project_id
            )
            SELECT
                COALESCE(p.name, CAST(p.id AS CHAR)) AS project_name,
                CAST(p.id AS CHAR) AS project_id,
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
                COALESCE(nfp.new_full_deposit_amount, 0) AS new_full_deposit_amount
            FROM projects p
            LEFT JOIN existing_deposit_summary ed ON ed.project_id = p.id
            LEFT JOIN existing_deposit_paid_summary ep ON ep.project_id = p.id
            LEFT JOIN new_part_deposit_summary np ON np.project_id = p.id
            LEFT JOIN new_part_deposit_paid_summary npp ON npp.project_id = p.id
            LEFT JOIN new_full_deposit_summary nf ON nf.project_id = p.id
            LEFT JOIN new_full_deposit_paid_summary nfp ON nfp.project_id = p.id
            ORDER BY COALESCE(p.name, CAST(p.id AS CHAR))
            """
            deposit_summary_df = cache_utils.cached_read_sql(session.get('user_id'), engine, text(deposit_summary_query))
    except Exception as ex:
        print(f"Error fetching ageing deposit summary: {ex}")
        deposit_summary_df = pd.DataFrame()

    if not deposit_summary_df.empty:
        deposit_summary_df['project_name'] = deposit_summary_df['project_name'].astype(str).str.strip()
        deposit_summary_df['project_id'] = deposit_summary_df['project_id'].astype(str).str.strip()
        deposit_summary_df['existing_deposit_count'] = pd.to_numeric(deposit_summary_df['existing_deposit_count'], errors='coerce').fillna(0).astype(int)
        deposit_summary_df['existing_deposit_paid_customers'] = pd.to_numeric(deposit_summary_df['existing_deposit_paid_customers'], errors='coerce').fillna(0).astype(int)
        deposit_summary_df['existing_deposit_value_of_invoice'] = pd.to_numeric(deposit_summary_df['existing_deposit_value_of_invoice'], errors='coerce').fillna(0.0)
        deposit_summary_df['existing_deposit_amount'] = pd.to_numeric(deposit_summary_df['existing_deposit_amount'], errors='coerce').fillna(0.0)
        deposit_summary_df['new_part_deposit_count'] = pd.to_numeric(deposit_summary_df['new_part_deposit_count'], errors='coerce').fillna(0).astype(int)
        deposit_summary_df['new_part_deposit_paid_customers'] = pd.to_numeric(deposit_summary_df['new_part_deposit_paid_customers'], errors='coerce').fillna(0).astype(int)
        deposit_summary_df['new_part_deposit_value_of_invoice'] = pd.to_numeric(deposit_summary_df['new_part_deposit_value_of_invoice'], errors='coerce').fillna(0.0)
        deposit_summary_df['new_part_deposit_amount'] = pd.to_numeric(deposit_summary_df['new_part_deposit_amount'], errors='coerce').fillna(0.0)
        deposit_summary_df['new_full_deposit_count'] = pd.to_numeric(deposit_summary_df['new_full_deposit_count'], errors='coerce').fillna(0).astype(int)
        deposit_summary_df['new_full_deposit_paid_customers'] = pd.to_numeric(deposit_summary_df['new_full_deposit_paid_customers'], errors='coerce').fillna(0).astype(int)
        deposit_summary_df['new_full_deposit_value_of_invoice'] = pd.to_numeric(deposit_summary_df['new_full_deposit_value_of_invoice'], errors='coerce').fillna(0.0)
        deposit_summary_df['new_full_deposit_amount'] = pd.to_numeric(deposit_summary_df['new_full_deposit_amount'], errors='coerce').fillna(0.0)

    all_brackets = bracket_order
    titles = ['Deposit', 'Instalments']
    counts_for_chart = {t: [0] * len(all_brackets) for t in titles}
    for t in titles:
        for i, b in enumerate(all_brackets):
            match = df_unique[(df_unique['title_norm'] == t) & (df_unique['largest_bracket'] == b)]
            cnt = int(match['customer_account_id'].nunique()) if not match.empty else 0
            counts_for_chart[t][i] = cnt

    fig = go.Figure()
    fig.add_trace(go.Bar(name='Deposit', x=['120+', '120', '90', '60', '30'], y=counts_for_chart['Deposit'], marker_color='#2b7cff'))
    fig.add_trace(go.Bar(name='Instalments', x=['120+', '120', '90', '60', '30'], y=counts_for_chart['Instalments'], marker_color='#ff7f0e'))
    fig.update_layout(
        barmode='group',
        title='Clients by Ageing Bracket (largest bracket only)',
        xaxis_title='Ageing Bracket',
        yaxis_title='Number of Clients',
        legend_title='Title'
    )

    display_brackets = [
        ('bal_30', '0-30 days'),
        ('bal_60', '31-60 days'),
        ('bal_90', '61-90 days'),
        ('bal_120', '90-120 days'),
        ('bal_120_plus', '>120 days')
    ]

    projects = df_unique['project_name'].fillna('Unknown').astype(str).unique().tolist()
    if not projects:
        projects = ['Unknown']

    totals_table_cols = [label for _, label in display_brackets] + ['Total']
    totals_blocks = {}
    store_entries = []
    for title in titles:
        sub_all = df_unique[df_unique['title_norm'] == title]
        counts_all = []
        sums_all = []
        for col, _ in display_brackets:
            counts_all.append(int(sub_all[sub_all['largest_bracket'] == col]['customer_account_id'].nunique()) if not sub_all.empty else 0)
            sums_all.append(float(sub_all.loc[sub_all['largest_bracket'] == col, col].sum()) if not sub_all.empty else 0.0)
        total_count = sum(counts_all)
        total_sum = sum(sums_all)
        percents_all = [(s / total_sum) * 100 if total_sum > 0 else 0.0 for s in sums_all]

        totals_blocks[title] = dbc.Table([
            html.Thead(html.Tr([html.Th('')] + [html.Th(c) for c in totals_table_cols])),
            html.Tbody([
                html.Tr([html.Td('Customer Count')] + [html.Td(c) for c in counts_all] + [html.Td(total_count)]),
                html.Tr([html.Td('Sum of Balances')] + [html.Td(f"{s:,.2f}") for s in sums_all] + [html.Td(f"{total_sum:,.2f}")]),
                html.Tr([html.Td('Percentage (%)')] + [html.Td(f"{p:.1f}%") for p in percents_all] + [html.Td('100.0%' if total_sum > 0 else '0.0%')])
            ])
        ], bordered=True, striped=True, hover=False, responsive=True)

        store_entries.append({
            'Project': 'ALL',
            'Title': title,
            'Metric': 'Customer Count',
            **{label: counts_all[i] for i, (_, label) in enumerate(display_brackets)},
            'Total': total_count
        })
        store_entries.append({
            'Project': 'ALL',
            'Title': title,
            'Metric': 'Sum of Balances',
            **{label: sums_all[i] for i, (_, label) in enumerate(display_brackets)},
            'Total': total_sum
        })
        store_entries.append({
            'Project': 'ALL',
            'Title': title,
            'Metric': 'Percentage',
            **{label: percents_all[i] for i, (_, label) in enumerate(display_brackets)},
            'Total': 100.0 if total_sum > 0 else 0.0
        })

    totals_card = dbc.Card([
        dbc.CardHeader(html.Div([
            html.H5("Totals (All Projects)", className='mb-0 d-inline'),
            dbc.Button([html.I(className='fas fa-file-csv me-2'), 'Download CSV'], id='ageing-download-global', color='secondary', size='sm', className='float-end')
        ])),
        dbc.CardBody([
            dbc.Row([
                dbc.Col([html.H6('Deposit'), totals_blocks['Deposit']], width=12, md=6),
                dbc.Col([html.H6('Instalments'), totals_blocks['Instalments']], width=12, md=6)
            ])
        ])
    ], className='mb-4')

    tables_children = [totals_card]

    for proj in projects:
        proj_display = str(proj).strip()
        summary_blocks = {}
        for title in titles:
            sub = df_unique[(df_unique['project_name'].fillna('Unknown').astype(str) == proj_display) & (df_unique['title_norm'] == title)]
            counts = []
            sums = []
            for col, _ in display_brackets:
                counts.append(int(sub[sub['largest_bracket'] == col]['customer_account_id'].nunique()) if not sub.empty else 0)
                sums.append(float(sub.loc[sub['largest_bracket'] == col, col].sum()) if not sub.empty else 0.0)
            total_count = sum(counts)
            total_sum = sum(sums)
            percents = [(s / total_sum) * 100 if total_sum > 0 else 0.0 for s in sums]

            summary_blocks[title] = dbc.Table([
                html.Thead(html.Tr([html.Th('')] + [html.Th(c) for c in totals_table_cols])),
                html.Tbody([
                    html.Tr([html.Td('Customer Count')] + [html.Td(c) for c in counts] + [html.Td(total_count)]),
                    html.Tr([html.Td('Sum of Balances')] + [html.Td(f"{s:,.2f}") for s in sums] + [html.Td(f"{total_sum:,.2f}")]),
                    html.Tr([html.Td('Percentage (%)')] + [html.Td(f"{p:.1f}%") for p in percents] + [html.Td('100.0%' if total_sum > 0 else '0.0%')])
                ])
            ], bordered=True, striped=True, hover=False, responsive=True)

            store_entries.append({
                'Project': proj_display,
                'Title': title,
                'Metric': 'Customer Count',
                **{label: counts[i] for i, (_, label) in enumerate(display_brackets)},
                'Total': total_count
            })
            store_entries.append({
                'Project': proj_display,
                'Title': title,
                'Metric': 'Sum of Balances',
                **{label: sums[i] for i, (_, label) in enumerate(display_brackets)},
                'Total': total_sum
            })
            store_entries.append({
                'Project': proj_display,
                'Title': title,
                'Metric': 'Percentage',
                **{label: percents[i] for i, (_, label) in enumerate(display_brackets)},
                'Total': 100.0 if total_sum > 0 else 0.0
            })

        project_summary_card = dbc.Card([
            dbc.CardHeader(html.Div([
                html.H5(f"Project: {proj_display}", className='mb-0 d-inline'),
                dbc.Button([html.I(className='fas fa-file-csv me-2'), 'Download CSV'], id={'type': 'download-project-btn', 'project': proj_display}, color='secondary', size='sm', className='float-end')
            ])),
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([html.H6('Deposit'), summary_blocks['Deposit']], width=12, md=6),
                    dbc.Col([html.H6('Instalments'), summary_blocks['Instalments']], width=12, md=6)
                ])
            ])
        ], className='mb-4')

        detail_rows = [
            ('Total Debtors 31-120Days', ['bal_60', 'bal_90', 'bal_120']),
            ('>120 Days', ['bal_120_plus']),
            ('91-120 Days', ['bal_120']),
            ('61-90 Days', ['bal_90']),
            ('31-60 Days', ['bal_60']),
            ('0-31 Days', ['bal_30'])
        ]
        detail_columns = ['Count', 'Paid', 'Previous Balance', 'Amount Outstanding', 'Amount Received']
        detail_blocks = {}

        # Build only Detailed Instalments (remove Detailed Deposits)
        for title in ['Instalments']:
            sub = df_unique[(df_unique['project_name'].fillna('Unknown').astype(str) == proj_display) & (df_unique['title_norm'] == title)]
            detail_table_rows = []
            for label, bucket_cols in detail_rows:
                mask = sub['largest_bracket'].isin(bucket_cols)
                cust_ids = sub.loc[mask, 'customer_account_id'].dropna().astype(str).unique().tolist()
                count_val = len(cust_ids)
                paid_val = len([cid for cid in cust_ids if cid in paid_customers])
                if 'amount_due' in sub.columns:
                    previous_balance_val = float(sub.loc[mask, 'amount_due'].sum()) if not sub.loc[mask].empty else 0.0
                else:
                    previous_balance_val = 0.0

                if 'amount_due' in sub.columns:
                    amount_outstanding_val = float(sub.loc[mask, 'amount_due'].sum()) if not sub.loc[mask].empty else 0.0
                else:
                    amount_outstanding_val = 0.0

                amount_received_val = sum(paid_amount_by_customer.get(cid, 0.0) for cid in cust_ids)

                detail_table_rows.append(
                    html.Tr([
                        html.Th(label),
                        html.Td(count_val),
                        html.Td(paid_val),
                        html.Td(f"{previous_balance_val:,.2f}"),
                        html.Td(f"{amount_outstanding_val:,.2f}"),
                        html.Td(f"{amount_received_val:,.2f}")
                    ])
                )

            detail_blocks[title] = dbc.Table([
                html.Thead(html.Tr([html.Th('')] + [html.Th(c) for c in detail_columns])),
                html.Tbody(detail_table_rows)
            ], bordered=True, striped=True, hover=False, responsive=True)

        project_detail_card = dbc.Card([
            dbc.CardHeader(html.H5(f"Detailed Project Summary: {proj_display}", className='mb-0')),
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([html.H6('Detailed Instalments'), detail_blocks['Instalments']], width=12)
                ])
            ])
        ], className='mb-4')

        proj_sub = df_unique[df_unique['project_name'].fillna('Unknown').astype(str) == proj_display]
        breakdown_rows = [
            ('Full deposits pending Instalments', lambda d: (
                (d['deposit_balance'] == 0) &
                (d['title_norm'] == 'Instalments') &
                (d['due_date'] < d['contract_start_date'])
            )),
            ('Net Debtors on Instalments', lambda d: (
                (d['deposit_balance'] == 0) &
                (d['debtors_balance'] != 0) &
                (d['title_norm'] == 'Instalments')
            )),
            ('Net Debtors On Deposit', lambda d: (
                (d['deposit_balance'] > 0) &
                (d['debtors_balance'] != 0) &
                (d['title_norm'] == 'Deposit')
            )),
            (f"{proj_display} Net Debtors", lambda d: (
                (d['debtors_balance'] > 0) &
                (d['title_norm'] == 'Instalments')
            ))
        ]
        breakdown_table_rows = []
        for label, condition in breakdown_rows:
            if proj_sub.empty:
                count_val = 0
                amount_outstanding_val = 0.0
            else:
                # Special handling for Full deposits pending Instalments: use debtors entries for the selected period,
                # if multiple entries exist for the same customer in the selected period, keep the one with the latest due_date.
                if label == 'Full deposits pending Instalments':
                    df_period = proj_sub.copy()
                    # Apply period filtering by due_date to match the selected period (Yearly/Monthly/Weekly)
                    try:
                        if 'due_date' in df_period.columns:
                            if period_type == 'Yearly' and year_value:
                                df_period = df_period[df_period['due_date'].dt.year == int(year_value)]
                            elif period_type == 'Monthly' and year_value:
                                if month_value and month_value != 'All':
                                    df_period = df_period[(df_period['due_date'].dt.year == int(year_value)) & (df_period['due_date'].dt.month == int(month_value))]
                                else:
                                    df_period = df_period[df_period['due_date'].dt.year == int(year_value)]
                            elif period_type == 'Weekly' and week_start and week_end:
                                start_dt = pd.to_datetime(week_start)
                                end_dt = pd.to_datetime(week_end)
                                df_period = df_period[(df_period['due_date'] >= start_dt) & (df_period['due_date'] <= end_dt)]
                    except Exception:
                        # If anything goes wrong with date filtering, fall back to original proj_sub
                        df_period = proj_sub.copy()

                    # Focus only on Instalments title
                    df_period = df_period[df_period['title_norm'] == 'Instalments']

                    if df_period.empty:
                        count_val = 0
                        amount_outstanding_val = 0.0
                    else:
                        # For each customer_account_id pick the entry with the latest due_date
                        if 'due_date' in df_period.columns:
                            df_sorted = df_period.sort_values(['customer_account_id', 'due_date'], ascending=[True, False])
                        else:
                            # If no due_date, fall back to existing ordering
                            df_sorted = df_period
                        df_selected = df_sorted.drop_duplicates(subset=['customer_account_id'], keep='first')

                        # Condition: deposit_balance == 0 and due_date < contract_start_date
                        if 'due_date' in df_selected.columns:
                            mask_selected = (df_selected['deposit_balance'] == 0) & (df_selected['due_date'] < df_selected['contract_start_date'])
                        else:
                            mask_selected = (df_selected['deposit_balance'] == 0) & (df_selected['due_date'] < df_selected['contract_start_date']) if 'due_date' in df_selected.columns and 'contract_start_date' in df_selected.columns else (df_selected['deposit_balance'] == 0)

                        count_val = int(df_selected.loc[mask_selected, 'customer_account_id'].nunique()) if not df_selected.loc[mask_selected].empty else 0
                        amount_outstanding_val = float(df_selected.loc[mask_selected, 'amount_due'].sum()) if 'amount_due' in df_selected.columns and not df_selected.loc[mask_selected].empty else 0.0
                else:
                    mask = condition(proj_sub)
                    count_val = int(proj_sub.loc[mask, 'customer_account_id'].nunique()) if not proj_sub.loc[mask].empty else 0
                    amount_outstanding_val = float(proj_sub.loc[mask, 'amount_due'].sum()) if 'amount_due' in proj_sub.columns and not proj_sub.loc[mask].empty else 0.0

            breakdown_table_rows.append(html.Tr([
                html.Th(label),
                html.Td(count_val),
                html.Td(0),
                html.Td(f"{amount_outstanding_val:,.2f}"),
                html.Td(0),
                html.Td(0)
            ]))

        debtors_breakdown_card = dbc.Card([
            dbc.CardHeader(html.H5(f"Debtors Breakdown: {proj_display}", className='mb-0')),
            dbc.CardBody([
                dbc.Table([
                    html.Thead(html.Tr([html.Th('')] + [html.Th(col) for col in ['Count', 'Paid', 'Amount Outstanding', 'Previous Outstanding', 'Amount Received']])),
                    html.Tbody(breakdown_table_rows)
                ], bordered=True, striped=True, hover=False, responsive=True)
            ])
        ], className='mb-4')

        # DEBTOR DEPOSIT ANALYSIS table
        project_stats = {
            'Existing Deposits': {'count': 0, 'paid': 0, 'invoice': 0.0, 'outstanding': 0.0},
            'New Part Deposits': {'count': 0, 'paid': 0, 'invoice': 0.0, 'outstanding': 0.0},
            'New Full Deposits': {'count': 0, 'paid': 0, 'invoice': 0.0, 'outstanding': 0.0}
        }

        if not deposit_summary_df.empty:
            normalized_project_name = proj_display.strip().lower()
            summary_row = deposit_summary_df[deposit_summary_df['project_name'].str.strip().str.lower() == normalized_project_name]
            if summary_row.empty:
                summary_row = deposit_summary_df[deposit_summary_df['project_id'] == proj_display]

            if not summary_row.empty:
                row = summary_row.iloc[0]
                project_stats['Existing Deposits'] = {
                    'count': int(row.get('existing_deposit_count', 0)),
                    'paid': int(row.get('existing_deposit_paid_customers', 0)),
                    'invoice': float(row.get('existing_deposit_value_of_invoice', 0.0)),
                    'outstanding': float(row.get('existing_deposit_amount', 0.0))
                }
                project_stats['New Part Deposits'] = {
                    'count': int(row.get('new_part_deposit_count', 0)),
                    'paid': int(row.get('new_part_deposit_paid_customers', 0)),
                    'invoice': float(row.get('new_part_deposit_value_of_invoice', 0.0)),
                    'outstanding': float(row.get('new_part_deposit_amount', 0.0))
                }
                project_stats['New Full Deposits'] = {
                    'count': int(row.get('new_full_deposit_count', 0)),
                    'paid': int(row.get('new_full_deposit_paid_customers', 0)),
                    'invoice': float(row.get('new_full_deposit_value_of_invoice', 0.0)),
                    'outstanding': float(row.get('new_full_deposit_amount', 0.0))
                }

        deposit_analysis_rows = [
            ('Existing Deposits', project_stats['Existing Deposits']),
            ('New Part Deposits', project_stats['New Part Deposits']),
            ('New Full Deposits', project_stats['New Full Deposits'])
        ]

        deposit_analysis_table_rows = []
        totals = {'count': 0, 'paid': 0, 'invoice': 0.0, 'outstanding': 0.0}

        for label, stats in deposit_analysis_rows:
            count_val = stats['count']
            paid_val = stats['paid']
            invoice_val = stats['invoice']
            outstanding_val = stats['outstanding']

            totals['count'] += count_val
            totals['paid'] += paid_val
            totals['invoice'] += invoice_val
            totals['outstanding'] += outstanding_val

            deposit_analysis_table_rows.append(html.Tr([
                html.Th(label),
                html.Td(count_val),
                html.Td(paid_val),
                html.Td(f"{invoice_val:,.2f}"),
                html.Td(f"{outstanding_val:,.2f}")
            ]))

        deposit_analysis_table_rows.append(html.Tr([
            html.Th('Total'),
            html.Th(totals['count']),
            html.Th(totals['paid']),
            html.Th(f"{totals['invoice']:,.2f}"),
            html.Th(f"{totals['outstanding']:,.2f}")
        ]))

        debtor_deposit_analysis_card = dbc.Card([
            dbc.CardHeader(html.H5(f"DEBTOR DEPOSIT ANALYSIS: {proj_display}", className='mb-0')),
            dbc.CardBody([
                dbc.Table([
                    html.Thead(html.Tr([html.Th('')] + [html.Th(col) for col in ['Count', 'Paid', 'Value of Invoice', 'Total Outstanding']])),
                    html.Tbody(deposit_analysis_table_rows)
                ], bordered=True, striped=True, hover=False, responsive=True)
            ])
        ], className='mb-4')

        tables_children.append(project_summary_card)
        tables_children.append(project_detail_card)
        tables_children.append(debtors_breakdown_card)
        tables_children.append(debtor_deposit_analysis_card)

    return fig, title_fig, amount_fig, tables_children, store_entries


@callback(
    Output('ageing-filter-collapse', 'is_open'),
    Input('filter-toggle-store', 'data'),
    State('ageing-filter-collapse', 'is_open'),
    prevent_initial_call=True
)
def toggle_ageing_filter_collapse(filter_data, is_open):
    if not filter_data:
        return is_open
    return not is_open


@callback(
    Output('ageing-download', 'data'),
    [
        Input('ageing-download-global', 'n_clicks'),
        Input({'type': 'download-project-btn', 'project': ALL}, 'n_clicks')
    ],
    [State('ageing-analysis-store', 'data')],
    prevent_initial_call=True
)
def handle_download(global_click, project_clicks, store_data):
    triggered = ctx.triggered_id
    if not triggered:
        return dash.no_update

    if not store_data:
        return dash.no_update
    df = pd.DataFrame(store_data)

    if triggered == 'ageing-download-global':
        if not global_click:
            return dash.no_update
        return dcc.send_data_frame(df.to_csv, 'ageing_analysis_all.csv', index=False)

    if isinstance(triggered, dict) and triggered.get('type') == 'download-project-btn':
        if not project_clicks or not any(project_clicks):
            return dash.no_update
        proj = triggered.get('project')
        proj_df = df[df['Project'] == proj]
        if proj_df.empty:
            return dash.no_update
        safe_name = str(proj).replace(' ', '_')
        return dcc.send_data_frame(proj_df.to_csv, f'ageing_analysis_{safe_name}.csv', index=False)

    return dash.no_update
