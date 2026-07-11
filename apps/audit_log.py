import dash_bootstrap_components as dbc
from dash import html, dcc, dash_table, Input, Output, State, callback
from apps.audit import fetch_audit_events
import dash

layout = html.Div([
    dbc.Container([
        dbc.Row([
            dbc.Col([
                html.H1([html.I(className="fas fa-clipboard-list me-2"), "Audit Logs"]),
                html.P(
                    "Review recent user activity and report access events captured by the audit system.",
                    className="lead text-muted"
                )
            ], width=12)
        ], className="mt-4 mb-3"),

        dbc.Row([
            dbc.Col([
                dbc.Button(
                    [html.I(className="fas fa-sync-alt me-2"), "Refresh Logs"],
                    id="audit-log-refresh-btn",
                    color="primary",
                    className="me-2"
                ),
                dbc.Input(
                    id="audit-log-search",
                    placeholder="Search by username, action, description, or source...",
                    type="text",
                    debounce=True,
                    style={"maxWidth": "500px"}
                )
            ], width=12)
        ], className="mb-3 align-items-center g-2"),

        dbc.Row([
            dbc.Col([
                dcc.Loading(
                    id="audit-log-loading",
                    type="default",
                    children=[
                        dash_table.DataTable(
                            id="audit-log-table",
                            columns=[
                                {"name": "Timestamp", "id": "created_at"},
                                {"name": "Username", "id": "username"},
                                {"name": "Action", "id": "action"},
                                {"name": "Description", "id": "description"},
                                {"name": "Source", "id": "source"},
                                {"name": "User ID", "id": "user_id"}
                            ],
                            data=[],
                            page_size=20,
                            sort_action="native",
                            filter_action="native",
                            row_selectable="single",
                            style_table={
                                "overflowX": "auto",
                                "minWidth": "100%"
                            },
                            style_header={
                                "backgroundColor": "#092f53",
                                "color": "white",
                                "fontWeight": "bold"
                            },
                            style_cell={
                                "textAlign": "left",
                                "padding": "8px",
                                "fontSize": "0.9rem",
                                "whiteSpace": "normal",
                                "height": "auto"
                            },
                            style_cell_conditional=[
                                {"if": {"column_id": "description"}, "width": "35%"},
                                {"if": {"column_id": "source"}, "width": "20%"},
                                {"if": {"column_id": "created_at"}, "width": "15%"},
                                {"if": {"column_id": "username"}, "width": "10%"},
                                {"if": {"column_id": "action"}, "width": "10%"},
                                {"if": {"column_id": "user_id"}, "width": "10%"}
                            ],
                        )
                    ]
                )
            ], width=12)
        ])
    ], fluid=True)
], style={"paddingTop": "20px", "paddingBottom": "40px"})


@callback(
    Output("audit-log-table", "data"),
    [Input("url", "pathname"), Input("audit-log-refresh-btn", "n_clicks")],
    [State("audit-log-search", "value")],
    prevent_initial_call=False
)
def load_audit_log_data(pathname, refresh_clicks, search_value):
    if pathname != '/apps/audit_log':
        return dash.no_update

    try:
        events = fetch_audit_events(limit=500)
        if search_value:
            query = search_value.strip().lower()
            events = [
                event for event in events
                if query in str(event.get('username', '')).lower()
                or query in str(event.get('action', '')).lower()
                or query in str(event.get('description', '')).lower()
                or query in str(event.get('source', '')).lower()
            ]
        return events
    except Exception as e:
        print(f"Error loading audit log events: {e}")
        return []
