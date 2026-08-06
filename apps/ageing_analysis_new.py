import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, callback, State, ctx, dash_table
from flask import session
from sqlalchemy import create_engine, text
import pandas as pd
import datetime
import builtins
import dash


# Helper: get DB engine from session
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
    dcc.Store(id='ageing-debtors-store', data=[]),
    dbc.Container([
        dbc.Row([
            dbc.Col([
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
                            ], width=12, md=4),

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
                            ], width=12, md=5),

                            dbc.Col([
                                dbc.Button([html.I(className='fas fa-sync-alt me-2'), 'Refresh'], id='ageing-new-refresh-btn', color='primary', className='w-100')
                            ], width=12, md=3)
                        ], className='g-3')
                    ])
                ], style={"minHeight": "400px"})
            ], className='shadow-sm mb-4')
        ]),

        dbc.Row([
            dbc.Col([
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
                        style_table={'overflowX': 'auto'},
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
                    html.Div(id='debtors-list-totals-container', className='mt-3')
                ], width=12)
            ])
    ], fluid=True)
])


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
        # Default start/end to full range
        start = min_due
        end = max_due
        return min_due, max_due, start, end
    except Exception as e:
        print(f"Error fetching due date range: {e}")
        return datetime.date(2000,1,1), datetime.datetime.now().date(), None, None


@callback(
    Output('debtors-list-table', 'data', allow_duplicate=True),
    Output('debtors-list-table', 'columns', allow_duplicate=True),
    Output('debtors-list-totals-container', 'children'),
    Input('ageing-new-refresh-btn', 'n_clicks'),
    Input('url', 'pathname'),
    State('ageing-debtors-due-range', 'start_date'),
    State('ageing-debtors-due-range', 'end_date'),
    State('ageing-new-project-dropdown', 'value'),
    prevent_initial_call=True
)
def refresh_debtors_list(n_clicks, pathname, start_date, end_date, project_value):
    if pathname is None or ('ageing_analysis' not in pathname):
        return dash.no_update, dash.no_update, dash.no_update

    engine = get_user_db_engine()
    if engine is None:
        return [], [], html.Div('No database connection available.', className='text-muted')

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
    if project_value and project_value != 'All':
        project_where = 'AND d.project_id = :proj_id'
        params['proj_id'] = project_value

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
            ca.stand_value,
            ROW_NUMBER() OVER (
                PARTITION BY d.customer_account_id, d.project_id
                ORDER BY d.due_date DESC
            ) AS rn
        FROM debtors d
        INNER JOIN projects p ON p.id = d.project_id
        INNER JOIN customer_accounts ca ON ca.account_number = d.property_number AND ca.deleted = 0
        WHERE d.due_date <= :end_date
          AND d.status != 'PAIDUP'
          AND d.debtors_balance != 0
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
        return [], [], html.Div('No data available for the selected range.', className='text-muted')

    if df is None or df.empty:
        return [], [], html.Div('No records found for the selected range.', className='text-muted')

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
    full_deposit_pending_instalments_count = int(df.loc[pending_instalments_mask, 'customer_account_id'].nunique()) if 'customer_account_id' in df.columns else 0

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

    ageing_totals_table = dbc.Table(
        [
            html.Thead(
                html.Tr([
                    html.Th('Category'),
                    html.Th('30'),
                    html.Th('60'),
                    html.Th('90'),
                    html.Th('120'),
                    html.Th('120+'),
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
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Th('120+'),
                    html.Td(str(instalment_bracket_counts.get('120+', 0)))
                ]),
                html.Tr([
                    html.Th('120'),
                    html.Td(str(instalment_bracket_counts.get('120', 0)))
                ]),
                html.Tr([
                    html.Th('90'),
                    html.Td(str(instalment_bracket_counts.get('90', 0)))
                ]),
                html.Tr([
                    html.Th('60'),
                    html.Td(str(instalment_bracket_counts.get('60', 0)))
                ]),
                html.Tr([
                    html.Th('30'),
                    html.Td(str(instalment_bracket_counts.get('30', 0)))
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
        else:
            net_debtors_on_deposits = 0
    except Exception:
        net_debtors_on_deposits = 0

    debtor_instalments_analysis_table = dbc.Table(
        [
            html.Thead(
                html.Tr([
                    html.Th('Analysis'),
                    html.Th('Count'),
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Th('Full Deposit Pending Instalments'),
                    html.Td(f"{full_deposit_pending_instalments_count:,}"),
                ]),
                html.Tr([
                    html.Th('Net Debtors on Instalments'),
                    html.Td(f"{net_debtors_on_instalments:,}"),
                ]),
                html.Tr([
                    html.Th('Net Debtors on Deposits'),
                    html.Td(f"{net_debtors_on_deposits:,}"),
                ])
            ])
        ],
        bordered=True,
        hover=True,
        responsive=True,
        size='sm',
        className='mb-3'
    )

    totals_card = dbc.Card([
        dbc.CardHeader(html.H6('Totals', className='mb-0')),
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
        dbc.CardHeader(html.H6('Debtor Instalments Analysis (Brackets)', className='mb-0')),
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

    # Debtors Deposit Analysis: compute using latest transaction per customer in selected period
    try:
        deposit_params = {'start_date': s_date, 'end_date': e_date}
        proj_where = ''
        if project_value and project_value != 'All':
            proj_where = 'AND t.project_id = :proj_id'
            deposit_params['proj_id'] = project_value

        sql_deposit = (
            "WITH ranked_transactions AS (\n"
            "    SELECT \n"
            "        t.*,\n"
            "        ROW_NUMBER() OVER (\n"
            "            PARTITION BY customer_account_id\n"
            "            ORDER BY transaction_date DESC\n"
            "        ) AS row_num\n"
            "    FROM transactions t\n"
            "    WHERE transaction_date >= :start_date\n"
            "      AND transaction_date <= :end_date\n"
            "      AND deleted = 0\n"
            "      AND posted = 0\n"
            "      AND transaction_type_id = 3\n"
            "      AND payment_category_id IN (3,4)\n"
        ) + ("      " + proj_where + "\n" if proj_where else "") + (
            ")\n"
            "SELECT \n"
            "    COUNT(*) AS count,\n"
            "    COUNT(*) AS Paid,\n"
            "    COALESCE(SUM(ca.stand_value), 0) AS value_of_invoice,\n"
            "    COALESCE(SUM(rt.amount), 0) AS amount\n"
            "FROM ranked_transactions rt\n"
            "LEFT JOIN customer_accounts ca\n"
            "    ON ca.id = rt.customer_account_id\n"
            "WHERE rt.row_num = 1;\n"
        )

        sql_new_part = (
            "WITH ranked_transactions AS (\n"
            "    SELECT \n"
            "        t.*,\n"
            "        ROW_NUMBER() OVER (\n"
            "            PARTITION BY customer_account_id\n"
            "            ORDER BY transaction_date DESC\n"
            "        ) AS row_num\n"
            "    FROM transactions t\n"
            "    WHERE transaction_date >= :start_date\n"
            "      AND transaction_date <= :end_date\n"
            "      AND deleted = 0\n"
            "      AND posted = 0\n"
            "      AND transaction_type_id = 3\n"
            "      AND payment_category_id = 2\n"
        ) + ("      " + proj_where + "\n" if proj_where else "") + (
            ")\n"
            "SELECT \n"
            "    COUNT(*) AS count,\n"
            "    COUNT(*) AS Paid,\n"
            "    COALESCE(SUM(ca.stand_value), 0) AS value_of_invoice,\n"
            "    COALESCE(SUM(rt.amount), 0) AS amount\n"
            "FROM ranked_transactions rt\n"
            "LEFT JOIN customer_accounts ca\n"
            "    ON ca.id = rt.customer_account_id\n"
            "WHERE rt.row_num = 1;\n"
        )

        try:
            with engine.connect() as conn:
                res_dep = conn.execute(text(sql_deposit), deposit_params)
                row_dep = res_dep.mappings().first()

            existing_count = int(row_dep['count']) if row_dep and 'count' in row_dep.keys() else 0
            existing_paid = int(row_dep['Paid']) if row_dep and 'Paid' in row_dep.keys() else 0
            value_of_invoice = float(row_dep['value_of_invoice']) if row_dep and 'value_of_invoice' in row_dep.keys() else 0.0
            amount_sum = float(row_dep['amount']) if row_dep and 'amount' in row_dep.keys() else 0.0

            res_new = conn.execute(text(sql_new_part), deposit_params)
            row_new = res_new.mappings().first()

            new_part_count = int(row_new['count']) if row_new and 'count' in row_new.keys() else 0
            new_part_paid = int(row_new['Paid']) if row_new and 'Paid' in row_new.keys() else 0
            new_part_value = float(row_new['value_of_invoice']) if row_new and 'value_of_invoice' in row_new.keys() else 0.0
            new_part_amount = float(row_new['amount']) if row_new and 'amount' in row_new.keys() else 0.0
        except Exception as e:
            print(f"Error fetching deposit analysis: {e}")
            existing_count = existing_paid = 0
            value_of_invoice = amount_sum = 0.0
            new_part_count = new_part_paid = 0
            new_part_value = new_part_amount = 0.0

    debtor_deposit_analysis_card = dbc.Card(
        children=[
            dbc.CardHeader(html.H6('DEBTORS DEPOSIT ANALYSIS', className='mb-0')),
            dbc.CardBody(
                children=[
                    dbc.Table(
                        children=[
                            html.Thead(html.Tr([html.Th('Analysis'), html.Th('Count'), html.Th('Paid'), html.Th('Value of Invoice'), html.Th('Amount')])),
                            html.Tbody(
                                children=[
                                    html.Tr([
                                        html.Th('Existing Deposit'),
                                        html.Td(f"{existing_count:,}"),
                                        html.Td(f"{existing_paid:,}"),
                                        html.Td(f"{value_of_invoice:,.2f}"),
                                        html.Td(f"{amount_sum:,.2f}")
                                    ]),
                                    html.Tr([
                                        html.Th('New Part Deposit'),
                                        html.Td(f"{new_part_count:,}"),
                                        html.Td(f"{new_part_paid:,}"),
                                        html.Td(f"{new_part_value:,.2f}"),
                                        html.Td(f"{new_part_amount:,.2f}")
                                    ])
                                ]
                            )
                        ],
                        bordered=True,
                        hover=True,
                        size='sm',
                        className='mb-0'
                    )
                ]
            )
        ],
        className='shadow-sm mb-4'
    )

    # Container to render the totals card first then the bracket card and deposit analysis card below it with spacing
    totals_container = html.Div([
        totals_card,
        html.Div(style={'height': '16px'}),
        debtor_instalments_bracket_card,
        html.Div(style={'height': '16px'}),
        debtor_deposit_analysis_card
    ])

    return data, columns, totals_container
