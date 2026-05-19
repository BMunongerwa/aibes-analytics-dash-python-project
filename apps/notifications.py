import dash_bootstrap_components as dbc
from dash import html, dcc, Input, Output, State, callback, no_update, ALL, ctx
import json
from datetime import datetime
import uuid
import logging

logger = logging.getLogger(__name__)

# Notification types
NOTIFICATION_TYPES = {
    "success": {"color": "success", "icon": "fa-check-circle", "bg": "#d4edda"},
    "error": {"color": "danger", "icon": "fa-exclamation-circle", "bg": "#f8d7da"},
    "warning": {"color": "warning", "icon": "fa-exclamation-triangle", "bg": "#fff3cd"},
    "info": {"color": "info", "icon": "fa-info-circle", "bg": "#d1ecf1"},
}

def create_notification_badge():
    """Create notification bell icon for appbar"""
    return html.Div([
        dbc.Button([
            html.I(className="fas fa-bell"),
            html.Span(
                id="notification-badge",
                className="badge bg-danger ms-1",
                style={"display": "none"}
            )
        ], id="notification-bell-btn", color="link", className="text-dark position-relative",
           title="View Notifications", style={"fontSize": "1.2rem"}),
    ])

def create_notification_container():
    """Create the notification display container (bottom-right)"""
    return html.Div(
        id="notification-container",
        style={
            "position": "fixed",
            "bottom": "20px",
            "right": "20px",
            "zIndex": "2000",
            "maxWidth": "400px",
            "maxHeight": "80vh",
            "overflowY": "auto"
        }
    )

def create_notification_modal():
    """Create modal to view all notifications"""
    return dbc.Modal([
        dbc.ModalHeader(
            html.Div([
                html.I(className="fas fa-bell me-2"),
                "All Notifications"
            ]),
            close_button=True
        ),
        dbc.ModalBody([
            html.Div(id="notifications-list", children=[
                html.Div("No notifications", className="text-center text-muted py-5")
            ])
        ]),
        dbc.ModalFooter([
            dbc.Button("Clear All", id="clear-all-notifications-btn", color="danger", size="sm"),
            dbc.Button("Close", id="close-notifications-modal-btn", color="secondary", size="sm")
        ])
    ], id="notifications-modal", size="lg", scrollable=True)

def create_notification_toast(notification_data):
    """Create a single notification toast for bottom-right display"""
    notif_id = notification_data.get("id", str(uuid.uuid4()))
    notif_type = notification_data.get("type", "info")
    title = notification_data.get("title", "Notification")
    message = notification_data.get("message", "")
    timestamp = notification_data.get("timestamp", datetime.now().strftime("%H:%M:%S"))
    
    type_config = NOTIFICATION_TYPES.get(notif_type, NOTIFICATION_TYPES["info"])
    
    return dbc.Toast([
        dbc.ToastHeader([
            html.I(className=f"fas {type_config['icon']} me-2", style={"color": type_config["bg"]}),
            html.Span(title, className="fw-bold"),
        ], close_button=True),
        dbc.ToastBody(
            html.Div([
                html.P(message, className="mb-1"),
                html.Small(timestamp, className="text-muted")
            ])
        )
    ], id={"type": "notification-toast", "index": notif_id},
        className="mb-2",
        style={"minWidth": "300px"}
    )

def create_notification_item(notification_data):
    """Create a notification item for the modal list"""
    notif_type = notification_data.get("type", "info")
    title = notification_data.get("title", "Notification")
    message = notification_data.get("message", "")
    timestamp = notification_data.get("timestamp", datetime.now().strftime("%H:%M:%S"))
    page = notification_data.get("page", "Unknown")
    
    type_config = NOTIFICATION_TYPES.get(notif_type, NOTIFICATION_TYPES["info"])
    
    return dbc.Card([
        dbc.CardBody([
            html.Div([
                html.Div([
                    html.I(className=f"fas {type_config['icon']}", 
                           style={"color": type_config["bg"], "fontSize": "1.2rem"})
                ], className="me-3", style={"flex": "0 0 auto"}),
                html.Div([
                    html.Div([
                        html.Span(title, className="fw-bold"),
                        html.Span(page, className="badge bg-secondary ms-2", style={"fontSize": "0.75rem"})
                    ]),
                    html.P(message, className="mb-1 small text-muted"),
                    html.Small(timestamp, className="text-muted")
                ], style={"flex": "1"})
            ], className="d-flex")
        ])
    ], className="mb-2")

def add_notification(notification_store, title, message, notif_type="info", page="Dashboard"):
    """
    Add a notification to the store
    
    Args:
        notification_store: Current notification store data (list)
        title: Notification title
        message: Notification message
        notif_type: Type of notification (success, error, warning, info)
        page: Page where notification originated
    
    Returns:
        Updated notification store (list)
    """
    if notification_store is None:
        notification_store = []
    
    new_notification = {
        "id": str(uuid.uuid4()),
        "title": title,
        "message": message,
        "type": notif_type,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "page": page
    }
    
    notification_store.append(new_notification)
    return notification_store


def extract_alert_info(alert_children):
    """
    Extract title and message from dbc.Alert children
    Used to convert alerts from status divs into notifications
    
    Args:
        alert_children: Children content of the Alert component
    
    Returns:
        Tuple of (title, message)
    """
    try:
        if not alert_children:
            return None, None
        
        # If it's a string, return it as message
        if isinstance(alert_children, str):
            return "Alert", alert_children
        
        # If it's a list of components, extract text
        if isinstance(alert_children, list):
            text_parts = []
            for item in alert_children:
                if isinstance(item, str):
                    text_parts.append(item)
                elif hasattr(item, 'children'):
                    if isinstance(item.children, str):
                        text_parts.append(item.children)
                    elif isinstance(item.children, list):
                        for child in item.children:
                            if isinstance(child, str):
                                text_parts.append(child)
            message = " ".join(text_parts)
            return "Alert", message
        
        return None, None
    except Exception as e:
        logger.warning(f"Error extracting alert info: {e}")
        return None, None


def determine_notification_type_from_alert_color(color):
    """
    Determine notification type based on alert color
    
    Args:
        color: Alert color (success, danger, warning, info)
    
    Returns:
        Notification type string
    """
    color_map = {
        "success": "success",
        "danger": "error",
        "warning": "warning",
        "info": "info",
        "primary": "info"
    }
    return color_map.get(color, "info")


def create_notification_from_alert(alert_color, alert_message, page_name):
    """
    Convert an alert message into a notification
    
    Args:
        alert_color: Color of the alert (success, danger, warning, info)
        alert_message: Message content
        page_name: Name of the page generating the alert
    
    Returns:
        Notification dictionary or None if message is empty
    """
    if not alert_message or (isinstance(alert_message, str) and not alert_message.strip()):
        return None
    
    notif_type = determine_notification_type_from_alert_color(alert_color)
    
    # Map alert color to meaningful title
    title_map = {
        "success": "Success",
        "danger": "Error",
        "warning": "Warning",
        "info": "Information"
    }
    title = title_map.get(alert_color, "Notification")
    
    return {
        "id": str(uuid.uuid4()),
        "title": title,
        "message": alert_message if isinstance(alert_message, str) else str(alert_message),
        "type": notif_type,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "page": page_name
    }


# Hidden stores to capture alerts from other pages
def create_notification_stores():
    """Create hidden stores for capturing notifications from different pages"""
    return html.Div([
        # Store for central notification list
        dcc.Store(id="notifications-store", data=[]),
        
        # Stores for capturing alerts from settings page
        dcc.Store(id="settings-company-alert-capture"),
        dcc.Store(id="settings-email-alert-capture"),
        dcc.Store(id="settings-targets-alert-capture"),
        dcc.Store(id="settings-logo-alert-capture"),
        dcc.Store(id="admin-user-alert-capture"),
        dcc.Store(id="test-email-alert-capture"),
        
        # Stores for capturing alerts from reports page
        dcc.Store(id="reports-generate-alert-capture"),
        dcc.Store(id="reports-copy-link-alert-capture"),
        dcc.Store(id="reports-email-alert-capture"),
    ])


# Callback to capture and process alerts from settings page
@callback(
    Output("notifications-store", "data", allow_duplicate=True),
    [Input("settings-company-alert-capture", "data"),
     Input("settings-email-alert-capture", "data"),
     Input("settings-targets-alert-capture", "data"),
     Input("settings-logo-alert-capture", "data"),
     Input("admin-user-alert-capture", "data"),
     Input("test-email-alert-capture", "data")],
    State("notifications-store", "data"),
    prevent_initial_call=True
)
def capture_settings_alerts(company_alert, email_alert, targets_alert, logo_alert, admin_alert, test_email_alert, notifications_store):
    """
    Capture alerts from settings page and add to notifications
    """
    if notifications_store is None:
        notifications_store = []
    
    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None
    
    alert_data = {
        "settings-company-alert-capture": (company_alert, "Settings - Company"),
        "settings-email-alert-capture": (email_alert, "Settings - Email"),
        "settings-targets-alert-capture": (targets_alert, "Settings - Targets"),
        "settings-logo-alert-capture": (logo_alert, "Settings - Logo"),
        "admin-user-alert-capture": (admin_alert, "Settings - Admin"),
        "test-email-alert-capture": (test_email_alert, "Settings - Email Test"),
    }
    
    if triggered_id in alert_data:
        alert_content, page_name = alert_data[triggered_id]
        if alert_content:
            try:
                alert_info = json.loads(alert_content) if isinstance(alert_content, str) else alert_content
                if alert_info and alert_info.get("message"):
                    notification = {
                        "id": str(uuid.uuid4()),
                        "title": alert_info.get("title", "Alert"),
                        "message": alert_info.get("message", ""),
                        "type": alert_info.get("type", "info"),
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "page": page_name
                    }
                    notifications_store.append(notification)
            except Exception as e:
                logger.warning(f"Error processing settings alert: {e}")
    
    return notifications_store


# Callback to capture and process alerts from reports page
@callback(
    Output("notifications-store", "data", allow_duplicate=True),
    [Input("reports-generate-alert-capture", "data"),
     Input("reports-copy-link-alert-capture", "data"),
     Input("reports-email-alert-capture", "data")],
    State("notifications-store", "data"),
    prevent_initial_call=True
)
def capture_reports_alerts(generate_alert, copy_link_alert, email_alert, notifications_store):
    """
    Capture alerts from reports page and add to notifications
    """
    if notifications_store is None:
        notifications_store = []
    
    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None
    
    alert_data = {
        "reports-generate-alert-capture": (generate_alert, "Reports - Generate"),
        "reports-copy-link-alert-capture": (copy_link_alert, "Reports - Share Link"),
        "reports-email-alert-capture": (email_alert, "Reports - Email"),
    }
    
    if triggered_id in alert_data:
        alert_content, page_name = alert_data[triggered_id]
        if alert_content:
            try:
                alert_info = json.loads(alert_content) if isinstance(alert_content, str) else alert_content
                if alert_info and alert_info.get("message"):
                    notification = {
                        "id": str(uuid.uuid4()),
                        "title": alert_info.get("title", "Alert"),
                        "message": alert_info.get("message", ""),
                        "type": alert_info.get("type", "info"),
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "page": page_name
                    }
                    notifications_store.append(notification)
            except Exception as e:
                logger.warning(f"Error processing reports alert: {e}")
    
    return notifications_store
