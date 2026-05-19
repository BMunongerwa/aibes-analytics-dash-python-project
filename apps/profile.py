"""
User Profile Page - Allows users to update their profile information and picture
"""

import dash
from dash import dcc, html, callback, Input, Output, State, ctx, no_update
import dash_bootstrap_components as dbc
from flask import session
import base64
from io import BytesIO
from PIL import Image
from sqlalchemy import create_engine, text
import logging

from apps.auth import update_username, update_profile_picture, get_user_by_id, get_profile_picture

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

layout = html.Div([
    dbc.Container([
        html.H1([
            html.I(className="fas fa-user-circle me-3"),
            "My Profile"
        ], className="mb-4 mt-4"),
        
        dbc.Row([
            # Profile Picture Section
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader(html.H5([
                        html.I(className="fas fa-image me-2"),
                        "Profile Picture"
                    ])),
                    dbc.CardBody([
                        html.Div(id="profile-pic-preview", className="text-center mb-3", style={
                            "minHeight": "200px",
                            "display": "flex",
                            "alignItems": "center",
                            "justifyContent": "center",
                            "backgroundColor": "#f8f9fa",
                            "borderRadius": "8px",
                            "border": "2px dashed #dee2e6"
                        }),
                        
                        dcc.Upload(
                            id='profile-picture-upload',
                            children=html.Div([
                                html.I(className="fas fa-cloud-upload-alt", style={"fontSize": "2rem", "color": "#007bff"}),
                                html.P("Drag and drop or click to upload", className="mt-2 mb-0"),
                                html.Small("PNG, JPG, JPEG (Max 5MB)", className="text-muted")
                            ], className="text-center py-4"),
                            style={
                                'width': '100%',
                                'height': '100px',
                                'lineHeight': '120px',
                                'borderWidth': '2px',
                                'borderStyle': 'dashed',
                                'borderRadius': '5px',
                                'textAlign': 'center',
                                'cursor': 'pointer',
                                'backgroundColor': '#f8f9fa',
                                'marginBottom': '1rem',
                                'position': 'relative',
                                'zIndex': '1'
                            },
                            accept='.png,.jpg,.jpeg,image/png,image/jpeg',
                            multiple=False,
                            max_size=5 * 1024 * 1024  # 5MB
                        ),
                        
                        # Hidden div to track upload status
                        html.Div(id="upload-status", style={"display": "none"}),
                        
                        # Button container - separate from upload
                        html.Div([
                            dbc.Button([
                                html.I(className="fas fa-save me-2"),
                                "Save Picture"
                            ], id="save-picture-btn", color="primary", className="me-2", disabled=True, style={"position": "relative", "zIndex": "10"}),
                            
                            dbc.Button([
                                html.I(className="fas fa-trash me-2"),
                                "Remove"
                            ], id="remove-picture-btn", color="danger", disabled=True, style={"position": "relative", "zIndex": "10"})
                        ], style={"marginTop": "1rem", "marginBottom": "1rem", "position": "relative", "zIndex": "10"}),
                        
                        html.Div(id="picture-message", className="mt-3")
                    ])
                ], className="shadow-lg")
            ], md=4, className="mb-4"),
            
            # User Info Section
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader(html.H5([
                        html.I(className="fas fa-info-circle me-2"),
                        "Account Information"
                    ])),
                    dbc.CardBody([
                        # Username
                        html.Div([
                            dbc.Label("Username", className="fw-bold"),
                            html.Div([
                                dbc.Input(
                                    id="username-input",
                                    type="text",
                                    placeholder="Enter your username",
                                    className="me-2",
                                    style={"flex": "1"}
                                ),
                                dbc.Button([
                                    html.I(className="fas fa-edit")
                                ], id="edit-username-btn", color="secondary", size="sm", className="ms-2")
                            ], className="d-flex", style={"gap": "0.5rem"})
                        ], className="mb-3"),
                        
                        # Email (Read-only)
                        html.Div([
                            dbc.Label("Email Address", className="fw-bold"),
                            dbc.Input(
                                id="email-input",
                                type="email",
                                placeholder="Your email",
                                disabled=True,
                                className="text-muted"
                            )
                        ], className="mb-3"),
                        
                        # First Name
                        html.Div([
                            dbc.Label("First Name", className="fw-bold"),
                            dbc.Input(
                                id="firstname-input",
                                type="text",
                                placeholder="Enter your first name",
                                disabled=True
                            )
                        ], className="mb-3"),
                        
                        # Last Name
                        html.Div([
                            dbc.Label("Last Name", className="fw-bold"),
                            dbc.Input(
                                id="lastname-input",
                                type="text",
                                placeholder="Enter your last name",
                                disabled=True
                            )
                        ], className="mb-3"),
                        
                        # Save Button
                        dbc.Button([
                            html.I(className="fas fa-save me-2"),
                            "Save Changes"
                        ], id="save-username-btn", color="success", className="w-100", disabled=True),
                        
                        html.Div(id="username-message", className="mt-3")
                    ])
                ], className="shadow-lg")
            ], md=8, className="mb-4")
        ]),
        
        # Account Stats
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H6("Member Since", className="text-muted mb-2"),
                        html.H5(id="member-since", className="mb-0 fw-bold")
                    ], className="text-center")
                ], className="shadow")
            ], md=3, className="mb-4"),
            
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H6("Last Login", className="text-muted mb-2"),
                        html.H5(id="last-login", className="mb-0 fw-bold")
                    ], className="text-center")
                ], className="shadow")
            ], md=3, className="mb-4"),
            
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H6("Account Status", className="text-muted mb-2"),
                        html.H5(id="account-status", className="mb-0 fw-bold")
                    ], className="text-center")
                ], className="shadow")
            ], md=3, className="mb-4"),
            
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H6("Connection", className="text-muted mb-2"),
                        html.H5(id="connection-status", className="mb-0 fw-bold")
                    ], className="text-center")
                ], className="shadow")
            ], md=3, className="mb-4")
        ]),
        
    ], className="py-4")
], className="min-vh-100", style={"backgroundColor": "#f8f9fa"})


# Load profile data when page loads
@callback(
    [Output("username-input", "value"),
     Output("email-input", "value"),
     Output("firstname-input", "value"),
     Output("lastname-input", "value"),
     Output("member-since", "children"),
     Output("last-login", "children"),
     Output("account-status", "children")],
    Input("profile-picture-upload", "id"),  # Dummy input to trigger on page load
    prevent_initial_call=False
)
def load_profile_data(dummy_input):
    try:
        db_connection_string = session.get('db_connection_string')
        user_id = session.get('user_id')
        
        if not db_connection_string or not user_id:
            return ["", "", "", "", "N/A", "N/A", 
                    html.Span(["❌ Not Connected"], style={"color": "#dc3545"})]
        
        engine = create_engine(db_connection_string)
        
        # Get user data
        user_data = get_user_by_id(engine, user_id)
        if not user_data:
            return ["", "", "", "", "N/A", "N/A", "Error", "Error",
                    dbc.Alert("User not found", color="danger")]
        
        # Format dates
        member_since = user_data.get('created_at', 'N/A')
        if member_since and member_since != 'N/A':
            member_since = member_since.strftime('%B %d, %Y') if hasattr(member_since, 'strftime') else str(member_since)
        
        last_login = user_data.get('last_login', 'Never')
        if last_login and last_login != 'Never':
            last_login = last_login.strftime('%B %d, %Y %H:%M') if hasattr(last_login, 'strftime') else str(last_login)
        else:
            last_login = 'Never'
        
        account_status = html.Span([
            html.I(className="fas fa-check-circle text-success me-2"),
            "Active"
        ]) if user_data.get('is_active') else html.Span([
            html.I(className="fas fa-times-circle text-danger me-2"),
            "Inactive"
        ])
        
        engine.dispose()
        
        return [
            user_data.get('username', ''),
            user_data.get('email', ''),
            user_data.get('first_name', ''),
            user_data.get('last_name', ''),
            member_since,
            last_login,
            account_status
        ]
    
    except Exception as e:
        logger.error(f"Error loading profile data: {e}")
        return ["", "", "", "", "Error", "Error",
                html.Span(["❌ Error"], style={"color": "#dc3545"})]


# Load connection status and picture
@callback(
    [Output("connection-status", "children", allow_duplicate=True),
     Output("profile-pic-preview", "children", allow_duplicate=True)],
    Input("profile-picture-upload", "id"),
    prevent_initial_call=True
)
def load_connection_and_picture(dummy_input):
    try:
        db_connection_string = session.get('db_connection_string')
        user_id = session.get('user_id')
        
        if not db_connection_string or not user_id:
            picture_preview = html.Div([
                html.I(className="fas fa-user-circle", style={"fontSize": "100px", "color": "#ccc"})
            ], className="text-center")
            connection_status = html.Span([
                html.I(className="fas fa-times-circle text-danger me-2"),
                "Not Connected"
            ])
            return [connection_status, picture_preview]
        
        engine = create_engine(db_connection_string)
        
        # Get profile picture
        picture_data = get_profile_picture(engine, user_id)
        
        # Create picture preview
        if picture_data and picture_data['picture']:
            try:
                # Convert binary to base64
                b64_string = base64.b64encode(picture_data['picture']).decode()
                picture_preview = html.Img(
                    src=f"data:image/png;base64,{b64_string}",
                    style={"maxHeight": "200px", "maxWidth": "200px", "borderRadius": "10px"}
                )
            except:
                picture_preview = html.Div([
                    html.I(className="fas fa-user-circle", style={"fontSize": "100px", "color": "#ccc"})
                ], className="text-center")
        else:
            picture_preview = html.Div([
                html.I(className="fas fa-user-circle", style={"fontSize": "100px", "color": "#ccc"})
            ], className="text-center")
        
        connection_status = html.Span([
            html.I(className="fas fa-database text-success me-2"),
            "Connected"
        ])
        
        engine.dispose()
        
        return [connection_status, picture_preview]
    
    except Exception as e:
        logger.error(f"Error loading connection: {e}")
        picture_preview = html.Div([
            html.I(className="fas fa-user-circle", style={"fontSize": "100px", "color": "#ccc"})
        ], className="text-center")
        connection_status = html.Span([
            html.I(className="fas fa-exclamation-triangle text-danger me-2"),
            "Error"
        ])
        return [connection_status, picture_preview]


# Enable Save button when image is selected
@callback(
    Output("save-picture-btn", "disabled"),
    Input("profile-picture-upload", "contents"),
    prevent_initial_call=True
)
def enable_save_button(contents):
    logger.info(f"[ENABLE SAVE] Contents changed, enabling save button: {contents is not None}")
    if contents:
        return False
    return True


# Enable Remove button when image exists
@callback(
    Output("remove-picture-btn", "disabled"),
    [Input("profile-picture-upload", "contents"),
     Input("profile-pic-preview", "children")],
    prevent_initial_call=True
)
def enable_remove_button(contents, preview):
    logger.info(f"[ENABLE REMOVE] Checking if remove button should be enabled - contents: {contents is not None}, preview: {preview is not None}")
    # Enable if either we have uploaded content or preview shows an image
    if contents or (preview and preview != ""):
        return False
    return True


# Show picture preview on upload (does NOT save to database)
@callback(
    [Output("profile-pic-preview", "children", allow_duplicate=True),
     Output("picture-message", "children", allow_duplicate=True)],
    Input("profile-picture-upload", "contents"),
    State("profile-picture-upload", "filename"),
    prevent_initial_call=True
)
def handle_picture_preview(contents, filename):
    """
    Handle picture preview and validation.
    This callback ONLY shows a preview - it does NOT save to database.
    To save, user must click the Save Picture button.
    """
    logger.info(f"[PREVIEW] Image selected: {filename if contents else 'None'} - This is PREVIEW ONLY, not saving to database")
    
    if contents is not None:
        try:
            # Parse the uploaded content
            content_type, content_string = contents.split(',')
            decoded = base64.b64decode(content_string)
            
            logger.info(f"[PREVIEW] Validating image {filename}...")
            
            # Validate image
            try:
                img = Image.open(BytesIO(decoded))
                img.verify()
                logger.info(f"[PREVIEW] Image validation passed - format: {img.format}, size: {img.size}")
            except Exception as img_error:
                logger.warning(f"[PREVIEW] Image validation failed: {img_error}")
                return [None, dbc.Alert([
                    html.I(className="fas fa-exclamation-triangle me-2"),
                    "Invalid image file"
                ], color="danger")]
            
            # Create preview with the base64 data (NOT saving)
            preview = html.Img(
                src=contents,
                style={"maxHeight": "200px", "maxWidth": "200px", "borderRadius": "10px"}
            )
            
            status = dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                f"✓ Picture ready to save: {filename} (Click 'Save Picture' button to save to database)"
            ], color="info")
            
            logger.info(f"[PREVIEW] ✓ Preview ready for {filename} - waiting for save button click")
            
            return [preview, status]
            
        except Exception as e:
            logger.error(f"[PREVIEW] Error processing image: {e}", exc_info=True)
            return [None, dbc.Alert([
                html.I(className="fas fa-exclamation-triangle me-2"),
                f"Error processing image: {str(e)}"
            ], color="danger")]
    
    logger.info("[PREVIEW] No image content")
    return [None, ""]


# Save profile picture - ONLY triggered by button click
@callback(
    [Output("picture-message", "children"),
     Output("profile-picture-upload", "contents"),
     Output("profile-pic-preview", "children", allow_duplicate=True)],
    Input("save-picture-btn", "n_clicks"),
    State("profile-picture-upload", "contents"),
    State("profile-picture-upload", "filename"),
    prevent_initial_call=True
)
def save_profile_picture(n_clicks, contents, filename):
    """
    Save profile picture to database.
    Only triggered when save button is clicked (n_clicks changes).
    """
    logger.info(f"[SAVE PICTURE] Save callback triggered! n_clicks={n_clicks}, has_contents={contents is not None}, filename={filename}")
    
    # Validate that button was actually clicked (must have at least 1 click)
    if not n_clicks:
        logger.warning(f"[SAVE PICTURE] Button not clicked - n_clicks is None or 0")
        return [dbc.Alert("Please select an image and click Save Picture", color="info"), no_update, no_update]
    
    # Validate that content exists
    if not contents:
        logger.warning(f"[SAVE PICTURE] No image content to save")
        return [dbc.Alert("No picture selected. Please upload an image first.", color="warning"), no_update, no_update]
    
    # Validate filename exists
    if not filename:
        logger.warning("[SAVE PICTURE] Filename is required")
        return [dbc.Alert("Filename is required", color="warning"), no_update, no_update]
    
    # Validate file extension
    allowed_extensions = ('.png', '.jpg', '.jpeg')
    if not filename.lower().endswith(allowed_extensions):
        logger.warning(f"[SAVE PICTURE] Invalid file extension: {filename}")
        return [dbc.Alert("Only PNG, JPG, and JPEG files are allowed", color="warning"), no_update, no_update]
    
    try:
        db_connection_string = session.get('db_connection_string')
        user_id = session.get('user_id')
        
        logger.info(f"[SAVE PICTURE] Attempting to save profile picture for user: {user_id}, filename: {filename}")
        logger.info(f"[SAVE PICTURE] Has db_connection_string: {bool(db_connection_string)}, Has user_id: {bool(user_id)}")
        
        if not db_connection_string or not user_id:
            logger.error(f"[SAVE PICTURE] Database connection or user_id missing - conn: {bool(db_connection_string)}, user: {user_id}")
            return [dbc.Alert("Database connection required. Please log in again.", color="danger"), no_update, no_update]
        
        # Extract base64 content
        try:
            content_type, content_string = contents.split(',')
            logger.info(f"[SAVE PICTURE] Content type: {content_type}, Content string length: {len(content_string)}")
        except ValueError as e:
            logger.error(f"[SAVE PICTURE] Invalid base64 content format: {e}")
            return [dbc.Alert("Invalid image format", color="warning"), no_update, no_update]
        
        # Decode base64
        try:
            decoded = base64.b64decode(content_string)
            logger.info(f"[SAVE PICTURE] Decoded image size: {len(decoded)} bytes")
        except Exception as decode_error:
            logger.error(f"[SAVE PICTURE] Base64 decode error: {decode_error}")
            return [dbc.Alert("Error processing image data", color="warning"), no_update, no_update]
        
        # Open and validate image
        try:
            img = Image.open(BytesIO(decoded))
            logger.info(f"[SAVE PICTURE] Image opened successfully - format: {img.format}, size: {img.size}")
            
            # Verify image integrity
            img.verify()
            
            # Reopen after verify (verify closes the file)
            img = Image.open(BytesIO(decoded))
            
            # Resize if too large
            img.thumbnail((500, 500))
            logger.info(f"[SAVE PICTURE] Image resized to: {img.size}")
            
            # Convert to PNG
            png_buffer = BytesIO()
            img.save(png_buffer, format='PNG')
            picture_bytes = png_buffer.getvalue()
            logger.info(f"[SAVE PICTURE] PNG buffer size: {len(picture_bytes)} bytes")
            
        except Exception as img_error:
            logger.error(f"[SAVE PICTURE] Image processing error: {img_error}", exc_info=True)
            return [dbc.Alert(f"Invalid image file: {str(img_error)}", color="warning"), no_update, no_update]
        
        # Update database
        try:
            logger.info(f"[SAVE PICTURE] Creating database engine...")
            engine = create_engine(db_connection_string)
            logger.info(f"[SAVE PICTURE] Calling update_profile_picture with {len(picture_bytes)} bytes...")
            result = update_profile_picture(engine, user_id, picture_bytes, filename)
            engine.dispose()
            logger.info(f"[SAVE PICTURE] Database update result: {result}")
        except Exception as db_error:
            logger.error(f"[SAVE PICTURE] Database error: {db_error}", exc_info=True)
            return [dbc.Alert(f"Database error: {str(db_error)}", color="danger"), no_update, no_update]
        
        # Check if update was successful
        if result.get('success'):
            logger.info(f"[SAVE PICTURE] ✓ Profile picture saved successfully for user {user_id}")
            # Show the saved image in preview
            preview_img = html.Img(
                src=contents,
                style={"maxHeight": "200px", "maxWidth": "200px", "borderRadius": "10px"}
            )
            success_msg = dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                "✓ Profile picture saved to database successfully!"
            ], color="success", dismissable=True)
            logger.info("[SAVE PICTURE] Returning success response")
            return [success_msg, no_update, preview_img]
        else:
            error_msg = result.get('message', 'Unknown error occurred')
            logger.error(f"[SAVE PICTURE] ✗ Database update failed: {error_msg}")
            return [dbc.Alert(f"Failed to save: {error_msg}", color="danger"), no_update, no_update]
    
    except Exception as e:
        logger.error(f"[SAVE PICTURE] ✗ Unexpected error: {e}", exc_info=True)
        return [dbc.Alert(f"Error saving picture: {str(e)}", color="danger"), no_update, no_update]


# Remove profile picture
@callback(
    Output("picture-message", "children", allow_duplicate=True),
    Input("remove-picture-btn", "n_clicks"),
    prevent_initial_call=True
)
def remove_profile_picture(n_clicks):
    logger.info(f"[REMOVE PICTURE] Remove button clicked! n_clicks={n_clicks}")
    
    if not n_clicks:
        logger.warning("[REMOVE PICTURE] Button not clicked")
        return ""
    
    try:
        db_connection_string = session.get('db_connection_string')
        user_id = session.get('user_id')
        
        logger.info(f"[REMOVE PICTURE] Attempting to remove picture for user: {user_id}")
        
        if not db_connection_string or not user_id:
            logger.error("[REMOVE PICTURE] Database connection or user_id missing")
            return dbc.Alert("Database connection required", color="danger")
        
        engine = create_engine(db_connection_string)
        result = update_profile_picture(engine, user_id, None, None)
        engine.dispose()
        
        logger.info(f"[REMOVE PICTURE] Remove result: {result}")
        
        if result['success']:
            logger.info(f"[REMOVE PICTURE] ✓ Profile picture removed successfully for user {user_id}")
            return dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                "✓ Profile picture removed successfully!"
            ], color="success", dismissable=True)
        else:
            logger.error(f"[REMOVE PICTURE] ✗ Remove failed: {result['message']}")
            return dbc.Alert(result['message'], color="danger")
    
    except Exception as e:
        logger.error(f"[REMOVE PICTURE] ✗ Error removing picture: {e}", exc_info=True)
        return dbc.Alert(f"Error removing picture: {str(e)}", color="danger")


# Enable username save button
@callback(
    Output("save-username-btn", "disabled"),
    Input("username-input", "value"),
    prevent_initial_call=True
)
def enable_username_save(username):
    if username and username.strip():
        return False
    return True


# Save username changes
@callback(
    Output("username-message", "children"),
    Input("save-username-btn", "n_clicks"),
    State("username-input", "value"),
    prevent_initial_call=True
)
def save_username(n_clicks, new_username):
    if not n_clicks or not new_username:
        return dbc.Alert("Enter a username", color="warning")
    
    try:
        db_connection_string = session.get('db_connection_string')
        user_id = session.get('user_id')
        
        if not db_connection_string or not user_id:
            return dbc.Alert("Database connection required", color="danger")
        
        engine = create_engine(db_connection_string)
        result = update_username(engine, user_id, new_username.strip())
        engine.dispose()
        
        if result['success']:
            # Update session with new username
            user_data = session.get('user_data', {})
            user_data['username'] = new_username.strip()
            session['user_data'] = user_data
            
            return dbc.Alert([
                html.I(className="fas fa-check-circle me-2"),
                "Username updated successfully!"
            ], color="success")
        else:
            return dbc.Alert(result['message'], color="danger")
    
    except Exception as e:
        logger.error(f"Error saving username: {e}")
        return dbc.Alert(f"Error saving username: {str(e)}", color="danger")
