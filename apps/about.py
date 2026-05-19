from dash import html
import dash_bootstrap_components as dbc

layout = html.Div([
    dbc.Container([
        dbc.Row([
            dbc.Col([
                html.H1([html.I(className="fas fa-info-circle me-2"), "About AIBES Analytics"]),
                html.P(
                    "AIBES Analytics is a customer debt and property performance dashboard built to help sales, collections, "
                    "and management teams make faster decisions from high-value data.",
                    className="lead text-muted"
                ),
                html.H4("How the system works"),
                html.P(
                    "AIBES Analytics connects to your database, loads customer, debtors, stand, project and ageing data, "
                    "and turns it into easy-to-read dashboards, reports, and chat-driven insights.",
                    className="text-muted"
                ),
                html.Ul([
                    html.Li([html.Strong("Data connection:"), " Securely connects to your configured database and keeps the session alive while you work."]),
                    html.Li([html.Strong("Smart dashboards:"), " Automatically calculates debt aging, high-risk exposure, sales progress, and project status."]),
                    html.Li([html.Strong("Debtors management:"), " Highlights overdue accounts and high-risk debtors so collections teams can act quickly."]),
                    html.Li([html.Strong("AI assistant:"), " Maintains your conversation while you move between pages, and helps you create reports from natural language queries."]),
                    html.Li([html.Strong("PDF exports:"), " Download reports and print any page as a PDF with a single click."]),
                ], className="mb-4"),
                html.H4("Why clients value AIBES Analytics"),
                html.Ul([
                    html.Li("A single source of truth for debt and collections performance."),
                    html.Li("Fast access to actionable insights with trend charts, ageing buckets, and risk signals."),
                    html.Li("Built-in reporting and data export for meetings and compliance."),
                    html.Li("A modern user experience with filters, charts, and chat-powered analytics.")
                ]),
                html.H4("Getting started"),
                html.Ol([
                    html.Li("Connect to your database using the database page."),
                    html.Li("Visit the Debtors page to review aging, highlight high-risk debtors, and export debtor reports."),
                    html.Li("Use the AI Assistant chat to ask for custom analysis and report generation."),
                ]),
            ], width=12)
        ], className="mt-4")
    ], fluid=True)
], style={"paddingTop": "20px", "paddingBottom": "40px"})
