import pandas as pd
from dash import callback, Input, Output, State

# Callbacks to generate CSV downloads for LEENGATE tables
@callback(
    Output("leengate-spitzkop-csv-download", "data"),
    Input("leengate-spitzkop-csv-btn", "n_clicks"),
    State("leengate-spitzkop-table", "data"),
    prevent_initial_call=True
)
def leengate_spitzkop_csv(n_clicks, table_data):
    if not n_clicks or not table_data:
        return None
    try:
        df = pd.DataFrame(table_data)
        return dict(content=df.to_csv(index=False), filename="leengate_spitzkop.csv")
    except Exception as e:
        print(f"Error creating Spitzkop CSV: {e}")
        return None


@callback(
    Output("leengate-stapleford-csv-download", "data"),
    Input("leengate-stapleford-csv-btn", "n_clicks"),
    State("leengate-stapleford-table", "data"),
    prevent_initial_call=True
)
def leengate_stapleford_csv(n_clicks, table_data):
    if not n_clicks or not table_data:
        return None
    try:
        df = pd.DataFrame(table_data)
        return dict(content=df.to_csv(index=False), filename="leengate_stapleford.csv")
    except Exception as e:
        print(f"Error creating Stapleford CSV: {e}")
        return None
