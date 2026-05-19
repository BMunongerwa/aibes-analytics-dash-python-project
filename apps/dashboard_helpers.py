import pandas as pd
import numpy as np
import datetime
from flask import session
from sqlalchemy import create_engine
import base64
import logging

# Set up logging
logger = logging.getLogger(__name__)

# Function to get user-specific database engine
def get_user_db_engine():
    """Get user-specific database engine connection"""
    if 'db_connection_string' in session and session['db_connection_string']:
        try:
            engine = create_engine(session['db_connection_string'])
            return engine
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            return None
    return None

# Helper function to convert common terms to dates
def parse_date_term(term):
    """Convert common terms like 'today', 'yesterday' to actual dates"""
    if not term:
        return datetime.date.today().strftime('%Y-%m-%d')
        
    term = term.lower().strip()
    today = datetime.date.today()
    
    if term == 'today':
        return today.strftime('%Y-%m-%d')
    elif term == 'yesterday':
        return (today - datetime.timedelta(days=1)).strftime('%Y-%m-%d')
    elif term == 'this week':
        start_of_week = today - datetime.timedelta(days=today.weekday())
        return start_of_week.strftime('%Y-%m-%d')
    elif term == 'last week':
        start_of_last_week = today - datetime.timedelta(days=today.weekday() + 7)
        return start_of_last_week.strftime('%Y-%m-%d')
    elif term == 'this month':
        return today.replace(day=1).strftime('%Y-%m-%d')
    elif term == 'last month':
        first_day_current_month = today.replace(day=1)
        last_month = first_day_current_month - datetime.timedelta(days=1)
        return last_month.replace(day=1).strftime('%Y-%m-%d')
    else:
        cleaned_term = term.replace('period', '').replace('from', '').replace('to', '').strip()
        try:
            # Try standard date formats
            for fmt in ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y%m%d']:
                try:
                    parsed_date = datetime.datetime.strptime(cleaned_term, fmt).date()
                    return parsed_date.strftime('%Y-%m-%d')
                except ValueError:
                    continue
            return cleaned_term
        except ValueError:
            return cleaned_term

# Function to create forecast data
def create_forecast(df_monthly, months_ahead=3):
    """Create forecast data using ML or simple averaging"""
    try:
        # Try to import ML libraries
        try:
            from sklearn.linear_model import LinearRegression
            ML_AVAILABLE = True
        except ImportError:
            ML_AVAILABLE = False
        
        if df_monthly.empty or len(df_monthly) < 2:
            return pd.DataFrame(columns=['month', 'total_stands_sold', 'type'])
        
        if ML_AVAILABLE:
            df_monthly = df_monthly.sort_values('month')
            X = np.array(df_monthly['month']).reshape(-1, 1)
            y = df_monthly['total_stands_sold'].values
            
            if len(y) < 2 or np.all(y == 0):
                return simple_forecast(df_monthly, months_ahead)
            
            model = LinearRegression()
            model.fit(X, y)
            
            last_month = df_monthly['month'].max()
            future_months = [last_month + i for i in range(1, months_ahead + 1)]
            future_X = np.array(future_months).reshape(-1, 1)
            predictions = model.predict(future_X)
            predictions = np.maximum(predictions, 0)
            
            forecast_df = pd.DataFrame({
                'month': future_months,
                'total_stands_sold': predictions,
                'type': 'forecast'
            })
        else:
            return simple_forecast(df_monthly, months_ahead)
            
        df_monthly['type'] = 'actual'
        result_df = pd.concat([df_monthly[['month', 'total_stands_sold', 'type']], forecast_df], ignore_index=True)
        return result_df
    except Exception as e:
        logger.error(f"Forecast error: {e}")
        return simple_forecast(df_monthly, months_ahead)

def simple_forecast(df_monthly, months_ahead=3):
    """Create simple forecast using moving average"""
    if df_monthly.empty:
        return pd.DataFrame(columns=['month', 'total_stands_sold', 'type'])
    
    df_monthly = df_monthly.sort_values('month')
    recent_data = df_monthly['total_stands_sold'].tail(min(3, len(df_monthly)))
    avg_value = recent_data.mean() if not recent_data.empty else 0
    
    last_month = df_monthly['month'].max()
    
    forecast_data = []
    for i in range(1, months_ahead + 1):
        forecast_data.append({
            'month': last_month + i,
            'total_stands_sold': max(0, avg_value),
            'type': 'forecast'
        })
    
    df_monthly['type'] = 'actual'
    result_df = pd.concat([df_monthly[['month', 'total_stands_sold', 'type']], 
                          pd.DataFrame(forecast_data)], ignore_index=True)
    return result_df

# Function to create download link for CSV
def parse_contents(df):
    """Convert dataframe to CSV download link"""
    if df is None or df.empty:
        return None
    
    try:
        csv_string = df.to_csv(index=False, encoding='utf-8')
        csv_bytes = csv_string.encode('utf-8')
        b64 = base64.b64encode(csv_bytes).decode()
        href = f"data:text/csv;base64,{b64}"
        return href
    except Exception as e:
        logger.error(f"Error creating CSV: {e}")
        return None

# Function to create simple YoY indicator
def create_simple_yoy_indicator(change_percent, previous_value, current_value, period_text):
    """Create a financial dashboard style YoY indicator with trend line and arrow"""
    from dash import html
    
    # Handle edge cases
    if previous_value == 0:
        if current_value == 0:
            return html.Div([
                html.Div([
                    html.I(className="fas fa-minus me-1", style={"color": "#6c757d", "fontSize": "8px"}),
                ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
                html.Span("No change", className="small", style={"color": "#6c757d", "marginLeft": "8px"})
            ], className="d-flex align-items-center justify-content-center")
        else:
            # For infinite growth, show upward arrow
            return html.Div([
                html.Div([
                    html.I(className="fas fa-arrow-trend-up me-1", style={"color": "#0def42", "fontSize": "25px"}),
                ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
                html.Span(f"+∞% (Prev: 0)", className="small", style={"color": "#0def42", "marginLeft": "30px"})
            ], className="d-flex align-items-center justify-content-center")
    
    # Normal case
    if change_percent > 0:
        # Positive growth - green up arrow
        return html.Div([
            html.Div([
                html.I(className="fas fa-arrow-trend-up me-1", style={"color": "#0def42", "fontSize": "25px"}),
            ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
            html.Span(f"+{change_percent:.1f}% (Prev: {previous_value:,.0f})", 
                     className="small", style={"color": "#0def42", "marginLeft": "30px"})
        ], className="d-flex align-items-center justify-content-center")
    elif change_percent < 0:
        # Negative growth - red down arrow
        return html.Div([
            html.Div([
                html.I(className="fas fa-arrow-trend-down me-1", style={"color": "#ed081f", "fontSize": "25px"}),
            ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
            html.Span(f"{change_percent:.1f}% (Prev: {previous_value:,.0f})", 
                     className="small", style={"color": "#ed081f", "marginLeft": "30px"})
        ], className="d-flex align-items-center justify-content-center")
    else:
        # No change - gray horizontal arrow
        return html.Div([
            html.Div([
                html.I(className="fas fa-minus me-1", style={"color": "#6c757d", "fontSize": "12px"}),
            ], style={"display": "inline-block", "width": "20px", "textAlign": "center"}),
            html.Span("0% (No change)", className="small", style={"color": "#6c757d", "marginLeft": "8px"})
        ], className="d-flex align-items-center justify-content-center")

# Function to suggest visualizations based on data structure
def suggest_visualization(df):
    """Generate visualization suggestions based on data structure"""
    if df.empty:
        return []
    
    suggestions = []
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
    
    # Handle single column dataframes
    if len(df.columns) == 1:
        col = df.columns[0]
        if col in numeric_cols:
            suggestions.append({
                "type": "line",
                "title": f"Trend of {col}",
                "x": df.index,
                "y": col
            })
            suggestions.append({
                "type": "bar",
                "title": f"Bar Chart of {col}",
                "x": df.index,
                "y": col
            })
        else:
            value_counts = df[col].value_counts()
            if len(value_counts) <= 20:  # Limit to 20 categories for readability
                suggestions.append({
                    "type": "bar",
                    "title": f"Count of {col}",
                    "x": value_counts.index,
                    "y": value_counts.values
                })
        return suggestions
    
    # Multi-column dataframes
    if len(numeric_cols) >= 1:
        # Bar chart with first numeric column
        y_col = numeric_cols[0]
        x_col = categorical_cols[0] if categorical_cols else df.index
        
        suggestions.append({
            "type": "bar",
            "title": f"{y_col} by {x_col}",
            "x": x_col,
            "y": y_col
        })
        
        # Line chart for time series if applicable
        if len(df) > 1:
            suggestions.append({
                "type": "line",
                "title": f"Trend of {y_col}",
                "x": df.index,
                "y": y_col
            })
    
    if len(numeric_cols) >= 2:
        suggestions.append({
            "type": "scatter",
            "title": f"{numeric_cols[1]} vs {numeric_cols[0]}",
            "x": numeric_cols[0],
            "y": numeric_cols[1]
        })
    
    # Add table view as an option
    suggestions.append({
        "type": "table",
        "title": "Data Table"
    })
    
    return suggestions[:4]  # Limit to 4 suggestions for clarity

# Function to enhance chatbot queries
def enhance_chatbot_query(user_message):
    """
    Enhance chatbot queries to ensure they include required elements:
    time range, project name (if applicable), and aggregation type
    """
    import re
    
    user_message = user_message.lower().strip()
    
    # Check if time range is specified, if not, add default
    time_patterns = [
        r'\b(?:from|between)\s+[\w\s\-]+\s+(?:to|and)\s+[\w\s\-]+',
        r'\b(today|yesterday|this week|last week|this month|last month)\b'
    ]
    
    has_time_range = any(re.search(pattern, user_message) for pattern in time_patterns)
    
    if not has_time_range:
        # Add default time range
        user_message += " for period today to yesterday"
    
    # Check if project is mentioned (for project-specific queries)
    project_specific_patterns = [
        r'.*project\s+(?:sales|performance|data).*',
        r'.*stands\s+(?:sold|available|reserved).*for\s+.*',
        r'.*sales\s+value.*for\s+.*'
    ]
    
    is_project_specific = any(re.search(pattern, user_message) for pattern in project_specific_patterns)
    
    # Add suggestions for aggregation if not specified
    if "show" in user_message and not any(op in user_message for op in ["sum", "average", "highest", "lowest", "total"]):
        if "sales" in user_message or "value" in user_message:
            user_message = user_message.replace("show", "show sum of")
        elif "stands" in user_message:
            user_message = user_message.replace("show", "show total")
    
    return user_message

# Function to generate specific project data query
def generate_specific_project_data_query(match):
    """Generate SQL query for specific project data requests"""
    data_type = match.group(1).lower()
    project_name = match.group(2) if match.group(2) else None
    start_date = parse_date_term(match.group(3))
    end_date = parse_date_term(match.group(4))
    
    # Base query components
    base_conditions = f"""
    WHERE ca.registration_date >= '{start_date}'
    AND ca.registration_date <= '{end_date}'
    AND ca.deleted = 0 AND ca.sale_type_id != 3
    """
    
    if project_name:
        base_conditions += f" AND p.name = '{project_name}'"
    
    if "stands sold" in data_type:
        query = f"""
            SELECT 
                COUNT(ca.customer_id) AS stands_sold
                {f", p.name AS project_name" if project_name else ""}
            FROM customer_accounts ca
            {f"INNER JOIN Projects p ON ca.project_id = p.id" if project_name else ""}
            {base_conditions}
        """
    elif "sale value" in data_type:
        query = f"""
            SELECT 
                SUM(ca.stand_value) AS total_sale_value
                {f", p.name AS project_name" if project_name else ""}
            FROM customer_accounts ca
            {f"INNER JOIN Projects p ON ca.project_id = p.id" if project_name else ""}
            {base_conditions}
        """
    elif "available stands" in data_type:
        available_conditions = f"""
        WHERE s.created_date >= '{start_date}'
        AND s.created_date <= '{end_date}'
        AND s.available = 1 AND s.to_sale = 1
        """
        if project_name:
            available_conditions += f" AND p.name = '{project_name}'"
            
        query = f"""
            SELECT 
                COUNT(s.stand_number) AS available_stands
                {f", p.name AS project_name" if project_name else ""}
            FROM Stands s
            {f"INNER JOIN Projects p ON s.project_id = p.id" if project_name else ""}
            {available_conditions}
        """
    elif "reserved stands" in data_type:
        reserved_conditions = f"""
        WHERE s.reserved_date >= '{start_date}'
        AND s.reserved_date <= '{end_date}'
        AND s.available = 1 AND s.to_sale = 0
        """
        if project_name:
            reserved_conditions += f" AND p.name = '{project_name}'"
            
        query = f"""
            SELECT 
                COUNT(s.stand_number) AS reserved_stands
                {f", p.name AS project_name" if project_name else ""}
            FROM Stands s
            {f"INNER JOIN Projects p ON s.project_id = p.id" if project_name else ""}
            {reserved_conditions}
        """
    elif "agent sales number" in data_type or "agent sales count" in data_type:
        query = f"""
            SELECT 
                ca.agent_name,
                COUNT(ca.customer_id) AS stands_sold
                {f", p.name AS project_name" if project_name else ""}
            FROM customer_accounts ca
            {f"INNER JOIN Projects p ON ca.project_id = p.id" if project_name else ""}
            {base_conditions}
            GROUP BY ca.agent_name
            {f", p.name" if project_name else ""}
            ORDER BY stands_sold DESC
        """
    elif "agent sales value" in data_type:
        query = f"""
            SELECT 
                ca.agent_name,
                SUM(ca.stand_value) AS total_sales
                {f", p.name AS project_name" if project_name else ""}
            FROM customer_accounts ca
            {f"INNER JOIN Projects p ON ca.project_id = p.id" if project_name else ""}
            {base_conditions}
            GROUP BY ca.agent_name
            {f", p.name" if project_name else ""}
            ORDER BY total_sales DESC
        """
    elif "customer account status" in data_type:
        query = f"""
            SELECT 
                ca.status,
                COUNT(*) AS count
                {f", p.name AS project_name" if project_name else ""}
            FROM customer_accounts ca
            {f"INNER JOIN Projects p ON ca.project_id = p.id" if project_name else ""}
            {base_conditions}
            GROUP BY ca.status
            {f", p.name" if project_name else ""}
            ORDER BY count DESC
        """
    else:
        # Default fallback
        query = f"""
            SELECT 
                COUNT(ca.customer_id) AS stands_sold,
                SUM(ca.stand_value) AS total_sale_value
                {f", p.name AS project_name" if project_name else ""}
            FROM customer_accounts ca
            {f"INNER JOIN Projects p ON ca.project_id = p.id" if project_name else ""}
            {base_conditions}
        """
    
    return query.strip()

# Function to generate aggregated query
def generate_aggregated_query(match):
    """Generate SQL query for aggregated statistics"""
    aggregation = match.group(1).lower()
    metric = match.group(2).lower()
    project_name = match.group(3) if match.group(3) else None
    start_date = parse_date_term(match.group(4))
    end_date = parse_date_term(match.group(5))
    
    # Map aggregation terms to SQL functions
    agg_map = {
        'highest': 'MAX',
        'lowest': 'MIN',
        'average': 'AVG',
        'sum': 'SUM'
    }
    
    # Map metrics to column names
    metric_map = {
        'sales value': 'stand_value',
        'stands sold': 'customer_id'  # We'll use COUNT for this
    }
    
    agg_function = agg_map.get(aggregation, 'SUM')
    
    if "stands sold" in metric:
        if project_name:
            query = f"""
                SELECT 
                    p.name AS project_name,
                    COUNT(ca.customer_id) AS stands_sold
                FROM customer_accounts ca
                INNER JOIN Projects p ON ca.project_id = p.id
                WHERE ca.registration_date >= '{start_date}'
                AND ca.registration_date <= '{end_date}'
                AND ca.deleted = 0 AND ca.sale_type_id != 3
                AND p.name = '{project_name}'
                GROUP BY p.name
                ORDER BY stands_sold { 'DESC' if aggregation == 'highest' else 'ASC' }
                LIMIT 1
            """
        else:
            query = f"""
                SELECT 
                    p.name AS project_name,
                    COUNT(ca.customer_id) AS stands_sold
                FROM customer_accounts ca
                INNER JOIN Projects p ON ca.project_id = p.id
                WHERE ca.registration_date >= '{start_date}'
                AND ca.registration_date <= '{end_date}'
                AND ca.deleted = 0 AND ca.sale_type_id != 3
                GROUP BY p.name
                ORDER BY stands_sold { 'DESC' if aggregation == 'highest' else 'ASC' }
                LIMIT 1
            """
    else:  # sales value
        if project_name:
            query = f"""
                SELECT 
                    p.name AS project_name,
                    {agg_function}(ca.stand_value) AS {aggregation}_{metric.replace(' ', '_')}
                FROM customer_accounts ca
                INNER JOIN Projects p ON ca.project_id = p.id
                WHERE ca.registration_date >= '{start_date}'
                AND ca.registration_date <= '{end_date}'
                AND ca.deleted = 0 AND ca.sale_type_id != 3
                AND p.name = '{project_name}'
                GROUP BY p.name
            """
        else:
            query = f"""
                SELECT 
                    p.name AS project_name,
                    {agg_function}(ca.stand_value) AS {aggregation}_{metric.replace(' ', '_')}
                FROM customer_accounts ca
                INNER JOIN Projects p ON ca.project_id = p.id
                WHERE ca.registration_date >= '{start_date}'
                AND ca.registration_date <= '{end_date}'
                AND ca.deleted = 0 AND ca.sale_type_id != 3
                GROUP BY p.name
                ORDER BY {aggregation}_{metric.replace(' ', '_')} { 'DESC' if aggregation in ['highest', 'sum'] else 'ASC' }
                LIMIT 1
            """
    
    return query.strip()

# Function to generate insights query
def generate_insights_query(match):
    """Generate SQL query for time-based insights"""
    time_period = match.group(1).lower()
    project_name = match.group(2) if match.group(2) else None
    
    # Map time periods to date conditions
    if time_period == "today":
        date_condition = "DATE(registration_date) = CURDATE()"
    elif time_period == "yesterday":
        date_condition = "DATE(registration_date) = DATE_SUB(CURDATE(), INTERVAL 1 DAY)"
    elif time_period == "last 7 days":
        date_condition = "registration_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)"
    elif time_period == "last 30 days":
        date_condition = "registration_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)"
    else:
        date_condition = "DATE(registration_date) = CURDATE()"  # fallback
    
    # Base query with joins
    base_query = f"""
        SELECT 
            COUNT(ca.customer_id) AS stands_sold,
            SUM(ca.stand_value) AS total_sales_value,
            COUNT(DISTINCT ca.agent_name) AS active_agents,
            AVG(ca.stand_value) AS avg_sale_value
        FROM customer_accounts ca
        {'INNER JOIN Projects p ON ca.project_id = p.id' if project_name else ''}
        WHERE {date_condition}
        AND ca.deleted = 0 AND ca.sale_type_id != 3
        {f"AND p.name = '{project_name}'" if project_name else ''}
    """
    
    return base_query.strip()

def get_lottie_animation_component():
    """
    Get a pulse circle button component for analysis pages.
    Displays a floating circle button with pulse animation and icon.
    """
    from dash import html
    
    return html.Div(
        html.Button(
            html.I(className="fas fa-sparkles"),
            className="pulse-circle-button",
            title="Analysis Tools",
            type="button",
            id="pulse-button",
            style={
                "position": "absolute",
                "width": "100px",
                "height": "100px",
                "borderRadius": "50%",
                "border": "none",
                "background": "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
                "boxShadow": "0 4px 15px rgba(102, 126, 234, 0.4)",
                "cursor": "pointer",
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "center",
                "transition": "all 0.3s ease",
                "outline": "none",
                "padding": "0",
                "zIndex": "1000"
            }
        ),
        style={
            "position": "fixed",
            "right": "20px",
            "bottom": "20px",
            "zIndex": "1000",
            "width": "100px",
            "height": "100px"
        },
        className="pulse-container"
    )