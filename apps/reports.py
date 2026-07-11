import os
import sys
import sqlite3
from datetime import datetime, timedelta, date
from reportlab.lib.pagesizes import letter, A4, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
import matplotlib.pyplot as plt
import matplotlib
from flask import session
matplotlib.use('Agg')  
import io
from sqlalchemy import create_engine, text
import pandas as pd
from apps import cache_utils
from reportlab.platypus import PageBreak
import qrcode
from urllib.parse import quote
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import ssl
import hashlib
import logging
from dateutil.relativedelta import relativedelta
import re

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ReportGenerator:
    def __init__(self, db_connection_string=None):
        self.db_connection_string = db_connection_string
        self.user_id = self._generate_user_id(db_connection_string) if db_connection_string else "default_user"
        
        # Set reports directory to local disk folder C:\generated_reports
        self.reports_dir = os.path.abspath(r"C:\generated_reports")
        self.ensure_reports_directory()
        logger.info(f"Reports directory set to: {self.reports_dir}")
        
    def _generate_user_id(self, db_connection_string):
        """Generate a unique user ID based on database connection string"""
        if db_connection_string:
            # Create a hash of the connection string to identify the user/database
            return hashlib.md5(db_connection_string.encode()).hexdigest()[:16]
        return "default_user"
    
    def ensure_reports_directory(self):
        """Create reports directory if it doesn't exist"""
        if not os.path.exists(self.reports_dir):
            os.makedirs(self.reports_dir)
            logger.info(f"Created reports directory: {self.reports_dir}")

    def get_user_reports_db_path(self):
        """Get the path to the user-specific reports database"""
        return os.path.join(self.reports_dir, f"reports_{self.user_id}.db")
    
    def get_company_info(self):
        """Get company information from settings"""
        try:
            if not self.db_connection_string:
                return {
                    'company_name': 'AIBES Real Estate',
                    'logo_path': None
                }
            
            engine = create_engine(self.db_connection_string)
            query = "SELECT company_name, logo_path FROM aibesinsights_company_settings WHERE id = 1"
            try:
                result = cache_utils.cached_read_sql(self.user_id, engine, query, params=None, timeout=600)
            except Exception:
                result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            if not result.empty:
                row = result.iloc[0]
                # Ensure company_name is never empty - use default if needed
                company_name = row['company_name'] if row['company_name'] and str(row['company_name']).strip() else 'AIBES Real Estate'
                return {
                    'company_name': company_name,
                    'logo_path': row['logo_path']
                }
            else:
                return {
                    'company_name': 'AIBES Real Estate',
                    'logo_path': None
                }
        except Exception as e:
            logger.error(f"Error getting company info for reports: {e}")
            return {
                'company_name': 'AIBES Real Estate',
                'logo_path': None
            }
    
    def get_phase_name(self, phase_id, phase_grouping="class_category"):
        """Get the phase/category name based on phase_id and grouping type"""
        if not self.db_connection_string or not phase_id:
            return "N/A"
        
        try:
            engine = create_engine(self.db_connection_string)
            
            if phase_grouping == "class_category":
                query = f"SELECT name FROM class_categories WHERE id = {phase_id} LIMIT 1"
            else:  # general_plan
                query = f"SELECT name FROM general_plans WHERE id = {phase_id} LIMIT 1"
            try:
                result = cache_utils.cached_read_sql(self.user_id, engine, query, params=None, timeout=600)
            except Exception:
                result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            if not result.empty:
                return str(result.iloc[0]['name'])
            return "N/A"
        except Exception as e:
            logger.warning(f"Error getting phase name: {e}")
            return "N/A"

            
    
    def get_email_settings(self):
        """Get email configuration from settings"""
        try:
            if not self.db_connection_string:
                return None
                
            engine = create_engine(self.db_connection_string)
            query = """
            SELECT smtp_server, smtp_port, email_username, email_password, 
                   sender_email, sender_name 
            FROM aibesinsights_email_settings WHERE id = 1
            """
            result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            if not result.empty:
                row = result.iloc[0]
                return {
                    'smtp_server': row['smtp_server'] or 'smtp.gmail.com',
                    'smtp_port': row['smtp_port'] or 587,
                    'username': row['email_username'],
                    'password': row['email_password'],
                    'sender_email': row['sender_email'],
                    'sender_name': row['sender_name'] or 'AIBES Reports System'
                }
            return None
        except Exception as e:
            print(f"Error getting email settings: {e}")
            return None
    
    def get_project_targets(self, project_id, start_date, end_date, report_type):
        """Get project-specific targets for the specified period"""
        try:
            if not self.db_connection_string:
                return {'sales_target': 0, 'stands_target': 0}
            
            engine = create_engine(self.db_connection_string)
            
            # Determine target type and conditions based on report period
            if report_type == "yearly":
                target_type = "yearly"
                target_year = start_date.year
                conditions = f"project_id = {project_id} AND target_type = '{target_type}' AND target_year = {target_year}"
            elif report_type == "monthly":
                target_type = "monthly"
                target_year = start_date.year
                target_month = start_date.month
                conditions = f"project_id = {project_id} AND target_type = '{target_type}' AND target_year = {target_year} AND target_month = {target_month}"
            elif report_type == "weekly":
                target_type = "weekly"
                target_year = start_date.year
                # Calculate week number
                week_number = start_date.isocalendar()[1]
                conditions = f"project_id = {project_id} AND target_type = '{target_type}' AND target_year = {target_year} AND target_week = {week_number}"
            else:
                # For custom/daily, return zeros
                engine.dispose()
                return {'sales_target': 0, 'stands_target': 0}
            
            query = f"""
            SELECT sales_target, stands_target
            FROM aibesinsights_project_targets
            WHERE {conditions}
            """
            
            result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            if not result.empty and len(result) > 0:
                sales_target = result.iloc[0]['sales_target'] if not pd.isna(result.iloc[0]['sales_target']) else 0
                stands_target = result.iloc[0]['stands_target'] if not pd.isna(result.iloc[0]['stands_target']) else 0
                return {
                    'sales_target': sales_target,
                    'stands_target': stands_target
                }
            else:
                return {
                    'sales_target': 0,
                    'stands_target': 0
                }
        except Exception as e:
            print(f"Error getting project targets: {e}")
            return {
                'sales_target': 0,
                'stands_target': 0
            }
    
    def get_period_targets(self, start_date, end_date, report_type):
        """Get overall targets for the specified period from the connected database"""
        try:
            if not self.db_connection_string:
                return {'sales_target': 0, 'stands_target': 0}
            
            engine = create_engine(self.db_connection_string)
            
            # Determine target type and conditions based on report period
            if report_type == "yearly":
                target_type = "yearly"
                target_year = start_date.year
                conditions = f"target_type = '{target_type}' AND target_year = {target_year}"
            elif report_type == "monthly":
                target_type = "monthly"
                target_year = start_date.year
                target_month = start_date.month
                conditions = f"target_type = '{target_type}' AND target_year = {target_year} AND target_month = {target_month}"
            elif report_type == "weekly":
                target_type = "weekly"
                target_year = start_date.year
                # Calculate week number
                week_number = start_date.isocalendar()[1]
                conditions = f"target_type = '{target_type}' AND target_year = {target_year} AND target_week = {week_number}"
            else:
                # For custom/daily, return zeros
                engine.dispose()
                return {'sales_target': 0, 'stands_target': 0}
            
            query = f"""
            SELECT SUM(sales_target) as total_sales_target, SUM(stands_target) as total_stands_target
            FROM aibesinsights_targets
            WHERE {conditions}
            """
            
            result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            if not result.empty and len(result) > 0:
                sales_target = result.iloc[0]['total_sales_target'] if not pd.isna(result.iloc[0]['total_sales_target']) else 0
                stands_target = result.iloc[0]['total_stands_target'] if not pd.isna(result.iloc[0]['total_stands_target']) else 0
                return {
                    'sales_target': sales_target,
                    'stands_target': stands_target
                }
            else:
                return {
                    'sales_target': 0,
                    'stands_target': 0
                }
        except Exception as e:
            print(f"Error getting targets: {e}")
            return {
                'sales_target': 0,
                'stands_target': 0
            }
    
    def get_custom_data(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Fetch data for custom date range with phase grouping support"""
        if not self.db_connection_string:
            return {}
            
        try:
            engine = create_engine(self.db_connection_string)
            
            # Format dates for SQL
            start_date_str = start_date.strftime('%Y-%m-%d')
            end_date_str = end_date.strftime('%Y-%m-%d')
            
            date_condition = f"DATE(registration_date) BETWEEN '{start_date_str}' AND '{end_date_str}'"
            transaction_date_condition = f"DATE(transaction_date) BETWEEN '{start_date_str}' AND '{end_date_str}'"

            
            
            # Determine phase JOIN clause based on phase_grouping
            if phase_grouping == "general_plan":
                phase_join = "LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id"
                stands_phase_join = "LEFT JOIN general_plans gp ON s.general_plan_id = gp.id"
                phase_select = "COALESCE(gp.name, 'Unassigned') AS phase_name"
                phase_groupby = "COALESCE(gp.name, 'Unassigned')"

            else:  # Default to class_category
                phase_join = "LEFT JOIN class_categories cc ON ca.class_category_id = cc.id"
                stands_phase_join = "LEFT JOIN class_categories cc ON s.class_category_id = cc.id"
                phase_select = "COALESCE(cc.name, 'Unassigned') AS phase_name"
                phase_groupby = "COALESCE(cc.name, 'Unassigned')"
                 
            
            # Get phase-based data using customer_accounts table with phase grouping
            project_data_query = f"""
            SELECT 
                {phase_select},
                p.name AS project_name,
    MAX(p.id) AS project_id,
                COUNT(*) AS stands_sold,
            SUM(ca.stand_value) AS stands_value
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            {phase_join}
            WHERE {date_condition} 
                AND ca.deleted = 0 
                AND ca.sale_type_id != 3
GROUP BY {phase_groupby}, p.name
            ORDER BY stands_value DESC
            """
            project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_data_query)
            
            # Get agent sales data - EXCLUDE sale_type_id = 3 (matching sales analysis logic)
            agent_data_query = f"""
            SELECT 
                ca.agent_name,
                p.name AS project_name,
                p.id AS project_id,
                {phase_select},
                COUNT(*) AS stands_sold,
                SUM(ca.stand_value) AS total_sales
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            {phase_join}
            WHERE {date_condition} 
                AND ca.deleted = 0 
                AND ca.agent_name IS NOT NULL 
                AND ca.agent_name != ''
                AND ca.sale_type_id != 3  -- EXCLUDE sale_type_id = 3
            GROUP BY ca.agent_name, p.id, p.name, {phase_groupby}
            ORDER BY ca.agent_name, p.name, {phase_groupby}
            """
            agent_df = cache_utils.cached_read_sql(session.get('user_id'), engine, agent_data_query)
            
            # Get customer account data - EXCLUDE sale_type_id = 3
            customer_data_query = f"""
            SELECT 
                status,
                COUNT(*) as count,
                SUM(deposit_amount) as total_deposit
            FROM customer_accounts
            WHERE {date_condition} 
                AND deleted = 0
                AND sale_type_id != 3  -- EXCLUDE sale_type_id = 3
            GROUP BY status
            ORDER BY count DESC
            """
            customer_df = cache_utils.cached_read_sql(session.get('user_id'), engine, customer_data_query)
            
            # Get overall summary - MATCH sales analysis logic
            summary_query = f"""
            SELECT 
                SUM(ca.stand_value) AS total_stand_value,
                COUNT(*) AS total_stands_sold
            FROM customer_accounts ca
            WHERE {date_condition}
                AND ca.deleted = 0
                AND ca.sale_type_id != 3
            """
            summary_df = cache_utils.cached_read_sql(session.get('user_id'), engine, summary_query)
            
            # Total deposit - EXCLUDE sale_type_id = 3
            total_deposit_query = f"""
            SELECT SUM(deposit_amount) AS total_deposit
            FROM customer_accounts
            WHERE {date_condition}
                AND deleted = 0
                AND sale_type_id != 3  -- EXCLUDE sale_type_id = 3
            """
            deposit_df = cache_utils.cached_read_sql(session.get('user_id'), engine, total_deposit_query)
            total_deposit = deposit_df.iloc[0]['total_deposit'] if not deposit_df.empty and not pd.isna(deposit_df.iloc[0]['total_deposit']) else 0
            
            # Total installment - EXCLUDE sale_type_id = 3
            total_installment_query = f"""
            SELECT SUM(amount) AS total_installment
            FROM customer_account_invoices
            WHERE {transaction_date_condition} 
                AND description = 'Instalment' 
                AND deleted = 0
            """
            installment_df = cache_utils.cached_read_sql(session.get('user_id'), engine, total_installment_query)
            total_installment = installment_df.iloc[0]['total_installment'] if not installment_df.empty and not pd.isna(installment_df.iloc[0]['total_installment']) else 0
            
            # Get stands inventory data (for stands report)
            stands_inventory_query = f"""
            SELECT 
                {phase_select},
                p.name AS project_name,
                MAX(p.id) AS project_id,
                COUNT(CASE WHEN s.available = 0 THEN s.stand_number END) AS stands_sold,
                COUNT(CASE WHEN s.available = 1 AND s.to_sale = 1 THEN 1 END) AS stands_available,
                COUNT(CASE WHEN s.available = 1 AND s.to_sale = 0 THEN 1 END) AS stands_reserved
            FROM Projects p
            INNER JOIN Stands s ON p.id = s.project_id
            {stands_phase_join}
            WHERE DATE(s.registration_date) BETWEEN '{start_date_str}' AND '{end_date_str}'
            GROUP BY {phase_groupby}, p.name
            ORDER BY p.name
            """
            stands_df = cache_utils.cached_read_sql(session.get('user_id'), engine, stands_inventory_query)
            
            engine.dispose()
            
            return {
                'project_data': project_df,
                'agent_data': agent_df,
                'customer_data': customer_df,
                'stands_data': stands_df,
                'summary': {
                    'total_stand_value': summary_df.iloc[0]['total_stand_value'] if not summary_df.empty and not pd.isna(summary_df.iloc[0]['total_stand_value']) else 0,
                    'total_stands_sold': summary_df.iloc[0]['total_stands_sold'] if not summary_df.empty and not pd.isna(summary_df.iloc[0]['total_stands_sold']) else 0,
                    'total_stands_available': stands_df['stands_available'].sum() if not stands_df.empty else 0,
                    'total_stands_reserved': stands_df['stands_reserved'].sum() if not stands_df.empty else 0,
                    'total_deposit': total_deposit,
                    'total_installment': total_installment
                },
                'start_date': start_date,
                'end_date': end_date,
                'report_type': report_type
            }
        except Exception as e:
            print(f"Error fetching custom data: {e}")
            return {}
    
    def get_project_count(self):
        """Get the total number of projects in the database"""
        if not self.db_connection_string:
            return 0
        
        try:
            engine = create_engine(self.db_connection_string)
            query = "SELECT COUNT(*) as count FROM Projects WHERE deleted = 0"
            result = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            return int(result.iloc[0]['count']) if not result.empty else 0
        except Exception as e:
            print(f"Error getting project count: {e}")
            return 0
    
    def get_cancellations_data(self, start_date, end_date, report_type="custom"):
        """Fetch cancellation data from terminated_accounts table grouped by general plan"""
        if not self.db_connection_string:
            return {}
        
        try:
            engine = create_engine(self.db_connection_string)
            
            # Format dates for SQL
            start_date_str = start_date.strftime('%Y-%m-%d')
            end_date_str = end_date.strftime('%Y-%m-%d')
            
            # Query terminated_accounts table with general_plans join for cancellation data
            cancellations_query = f"""
            SELECT 
                ta.termination_date,
                ta.customer_account_id,
                ta.stand_value,
                ta.reason,
                ca.account_number,
                ca.account_name,
                ca.agent_name,
                ca.general_plan_id,
                COALESCE(gp.name, 'Unassigned') AS general_plan_name
            FROM terminated_accounts ta
            LEFT JOIN customer_accounts ca ON ta.stand_id = ca.stand_id
            LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
            WHERE DATE(ta.termination_date) BETWEEN '{start_date_str}' AND '{end_date_str}'
            
            ORDER BY ta.termination_date DESC
            """
            
            cancellations_df = cache_utils.cached_read_sql(session.get('user_id'), engine, cancellations_query)
            
            # Get summary data
            if not cancellations_df.empty:
                total_cancellations = len(cancellations_df)
                total_stand_value = cancellations_df['stand_value'].sum()
            else:
                total_cancellations = 0
                total_stand_value = 0
            
            engine.dispose()
            
            return {
                'cancellations_data': cancellations_df,
                'summary': {
                    'total_cancellations': total_cancellations,
                    'total_stand_value': total_stand_value
                },
                'start_date': start_date,
                'end_date': end_date,
                'report_type': report_type
            }
        except Exception as e:
            print(f"Error fetching cancellations data: {e}")
            return {}
    
    def get_monthly_breakdown_for_project(self, project_id, year):
        """Get monthly breakdown for a specific project for a given year"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            
            query = f"""
            SELECT 
                MONTH(ca.registration_date) as month,
                MONTHNAME(ca.registration_date) as month_name,
                COUNT(*) as stands_sold,
                SUM(ca.stand_value) as total_value,
                SUM(ca.deposit_amount) as total_deposit
            FROM customer_accounts ca
            WHERE ca.project_id = {project_id}
                AND YEAR(ca.registration_date) = {year}
                AND ca.deleted = 0
                AND ca.sale_type_id != 3
            GROUP BY MONTH(ca.registration_date), MONTHNAME(ca.registration_date)
            ORDER BY MONTH(ca.registration_date)
            """
            
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            
            return df
        except Exception as e:
            print(f"Error getting monthly breakdown for project {project_id}: {e}")
            return pd.DataFrame()
    
    def create_project_comparison_chart(self, project_df, title="Project Comparison"):
        """Create a comparison chart showing stands sold vs sales value for each project"""
        try:
            if project_df.empty:
                return None
            
            # Create comparison chart
            fig, ax1 = plt.subplots(figsize=(12, 6))
            
            # Create project labels
            project_labels = project_df['project_name'].tolist()
            
            # Plot stands sold (bar chart)
            bars = ax1.bar(range(len(project_labels)), project_df['stands_sold'], 
                          color="#073c5d", alpha=0.7, label='Stands Sold', width=0.6)
            ax1.set_xlabel('Projects', fontsize=12)
            ax1.set_ylabel('Stands Sold', color="#850b5c", fontsize=12)
            ax1.tick_params(axis='y', labelcolor="#850b5c")
            
            # Add value labels on bars
            for i, (bar, value) in enumerate(zip(bars, project_df['stands_sold'])):
                ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, 
                        str(int(value)), ha='center', va='bottom', fontweight='bold', 
                        color="#850b5c")
            
            # Create second y-axis for sales value (line plot)
            ax2 = ax1.twinx()
            line = ax2.plot(range(len(project_labels)), project_df['stands_value'], 
                           color="#e2c419", marker='o', linewidth=3, markersize=8, 
                           label='Sales Value ($)')
            ax2.set_ylabel('Sales Value ($)', color="#0a7981", fontsize=12)
            ax2.tick_params(axis='y', labelcolor="#0a7981")
            
            # Format sales values on line points
            for i, (x, y) in enumerate(zip(range(len(project_labels)), project_df['stands_value'])):
                ax2.text(x, y + (y * 0.05), f'${y:,.0f}', ha='center', va='bottom', 
                        fontweight='bold', color="#0a7981")
            
            # Set x-axis labels
            ax1.set_xticks(range(len(project_labels)))
            ax1.set_xticklabels(project_labels, rotation=45, ha='right')
            
            # Title and legend
            plt.title(title, fontsize=14, pad=20)
            ax1.grid(True, alpha=0.3, axis='y')
            
            # Improve styling
            ax1.spines['top'].set_visible(False)
            ax2.spines['top'].set_visible(False)
            ax1.set_ylim(0, project_df['stands_sold'].max() * 1.3)
            ax2.set_ylim(0, project_df['stands_value'].max() * 1.3)
            
            # Add legend
            bars_legend = plt.Rectangle((0,0),1,1, fc="#073c5d", alpha=0.7)
            line_legend = plt.Line2D([0], [0], color="#e2c419", linewidth=3, marker='o')
            ax1.legend([bars_legend, line_legend], ['Stands Sold', 'Sales Value ($)'], 
                      loc='upper left')
            
            # Adjust layout
            plt.tight_layout()
            
            # Save to bytes
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=300, facecolor='white')
            img_buffer.seek(0)
            plt.close(fig)
            
            return img_buffer
        except Exception as e:
            print(f"Error creating project comparison chart: {e}")
            return None
    
    def create_agent_sales_chart(self, agent_df, title="Agent Sales Performance"):
        """Create a horizontal stacked bar chart showing agent sales by project"""
        try:
            if agent_df.empty:
                return None
            
            # Aggregate data by agent for total sales
            agent_summary = agent_df.groupby('agent_name').agg({
                'stands_sold': 'sum',
                'total_sales': 'sum'
            }).reset_index()
            agent_summary = agent_summary.sort_values('total_sales', ascending=True).head(15)  # Top 15 agents
            
            if agent_summary.empty:
                return None
            
            # Create horizontal bar chart
            fig, ax = plt.subplots(figsize=(12, max(6, len(agent_summary) * 0.5)))  # Dynamic height
            
            y_pos = range(len(agent_summary))
            bars = ax.barh(y_pos, agent_summary['total_sales'], 
                          color='#007bff', height=0.7, alpha=0.8)
            
            # Add value labels on bars
            for i, (bar, value) in enumerate(zip(bars, agent_summary['total_sales'])):
                ax.text(bar.get_width() + (bar.get_width() * 0.01), bar.get_y() + bar.get_height()/2,
                       f'${value:,.0f}\n({agent_summary.iloc[i]["stands_sold"]} stands)',
                       ha='left', va='center', fontweight='bold', fontsize=9)
            
            # Styling
            ax.set_yticks(y_pos)
            ax.set_yticklabels(agent_summary['agent_name'])
            ax.set_xlabel('Total Sales ($)', fontsize=12)
            ax.set_title(title, fontsize=14, pad=20)
            ax.grid(True, alpha=0.3, axis='x')
            
            # Remove top and right spines
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            
            plt.tight_layout()
            
            # Save to bytes
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=300, facecolor='white')
            img_buffer.seek(0)
            plt.close(fig)
            
            return img_buffer
        except Exception as e:
            print(f"Error creating agent sales chart: {e}")
            return None
    
    def create_customer_status_chart(self, customer_df, title="Customer Account Status"):
        """Create a pie chart showing customer account status distribution"""
        try:
            if customer_df.empty:
                return None
            
            # Create pie chart
            fig, ax = plt.subplots(figsize=(10, 8))
            
            # Define colors for different statuses
            status_colors = {
                'ACTIVE': '#007bff',
                'PAIDUP': '#28a745',
                'TERMINATED': '#dc3545',
                'DEFAULT': '#6c757d'
            }
            
            # Map colors to statuses
            colors_list = [status_colors.get(str(status).upper(), status_colors['DEFAULT']) 
                     for status in customer_df['status']]
            
            # Create pie chart
            wedges, texts, autotexts = ax.pie(
                customer_df['count'], 
                labels=customer_df['status'], 
                autopct='%1.1f%%',
                colors=colors_list,
                startangle=90,
                explode=[0.05] * len(customer_df)  # Slightly explode all slices
            )
            
            # Style the text
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontweight('bold')
            
            ax.set_title(title, fontsize=16, pad=20)
            
            # Add legend
            ax.legend(wedges, customer_df['status'], title="Status", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
            
            plt.tight_layout()
            
            # Save to bytes
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=300, facecolor='white')
            img_buffer.seek(0)
            plt.close(fig)
            
            return img_buffer
        except Exception as e:
            print(f"Error creating customer status chart: {e}")
            return None
    
    def create_stands_vs_target_chart(self, project_df, title="Stands Sold vs Target by Project"):
        """Create a bar chart comparing stands sold vs target for each project"""
        try:
            if project_df.empty:
                return None
            
            # Create comparison chart for stands
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # Create project labels
            project_labels = project_df['project_name'].tolist()
            x_pos = range(len(project_labels))
            
            # Plot actual stands sold and targets side by side
            width = 0.35
            bars1 = ax.bar([x - width/2 for x in x_pos], project_df['stands_sold'], 
                          width, label='Actual Stands Sold', color='#073c5d', alpha=0.8)
            bars2 = ax.bar([x + width/2 for x in x_pos], project_df['target_stands'], 
                          width, label='Target Stands', color='#e2c419', alpha=0.8)
            
            # Do not add value labels on bars for cleaner print reports
            
            # Styling
            ax.set_xlabel('Projects', fontsize=12)
            ax.set_ylabel('Number of Stands', fontsize=12)
            ax.set_title(title, fontsize=14, pad=20)
            ax.set_xticks(x_pos)
            ax.set_xticklabels(project_labels, rotation=45, ha='right')
            ax.legend()
            ax.grid(True, alpha=0.3, axis='y')
            
            # Remove top and right spines
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            
            plt.tight_layout()
            
            # Save to bytes
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=300, facecolor='white')
            img_buffer.seek(0)
            plt.close(fig)
            
            return img_buffer
        except Exception as e:
            print(f"Error creating stands vs target chart: {e}")
            return None
    
    def create_value_vs_target_chart(self, project_df, title="Sales Value vs Target by Project"):
        """Create a bar chart comparing sales value vs target for each project"""
        try:
            if project_df.empty:
                return None
            
            # Create comparison chart for sales value
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # Create project labels
            project_labels = project_df['project_name'].tolist()
            x_pos = range(len(project_labels))
            
            # Plot actual sales value and targets side by side
            width = 0.35
            bars1 = ax.bar([x - width/2 for x in x_pos], project_df['stands_value'], 
                          width, label='Actual Sales Value', color='#0a7981', alpha=0.8)
            bars2 = ax.bar([x + width/2 for x in x_pos], project_df['target_value'], 
                          width, label='Target Sales Value', color='#ff6b6b', alpha=0.8)
            
            # Do not add value labels on bars for cleaner print reports
            
            # Styling
            ax.set_xlabel('Projects', fontsize=12)
            ax.set_ylabel('Sales Value ($)', fontsize=12)
            ax.set_title(title, fontsize=14, pad=20)
            ax.set_xticks(x_pos)
            ax.set_xticklabels(project_labels, rotation=45, ha='right')
            ax.legend()
            ax.grid(True, alpha=0.3, axis='y')
            
            # Remove top and right spines
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            
            plt.tight_layout()
            
            # Save to bytes
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=300, facecolor='white')
            img_buffer.seek(0)
            plt.close(fig)
            
            return img_buffer
        except Exception as e:
            print(f"Error creating value vs target chart: {e}")
            return None
    
    def create_cancellations_trend_chart(self, cancellations_df, title="Cancellations Trend"):
        """Create a chart showing cancellations trend over time"""
        try:
            if cancellations_df.empty:
                return None
            
            # Ensure termination_date is in datetime format
            cancellations_df['termination_date'] = pd.to_datetime(cancellations_df['termination_date'])
            
            # Group by month to get monthly trends
            monthly_data = cancellations_df.groupby(cancellations_df['termination_date'].dt.to_period('M')).agg({
                'customer_account_id': 'count',  # Count of cancellations
                'stand_value': 'sum'  # Total value cancelled
            }).reset_index()
            
            # Convert period back to timestamp for plotting
            monthly_data['termination_date'] = monthly_data['termination_date'].dt.to_timestamp()
            monthly_data = monthly_data.sort_values('termination_date')
            
            # Create figure with two y-axes
            fig, ax1 = plt.subplots(figsize=(12, 6))
            
            # Plot count of cancellations as bars
            bars = ax1.bar(monthly_data['termination_date'], monthly_data['customer_account_id'], 
                          color="#ff6b6b", alpha=0.7, label='Number of Cancellations', width=15)
            ax1.set_xlabel('Month', fontsize=12)
            ax1.set_ylabel('Number of Cancellations', color="#ff6b6b", fontsize=12)
            ax1.tick_params(axis='y', labelcolor="#ff6b6b")
            
            # Add value labels on bars
            for i, (bar, value) in enumerate(zip(bars, monthly_data['customer_account_id'])):
                ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, 
                        str(int(value)), ha='center', va='bottom', fontweight='bold', 
                        color="#ff6b6b")
            
            # Format x-axis dates
            import matplotlib.dates as mdates
            ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
            ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=max(1, len(monthly_data)//6)))
            plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right')
            
            # Title and legend
            plt.title(title, fontsize=14, pad=20)
            ax1.grid(True, alpha=0.3, axis='y')
            
            # Improve styling
            ax1.spines['top'].set_visible(False)
            
            # Add legend
            bars_legend = plt.Rectangle((0,0),1,1, fc="#ff6b6b", alpha=0.7)
            ax1.legend([bars_legend], ['Number of Cancellations'], 
                      loc='upper left')
            
            # Adjust layout
            plt.tight_layout()
            
            # Save to bytes
            img_buffer = io.BytesIO()
            plt.savefig(img_buffer, format='png', bbox_inches='tight', dpi=300, facecolor='white')
            img_buffer.seek(0)
            plt.close(fig)
            
            return img_buffer
        except Exception as e:
            print(f"Error creating cancellations trend chart: {e}")
            return None
    
    def send_report_via_email(self, filepath, recipient_emails, subject=None, message=None):
        """Send report via email"""
        try:
            # Getting email settings
            email_settings = self.get_email_settings()
            if not email_settings:
                return False, "Email settings not configured. Please configure email settings in the Settings page."
            
            # Checking required fields
            if not email_settings.get('username') or not email_settings.get('password'):
                return False, "Email username and password not configured."
            
            if not email_settings.get('sender_email'):
                return False, "Sender email address not configured."
            
            if not recipient_emails:
                return False, "No recipient emails provided"
            
            # Default values
            if not subject:
                subject = f"Sales Report - {os.path.basename(filepath)}"
            
            if not message:
                message = "<p>Please find the attached sales report.</p>"
            
            # Message creation
            msg = MIMEMultipart()
            msg['From'] = f"{email_settings['sender_name']} <{email_settings['sender_email']}>"
            msg['To'] = ", ".join(recipient_emails) if isinstance(recipient_emails, list) else recipient_emails
            msg['Subject'] = subject
            
            # Adding html body
            html_body = f"""
            <html>
                <body>
                    <h2>Sales Report</h2>
                    <p>{message}</p>
                    <hr>
                    <p><em>This is an automated message from {email_settings['sender_name']}</em></p>
                </body>
            </html>
            """
            msg.attach(MIMEText(html_body, 'html'))
            
            # Adding attachment
            if os.path.exists(filepath):
                with open(filepath, "rb") as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {os.path.basename(filepath)}'
                )
                msg.attach(part)
            else:
                return False, f"Report file not found: {filepath}"
            
            # Sending email
            try:
                context = ssl.create_default_context()
                with smtplib.SMTP(email_settings['smtp_server'], email_settings['smtp_port']) as server:
                    server.starttls(context=context)
                    server.login(email_settings['username'], email_settings['password'])
                    server.send_message(msg)
                
                return True, "Report sent successfully"
            except smtplib.SMTPAuthenticationError:
                return False, "Email authentication failed. Please check your username and password."
            except smtplib.SMTPRecipientsRefused:
                return False, "All recipient addresses were refused. Please check the email addresses."
            except smtplib.SMTPServerDisconnected:
                return False, "SMTP server disconnected. Please check your SMTP settings."
            except Exception as e:
                return False, f"Failed to send email: {str(e)}"
                
        except Exception as e:
            print(f"Error sending email: {e}")
            return False, f"Failed to send email: {str(e)}"
    
    def delete_report_from_db(self, filename):
        """Legacy method kept for compatibility; no database report storage is used."""
        return True, "Database report deletion disabled; reports are stored on disk only"
    
    def delete_report(self, filename):
        """Delete a report file from local disk"""
        try:
            # Validation of the filename parameter
            if not filename:
                return False, "No filename provided"
            
            # Delete the report file
            filepath = os.path.join(self.reports_dir, filename)
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                    logger.info(f"Report file {filename} has been deleted from filesystem")
                    return True, "Report file deleted successfully from filesystem"
                except Exception as e:
                    return False, f"Failed to delete report file: {str(e)}"
            else:
                return False, "Report file not found"
                
        except Exception as e:
            print(f"Error deleting report: {e}")
            return False, f"Failed to delete report: {str(e)}"
    
    def create_cover_page(self, company_info, report_type, start_date, end_date, report_category=None):
        """Create a stylish cover page for the report"""
        from reportlab.platypus import Spacer, PageBreak
        from reportlab.lib.units import inch
        
        story = []
        styles = getSampleStyleSheet()
        
        # Custom styles for cover page
        title_style = ParagraphStyle(
            'CoverTitle',
            parent=styles['Heading1'],
            fontSize=30,
            spaceAfter=30,
            alignment=1,
            textColor=colors.HexColor("#0F1013"),
            fontName='Helvetica-Bold'
        )
        
        subtitle_style = ParagraphStyle(
            'CoverSubtitle',
            parent=styles['Heading2'],
            fontSize=18,
            spaceAfter=25,
            alignment=1,
            textColor=colors.HexColor("#0D70E1"),
            fontName='Helvetica'
        )
        
        info_style = ParagraphStyle(
            'CoverInfo',
            parent=styles['Normal'],
            fontSize=14,
            spaceAfter=15,
            alignment=1,
            textColor=colors.HexColor("#333333"),
            fontName='Helvetica'
        )
        
        date_style = ParagraphStyle(
            'CoverDate',
            parent=styles['Normal'],
            fontSize=12,
            spaceAfter=10,
            alignment=1,
            textColor=colors.HexColor("#666666"),
            fontName='Helvetica'
        )
        
        # Add some initial spacing
        story.append(Spacer(1, 2*inch))
        
        # Add company logo if available
        if company_info['logo_path'] and os.path.exists(company_info['logo_path']):
            try:
                # Position logo at top-left corner
                logo_img = Image(company_info['logo_path'], width=4.5*inch, height=1.5*inch)
                story.append(logo_img)
                story.append(Spacer(1, 0.5*inch))
            except Exception as e:
                print(f"Warning: Could not load company logo: {e}")
        
        # Add company name in the center
        story.append(Paragraph(company_info['company_name'], title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Add report title based on category
        if report_category:
            report_titles = {
                'sales': 'SALES PERFORMANCE REPORT',
                'stands': 'STANDS INVENTORY REPORT',
                'customer': 'CUSTOMER ACCOUNT REPORT',
                'agent': 'AGENT PERFORMANCE REPORT',
                'cancellations': 'CANCELLATIONS REPORT',
                'collections': 'COLLECTIONS REPORT',
                'timeline': 'TIMELINE-BASED REPORT',
                'combined': 'SALES AND LAND-BANK REPORT',
                'ageing_summary': 'AGEING SUMMARY REPORT'
            }
            report_subtitle = report_titles.get(report_category, 'REPORT')
        else:
            report_subtitle = "SALES AND LAND-BANK REPORT"
            
        story.append(Paragraph(report_subtitle, subtitle_style))
        story.append(Spacer(1, 0.5*inch))
        
        # Add report type
        report_type_text = report_type.title()
        story.append(Paragraph(f"Report Type: {report_type_text}", info_style))
        
        # Add period range
        period_text = f"Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        story.append(Paragraph(period_text, info_style))
        
        # Add report category if specified
        if report_category:
            category_names = {
                'sales': 'Sales Performance',
                'stands': 'Stands Inventory',
                'customer': 'Customer Accounts',
                'agent': 'Agent Performance',
                'timeline': 'Timeline-Based Analysis',
                'combined': 'Combined Report'
            }
            category_text = f"Category: {category_names.get(report_category, report_category.title())}"
            story.append(Paragraph(category_text, info_style))
        
        # Add generation timestamp
        generated_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        story.append(Paragraph(f"Generated on: {generated_time}", date_style))
        
        # Add decorative line
        story.append(Spacer(1, 0.8*inch))
        story.append(Paragraph("—" * 50, ParagraphStyle('Line', alignment=1, textColor=colors.HexColor("#cccccc"))))
        
        # Add company slogan or additional info
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph("AIBES Analytics Data-Driven Insights for Better Decision Making", 
                              ParagraphStyle('Slogan', alignment=1, fontSize=10, 
                                           textColor=colors.HexColor("#888888"))))
        
        story.append(PageBreak())
        return story
    
    def generate_sales_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Sales Performance Report"""
        try:
            # Get data with phase grouping
            data = self.get_custom_data(start_date, end_date, report_type, phase_grouping)
            if not data:
                return None, "No data available for the selected period"
            
            # Get overall targets for the period
            overall_targets = self.get_period_targets(start_date, end_date, report_type)
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename with user ID to ensure uniqueness
            filename = f"sales_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'sales')
            story.extend(cover_story)
            
            # Custom styles for content pages
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1, 
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Sales Performance Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()}", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Sales Summary table with targets
            summary_data = data['summary']
            actual_sales = summary_data['total_stand_value'] or 0
            actual_stands = summary_data['total_stands_sold'] or 0
            target_sales = overall_targets['sales_target'] or 0
            target_stands = overall_targets['stands_target'] or 0
            
            sales_variance = actual_sales - target_sales
            stands_variance = actual_stands - target_stands
            
            # Format variances with proper signs (no colors)
            if sales_variance >= 0:
                sales_variance_text = f"+${sales_variance:,.2f}"
            else:
                sales_variance_text = f"-${abs(sales_variance):,.2f}"
                
            if stands_variance >= 0:
                stands_variance_text = f"+{stands_variance:,}"
            else:
                stands_variance_text = f"-{abs(stands_variance):,}"
            
            summary_table_data = [
                ['Metric', 'Actual', 'Target', 'Variance'],
                ['Total Stand Value', 
                 f"${actual_sales:,.2f}", 
                 f"${target_sales:,.2f}",
                 sales_variance_text],
                ['Total Stands Sold', 
                 str(actual_stands), 
                 str(target_stands),
                 stands_variance_text],
                ['Total Deposit', f"${summary_data['total_deposit'] or 0:,.2f}", 'N/A', 'N/A'],
                ['Total Installment', f"${summary_data['total_installment'] or 0:,.2f}", 'N/A', 'N/A']
            ]
            
            summary_table = Table(summary_table_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
            ]))
            
            story.append(Paragraph("Sales Summary with Targets", subtitle_style))
            story.append(summary_table)
            story.append(Spacer(1, 30))
            
            # Project-wise Sales Analysis
            if not data['project_data'].empty:
                # Add target information to project data
                project_data_with_targets = data['project_data'].copy()
                target_stands_list = []
                target_value_list = []
                
                for _, row in project_data_with_targets.iterrows():
                    project_id = row['project_id']
                    project_targets = self.get_project_targets(project_id, start_date, end_date, report_type)
                    target_stands_list.append(project_targets['stands_target'] or 0)
                    target_value_list.append(project_targets['sales_target'] or 0)
                
                project_data_with_targets['target_stands'] = target_stands_list
                project_data_with_targets['target_value'] = target_value_list

                # Keep phase-level detail for the breakdown table
                project_phase_data = project_data_with_targets.copy()
                
                # Table: Sales Value vs Target by Project
                story.append(Paragraph("Sales Value vs Target by Project", subtitle_style))

                # Aggregate by project (include target columns to preserve them after grouping)
                project_data_with_targets = project_data_with_targets.groupby(['project_id', 'project_name']).agg({
                    'stands_sold': 'sum',
                    'stands_value': 'sum',
                    'target_value': 'sum',
                    'target_stands': 'sum'
                }).reset_index()

                # Add a phase-level breakdown table before the aggregated project table
                phase_value_table_data = [['Project Name', 'Phase Name', 'Stands Sold', 'Actual Value ($)', 'Target Value ($)', 'Variance']]
                for _, row in project_phase_data.iterrows():
                    actual_value = row['stands_value'] if pd.notna(row['stands_value']) else 0
                    target_value = row['target_value'] if pd.notna(row['target_value']) else 0
                    actual_stands = row['stands_sold'] if pd.notna(row['stands_sold']) else 0
                    target_stands = row['target_stands'] if pd.notna(row['target_stands']) else 0
                    value_variance = actual_value - target_value
                    if value_variance >= 0:
                        value_variance_text = f"+${value_variance:,.2f}"
                    else:
                        value_variance_text = f"-${abs(value_variance):,.2f}"
                    phase_name = str(row['phase_name']) if pd.notna(row.get('phase_name')) else 'Unassigned'
                    phase_value_table_data.append([
                        str(row['project_name']) if pd.notna(row['project_name']) else 'Unknown Project',
                        phase_name,
                        str(int(actual_stands)),
                        f"${actual_value:,.2f}",
                        f"${target_value:,.2f}",
                        value_variance_text
                    ])

                total_phase_actual_stands = project_phase_data['stands_sold'].sum()
                total_phase_actual_value = project_phase_data['stands_value'].sum()
                total_phase_target_value = project_phase_data['target_value'].sum()
                total_phase_variance = total_phase_actual_value - total_phase_target_value
                if total_phase_variance >= 0:
                    total_phase_variance_text = f"+${total_phase_variance:,.2f}"
                else:
                    total_phase_variance_text = f"-${abs(total_phase_variance):,.2f}"
                phase_value_table_data.append(['TOTAL', '', str(int(total_phase_actual_stands)), f"${total_phase_actual_value:,.2f}", f"${total_phase_target_value:,.2f}", total_phase_variance_text])

                phase_value_table = Table(phase_value_table_data, colWidths=[2.0*inch, 1.6*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1.2*inch])
                phase_value_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 9),
                    ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                    ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                ]))
                story.append(Paragraph("Sales Value vs Target by Project and Phase", subtitle_style))
                story.append(phase_value_table)
                story.append(Spacer(1, 20))

                value_table_data = [['Project Name', 'Stands Sold', 'Actual Value ($)', 'Target Value ($)', 'Variance']]

                for _, row in project_data_with_targets.iterrows():
                    actual_value = row['stands_value'] if pd.notna(row['stands_value']) else 0
                    target_value = row['target_value'] if pd.notna(row['target_value']) else 0
                    actual_stands = row['stands_sold'] if pd.notna(row['stands_sold']) else 0
                    target_stands = row['target_stands'] if pd.notna(row['target_stands']) else 0
                    value_variance = actual_value - target_value
                    
                    # Format variance without colors
                    if value_variance >= 0:
                        value_variance_text = f"+${value_variance:,.2f}"
                    else:
                        value_variance_text = f"-${abs(value_variance):,.2f}"
                    
                    project_name = str(row['project_name']) if pd.notna(row['project_name']) else 'Unknown Project'
                    value_table_data.append([
                        project_name,
                        str(int(actual_stands)),
                        f"${actual_value:,.2f}",
                        f"${target_value:,.2f}",
                        value_variance_text
                    ])
                
                # Add totals row
                if len(project_data_with_targets) > 1:
                    total_actual_stands = project_data_with_targets['stands_sold'].sum()
                    total_actual_value = project_data_with_targets['stands_value'].sum()
                    total_target_value = project_data_with_targets['target_value'].sum()
                    total_value_variance = total_actual_value - total_target_value
                    
                    # Format total variance without colors
                    if total_value_variance >= 0:
                        total_value_variance_text = f"+${total_value_variance:,.2f}"
                    else:
                        total_value_variance_text = f"-${abs(total_value_variance):,.2f}"
                    
                    value_table_data.append([
                        'TOTAL',
                        str(int(total_actual_stands)),
                        f"${total_actual_value:,.2f}",
                        f"${total_target_value:,.2f}",
                        total_value_variance_text
                    ])
                
                value_table = Table(value_table_data, colWidths=[2*inch, 0.8*inch, 1.5*inch, 1.5*inch, 1.5*inch])
                
                # Define base table styles
                value_table_styles = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 9),
                ]

                # Conditionally add bold/colored footer only if multiple rows exist
                if len(project_data_with_targets) > 1:
                    value_table_styles.extend([
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ])

                value_table.setStyle(TableStyle(value_table_styles))
                
                story.append(value_table)
                story.append(Spacer(1, 20))
                
                # Value vs Target Bar Chart
                value_chart_img = self.create_value_vs_target_chart(project_data_with_targets, 
                                                                 f"Sales Value vs Target ({report_type.title()})")
                if value_chart_img:
                    story.append(Paragraph("Sales Value vs Target Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    img_buffer2 = io.BytesIO(value_chart_img.getvalue())
                    story.append(Image(img_buffer2, width=7*inch, height=4*inch))
                    story.append(Spacer(1, 30))

            # Agent Sales Performance Table
            if not data['agent_data'].empty:
                # Aggregate agent data by agent_name
                agent_summary = data['agent_data'].groupby('agent_name').agg({
                    'stands_sold': 'sum',
                    'total_sales': 'sum'
                }).reset_index().sort_values('total_sales', ascending=False)

                if not agent_summary.empty:
                    story.append(Paragraph("Agent Sales Performance", subtitle_style))
                    story.append(Spacer(1, 12))

                    agent_table_data = [['Agent Name', 'Stands Sold', 'Total Sales Value ($)']]

                    total_agent_stands = 0
                    total_agent_sales = 0

                    for _, row in agent_summary.iterrows():
                        agent_name = str(row['agent_name']) if pd.notna(row['agent_name']) else 'Unknown Agent'
                        stands_sold = int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0
                        total_sales = float(row['total_sales']) if pd.notna(row['total_sales']) else 0

                        total_agent_stands += stands_sold
                        total_agent_sales += total_sales

                        agent_table_data.append([
                            agent_name,
                            str(stands_sold),
                            f"${total_sales:,.2f}"
                        ])

                    # Add totals row
                    agent_table_data.append([
                        'TOTAL',
                        str(total_agent_stands),
                        f"${total_agent_sales:,.2f}"
                    ])

                    agent_table = Table(agent_table_data, colWidths=[3*inch, 1.5*inch, 2.5*inch])
                    agent_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 10),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                        ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                        ('FONTSIZE', (0, 1), (-1, -2), 9),
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ]))

                    story.append(agent_table)
                    story.append(Spacer(1, 30))
            
            # Collections Analysis
            try:
                # Query collections data from transactions table - simpler query
                collections_query = f"""
                SELECT 
                    DATE(transaction_date) AS collection_date,
                    SUM(amount) AS daily_total
                FROM transactions
                WHERE deleted = 0 
                  AND transaction_type_id = 3 
                  AND suspense = 1 
                  AND posted = 0
                  AND DATE(transaction_date) >= '{start_date.strftime('%Y-%m-%d')}' 
                  AND DATE(transaction_date) <= '{end_date.strftime('%Y-%m-%d')}'
                GROUP BY DATE(transaction_date)
                ORDER BY DATE(transaction_date)
                """
                
                logger.info(f"Collections query: {collections_query}")
                collections_df = cache_utils.cached_read_sql(session.get('user_id'), self.engine, collections_query)
                logger.info(f"Collections data retrieved: {len(collections_df)} rows")
                
                if not collections_df.empty and len(collections_df) > 0:
                    total_collections = collections_df['daily_total'].sum()
                    
                    story.append(Paragraph("Collections Analysis", subtitle_style))
                    story.append(Spacer(1, 12))
                    
                    # Collections Summary
                    collections_summary_data = [
                        ['Metric', 'Amount ($)'],
                        ['Total Collections', f"${total_collections:,.2f}"],
                        ['Collection Days', str(len(collections_df))],
                        ['Average per Day', f"${(total_collections / len(collections_df)):,.2f}"]
                    ]
                    
                    collections_summary_table = Table(collections_summary_data, colWidths=[2.5*inch, 1.5*inch])
                    collections_summary_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 10),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ]))
                    
                    story.append(collections_summary_table)
                    story.append(Spacer(1, 20))
                    
                    # Daily Collections Table
                    if len(collections_df) <= 31:  # Show table if 31 days or less
                        story.append(Paragraph("Daily Collections Detail", subtitle_style))
                        story.append(Spacer(1, 12))
                        
                        collections_detail_data = [['Date', 'Collections ($)']]
                        for _, row in collections_df.iterrows():
                            date_str = row['collection_date'].strftime('%Y-%m-%d') if pd.notna(row['collection_date']) else 'N/A'
                            amount = float(row['daily_total']) if pd.notna(row['daily_total']) else 0
                            collections_detail_data.append([date_str, f"${amount:,.2f}"])
                        
                        # Add totals row
                        collections_detail_data.append(['TOTAL', f"${total_collections:,.2f}"])
                        
                        detail_table = Table(collections_detail_data, colWidths=[2*inch, 2*inch])
                        detail_table.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, 0), 10),
                            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                            ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                            ('GRID', (0, 0), (-1, -1), 1, colors.black),
                            ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                            ('FONTSIZE', (0, 1), (-1, -2), 8),
                            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                        ]))
                        story.append(detail_table)
                    else:
                        # For longer periods, show monthly summary
                        story.append(Paragraph("Collections by Month", subtitle_style))
                        story.append(Spacer(1, 12))
                        
                        collections_df['month'] = pd.to_datetime(collections_df['collection_date']).dt.to_period('M')
                        monthly_collections = collections_df.groupby('month')['daily_total'].sum().reset_index()
                        
                        monthly_data = [['Month', 'Collections ($)']]
                        for _, row in monthly_collections.iterrows():
                            month_str = str(row['month'])
                            amount = float(row['daily_total'])
                            monthly_data.append([month_str, f"${amount:,.2f}"])
                        
                        monthly_data.append(['TOTAL', f"${total_collections:,.2f}"])
                        
                        monthly_table = Table(monthly_data, colWidths=[2*inch, 2*inch])
                        monthly_table.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('FONTSIZE', (0, 0), (-1, 0), 10),
                            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                            ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                            ('GRID', (0, 0), (-1, -1), 1, colors.black),
                            ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                            ('FONTSIZE', (0, 1), (-1, -2), 9),
                            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                        ]))
                        story.append(monthly_table)
                    
                    story.append(Spacer(1, 30))
                else:
                    logger.info("No collections data found for the selected period")
                    
            except Exception as e:
                logger.error(f"Error generating collections analysis: {str(e)}", exc_info=True)
            
            # Monthly breakdown for single-project yearly reports
            if report_type == "yearly":
                project_count = self.get_project_count()
                if project_count == 1:
                    # Get the single project ID
                    project_data = data['project_data']
                    if not project_data.empty:
                        project_id = int(project_data.iloc[0]['project_id'])
                        project_name = project_data.iloc[0]['project_name']
                        
                        # Get monthly breakdown for this project
                        monthly_data = self.get_monthly_breakdown_for_project(project_id, start_date.year)
                        
                        if not monthly_data.empty:
                            story.append(Paragraph(f"Monthly Breakdown - {project_name}", subtitle_style))
                            story.append(Spacer(1, 12))
                            
                            # Create monthly breakdown table
                            monthly_table_data = [['Month', 'Stands Sold', 'Sales Value ($)', 'Deposit Received ($)']]
                            
                            total_stands_monthly = 0
                            total_value_monthly = 0
                            total_deposit_monthly = 0
                            
                            for _, row in monthly_data.iterrows():
                                month_name = row['month_name'] if pd.notna(row['month_name']) else 'Unknown'
                                stands = int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0
                                value = float(row['total_value']) if pd.notna(row['total_value']) else 0
                                deposit = float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0
                                
                                total_stands_monthly += stands
                                total_value_monthly += value
                                total_deposit_monthly += deposit
                                
                                monthly_table_data.append([
                                    month_name,
                                    str(stands),
                                    f"${value:,.2f}",
                                    f"${deposit:,.2f}"
                                ])
                            
                            # Add totals row
                            monthly_table_data.append([
                                'TOTAL',
                                str(total_stands_monthly),
                                f"${total_value_monthly:,.2f}",
                                f"${total_deposit_monthly:,.2f}"
                            ])
                            
                            monthly_table = Table(monthly_table_data, colWidths=[1.5*inch, 1.5*inch, 2*inch, 2*inch])
                            monthly_table.setStyle(TableStyle([
                                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                                ('FONTSIZE', (0, 0), (-1, 0), 10),
                                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                                ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                                ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                                ('FONTSIZE', (0, 1), (-1, -2), 9),
                                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                            ]))
                            
                            story.append(monthly_table)
                            story.append(Spacer(1, 30))
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info in connected database (including file content)
            try:
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary_data, 'sales')
                logger.info(f"Sales report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Sales report: {e}")
            return None, f"Failed to generate Sales report: {str(e)}"
    
    def generate_stands_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Stands Inventory Report"""
        try:
            # Get data with phase grouping
            data = self.get_custom_data(start_date, end_date, report_type, phase_grouping)
            if not data:
                return None, "No data available for the selected period"
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename with user ID to ensure uniqueness
            filename = f"stands_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'stands')
            story.extend(cover_story)
            
            # Custom styles for content pages
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1, 
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Stands Inventory Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()}", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Stands Summary
            summary_data = data['summary']
            summary_table_data = [
                ['Metric', 'Count'],
                ['Total Stands Sold', str(summary_data['total_stands_sold'] or 0)],
                ['Total Stands Available', str(summary_data['total_stands_available'] or 0)],
                ['Total Stands Reserved', str(summary_data['total_stands_reserved'] or 0)],
                ['Total Stands in Inventory', str((summary_data['total_stands_sold'] or 0) + 
                                                 (summary_data['total_stands_available'] or 0) + 
                                                 (summary_data['total_stands_reserved'] or 0))]
            ]
            
            summary_table = Table(summary_table_data, colWidths=[3*inch, 2*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
            ]))
            
            story.append(Paragraph("Stands Inventory Summary", subtitle_style))
            story.append(summary_table)
            story.append(Spacer(1, 30))
            
            # Stands Status by Project (using stands_data from get_custom_data)
            if not data.get('stands_data', pd.DataFrame()).empty:
                # Use the project_data query logic to get stands_sold for consistency with other reports
                stands_status_data = data['project_data'].copy()
                
                # Create a mapping of project_id to project_name from project_data
                project_id_mapping = data['project_data'][['project_id', 'project_name']].set_index('project_id')['project_name'].to_dict()
                
                # Map project names to stands_df
                stands_data_with_names = data['stands_data'].copy()
                stands_data_with_names['project_name'] = stands_data_with_names['project_id'].map(project_id_mapping).fillna('Unknown Project')
                
                # Add stands_status data to the filtered project_data
                stands_status_with_targets = stands_data_with_names.merge(
                    data['project_data'][['project_id', 'stands_sold', 'stands_value']],
                    on='project_id',
                    how='left',
                    suffixes=('_status', '_sales')
                )
                
                # Add target information to stands status data
                target_stands_list = []
                target_value_list = []
                
                for _, row in stands_status_with_targets.iterrows():
                    project_id = row['project_id']
                    project_targets = self.get_project_targets(project_id, start_date, end_date, report_type)
                    target_stands_list.append(project_targets['stands_target'] or 0)
                    target_value_list.append(project_targets['sales_target'] or 0)
                
                stands_status_with_targets['target_stands'] = target_stands_list
                stands_status_with_targets['target_value'] = target_value_list
                
                # Table: Stand Status by Project
                story.append(Paragraph("Stand Status by Project", subtitle_style))

                # Aggregate stands status by project
                stands_status_with_targets = stands_status_with_targets.groupby(['project_id', 'project_name']).agg({
                    'stands_sold_sales': 'sum',
                    'stands_reserved': 'sum',
                    'stands_available': 'sum'
                }).reset_index()

                # Recalculate targets for aggregated projects
                target_stands_list = []
                for _, row in stands_status_with_targets.iterrows():
                    project_targets = self.get_project_targets(row['project_id'], start_date, end_date, report_type)
                    target_stands_list.append(project_targets['stands_target'] or 0)
                stands_status_with_targets['target_stands'] = target_stands_list

                status_table_data = [['Project Name', 'Stands Sold', 'Stands Reserved', 'Stands Available', 'Target Stands', 'Total Stands']]

                for _, row in stands_status_with_targets.iterrows():
                    stands_sold = int(row['stands_sold_sales']) if pd.notna(row['stands_sold_sales']) else 0
                    stands_reserved = int(row['stands_reserved']) if pd.notna(row['stands_reserved']) else 0
                    stands_available = int(row['stands_available']) if pd.notna(row['stands_available']) else 0
                    target_stands = int(row['target_stands']) if pd.notna(row['target_stands']) else 0
                    total_stands = stands_sold + stands_reserved + stands_available
                    
                    # Get phase_name if available
                    
                    phase_name = str(row['phase_name']) if pd.notna(row.get('phase_name')) else 'Unassigned'
                    
                    status_table_data.append([

                       
                        (str(row['project_name']) if pd.notna(row['project_name']) else 'Unknown Project')+'...'+ phase_name,
                        str(stands_sold),
                        str(stands_reserved),
                        str(stands_available),
                        str(target_stands),
                        str(total_stands)
                    ])
                
                # Add totals row
                if len(stands_status_with_targets) > 1:
                    total_sold = stands_status_with_targets['stands_sold_sales'].sum()
                    total_reserved = stands_status_with_targets['stands_reserved'].sum()
                    total_available = stands_status_with_targets['stands_available'].sum()
                    total_target = stands_status_with_targets['target_stands'].sum()
                    total_all = total_sold + total_reserved + total_available
                    
                    status_table_data.append([
                        'TOTAL', 
                        str(int(total_sold)),
                        str(int(total_reserved)),
                        str(int(total_available)),
                        str(int(total_target)),
                        str(int(total_all))
                    ])
                
                status_table = Table(status_table_data, colWidths=[2.5*inch, 1.0*inch, 1.0*inch, 1.0*inch, 1.0*inch, 1.0*inch])
                
                # Define base table styles
                status_table_styles = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 9),
                ]

                # Conditionally add bold/colored footer only if multiple rows exist
                if len(stands_status_with_targets) > 1:
                    status_table_styles.extend([
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ])

                status_table.setStyle(TableStyle(status_table_styles))
                
                story.append(status_table)
                story.append(Spacer(1, 30))
                
                # Stands vs Target Bar Chart
                stands_chart_img = self.create_stands_vs_target_chart(stands_status_with_targets, 
                                                                   f"Stands Sold vs Target ({report_type.title()})")
                if stands_chart_img:
                    story.append(Paragraph("Stands Sold vs Target Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    img_buffer = io.BytesIO(stands_chart_img.getvalue())
                    story.append(Image(img_buffer, width=7*inch, height=4*inch))
                    story.append(Spacer(1, 30))
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info in connected database (including file content)
            try:
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary_data, 'stands')
                logger.info(f"Stands report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Stands report: {e}")
            return None, f"Failed to generate Stands report: {str(e)}"
    
    def generate_customer_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Customer Account Report"""
        try:
            # Get data with phase grouping
            data = self.get_custom_data(start_date, end_date, report_type, phase_grouping)
            if not data:
                return None, "No data available for the selected period"
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename with user ID to ensure uniqueness
            filename = f"customer_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'customer')
            story.extend(cover_story)
            
            # Custom styles for content pages
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1, 
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Customer Account Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()}", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Customer Account Summary
            if not data['customer_data'].empty:
                customer_summary = data['customer_data'].copy()
                
                summary_table_data = [['Status', 'Count', 'Total Deposit ($)']]
                
                for _, row in customer_summary.iterrows():
                    status = str(row['status']) if pd.notna(row['status']) else 'Unknown'
                    count = int(row['count']) if pd.notna(row['count']) else 0
                    total_deposit = float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0
                    
                    summary_table_data.append([
                        status,
                        str(count),
                        f"${total_deposit:,.2f}"
                    ])
                
                # Add totals row
                total_count = customer_summary['count'].sum()
                total_deposit = customer_summary['total_deposit'].sum()
                
                summary_table_data.append([
                    'TOTAL',
                    str(int(total_count)),
                    f"${total_deposit:,.2f}"
                ])
                
                summary_table = Table(summary_table_data, colWidths=[2*inch, 1.5*inch, 2*inch])
                
                # Define base table styles
                summary_table_styles = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 12),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 10),
                ]

                # Conditionally add bold/colored footer only if multiple rows exist
                if len(customer_summary) > 1:
                    summary_table_styles.extend([
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ])

                summary_table.setStyle(TableStyle(summary_table_styles))
                
                story.append(Paragraph("Customer Account Summary", subtitle_style))
                story.append(summary_table)
                story.append(Spacer(1, 30))
                
                # Customer Status Chart
                customer_chart_img = self.create_customer_status_chart(customer_summary, 
                                                                    f"Customer Account Status Distribution ({report_type.title()})")
                if customer_chart_img:
                    story.append(Paragraph("Customer Account Status Distribution", subtitle_style))
                    story.append(Spacer(1, 12))
                    img_buffer = io.BytesIO(customer_chart_img.getvalue())
                    story.append(Image(img_buffer, width=7*inch, height=5*inch))
                    story.append(Spacer(1, 30))
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info in connected database (including file content)
            try:
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, data['summary'], 'customer')
                logger.info(f"Customer report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Customer report: {e}")
            return None, f"Failed to generate Customer report: {str(e)}"
    
    def generate_agent_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Agent Performance Report"""
        try:
            # Get data with phase grouping
            data = self.get_custom_data(start_date, end_date, report_type, phase_grouping)
            if not data:
                return None, "No data available for the selected period"
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename with user ID to ensure uniqueness
            filename = f"agent_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'agent')
            story.extend(cover_story)
            
            # Custom styles for content pages
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1, 
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Agent Performance Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()}", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Agent Sales Performance Summary Table (excluding sale_type_id = 3)
            if not data['agent_data'].empty:
                story.append(Paragraph("Agent Sales Performance Summary", subtitle_style))
                
                # Group by agent and sum up their performance
                agent_summary = data['agent_data'].groupby('agent_name').agg({
                    'stands_sold': 'sum',
                    'total_sales': 'sum'
                }).reset_index()
                
                # Sort by total sales descending
                agent_summary = agent_summary.sort_values('total_sales', ascending=False)
                
                # Create summary table
                summary_table_data = [['Rank', 'Agent Name', 'Stands Sold', 'Total Sales ($)']]
                
                for idx, (_, row) in enumerate(agent_summary.iterrows(), 1):
                    summary_table_data.append([
                        str(idx),
                        str(row['agent_name']),
                        str(int(row['stands_sold'])),
                        f"${float(row['total_sales']):,.2f}"
                    ])
                
                summary_table = Table(summary_table_data, colWidths=[0.5*inch, 2*inch, 1*inch, 1.5*inch])
                summary_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                ]))
                
                story.append(summary_table)
                story.append(Spacer(1, 30))
            
            # Agent Sales Performance by Project Table
            if not data['agent_data'].empty:
                story.append(Paragraph("Agent Sales Performance by Project and Phase", subtitle_style))
                story.append(Spacer(1, 12))

                # Group agent sales by project and phase
                projects_df = data['agent_data'][['project_id', 'project_name']].drop_duplicates().sort_values('project_name')
                for _, project_row in projects_df.iterrows():
                    project_id = project_row['project_id']
                    project_name = project_row['project_name'] if pd.notna(project_row['project_name']) else 'Unknown Project'
                    story.append(Paragraph(f"Project: {project_name}", styles['Heading4']))
                    story.append(Spacer(1, 6))

                    project_df = data['agent_data'][data['agent_data']['project_id'] == project_id].copy()
                    if project_df.empty:
                        story.append(Paragraph("No agent sales data for this project.", meta_style))
                        story.append(Spacer(1, 18))
                        continue

                    value_pivot = project_df.pivot_table(
                        index='agent_name',
                        columns='phase_name',
                        values='total_sales',
                        aggfunc='sum',
                        fill_value=0
                    )

                    stands_pivot = project_df.pivot_table(
                        index='agent_name',
                        columns='phase_name',
                        values='stands_sold',
                        aggfunc='sum',
                        fill_value=0
                    )

                    phase_cols = sorted(value_pivot.columns.tolist())
                    value_pivot['Agent Total ($)'] = value_pivot.sum(axis=1)
                    stands_pivot['Agent Total Stands'] = stands_pivot.sum(axis=1)

                    # Add new display columns for targets
                    display_columns = [
                        'Agent Name',
                        *phase_cols,
                        'Agent\nTotal\n($)',
                        'Agent\nTotal\nStands',
                        'Period\nTarget\n',
                        'Stands\nTarget\n'
                    ]
                    table_data = [display_columns]

                    # Open a lightweight DB connection to fetch per-agent targets
                    engine_local = create_engine(self.db_connection_string)
                    conn_local = engine_local.connect()

                    # Accumulators for target totals
                    period_target_total = 0.0
                    stands_target_total = 0

                    for agent_name in value_pivot.index:
                        row_vals = [str(agent_name)]
                        for phase in phase_cols:
                            sales_value = value_pivot.at[agent_name, phase]
                            stands_count = stands_pivot.at[agent_name, phase] if phase in stands_pivot.columns else 0
                            formatted_cell = f"${sales_value:,.2f}\n({int(stands_count)} stands)"
                            row_vals.append(formatted_cell)

                        # Total sales and stands for the agent
                        total_sales_val = float(value_pivot.at[agent_name, 'Agent Total ($)'])
                        total_stands_val = int(stands_pivot.at[agent_name, 'Agent Total Stands'])

                        # Fetch the most relevant agent target row (prefer matching month if available)
                        try:
                            target_query = text("""
                                SELECT monthly_target, weekly_target, yearly_target, stands_target, target_month
                                FROM analytic_agent_targets
                                WHERE project_id = :project_id AND agent_name = :agent_name
                                ORDER BY (target_month IS NOT NULL) DESC, target_month DESC
                                LIMIT 1
                            """)
                            target_row = conn_local.execute(target_query, {"project_id": project_id, "agent_name": agent_name}).fetchone()
                        except Exception:
                            target_row = None

                        monthly_target = None
                        weekly_target = None
                        yearly_target = None
                        stands_target = None
                        if target_row:
                            monthly_target, weekly_target, yearly_target, stands_target, _ = target_row

                        # Choose period-specific target based on requested report_type
                        if report_type == 'yearly':
                            period_target = yearly_target
                        elif report_type == 'weekly':
                            period_target = weekly_target
                        else:  # monthly or custom/default -> use monthly_target
                            period_target = monthly_target

                        # Append totals (without inline targets)
                        row_vals.append(f"${total_sales_val:,.2f}")
                        row_vals.append(f"{total_stands_val}")

                        # Also include explicit period target and stands target columns for clarity
                        if period_target is not None and not pd.isna(period_target):
                            row_vals.append(f"${float(period_target):,.2f}")
                            try:
                                period_target_total += float(period_target)
                            except Exception:
                                pass
                        else:
                            row_vals.append('-')

                        if stands_target is not None and not pd.isna(stands_target):
                            row_vals.append(str(int(stands_target)))
                            try:
                                stands_target_total += int(stands_target)
                            except Exception:
                                pass
                        else:
                            row_vals.append('-')

                        table_data.append(row_vals)

                    # Close local connection
                    conn_local.close()
                    engine_local.dispose()

                    # Add totals row for the project
                    total_row = ['TOTAL']
                    for phase in phase_cols:
                        phase_total_sales = value_pivot[phase].sum()
                        phase_total_stands = stands_pivot[phase].sum() if phase in stands_pivot.columns else 0
                        total_row.append(f"${phase_total_sales:,.2f}\n({int(phase_total_stands)} stands)")
                    actual_total_sales = float(value_pivot['Agent Total ($)'].sum())
                    actual_total_stands = int(stands_pivot['Agent Total Stands'].sum())

                    total_row.append(f"${actual_total_sales:,.2f}")
                    total_row.append(str(actual_total_stands))

                    # Targets totals and variances
                    if period_target_total and period_target_total > 0:
                        sales_variance = actual_total_sales - period_target_total
                        total_row.append(f"${period_target_total:,.2f}\nVar-${sales_variance:,.2f}\n")
                    else:
                        total_row.append('-')

                    if stands_target_total and stands_target_total > 0:
                        stands_variance = actual_total_stands - stands_target_total
                        total_row.append(f"{stands_target_total}\nVar: {stands_variance:+d}\n")
                    else:
                        total_row.append('-')
                    table_data.append(total_row)

                    # Build table column widths
                    num_columns = len(display_columns)
                    agent_col_width = 1.5 * inch
                    other_col_width = max(0.6 * inch, (7.5 * inch - agent_col_width) / (num_columns - 1))
                    col_widths = [agent_col_width] + [other_col_width] * (num_columns - 1)

                    agent_table = Table(table_data, colWidths=col_widths, repeatRows=1)
                    agent_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F3559')),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 9),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 1), (-1, -1), 8),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                        ('LEFTPADDING', (0, 0), (-1, -1), 3),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
                        ('TOPPADDING', (0, 0), (-1, -1), 2),
                        ('BOTTOMPADDING', (0, 1), (-1, -1), 2),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e9ecef')),
                    ]))

                    story.append(agent_table)
                    story.append(Spacer(1, 18))

                story.append(Spacer(1, 12))

            # Agent sales chart
            if not data['agent_data'].empty:
                agent_chart_img = self.create_agent_sales_chart(data['agent_data'], 
                                                              f"Agent Sales Performance ({report_type.title()})")
                if agent_chart_img:
                    story.append(Paragraph("Agent Sales Performance Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    
                    # chart image
                    img_buffer3 = io.BytesIO(agent_chart_img.getvalue())
                    story.append(Image(img_buffer3, width=7*inch, height=4*inch))
                    story.append(PageBreak())
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info in connected database (including file content)
            try:
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, data['summary'], 'agent')
                logger.info(f"Agent report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Agent report: {e}")
            return None, f"Failed to generate Agent report: {str(e)}"
    
    def generate_cancellations_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Cancellations Report from terminated_accounts table"""
        try:
            # Get data
            data = self.get_cancellations_data(start_date, end_date, report_type)
            if not data:
                return None, "No cancellation data available for the selected period"
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename with user ID to ensure uniqueness
            filename = f"cancellations_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # Remove existing file if it exists to avoid permission issues
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except Exception as e:
                    print(f"Warning: Could not delete existing report: {e}")
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'cancellations')
            story.extend(cover_story)
            
            # Custom styles for content pages
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1, 
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Cancellations Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()}", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Cancellations Summary
            summary_data = data['summary']
            summary_table_data = [
                ['Metric', 'Value'],
                ['Total Cancellations', str(summary_data['total_cancellations'] or 0)],
                ['Total Stand Value Cancelled', f"${summary_data['total_stand_value'] or 0:,.2f}"]
            ]
            
            summary_table = Table(summary_table_data, colWidths=[3*inch, 2*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
            ]))
            
            story.append(Paragraph("Cancellations Summary", subtitle_style))
            story.append(summary_table)
            story.append(Spacer(1, 30))
            
            # Detailed Cancellations List
            if not data['cancellations_data'].empty:
                story.append(Paragraph("Detailed Cancellations List", subtitle_style))
                story.append(Spacer(1, 12))
                
                # Create styles for table cells
                cell_style = styles['Normal']
                cell_style.fontSize = 9
                
                cancellations_table_data = [['General Plan', 'Termination Date', 'Account Number', 'Account Name', 'Agent Name', 'Stand Value ($)', 'Cancellation Reason']]
                
                for _, row in data['cancellations_data'].iterrows():
                    general_plan_name = str(row['general_plan_name']) if pd.notna(row.get('general_plan_name')) else 'Unassigned'
                    termination_date = row['termination_date'].strftime('%Y-%m-%d') if pd.notna(row['termination_date']) else 'N/A'
                    account_number = str(row['account_number']) if pd.notna(row['account_number']) else 'N/A'
                    account_name = str(row['account_name']) if pd.notna(row['account_name']) else 'N/A'
                    agent_name = str(row['agent_name']) if pd.notna(row['agent_name']) else 'Not Assigned'
                    stand_value = f"${float(row['stand_value']) or 0:,.2f}" if pd.notna(row['stand_value']) else '$0.00'
                    reason = str(row['reason']) if pd.notna(row['reason']) else 'Not Specified'
                    
                    # Wrap reason and account_name text in Paragraph for multi-line support
                    account_name_paragraph = Paragraph(account_name, cell_style)
                    reason_paragraph = Paragraph(reason, cell_style)
                    
                    cancellations_table_data.append([
                        general_plan_name,
                        termination_date,
                        account_number,
                        account_name_paragraph,
                        agent_name,
                        stand_value,
                        reason_paragraph
                    ])
                
                # Add totals row if multiple records
                if len(data['cancellations_data']) > 1:
                    total_stand_value = data['cancellations_data']['stand_value'].sum()
                    cancellations_table_data.append([
                        'TOTAL',
                        '', 
                        '',
                        '',
                        str(len(data['cancellations_data'])),
                        f"${total_stand_value:,.2f}",
                        ''
                    ])
                
                cancellations_table = Table(cancellations_table_data, colWidths=[0.9*inch, 1.0*inch, 1.0*inch, 1.2*inch, 1.0*inch, 1.0*inch, 1.5*inch])
                
                # Define table styles with multi-line support
                cancellations_styles = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (3, -1), 'CENTER'),
                    ('ALIGN', (2, 1), (2, -1), 'LEFT'),
                    ('ALIGN', (5, 0), (5, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 8),
                    ('LEFTPADDING', (2, 0), (2, -1), 6),
                    ('RIGHTPADDING', (2, 0), (2, -1), 6),
                    ('LEFTPADDING', (5, 0), (5, -1), 6),
                    ('RIGHTPADDING', (5, 0), (5, -1), 6),
                    ('TOPPADDING', (0, 1), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 1), (-1, -1), 8),
                ]
                
                # Conditionally add bold/colored footer only if multiple rows exist
                if len(data['cancellations_data']) > 1:
                    cancellations_styles.extend([
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ])
                
                cancellations_table.setStyle(TableStyle(cancellations_styles))
                story.append(cancellations_table)
                story.append(Spacer(1, 30))
                
                # Cancellations by Month Chart
                cancellations_chart_img = self.create_cancellations_trend_chart(data['cancellations_data'], 
                                                                   f"Cancellations Trend ({report_type.title()})")
                if cancellations_chart_img:
                    story.append(Paragraph("Cancellations Trend Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    img_buffer = io.BytesIO(cancellations_chart_img.getvalue())
                    story.append(Image(img_buffer, width=7*inch, height=4*inch))
                    story.append(Spacer(1, 30))
            
            # Build PDF
            try:
                doc.build(story)
            except PermissionError as pe:
                print(f"Permission denied when writing to {filepath}: {pe}")
                return None, f"Permission denied: The file may be open in another program. Please close any open PDFs and try again."
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info in connected database (including file content)
            try:
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary_data, 'cancellations')
                logger.info(f"Cancellations report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Cancellations report: {e}")
            return None, f"Failed to generate Cancellations report: {str(e)}"
    
    def get_timeline_yearly_data(self):
        """Get yearly summary for all projects combined"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            query = """
            SELECT 
                YEAR(ca.registration_date) as year,
                COUNT(*) as stands_sold,
                SUM(ca.stand_value) as total_sales_value,
                SUM(ca.deposit_amount) as total_deposit,
                COUNT(DISTINCT ca.customer_id) as total_customers,
                COUNT(DISTINCT ca.agent_id) as total_agents,
                COUNT(DISTINCT ca.project_id) as total_projects_active
            FROM customer_accounts ca
            WHERE ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY YEAR(ca.registration_date)
            ORDER BY YEAR(ca.registration_date) DESC
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            return df
        except Exception as e:
            print(f"Error getting timeline yearly data: {e}")
            return pd.DataFrame()
    
    def get_timeline_monthly_data(self, year):
        """Get monthly summary for all projects combined for a specific year"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            query = f"""
            SELECT 
                MONTH(ca.registration_date) as month,
                MONTHNAME(ca.registration_date) as month_name,
                COUNT(*) as stands_sold,
                SUM(ca.stand_value) as total_sales_value,
                SUM(ca.deposit_amount) as total_deposit,
                COUNT(DISTINCT ca.customer_id) as total_customers,
                COUNT(DISTINCT ca.agent_id) as total_agents,
                COUNT(DISTINCT ca.project_id) as total_projects_active
            FROM customer_accounts ca
            WHERE YEAR(ca.registration_date) = {year}
                AND ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY MONTH(ca.registration_date), MONTHNAME(ca.registration_date)
            ORDER BY MONTH(ca.registration_date)
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            return df
        except Exception as e:
            print(f"Error getting timeline monthly data: {e}")
            return pd.DataFrame()
    
    def get_timeline_weekly_data(self, year, month):
        """Get weekly summary for all projects combined for a specific month"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            query = f"""
            SELECT 
                WEEK(ca.registration_date) as week_number,
                YEAR(ca.registration_date) as week_year,
                DATE_FORMAT(ca.registration_date, '%Y-%m-%d') as week_start_date,
                COUNT(*) as stands_sold,
                SUM(ca.stand_value) as total_sales_value,
                SUM(ca.deposit_amount) as total_deposit,
                COUNT(DISTINCT ca.customer_id) as total_customers,
                COUNT(DISTINCT ca.agent_id) as total_agents,
                COUNT(DISTINCT ca.project_id) as total_projects_active
            FROM customer_accounts ca
            WHERE YEAR(ca.registration_date) = {year}
                AND MONTH(ca.registration_date) = {month}
                AND ca.deleted = 0 AND ca.sale_type_id != 3
            GROUP BY WEEK(ca.registration_date), YEAR(ca.registration_date)
            ORDER BY WEEK(ca.registration_date)
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            return df
        except Exception as e:
            print(f"Error getting timeline weekly data: {e}")
            return pd.DataFrame()
    
    def get_timeline_daily_data(self, year, month, week_number=None, specific_date=None):
        """Get daily summary for all projects combined"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            
            if specific_date:
                # Get data for a specific date
                query = f"""
                SELECT 
                    DATE(ca.registration_date) as date,
                    DAYNAME(ca.registration_date) as day_name,
                    COUNT(*) as stands_sold,
                    SUM(ca.stand_value) as total_sales_value,
                    SUM(ca.deposit_amount) as total_deposit,
                    COUNT(DISTINCT ca.customer_id) as total_customers,
                    COUNT(DISTINCT ca.agent_id) as total_agents,
                    COUNT(DISTINCT ca.project_id) as total_projects_active
                FROM customer_accounts ca
                WHERE DATE(ca.registration_date) = '{specific_date}'
                    AND ca.deleted = 0 AND ca.sale_type_id != 3
                GROUP BY DATE(ca.registration_date), DAYNAME(ca.registration_date)
                """
            else:
                # Get data for all days in a week
                query = f"""
                SELECT 
                    DATE(ca.registration_date) as date,
                    DAYNAME(ca.registration_date) as day_name,
                    COUNT(*) as stands_sold,
                    SUM(ca.stand_value) as total_sales_value,
                    SUM(ca.deposit_amount) as total_deposit,
                    COUNT(DISTINCT ca.customer_id) as total_customers,
                    COUNT(DISTINCT ca.agent_id) as total_agents,
                    COUNT(DISTINCT ca.project_id) as total_projects_active
                FROM customer_accounts ca
                WHERE YEAR(ca.registration_date) = {year}
                    AND MONTH(ca.registration_date) = {month}
                    AND WEEK(ca.registration_date) = {week_number}
                    AND ca.deleted = 0 AND ca.sale_type_id != 3
                GROUP BY DATE(ca.registration_date), DAYNAME(ca.registration_date)
                ORDER BY DATE(ca.registration_date)
                """
            
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            return df
        except Exception as e:
            print(f"Error getting timeline daily data: {e}")
            return pd.DataFrame()
    
    def get_timeline_agent_performance(self, start_date, end_date):
        """Get agent performance data aggregated from all projects"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            query = f"""
            SELECT 
                a.id as agent_id,
                CONCAT(a.first_name, ' ', a.last_name) as agent_name,
                COUNT(ca.id) as total_stands_sold,
                SUM(ca.stand_value) as total_sales_value,
                SUM(ca.deposit_amount) as total_deposit,
                COUNT(DISTINCT ca.customer_id) as unique_customers,
                COUNT(DISTINCT ca.project_id) as projects_worked
            FROM agents a
            LEFT JOIN customer_accounts ca ON a.id = ca.agent_id 
                AND ca.registration_date >= '{start_date}' 
                AND ca.registration_date <= '{end_date}'
                AND ca.deleted = 0 AND ca.sale_type_id != 3
            WHERE a.deleted = 0
            GROUP BY a.id, a.first_name, a.last_name
            ORDER BY total_sales_value DESC
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            return df
        except Exception as e:
            print(f"Error getting timeline agent performance: {e}")
            return pd.DataFrame()
    
    def get_timeline_project_summary(self, start_date, end_date):
        """Get project-wise summary data aggregated for timeline reports"""
        if not self.db_connection_string:
            return pd.DataFrame()
        
        try:
            engine = create_engine(self.db_connection_string)
            query = f"""
            SELECT 
                p.id as project_id,
                p.project_name,
                COUNT(ca.id) as stands_sold,
                SUM(ca.stand_value) as total_sales_value,
                SUM(ca.deposit_amount) as total_deposit,
                COUNT(DISTINCT ca.agent_id) as total_agents,
                COUNT(DISTINCT ca.customer_id) as total_customers
            FROM Projects p
            LEFT JOIN customer_accounts ca ON p.id = ca.project_id 
                AND ca.registration_date >= '{start_date}' 
                AND ca.registration_date <= '{end_date}'
                AND ca.deleted = 0 AND ca.sale_type_id != 3
            WHERE p.deleted = 0
            GROUP BY p.id, p.project_name
            ORDER BY total_sales_value DESC
            """
            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            engine.dispose()
            return df
        except Exception as e:
            print(f"Error getting timeline project summary: {e}")
            return pd.DataFrame()
    
    def generate_developed_stands_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Developed Stands Analysis Report grouped by General Plan"""
        try:
            if not self.db_connection_string:
                return None, "Database connection not available"
            
            engine = create_engine(self.db_connection_string)
            company_info = self.get_company_info()
            
            # Fetch stands data grouped by general plan
            with engine.connect() as connection:
                # Get total stands by general plan
                total_stands_query = text("""
                SELECT 
                    COALESCE(gp.name, 'Unassigned') AS general_plan_name,
                    COUNT(s.id) as total_count
                FROM stands s
                LEFT JOIN general_plans gp ON s.general_plan_id = gp.id
                GROUP BY s.general_plan_id, COALESCE(gp.name, 'Unassigned')
                ORDER BY COALESCE(gp.name, 'Unassigned')
                """)
                total_stands_df = cache_utils.cached_read_sql(session.get('user_id'), connection, total_stands_query)
                
                # Get sold stands by general plan
                sold_stands_query = text("""
                SELECT 
                    COALESCE(gp.name, 'Unassigned') AS general_plan_name,
                    COUNT(ca.id) as sold_count, 
                    COALESCE(SUM(ca.stand_value), 0) as sold_value            
                FROM customer_accounts ca
                LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
                WHERE ca.deleted = 0 and ca.sale_type_id != 3   
                GROUP BY ca.general_plan_id, COALESCE(gp.name, 'Unassigned')
                ORDER BY COALESCE(gp.name, 'Unassigned')
                """)
                sold_stands_df = cache_utils.cached_read_sql(session.get('user_id'), connection, sold_stands_query)
                
                # Get fully paid stands by general plan
                fully_paid_query = text("""
                SELECT 
                    COALESCE(gp.name, 'Unassigned') AS general_plan_name,
                    COUNT(ca.id) as fully_paid_count, 
                    COALESCE(SUM(ca.stand_value), 0) as fully_paid_value
                FROM customer_accounts ca
                LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
                WHERE ca.status = 'PAIDUP'
                GROUP BY ca.general_plan_id, COALESCE(gp.name, 'Unassigned')
                ORDER BY COALESCE(gp.name, 'Unassigned')
                """)
                fully_paid_df = cache_utils.cached_read_sql(session.get('user_id'), connection, fully_paid_query)
                
                # Get active stands by general plan
                active_stands_query = text("""
                SELECT 
                    COALESCE(gp.name, 'Unassigned') AS general_plan_name,
                    COUNT(ca.id) as active_count, 
                    COALESCE(SUM(ca.current_amount_paid), 0) as active_value
                FROM customer_accounts ca
                LEFT JOIN general_plans gp ON ca.general_plan_id = gp.id
                WHERE ca.status = 'ACTIVE'
                GROUP BY ca.general_plan_id, COALESCE(gp.name, 'Unassigned')
                ORDER BY COALESCE(gp.name, 'Unassigned')
                """)
                active_stands_df = cache_utils.cached_read_sql(session.get('user_id'), connection, active_stands_query)
            
            engine.dispose()
            
            # Merge all dataframes on general_plan_name for consolidated view
            consolidated_df = total_stands_df.copy()
            consolidated_df.columns = ['general_plan_name', 'total_count']
            consolidated_df = consolidated_df.merge(sold_stands_df, on='general_plan_name', how='left').fillna(0)
            consolidated_df = consolidated_df.merge(fully_paid_df, on='general_plan_name', how='left').fillna(0)
            consolidated_df = consolidated_df.merge(active_stands_df, on='general_plan_name', how='left').fillna(0)
            
            # Get overall totals
            total_count = int(consolidated_df['total_count'].sum())
            sold_count = int(consolidated_df['sold_count'].sum())
            sold_value = float(consolidated_df['sold_value'].sum())
            fully_paid_count = int(consolidated_df['fully_paid_count'].sum())
            fully_paid_value = float(consolidated_df['fully_paid_value'].sum())
            active_count = int(consolidated_df['active_count'].sum())
            active_value = float(consolidated_df['active_value'].sum())
            
            # Generate PDF
            filename = f"developed_stands_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except Exception as e:
                    print(f"Warning: Could not delete existing report: {e}")
            
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, 'custom', start_date, end_date, 'developed_stands')
            story.extend(cover_story)
            
            # Custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1,
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Developed Stands Analysis Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
            story.append(Spacer(1, 30))
            
            # Summary metrics table - breakdown by general plan
            summary_data = [
                ['General Plan', 'Total Stands', 'Sold Stands', 'Sold Value', 'Fully Paid', 'Fully Paid Value']
            ]
            
            for _, row in consolidated_df.iterrows():
                general_plan = str(row['general_plan_name']) if pd.notna(row.get('general_plan_name')) else 'Unassigned'
                summary_data.append([
                    general_plan,
                    str(int(row['total_count'])),
                    str(int(row['sold_count'])),
                    f"${float(row['sold_value']):,.0f}",
                    str(int(row['fully_paid_count'])),
                    f"${float(row['fully_paid_value']):,.0f}"
                ])
            
            # Add totals row
            summary_data.append([
                'TOTAL',
                str(total_count),
                str(sold_count),
                f"${sold_value:,.0f}",
                str(fully_paid_count),
                f"${fully_paid_value:,.0f}"
            ])
            
            summary_table = Table(summary_data, colWidths=[1.5*inch, 1.0*inch, 1.0*inch, 1.2*inch, 1.0*inch, 1.2*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('TOPPADDING', (0, 0), (-1, 0), 10),
                ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#d3d3d3")),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('TEXTCOLOR', (0, -1), (-1, -1), colors.black),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor("#f8f8f8")])
            ]))
            
            story.append(Paragraph("Developed Stands by General Plan", subtitle_style))
            story.append(summary_table)
            story.append(Spacer(1, 20))
            
            # Active stands breakdown
            active_data = [
                ['General Plan', 'Active Stands', 'Active Value']
            ]
            
            for _, row in consolidated_df.iterrows():
                general_plan = str(row['general_plan_name']) if pd.notna(row.get('general_plan_name')) else 'Unassigned'
                active_data.append([
                    general_plan,
                    str(int(row['active_count'])),
                    f"${float(row['active_value']):,.0f}"
                ])
            
            # Add totals for active stands
            active_data.append([
                'TOTAL',
                str(active_count),
                f"${active_value:,.0f}"
            ])
            
            active_table = Table(active_data, colWidths=[1.5*inch, 1.2*inch, 1.5*inch])
            active_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2C78BE")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('TOPPADDING', (0, 0), (-1, 0), 10),
                ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#d3d3d3")),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor("#f8f8f8")])
            ]))
            
            story.append(Paragraph("Active Stands by General Plan", subtitle_style))
            story.append(active_table)
            story.append(Spacer(1, 30))
            
            # Key metrics by general plan
            story.append(Paragraph("Key Metrics by General Plan", subtitle_style))
            
            metrics_table_data = [
                ['General Plan', 'Sold %', 'Fully Paid %', 'Active %']
            ]
            
            for _, row in consolidated_df.iterrows():
                general_plan = str(row['general_plan_name']) if pd.notna(row.get('general_plan_name')) else 'Unassigned'
                total = int(row['total_count'])
                sold_pct = (int(row['sold_count'])/total*100) if total > 0 else 0
                paid_pct = (int(row['fully_paid_count'])/total*100) if total > 0 else 0
                active_pct = (int(row['active_count'])/total*100) if total > 0 else 0
                
                metrics_table_data.append([
                    general_plan,
                    f"{sold_pct:.1f}%",
                    f"{paid_pct:.1f}%",
                    f"{active_pct:.1f}%"
                ])
            
            # Add overall totals
            metrics_table_data.append([
                'OVERALL',
                f"{(sold_count/total_count*100) if total_count > 0 else 0:.1f}%",
                f"{(fully_paid_count/total_count*100) if total_count > 0 else 0:.1f}%",
                f"{(active_count/total_count*100) if total_count > 0 else 0:.1f}%"
            ])
            
            metrics_table = Table(metrics_table_data, colWidths=[2*inch, 1.2*inch, 1.2*inch, 1.2*inch])
            metrics_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 11),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e0e0e0")),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor("#f0f0f0")])
            ]))
            
            story.append(metrics_table)
            story.append(Spacer(1, 30))
            
            # Build PDF
            try:
                doc.build(story)
            except PermissionError as pe:
                print(f"Permission denied when writing to {filepath}: {pe}")
                return None, f"Permission denied: The file may be open in another program. Please close any open PDFs and try again."
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info (including file content)
            try:
                summary_info = {
                    'total_stands': total_count,
                    'sold_stands': sold_count,
                    'sold_value': sold_value,
                    'fully_paid_stands': fully_paid_count,
                    'fully_paid_value': fully_paid_value,
                    'active_stands': active_count,
                    'active_value': active_value
                }
                self.store_report_and_metadata(filepath, filename, start_date, end_date, 'custom', summary_info, 'developed_stands')
                logger.info(f"Developed stands report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Developed Stands report: {e}")
            return None, f"Failed to generate Developed Stands report: {str(e)}"
    
    def generate_timeline_report(self, start_date, end_date, report_type="yearly", phase_grouping="class_category"):
        """Generate Timeline-Based Report (Aggregated from all projects)"""
        try:
            # Determine which data to fetch based on report_type
            if report_type == "yearly":
                timeline_data = self.get_timeline_yearly_data()
                if timeline_data.empty:
                    return None, "No yearly data available"
            elif report_type == "monthly":
                # For monthly, we need a year parameter - use current year if not specified
                year = start_date.year
                timeline_data = self.get_timeline_monthly_data(year)
                if timeline_data.empty:
                    return None, f"No monthly data available for year {year}"
            elif report_type == "weekly":
                # For weekly, we need year and month
                year = start_date.year
                month = start_date.month
                timeline_data = self.get_timeline_weekly_data(year, month)
                if timeline_data.empty:
                    return None, f"No weekly data available for {year}-{month:02d}"
            elif report_type == "daily":
                # For daily, get all days in the range
                timeline_data = self.get_timeline_daily_data(
                    start_date.year, 
                    start_date.month, 
                    week_number=None,
                    specific_date=None
                )
                if timeline_data.empty:
                    return None, "No daily data available"
            else:
                return None, f"Unknown timeline report type: {report_type}"
            
            # Get agent performance for the period
            agent_data = self.get_timeline_agent_performance(start_date, end_date)
            
            # Get project summary for the period
            project_data = self.get_timeline_project_summary(start_date, end_date)
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename
            filename = f"timeline_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'timeline')
            story.extend(cover_story)
            
            # Custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1,
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph(f"Timeline Report - {report_type.title()}", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()} (All Projects)", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Timeline Data Table
            story.append(Paragraph(f"Timeline Summary ({report_type.title()})", subtitle_style))
            
            # Build table based on report type
            if report_type == "yearly":
                table_data = [['Year', 'Stands Sold', 'Sales Value ($)', 'Deposit ($)', 'Customers', 'Agents', 'Projects']]
                for _, row in timeline_data.iterrows():
                    table_data.append([
                        str(int(row['year'])),
                        str(int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0),
                        f"${float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0:,.2f}",
                        f"${float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0:,.2f}",
                        str(int(row['total_customers']) if pd.notna(row['total_customers']) else 0),
                        str(int(row['total_agents']) if pd.notna(row['total_agents']) else 0),
                        str(int(row['total_projects_active']) if pd.notna(row['total_projects_active']) else 0)
                    ])
                col_widths = [0.8*inch, 1*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1*inch]
            
            elif report_type == "monthly":
                table_data = [['Month', 'Stands Sold', 'Sales Value ($)', 'Deposit ($)', 'Customers', 'Agents', 'Projects']]
                for _, row in timeline_data.iterrows():
                    table_data.append([
                        str(row['month_name']),
                        str(int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0),
                        f"${float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0:,.2f}",
                        f"${float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0:,.2f}",
                        str(int(row['total_customers']) if pd.notna(row['total_customers']) else 0),
                        str(int(row['total_agents']) if pd.notna(row['total_agents']) else 0),
                        str(int(row['total_projects_active']) if pd.notna(row['total_projects_active']) else 0)
                    ])
                col_widths = [1*inch, 1*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1*inch]
            
            else:  # weekly or daily
                table_data = [['Period', 'Stands Sold', 'Sales Value ($)', 'Deposit ($)', 'Customers', 'Agents', 'Projects']]
                period_col = 'day_name' if report_type == "daily" else 'week_number'
                
                for _, row in timeline_data.iterrows():
                    if report_type == "daily":
                        period_str = f"{row['day_name']} ({row['date']})"
                    else:
                        period_str = f"Week {int(row['week_number'])}"
                    
                    table_data.append([
                        period_str,
                        str(int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0),
                        f"${float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0:,.2f}",
                        f"${float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0:,.2f}",
                        str(int(row['total_customers']) if pd.notna(row['total_customers']) else 0),
                        str(int(row['total_agents']) if pd.notna(row['total_agents']) else 0),
                        str(int(row['total_projects_active']) if pd.notna(row['total_projects_active']) else 0)
                    ])
                col_widths = [1.2*inch, 1*inch, 1.2*inch, 1.2*inch, 1*inch, 1*inch, 1*inch]
            
            timeline_table = Table(table_data, colWidths=col_widths)
            timeline_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white])
            ]))
            
            story.append(timeline_table)
            story.append(Spacer(1, 30))
            
            # Add Bar Graphs from Summary Data
            try:
                # Prepare data for bar graphs
                if report_type == "yearly":
                    periods = [str(int(row['year'])) for _, row in timeline_data.iterrows()]
                    stands_sold_values = [int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0 for _, row in timeline_data.iterrows()]
                    sales_value_values = [float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0 for _, row in timeline_data.iterrows()]
                
                elif report_type == "monthly":
                    periods = [str(row['month_name']) for _, row in timeline_data.iterrows()]
                    stands_sold_values = [int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0 for _, row in timeline_data.iterrows()]
                    sales_value_values = [float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0 for _, row in timeline_data.iterrows()]
                
                elif report_type == "weekly":
                    periods = [f"Week {int(row['week_number'])}" for _, row in timeline_data.iterrows()]
                    stands_sold_values = [int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0 for _, row in timeline_data.iterrows()]
                    sales_value_values = [float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0 for _, row in timeline_data.iterrows()]
                
                else:  # daily
                    periods = [f"{row['day_name']} ({row['date']})" for _, row in timeline_data.iterrows()]
                    stands_sold_values = [int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0 for _, row in timeline_data.iterrows()]
                    sales_value_values = [float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0 for _, row in timeline_data.iterrows()]
                
                # Create Stands Sold Bar Graph
                fig1, ax1 = plt.subplots(figsize=(8, 4))
                ax1.bar(periods, stands_sold_values, color='#073c5d', alpha=0.8, edgecolor='black', linewidth=1.2)
                ax1.set_title('Stands Sold by Period', fontsize=14, fontweight='bold')
                ax1.set_xlabel('Period', fontsize=11, fontweight='bold')
                ax1.set_ylabel('Number of Stands', fontsize=11, fontweight='bold')
                ax1.grid(axis='y', alpha=0.3, linestyle='--')
                ax1.tick_params(axis='x', rotation=45)
                plt.tight_layout()
                
                # Save figure to temporary file
                import io
                from PIL import Image
                img_buffer1 = io.BytesIO()
                fig1.savefig(img_buffer1, format='png', dpi=150, bbox_inches='tight')
                img_buffer1.seek(0)
                plt.close(fig1)
                
                # Add bar graph image to PDF
                img1 = Image(img_buffer1, width=7*inch, height=3.5*inch)
                story.append(img1)
                story.append(Spacer(1, 20))
                
                # Create Sales Value Bar Graph
                fig2, ax2 = plt.subplots(figsize=(8, 4))
                ax2.bar(periods, sales_value_values, color='#850b5c', alpha=0.8, edgecolor='black', linewidth=1.2)
                ax2.set_title('Sales Value by Period', fontsize=14, fontweight='bold')
                ax2.set_xlabel('Period', fontsize=11, fontweight='bold')
                ax2.set_ylabel('Sales Value ($)', fontsize=11, fontweight='bold')
                ax2.grid(axis='y', alpha=0.3, linestyle='--')
                ax2.tick_params(axis='x', rotation=45)
                
                # Format y-axis as currency
                ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x/1000:.0f}K' if x >= 1000 else f'${x:.0f}'))
                plt.tight_layout()
                
                # Save figure to temporary file
                img_buffer2 = io.BytesIO()
                fig2.savefig(img_buffer2, format='png', dpi=150, bbox_inches='tight')
                img_buffer2.seek(0)
                plt.close(fig2)
                
                # Add bar graph image to PDF
                img2 = Image(img_buffer2, width=7*inch, height=3.5*inch)
                story.append(img2)
                story.append(Spacer(1, 30))
                
            except Exception as e:
                logger.warning(f"Could not generate timeline bar graphs: {e}")
            
            # Project Summary Section
            if not project_data.empty:
                story.append(PageBreak())
                story.append(Paragraph("Project-wise Summary", subtitle_style))
                story.append(Spacer(1, 12))
                
                project_table_data = [['Project Name', 'Stands Sold', 'Sales Value ($)', 'Agents', 'Customers']]
                for _, row in project_data.iterrows():
                    project_table_data.append([
                        str(row['project_name']) if pd.notna(row['project_name']) else 'Unknown',
                        str(int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0),
                        f"${float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0:,.2f}",
                        str(int(row['total_agents']) if pd.notna(row['total_agents']) else 0),
                        str(int(row['total_customers']) if pd.notna(row['total_customers']) else 0)
                    ])
                
                project_table = Table(project_table_data, colWidths=[2*inch, 1.2*inch, 1.5*inch, 1*inch, 1.2*inch])
                project_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white])
                ]))
                
                story.append(project_table)
                story.append(Spacer(1, 30))
            
            # Agent Performance Section
            if not agent_data.empty:
                story.append(PageBreak())
                story.append(Paragraph("Agent Performance Summary", subtitle_style))
                story.append(Spacer(1, 12))
                
                agent_table_data = [['Agent', 'Stands Sold', 'Sales Value', 'Deposit ($)', 'Customers']]
                for _, row in agent_data.iterrows():
                    agent_table_data.append([
                        str(row['agent_name']) if pd.notna(row['agent_name']) else 'Unknown',
                        str(int(row['total_stands_sold']) if pd.notna(row['total_stands_sold']) else 0),
                        f"${float(row['total_sales_value']) if pd.notna(row['total_sales_value']) else 0:,.2f}",
                        f"${float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0:,.2f}",
                        str(int(row['unique_customers']) if pd.notna(row['unique_customers']) else 0)
                    ])
                
                agent_table = Table(agent_table_data, colWidths=[1.8*inch, 1.2*inch, 1.5*inch, 1.5*inch, 1.2*inch])
                agent_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white])
                ]))
                
                story.append(agent_table)
                story.append(Spacer(1, 30))
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building Timeline PDF: {e}")
                return None, f"Failed to build Timeline PDF: {str(e)}"
            
            # Store report info in connected database
            try:
                summary_data = {
                    'total_stands_sold': int(timeline_data['stands_sold'].sum()) if not timeline_data.empty else 0,
                    'total_sales_value': float(timeline_data['total_sales_value'].sum()) if not timeline_data.empty else 0,
                    'total_deposit': float(timeline_data['total_deposit'].sum()) if not timeline_data.empty else 0
                }
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary_data, 'timeline')
                logger.info(f"Timeline report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store timeline report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Timeline report: {e}")
            return None, f"Failed to generate Timeline report: {str(e)}"
    
    def generate_combined_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Combined Report (backward compatibility)"""
        try:
            # Get data
            data = self.get_custom_data(start_date, end_date, report_type)
            if not data:
                return None, "No data available for the selected period"
            
            # Get overall targets for the period
            overall_targets = self.get_period_targets(start_date, end_date, report_type)
            
            # Get company info
            company_info = self.get_company_info()
            
            # Generate filename with user ID to ensure uniqueness
            filename = f"report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # PDF document
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Add cover page
            cover_story = self.create_cover_page(company_info, report_type, start_date, end_date, 'combined')
            story.extend(cover_story)
            
            # Custom styles for content pages
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1, 
                textColor=colors.HexColor("#0F1013")
            )
            
            subtitle_style = ParagraphStyle(
                'CustomSubtitle',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=20,
                textColor=colors.HexColor("#2C78BE")
            )
            
            # Content Header
            story.append(Paragraph(company_info['company_name'], title_style))
            story.append(Paragraph("Sales and Stands Report", styles['Heading2']))
            story.append(Spacer(1, 20))
            
            # Report metadata
            meta_style = styles['Normal']
            story.append(Paragraph(f"<b>Report Type:</b> {report_type.title()}", meta_style))
            story.append(Paragraph(f"<b>Period:</b> {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}", meta_style))
            story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
            story.append(Spacer(1, 30))
            
            # Overall Summary table with targets
            summary_data = data['summary']
            actual_sales = summary_data['total_stand_value'] or 0
            actual_stands = summary_data['total_stands_sold'] or 0
            target_sales = overall_targets['sales_target'] or 0
            target_stands = overall_targets['stands_target'] or 0
            
            sales_variance = actual_sales - target_sales
            stands_variance = actual_stands - target_stands
            
            # Format variances with proper signs (no colors)
            if sales_variance >= 0:
                sales_variance_text = f"+${sales_variance:,.2f}"
            else:
                sales_variance_text = f"-${abs(sales_variance):,.2f}"
                
            if stands_variance >= 0:
                stands_variance_text = f"+{stands_variance:,}"
            else:
                stands_variance_text = f"-{abs(stands_variance):,}"
            
            summary_table_data = [
                ['Metric', 'Actual', 'Target', 'Variance'],
                ['Total Stand Value', 
                 f"${actual_sales:,.2f}", 
                 f"${target_sales:,.2f}",
                 sales_variance_text],
                ['Total Stands Sold', 
                 str(actual_stands), 
                 str(target_stands),
                 stands_variance_text],
                ['Total Stands Available', str(summary_data['total_stands_available'] or 0), 'N/A', 'N/A'],
                ['Total Stands Reserved', str(summary_data['total_stands_reserved'] or 0), 'N/A', 'N/A'],
                ['Total Deposit', f"${summary_data['total_deposit'] or 0:,.2f}", 'N/A', 'N/A'],
                ['Total Installment', f"${summary_data['total_installment'] or 0:,.2f}", 'N/A', 'N/A']
            ]
            
            summary_table = Table(summary_table_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
            ]))
            
            story.append(Paragraph("Summary with Targets", subtitle_style))
            story.append(summary_table)
            story.append(Spacer(1, 30))
            
            # Project-wise Analysis - Separated into two tables
            if not data['project_data'].empty:
                # Add target information to project data
                project_data_with_targets = data['project_data'].copy()
                target_stands_list = []
                target_value_list = []
                
                for _, row in project_data_with_targets.iterrows():
                    project_id = row['project_id']
                    project_targets = self.get_project_targets(project_id, start_date, end_date, report_type)
                    target_stands_list.append(project_targets['stands_target'] or 0)
                    target_value_list.append(project_targets['sales_target'] or 0)
                
                project_data_with_targets['target_stands'] = target_stands_list
                project_data_with_targets['target_value'] = target_value_list
                
                phase_label =  "General Plan" if phase_grouping == "general_plan" else "Class Category"
                # Aggregate for summary tables
                project_summary_agg = project_data_with_targets.groupby(['project_id', 'project_name']).agg({
                    'stands_sold': 'sum',
                    'stands_value': 'sum',
                    'target_stands': 'sum',
                    'target_value': 'sum'
                }).reset_index()

                # Table 1: Stands Sold vs Target
                story.append(Paragraph("Stands Sold vs Target by Project", subtitle_style))

                stands_table_data = [['Project Name', 'Stands Sold', 'Target Stands', 'Variance']]

                for _, row in project_summary_agg.iterrows():
                    actual_stands = int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0
                    target_stands = int(row['target_stands']) if pd.notna(row['target_stands']) else 0
                    stands_variance = actual_stands - target_stands
                    
                    # Format variance without colors
                    if stands_variance >= 0:
                        stands_variance_text = f"+{stands_variance:,}"
                    else:
                        stands_variance_text = f"-{abs(stands_variance):,}"
                    
                    phase_name = str(row['phase_name']) if pd.notna(row.get('phase_name')) else 'Unassigned'
                    stands_table_data.append([
                        (str(row['project_name']) if pd.notna(row['project_name']) else 'Unknown Project'),
                        str(actual_stands),
                        str(target_stands),
                        stands_variance_text
                    ])
                
                # Add totals row
                if len(project_data_with_targets) > 1:
                    total_actual_stands = project_data_with_targets['stands_sold'].sum()
                    total_target_stands = project_data_with_targets['target_stands'].sum()
                    total_stands_variance = total_actual_stands - total_target_stands
                    
                    # Format total variance without colors
                    if total_stands_variance >= 0:
                        total_stands_variance_text = f"+{total_stands_variance:,}"
                    else:
                        total_stands_variance_text = f"-{abs(total_stands_variance):,}"
                    
                    stands_table_data.append([
                        'TOTAL',
                        str(int(total_actual_stands)),
                        str(int(total_target_stands)),
                        total_stands_variance_text
                    ])
                
                stands_table = Table(stands_table_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
                
                # Define base table styles
                stands_table_styles = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 9),
                ]

                # Conditionally add bold/colored footer only if multiple rows exist
                if len(project_data_with_targets) > 1:
                    stands_table_styles.extend([
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ])

                stands_table.setStyle(TableStyle(stands_table_styles))
                
                story.append(stands_table)
                story.append(Spacer(1, 20))
                
                # Stands vs Target Bar Chart
                stands_chart_img = self.create_stands_vs_target_chart(project_summary_agg, 
                                                                   f"Stands Sold vs Target ({report_type.title()})")
                if stands_chart_img:
                    story.append(Paragraph("Stands Sold vs Target Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    img_buffer = io.BytesIO(stands_chart_img.getvalue())
                    story.append(Image(img_buffer, width=7*inch, height=4*inch))
                    story.append(Spacer(1, 30))
                
                # Table 2: Sales Value vs Target
                story.append(Paragraph("Sales Value vs Target by Project", subtitle_style))
                
                value_table_data = [['Project', 'Actual', 'Target', 'Variance']]
                
                for _, row in project_data_with_targets.iterrows():
                    actual_value = row['stands_value'] if pd.notna(row['stands_value']) else 0
                    target_value = row['target_value'] if pd.notna(row['target_value']) else 0
                    value_variance = actual_value - target_value
                    
                    # Format variance without colors
                    if value_variance >= 0:
                        value_variance_text = f"+${value_variance:,.2f}"
                    else:
                        value_variance_text = f"-${abs(value_variance):,.2f}"

                    phase_name = str(row['phase_name']) if pd.notna(row.get('phase_name')) else 'Unassigned'
                    value_table_data.append([
                        
                        (str(row['project_name']) if pd.notna(row['project_name']) else 'Unknown Project')+ '...' + phase_name,
                        f"${actual_value:,.2f}",
                        f"${target_value:,.2f}",
                        value_variance_text
                    ])
                
                # Add totals row
                if len(project_data_with_targets) > 1:
                    total_actual_value = project_data_with_targets['stands_value'].sum()
                    total_target_value = project_data_with_targets['target_value'].sum()
                    total_value_variance = total_actual_value - total_target_value
                    
                    # Format total variance without colors
                    if total_value_variance >= 0:
                        total_value_variance_text = f"+${total_value_variance:,.2f}"
                    else:
                        total_value_variance_text = f"-${abs(total_value_variance):,.2f}"
                    
                    value_table_data.append([
                        'TOTAL', 
                        f"${total_actual_value:,.2f}",
                        f"${total_target_value:,.2f}",
                        total_value_variance_text
                    ])
                
                value_table = Table(value_table_data, colWidths=[2.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])
                
                # Define base table styles
                value_table_styles = [
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -2), 9),
                ]

                # Conditionally add bold/colored footer only if multiple rows exist
                if len(project_data_with_targets) > 1:
                    value_table_styles.extend([
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ])

                value_table.setStyle(TableStyle(value_table_styles))
                
                story.append(value_table)
                story.append(Spacer(1, 20))
                
                # Value vs Target Bar Chart
                value_chart_img = self.create_value_vs_target_chart(project_summary_agg, 
                                                                 f"Sales Value vs Target ({report_type.title()})")
                if value_chart_img:
                    story.append(Paragraph("Sales Value vs Target Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    img_buffer2 = io.BytesIO(value_chart_img.getvalue())
                    story.append(Image(img_buffer2, width=7*inch, height=4*inch))
                    story.append(Spacer(1, 30))
                
                # Table 3: Stands Status (Sold, Reserved, Available) - using filtered project_data
                # Use the project_data query logic to get stands_sold for consistency
                project_data_for_status = data['project_data'].copy()
                
                # Create a mapping of project_id to project_name from project_data
                project_id_mapping = data['project_data'][['project_id', 'project_name']].set_index('project_id')['project_name'].to_dict()
                
                # Map project names to stands_df
                stands_data_with_names = data['stands_data'].copy()
                stands_data_with_names['project_name'] = stands_data_with_names['project_id'].map(project_id_mapping).fillna('Unknown Project')
                
                # Combine the data to create the status table
                stands_status_with_targets = stands_data_with_names.merge(
                    data['project_data'][['project_id', 'phase_name', 'stands_sold', 'stands_value']],
                    on=['project_id', 'phase_name'],
                    how='left',
                    suffixes=('_status', '_sales')
                )
                
                # Add target information to stands status data
                target_stands_list = []
                target_value_list = []
                
                for _, row in stands_status_with_targets.iterrows():
                    project_id = row['project_id']
                    project_targets = self.get_project_targets(project_id, start_date, end_date, report_type)
                    target_stands_list.append(project_targets['stands_target'] or 0)
                    target_value_list.append(project_targets['sales_target'] or 0)
                
                stands_status_with_targets['target_stands'] = target_stands_list
                stands_status_with_targets['target_value'] = target_value_list
                
                # Iterate through each unique project to create broken down sections
                # --- SUMMARY SECTION (Aggregated by Project) ---
                story.append(Paragraph("Overall Project Performance Summary", subtitle_style))
                
                # Aggregate data to project level (removing phase breakdown for these specific items)
                agg_project_df = project_data_with_targets.groupby('project_name').agg({
                    'stands_sold': 'sum',
                    'target_stands': 'sum',
                    'stands_value': 'sum',
                    'target_value': 'sum'
                }).reset_index()

                # 1. Aggregated Stands Sold vs Target Table
                story.append(Paragraph("Stands Sold vs Target by Project (Totals)", styles['Heading3']))
                stands_summary_data = [['Project Name', 'Stands Sold', 'Target Stands', 'Variance']]
                for _, row in agg_project_df.iterrows():
                    actual = int(row['stands_sold'])
                    target = int(row['target_stands'])
                    variance = actual - target
                    stands_summary_data.append([str(row['project_name']), str(actual), str(target), f"{variance:+}"])
                
                # Add totals row for the table
                total_sold_sum = agg_project_df['stands_sold'].sum()
                total_target_sum = agg_project_df['target_stands'].sum()
                stands_summary_data.append(['TOTAL', str(int(total_sold_sum)), str(int(total_target_sum)), f"{int(total_sold_sum - total_target_sum):+}"])

                summ_stands_table = Table(stands_summary_data, colWidths=[2.5*inch, 1.2*inch, 1.2*inch, 1.2*inch])
                summ_stands_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef")),
                    ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ]))
                story.append(summ_stands_table)
                story.append(Spacer(1, 20))

                # 2. Aggregated Sales Value vs Target Table
                story.append(Paragraph("Sales Value vs Target by Project (Totals)", styles['Heading3']))
                value_summary_data = [['Project Name', 'Actual Value ($)', 'Target Value ($)', 'Variance']]
                for _, row in agg_project_df.iterrows():
                    actual = row['stands_value']
                    target = row['target_value']
                    variance = actual - target
                    value_summary_data.append([str(row['project_name']), f"${actual:,.2f}", f"${target:,.2f}", f"${variance:+,.2f}"])

                # Add totals row
                total_val_sum = agg_project_df['stands_value'].sum()
                total_val_target_sum = agg_project_df['target_value'].sum()
                value_summary_data.append(['TOTAL', f"${total_val_sum:,.2f}", f"${total_val_target_sum:,.2f}", f"${total_val_sum - total_val_target_sum:+,.2f}"])

                summ_val_table = Table(value_summary_data, colWidths=[2.5*inch, 1.3*inch, 1.3*inch, 1.3*inch])
                summ_val_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef")),
                    ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ]))
                story.append(summ_val_table)
                story.append(Spacer(1, 20))

                # 3. Aggregated Sales Value vs Target Chart
                # Pass agg_project_df to reuse existing chart functions for project breakdown
                val_chart = self.create_value_vs_target_chart(agg_project_df, f"Overall Sales Value vs Target by Project")
                if val_chart:
                    img_buf = io.BytesIO(val_chart.getvalue())
                    story.append(Image(img_buf, width=7*inch, height=4*inch))
                    story.append(Spacer(1, 20))

                story.append(PageBreak())

                # --- PROJECT DETAIL SECTION ---
                unique_projects = project_data_with_targets['project_name'].unique()
                for proj_name in unique_projects:
                    story.append(Paragraph(f"Project Breakdown: {proj_name}", subtitle_style))
                    
                    # Filter data for this project
                    proj_sales_df = project_data_with_targets[project_data_with_targets['project_name'] == proj_name]
                    proj_status_df = stands_status_with_targets[stands_status_with_targets['project_name'] == proj_name]
                    
                    # 1. Stands Sold vs Target Table (By Phase)
                    story.append(Paragraph(f"Stands Sold vs Target - {proj_name}", styles['Heading3']))
                    stands_data = [['Phase Name', 'Sold', 'Target', 'Variance']]
                    for _, row in proj_sales_df.iterrows():
                        actual = int(row['stands_sold'])
                        target = int(row['target_stands'])
                        variance = actual - target
                        var_text = f"{variance:+}"
                        stands_data.append([str(row['phase_name']), str(actual), str(target), var_text])
                    # Stand Status Table (By Phase)
                    story.append(Paragraph(f"Stand Status Summary - {proj_name}", styles['Heading3']))
                    status_data = [['Phase Name', 'Sold', 'Reserved', 'Available', 'Total']]
                    
                    st_table = Table(stands_data, colWidths=[2.5*inch, 1.2*inch, 1.2*inch, 1.2*inch])
                    st_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ]))
                    story.append(st_table)
                    story.append(Spacer(1, 15))

                    # 2. Sales Value vs Target Table (By Phase)
                    story.append(Paragraph(f"Sales Value vs Target - {proj_name}", styles['Heading3']))
                    value_data = [['Phase Name', 'Actual Value ($)', 'Target Value ($)', 'Variance']]
                    for _, row in proj_sales_df.iterrows():
                        actual = row['stands_value']
                        target = row['target_value']
                        variance = actual - target
                        var_text = f"{variance:+,.2f}"
                        value_data.append([str(row['phase_name']), f"${actual:,.2f}", f"${target:,.2f}", var_text])

                    val_table = Table(value_data, colWidths=[2.5*inch, 1.3*inch, 1.3*inch, 1.3*inch])
                    val_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ]))
                    story.append(val_table)
                    story.append(Spacer(1, 15))
                    p_sold, p_res, p_avail = 0, 0, 0
                    
                    # Project charts removed from per-project breakdown (tables only)

                    # 4. Stand Status Table (By Phase)
                    story.append(Paragraph(f"Stand Status Summary - {proj_name}", styles['Heading3']))
                    status_data = [['Phase Name', 'Sold', 'Reserved', 'Available', 'Total']]
                    for _, row in proj_status_df.iterrows():
                        sold = int(row['stands_sold_sales']) if pd.notna(row['stands_sold_sales']) else 0
                        res = int(row['stands_reserved']) if pd.notna(row['stands_reserved']) else 0
                        avail = int(row['stands_available']) if pd.notna(row['stands_available']) else 0
                        
                        p_sold += sold
                        p_res += res
                        p_avail += avail
                        
                        status_data.append([
                            str(row['phase_name']), 
                            str(sold), 
                            str(res), 
                            str(avail), 
                            str(sold + res + avail)
                        ])
                    
                    # Add Totals row for the specific project tables
                    status_data.append([
                        'TOTAL',
                        str(p_sold),
                        str(p_res),
                        str(p_avail),
                        str(p_sold + p_res + p_avail)
                    ])
                    
                    stat_table = Table(status_data, colWidths=[2.5*inch, 1*inch, 1*inch, 1*inch, 1*inch])
                    stat_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef")),
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                    ]))
                    story.append(stat_table)
                    story.append(PageBreak())
            
            # Agent Sales Performance - Summary totals only
            if not data['agent_data'].empty:
                story.append(Paragraph("Agent Sales Performance", subtitle_style))
                
                # Group by agent and calculate totals
                agent_totals = data['agent_data'].groupby('agent_name').agg({
                    'stands_sold': 'sum',
                    'total_sales': 'sum'
                }).reset_index()
                
                agent_totals.columns = ['Agent Name', 'Total Stands', 'Total Sales']
                agent_totals = agent_totals.sort_values('Total Sales', ascending=False)
                
                # Create table data
                agent_table_data = [['Agent Name', 'Total Stands', 'Total Sales ($)']]
                
                for _, row in agent_totals.iterrows():
                    agent_table_data.append([
                        str(row['Agent Name']),
                        str(int(row['Total Stands'])),
                        f"${float(row['Total Sales']):,.2f}"
                    ])
                
                # Add totals row
                total_stands_all = agent_totals['Total Stands'].sum()
                total_sales_all = agent_totals['Total Sales'].sum()
                agent_table_data.append([
                    'TOTAL',
                    str(int(total_stands_all)),
                    f"${total_sales_all:,.2f}"
                ])
                
                agent_table = Table(agent_table_data, colWidths=[2.5*inch, 1.5*inch, 2*inch])
                agent_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                    ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 11),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                    ('TOPPADDING', (0, 0), (-1, 0), 10),
                    ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                    ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#d3d3d3")),
                    ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -1), 10),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor("#f8f8f8")])
                ]))
                
                story.append(agent_table)
                story.append(Spacer(1, 30))
            
            # Agent sales chart
            if not data['agent_data'].empty:
                agent_chart_img = self.create_agent_sales_chart(data['agent_data'], 
                                                              f"Agent Sales Performance ({report_type.title()})")
                if agent_chart_img:
                    story.append(Paragraph("Agent Sales Performance Chart", subtitle_style))
                    story.append(Spacer(1, 12))
                    
                    # chart image
                    img_buffer3 = io.BytesIO(agent_chart_img.getvalue())
                    story.append(Image(img_buffer3, width=7*inch, height=4*inch))
                    story.append(PageBreak())
            
            # Monthly breakdown for single-project yearly reports
            if report_type == "yearly":
                project_count = self.get_project_count()
                if project_count == 1:
                    # Get the single project ID
                    project_data = data['project_data']
                    if not project_data.empty:
                        project_id = int(project_data.iloc[0]['project_id'])
                        project_name = project_data.iloc[0]['project_name']
                        
                        # Get monthly breakdown for this project
                        monthly_data = self.get_monthly_breakdown_for_project(project_id, start_date.year)
                        
                        if not monthly_data.empty:
                            story.append(PageBreak())
                            story.append(Paragraph(f"Monthly Breakdown - {project_name}", subtitle_style))
                            story.append(Spacer(1, 12))
                            
                            # Create monthly breakdown table
                            monthly_table_data = [['Month', 'Stands Sold', 'Sales Value ($)', 'Deposit Received ($)']]
                            
                            total_stands_monthly = 0
                            total_value_monthly = 0
                            total_deposit_monthly = 0
                            
                            for _, row in monthly_data.iterrows():
                                month_name = row['month_name'] if pd.notna(row['month_name']) else 'Unknown'
                                stands = int(row['stands_sold']) if pd.notna(row['stands_sold']) else 0
                                value = float(row['total_value']) if pd.notna(row['total_value']) else 0
                                deposit = float(row['total_deposit']) if pd.notna(row['total_deposit']) else 0
                                
                                total_stands_monthly += stands
                                total_value_monthly += value
                                total_deposit_monthly += deposit
                                
                                monthly_table_data.append([
                                    month_name,
                                    str(stands),
                                    f"${value:,.2f}",
                                    f"${deposit:,.2f}"
                                ])
                            
                            # Add totals row
                            monthly_table_data.append([
                                'TOTAL',
                                str(total_stands_monthly),
                                f"${total_value_monthly:,.2f}",
                                f"${total_deposit_monthly:,.2f}"
                            ])
                            
                            monthly_table = Table(monthly_table_data, colWidths=[1.5*inch, 1.5*inch, 2*inch, 2*inch])
                            monthly_table.setStyle(TableStyle([
                                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                                ('FONTSIZE', (0, 0), (-1, 0), 10),
                                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                                ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                                ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                                ('FONTSIZE', (0, 1), (-1, -2), 9),
                                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                            ]))
                            
                            story.append(monthly_table)
                            story.append(Spacer(1, 30))
            
            # Agent Sales Breakdown by Project and Phase
            if not data['agent_data'].empty:
                story.append(Paragraph("Agent Sales Breakdown by Project and Phase", subtitle_style))
                
                # Group agent data by project and phase
                agent_project_phase = data['agent_data'].groupby(['project_name', 'phase_name', 'agent_name']).agg({
                    'stands_sold': 'sum',
                    'total_sales': 'sum'
                }).reset_index()
                
                # Get unique projects
                unique_projects = agent_project_phase['project_name'].unique()
                
                for project_name in sorted(unique_projects):
                    project_data = agent_project_phase[agent_project_phase['project_name'] == project_name]
                    
                    story.append(Paragraph(f"Project: {project_name}", styles['Heading3']))
                    
                    # Create table for this project
                    agent_table_data = [['Phase Name', 'Agent Name', 'Stands Sold', 'Sales Value ($)']]
                    
                    # Sort by phase name, then by sales value descending
                    project_data = project_data.sort_values(['phase_name', 'total_sales'], ascending=[True, False])
                    
                    for _, row in project_data.iterrows():
                        agent_table_data.append([
                            str(row['phase_name']) if pd.notna(row['phase_name']) else 'Unassigned',
                            str(row['agent_name']),
                            str(int(row['stands_sold'])),
                            f"${float(row['total_sales']):,.2f}"
                        ])
                    
                    # Add project totals
                    if len(project_data) > 1:
                        total_stands = project_data['stands_sold'].sum()
                        total_sales = project_data['total_sales'].sum()
                        agent_table_data.append([
                            'TOTAL',
                            '',
                            str(int(total_stands)),
                            f"${total_sales:,.2f}"
                        ])
                    
                    agent_table = Table(agent_table_data, colWidths=[1.5*inch, 2*inch, 1*inch, 1.5*inch])
                    agent_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 9),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                        ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                        ('FONTSIZE', (0, 1), (-1, -2), 8),
                        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef"))
                    ]))
                    
                    story.append(agent_table)
                    story.append(Spacer(1, 15))
                
                story.append(Spacer(1, 20))
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building PDF: {e}")
                return None, f"Failed to build PDF: {str(e)}"
            
            # Store report info in connected database (including file content)
            try:
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary_data, 'combined')
                logger.info(f"Combined report {filename} has been saved to disk and database")
            except Exception as e:
                print(f"Warning: Could not store report info in database: {e}")
            
            return filepath, None
        except Exception as e:
            print(f"Error generating Combined report: {e}")
            return None, f"Failed to generate Combined report: {str(e)}"
    
    def generate_debtors_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Debtors Report with ageing analysis"""
        try:
            # Create engine from connection string
            if not self.db_connection_string:
                return None, "Database connection not available"
            
            engine = create_engine(self.db_connection_string)
            
            # Query debtors data directly from the database
            debtors_query = """
            SELECT 
                d.id,
                d.debtors_balance,
                d.amount_due,
                d.account_balance,
                ca.account_name AS debtor_name,
                ca.stand_id,
                p.name AS project_name,
                aa.bal_120_plus AS ageing_120_plus,
                aa.bal_120 AS ageing_120,
                aa.bal_90 AS ageing_90,
                aa.bal_60 AS ageing_60,
                aa.bal_30 AS ageing_30,
                ca.registration_date
            FROM debtors d
            INNER JOIN customer_accounts ca ON d.customer_account_id = ca.customer_id
            LEFT JOIN projects p ON d.project_id = p.id
            LEFT JOIN ageing_analyses aa ON d.customer_account_id = aa.customer_account_id
            WHERE DATE(ca.registration_date) BETWEEN %s AND %s
            AND d.amount_due > 0
            ORDER BY d.amount_due DESC
            """
            
            debtors_df = cache_utils.cached_read_sql(session.get('user_id'), engine, debtors_query, params=(start_date, end_date))
            
            if debtors_df is None or debtors_df.empty:
                engine.dispose()
                return None, "No debtors data available for the selected period"

            # Normalize numeric values and remove exact duplicate records by debtor name + stand id
            numeric_cols = ['amount_due', 'account_balance', 'ageing_120_plus', 'ageing_120', 'ageing_90', 'ageing_60', 'ageing_30']
            for col in numeric_cols:
                if col in debtors_df.columns:
                    debtors_df[col] = pd.to_numeric(debtors_df[col], errors='coerce').fillna(0)

            if 'debtor_name' in debtors_df.columns and 'stand_id' in debtors_df.columns:
                debtors_df = debtors_df.drop_duplicates(subset=['debtor_name', 'stand_id'], keep='first').reset_index(drop=True)

            if debtors_df.empty:
                engine.dispose()
                return None, "No debtors data available for the selected period"
            
            # Generate filename
            filename = f"debtors_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            
            # Create PDF
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, PageBreak, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from datetime import datetime
            
            # Prepare data for PDF using landscape orientation
            doc = SimpleDocTemplate(
                filepath,
                pagesize=landscape(A4),
                leftMargin=0.5*inch,
                rightMargin=0.5*inch,
                topMargin=0.5*inch,
                bottomMargin=0.5*inch
            )
            styles = getSampleStyleSheet()
            story = []
            
            # Add title
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1,
                textColor=colors.HexColor("#0F1013")
            )
            normal_wrap_style = ParagraphStyle(
                'NormalWrap',
                parent=styles['Normal'],
                fontSize=8,
                leading=10,
                wordWrap='CJK'
            )
            
            company_info = self.get_company_info()
            story.append(Paragraph(company_info.get('company_name', 'AIBES'), title_style))
            story.append(Paragraph(f"Debtors Report - {start_date.strftime('%d %B %Y')} to {end_date.strftime('%d %B %Y')}", styles['Heading2']))
            story.append(Paragraph(f"Generated: {datetime.now().strftime('%d %B %Y %H:%M:%S')}", styles['Normal']))
            story.append(Spacer(1, 20))
            
            # Create table data from debtors dataframe
            table_data = [['Debtor Name', 'Stand ID', 'Amount Due', 'Current Balance', '120+ Days', '120 Days', '90 Days', '60 Days', '30 Days']]
            
            for _, row in debtors_df.iterrows():
                table_data.append([
                    Paragraph(str(row.get('debtor_name', '')), normal_wrap_style),
                    Paragraph(str(row.get('stand_id', '')), normal_wrap_style),
                    Paragraph(f"${float(row.get('amount_due', 0)):,.2f}", normal_wrap_style),
                    Paragraph(f"${float(row.get('account_balance', 0)):,.2f}", normal_wrap_style),
                    Paragraph(str(int(row.get('ageing_120_plus', 0)) if pd.notna(row.get('ageing_120_plus')) else 0), normal_wrap_style),
                    Paragraph(str(int(row.get('ageing_120', 0)) if pd.notna(row.get('ageing_120')) else 0), normal_wrap_style),
                    Paragraph(str(int(row.get('ageing_90', 0)) if pd.notna(row.get('ageing_90')) else 0), normal_wrap_style),
                    Paragraph(str(int(row.get('ageing_60', 0)) if pd.notna(row.get('ageing_60')) else 0), normal_wrap_style),
                    Paragraph(str(int(row.get('ageing_30', 0)) if pd.notna(row.get('ageing_30')) else 0), normal_wrap_style)
                ])

            # Add totals row for numeric columns
            totals_amount_due = debtors_df['amount_due'].sum() if 'amount_due' in debtors_df.columns else 0
            totals_account_balance = debtors_df['account_balance'].sum() if 'account_balance' in debtors_df.columns else 0
            totals_120_plus = debtors_df['ageing_120_plus'].sum() if 'ageing_120_plus' in debtors_df.columns else 0
            totals_120 = debtors_df['ageing_120'].sum() if 'ageing_120' in debtors_df.columns else 0
            totals_90 = debtors_df['ageing_90'].sum() if 'ageing_90' in debtors_df.columns else 0
            totals_60 = debtors_df['ageing_60'].sum() if 'ageing_60' in debtors_df.columns else 0
            totals_30 = debtors_df['ageing_30'].sum() if 'ageing_30' in debtors_df.columns else 0

            table_data.append([
                Paragraph('TOTAL', normal_wrap_style),
                Paragraph('', normal_wrap_style),
                Paragraph(f"${totals_amount_due:,.2f}", normal_wrap_style),
                Paragraph(f"${totals_account_balance:,.2f}", normal_wrap_style),
                Paragraph(str(int(totals_120_plus)), normal_wrap_style),
                Paragraph(str(int(totals_120)), normal_wrap_style),
                Paragraph(str(int(totals_90)), normal_wrap_style),
                Paragraph(str(int(totals_60)), normal_wrap_style),
                Paragraph(str(int(totals_30)), normal_wrap_style)
            ])
            
            # Create and style table
            debtors_table = Table(table_data, colWidths=[2.5*inch, 1.2*inch, 1.2*inch, 1.4*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.9*inch])
            debtors_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F3559")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -2), colors.white),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e9ecef")),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 1), (-1, -2), 8),
                ('FONTSIZE', (0, -1), (-1, -1), 8),
                ('LEFTPADDING', (0, 1), (-1, -1), 4),
                ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                ('TOPPADDING', (0, 1), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
            ]))
            
            story.append(debtors_table)
            story.append(Spacer(1, 20))
            
            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building debtors PDF: {e}")
                engine.dispose()
                return None, f"Failed to build debtors PDF: {str(e)}"
            
            # Store report info
            try:
                summary_data = {
                    'total_debtors': len(debtors_df),
                    'total_amount_due': float(debtors_df.get('amount_due', pd.Series([0])).sum())
                }
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary_data, 'debtors')
                logger.info(f"Debtors report {filename} has been saved")
            except Exception as e:
                print(f"Warning: Could not store debtors report info in database: {e}")
            
            engine.dispose()
            return filepath, None
        except Exception as e:
            print(f"Error generating debtors report: {e}")
            return None, f"Failed to generate debtors report: {str(e)}"

    def generate_ageing_summary_report(self):
        """Generate an ageing summary report per project split into two tables:
        - Deposit: projects with deposit totals, showing ageing bracket sums
        - Instalments: projects with instalment totals, showing ageing bracket sums

        Returns a dict with two DataFrames under keys 'deposit' and 'instalment', or (None, error_msg).
        """
        try:
            if not self.db_connection_string:
                return None, "Database connection not available"

            engine = create_engine(self.db_connection_string)

            # Aggregate ageing buckets per project
            ageing_agg_query = """
            SELECT
                COALESCE(p.name, 'Unknown') AS project_name,
                COALESCE(SUM(aa.bal_120_plus),0) AS bal_120_plus,
                COALESCE(SUM(aa.bal_120),0) AS bal_120,
                COALESCE(SUM(aa.bal_90),0) AS bal_90,
                COALESCE(SUM(aa.bal_60),0) AS bal_60,
                COALESCE(SUM(aa.bal_30),0) AS bal_30,
                COALESCE(SUM(aa.debtors_balance),0) AS debtors_balance
            FROM ageing_analyses aa
            LEFT JOIN projects p ON aa.project_id = p.id
            WHERE aa.debtors_balance IS NOT NULL AND aa.debtors_balance != 0
            GROUP BY p.name
            ORDER BY p.name
            """

            ageing_df = cache_utils.cached_read_sql(session.get('user_id'), engine, ageing_agg_query)

            # Aggregate Deposit and Instalments directly from ageing_analyses.title per project
            deposit_agg_query = """
            SELECT
                COALESCE(p.name, 'Unknown') AS project_name,
                COALESCE(SUM(aa.bal_120_plus),0) AS bal_120_plus,
                COALESCE(SUM(aa.bal_120),0) AS bal_120,
                COALESCE(SUM(aa.bal_90),0) AS bal_90,
                COALESCE(SUM(aa.bal_60),0) AS bal_60,
                COALESCE(SUM(aa.bal_30),0) AS bal_30,
                COALESCE(SUM(aa.debtors_balance),0) AS debtors_balance
            FROM ageing_analyses aa
            LEFT JOIN projects p ON aa.project_id = p.id
            WHERE aa.title = 'Deposit' AND aa.debtors_balance IS NOT NULL AND aa.debtors_balance != 0
            GROUP BY p.name
            ORDER BY p.name
            """

            deposit_df = cache_utils.cached_read_sql(session.get('user_id'), engine, deposit_agg_query)

            instalment_agg_query = """
            SELECT
                COALESCE(p.name, 'Unknown') AS project_name,
                COALESCE(SUM(aa.bal_120_plus),0) AS bal_120_plus,
                COALESCE(SUM(aa.bal_120),0) AS bal_120,
                COALESCE(SUM(aa.bal_90),0) AS bal_90,
                COALESCE(SUM(aa.bal_60),0) AS bal_60,
                COALESCE(SUM(aa.bal_30),0) AS bal_30,
                COALESCE(SUM(aa.debtors_balance),0) AS debtors_balance
            FROM ageing_analyses aa
            LEFT JOIN projects p ON aa.project_id = p.id
            WHERE aa.title = 'Instalments' AND aa.debtors_balance IS NOT NULL AND aa.debtors_balance != 0
            GROUP BY p.name
            ORDER BY p.name
            """

            instalment_df = cache_utils.cached_read_sql(session.get('user_id'), engine, instalment_agg_query)

            # Merge ageing aggregates with deposits and instalments
            if ageing_df is None:
                ageing_df = pd.DataFrame(columns=['project_name','bal_120_plus','bal_120','bal_90','bal_60','bal_30','debtors_balance'])

            # Ensure project_name column exists
            if 'project_name' not in ageing_df.columns:
                ageing_df['project_name'] = 'Unknown'

            # Normalize numeric columns
            numeric_cols = ['bal_120_plus','bal_120','bal_90','bal_60','bal_30','debtors_balance']
            for col in numeric_cols:
                if col in ageing_df.columns:
                    ageing_df[col] = pd.to_numeric(ageing_df[col], errors='coerce').fillna(0)

            deposit_df = deposit_df if deposit_df is not None else pd.DataFrame(columns=['project_name','total_deposit'])
            instalment_df = instalment_df if instalment_df is not None else pd.DataFrame(columns=['project_name','total_instalments'])

            # Merge for Deposit table (only include projects with deposits > 0)
            # Build Deposit and Instalments tables from ageing_analyses aggregations
            deposit_table = deposit_df.copy() if deposit_df is not None else pd.DataFrame(columns=['project_name'] + numeric_cols)
            instalment_table = instalment_df.copy() if instalment_df is not None else pd.DataFrame(columns=['project_name'] + numeric_cols)

            # Ensure project_name exists
            if 'project_name' not in deposit_table.columns:
                deposit_table['project_name'] = 'Unknown'
            if 'project_name' not in instalment_table.columns:
                instalment_table['project_name'] = 'Unknown'

            # Normalize numeric columns and drop debtors_balance for display
            bracket_cols = ['bal_120_plus','bal_120','bal_90','bal_60','bal_30']
            for col in bracket_cols + ['debtors_balance']:
                if col in deposit_table.columns:
                    deposit_table[col] = pd.to_numeric(deposit_table[col], errors='coerce').fillna(0)
                if col in instalment_table.columns:
                    instalment_table[col] = pd.to_numeric(instalment_table[col], errors='coerce').fillna(0)

            if 'debtors_balance' in deposit_table.columns:
                deposit_table = deposit_table.drop(columns=['debtors_balance'])
            if 'debtors_balance' in instalment_table.columns:
                instalment_table = instalment_table.drop(columns=['debtors_balance'])

            # Compute totals column for display
            deposit_table['totals'] = deposit_table[bracket_cols].sum(axis=1) if all(c in deposit_table.columns for c in bracket_cols) else 0
            instalment_table['totals'] = instalment_table[bracket_cols].sum(axis=1) if all(c in instalment_table.columns for c in bracket_cols) else 0

            # Add totals row for each table
            def append_totals_row(df, value_cols):
                if df.empty:
                    totals = {c: 0 for c in df.columns}
                    totals['project_name'] = 'Totals'
                    return pd.DataFrame([totals])
                totals = {}
                for c in df.columns:
                    if c == 'project_name':
                        totals[c] = 'Totals'
                    elif c in value_cols:
                        totals[c] = df[c].sum()
                    else:
                        totals[c] = ''
                return pd.concat([df, pd.DataFrame([totals])], ignore_index=True)

            deposit_table = append_totals_row(deposit_table, bracket_cols + ['totals'])
            instalment_table = append_totals_row(instalment_table, bracket_cols + ['totals'])

            # Compute debtors summary: total debtors balance and unique client count per project
            debtors_summary_query = """
            SELECT
                COALESCE(p.name, 'Unknown') AS project_name,
                COALESCE(SUM(aa.debtors_balance), 0) AS total_debtors_balance,
                COUNT(DISTINCT aa.customer_account_id) AS num_clients
            FROM ageing_analyses aa
            LEFT JOIN projects p ON aa.project_id = p.id
            WHERE aa.debtors_balance IS NOT NULL AND aa.debtors_balance != 0
            GROUP BY p.name
            ORDER BY p.name
            """
            debtors_summary_df = cache_utils.cached_read_sql(session.get('user_id'), engine, debtors_summary_query)
            if debtors_summary_df is None:
                debtors_summary_df = pd.DataFrame(columns=['project_name', 'total_debtors_balance', 'num_clients'])
            
            # Add totals row for debtors summary
            debtors_summary_df = append_totals_row(debtors_summary_df, ['total_debtors_balance', 'num_clients'])

            # Build project-level financials table
            # For each project: total stand value (sum of customer_accounts.stand_value linked by customer_account_id),
            # total deposit_paid (debtors.deposit_paid), number of clients, customer payments (debtors.amount_paid),
            # and total book value (debtors.debtors_balance). Exclude records with status = 'PAIDUP'.
            project_financials_query = """
            SELECT
                COALESCE(p.name, 'Unknown') AS project_name,
                COALESCE(SUM(ca.stand_value), 0) AS total_stand_value,
                COALESCE(SUM(d.deposit_paid), 0) AS total_deposit_paid,
                COUNT(DISTINCT d.customer_account_id) AS num_clients,
                COALESCE(SUM(d.amount_paid), 0) AS customerpayments,
                COALESCE(SUM(d.debtors_balance), 0) AS total_book_value
            FROM debtors d
            LEFT JOIN customer_accounts ca ON d.customer_account_id = ca.id
            LEFT JOIN projects p ON ca.project_id = p.id
            WHERE d.customer_account_id IS NOT NULL
              AND (d.status IS NULL OR UPPER(d.status) != 'PAIDUP')
            GROUP BY p.name
            ORDER BY p.name
            """

            project_financials_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_financials_query)
            if project_financials_df is None:
                project_financials_df = pd.DataFrame(columns=['project_name','total_stand_value','total_deposit_paid','num_clients','customerpayments','total_book_value'])

            # Ensure numeric types and add totals row
            for col in ['total_stand_value','total_deposit_paid','num_clients','customerpayments','total_book_value']:
                if col in project_financials_df.columns:
                    project_financials_df[col] = pd.to_numeric(project_financials_df[col], errors='coerce').fillna(0)

            project_financials_df = append_totals_row(project_financials_df, ['total_stand_value','total_deposit_paid','num_clients','customerpayments','total_book_value'])

            engine.dispose()

            return {
                'deposit': deposit_table,
                'instalment': instalment_table,
                'debtors_summary': debtors_summary_df,
                'project_financials': project_financials_df
            }, None
        except Exception as e:
            print(f"Error generating ageing summary report: {e}")
            try:
                engine.dispose()
            except Exception:
                pass
            return None, str(e)

    def generate_debtors_summary_pdf(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Debtors Summary PDF (Portrait) with cover page and a simple table:
        Columns: Project, Purchase Price, Deposit Amount, Balance
        """
        try:
            if not self.db_connection_string:
                return None, "Database connection not available"

            engine = create_engine(self.db_connection_string)

            # Query per-project aggregates: purchase price (sum of stand_value), deposit_paid, debtors_balance
            query = f"""
            SELECT
                COALESCE(p.name, 'Unknown') AS project_name,
                COALESCE(SUM(ca.stand_value), 0) AS purchase_price,
                COALESCE(SUM(d.deposit_paid), 0) AS deposit_amount,
                COALESCE(SUM(d.debtors_balance), 0) AS balance
            FROM debtors d
            LEFT JOIN customer_accounts ca ON d.customer_account_id = ca.id
            LEFT JOIN projects p ON ca.project_id = p.id
            WHERE d.customer_account_id IS NOT NULL
              AND (d.status IS NULL OR UPPER(d.status) != 'PAIDUP')
            GROUP BY p.name
            ORDER BY p.name
            """

            df = cache_utils.cached_read_sql(session.get('user_id'), engine, query)
            if df is None:
                df = pd.DataFrame(columns=['project_name','purchase_price','deposit_amount','balance'])

            # Ensure numeric cols
            for col in ['purchase_price','deposit_amount','balance']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

            # Append totals row
            def append_totals(df):
                if df.empty:
                    return pd.DataFrame([{'project_name':'Totals','purchase_price':0,'deposit_amount':0,'balance':0}])
                totals = {
                    'project_name':'Totals'
                }
                for c in ['purchase_price','deposit_amount','balance']:
                    totals[c] = df[c].sum() if c in df.columns else 0
                return pd.concat([df, pd.DataFrame([totals])], ignore_index=True)

            df = append_totals(df)

            # Build PDF (Portrait A4)
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.lib import colors
            from datetime import datetime

            filename = f"debtors_summary_{self.user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
            filepath = os.path.join(self.reports_dir, filename)

            doc = SimpleDocTemplate(filepath, pagesize=A4, leftMargin=0.5*inch, rightMargin=0.5*inch, topMargin=0.5*inch, bottomMargin=0.5*inch)
            styles = getSampleStyleSheet()

            story = self.create_cover_page(self.get_company_info(), report_type, start_date, end_date, 'debtors_summary')

            # Table header
            table_data = [[
                Paragraph('<b>Project</b>', styles['Normal']),
                Paragraph('<b>Purchase Price</b>', styles['Normal']),
                Paragraph('<b>Deposit Amount</b>', styles['Normal']),
                Paragraph('<b>Balance</b>', styles['Normal'])
            ]]

            # Add rows
            for _, r in df.iterrows():
                table_data.append([
                    r.get('project_name',''),
                    f"${float(r.get('purchase_price',0)):,.2f}" if pd.notna(r.get('purchase_price',0)) else "$0.00",
                    f"${float(r.get('deposit_amount',0)):,.2f}" if pd.notna(r.get('deposit_amount',0)) else "$0.00",
                    f"${float(r.get('balance',0)):,.2f}" if pd.notna(r.get('balance',0)) else "$0.00",
                ])

            tbl = Table(table_data, hAlign='LEFT', colWidths=[3.0*inch, 1.5*inch, 1.5*inch, 1.5*inch])
            tbl.setStyle(TableStyle([
                ('GRID',(0,0),(-1,-1),0.5,colors.grey),
                ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0F3559')),
                ('TEXTCOLOR',(0,0),(-1,0),colors.white),
                ('ALIGN',(1,1),(-1,-1),'RIGHT'),
                ('VALIGN',(0,0),(-1,-1),'MIDDLE')
            ]))

            story.append(Paragraph(self.get_company_info().get('company_name',''), styles['Heading2']))
            story.append(Spacer(1,12))
            story.append(Paragraph('Debtors Summary', styles['Heading3']))
            story.append(Spacer(1,12))
            story.append(tbl)

            try:
                doc.build(story)
            except Exception as e:
                engine.dispose()
                return None, str(e)

            engine.dispose()
            return filepath, None
        except Exception as e:
            try:
                engine.dispose()
            except Exception:
                pass
            return None, str(e)

    def generate_ageing_summary_pdf(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate a PDF Ageing Summary report with cover page, bar charts and tables."""
        try:
            if not self.db_connection_string:
                return None, "Database connection not available"

            # Get the ageing tables data
            result, err = self.generate_ageing_summary_report()
            if err or not result:
                return None, f"Could not build ageing summary data: {err}"

            deposit_df = result.get('deposit', pd.DataFrame())
            instal_df = result.get('instalment', pd.DataFrame())
            debtors_df = result.get('debtors_summary', pd.DataFrame())
            project_financials_df = result.get('project_financials', pd.DataFrame())

            # Create filename
            filename = f"ageing_summary_{self.user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
            filepath = os.path.join(self.reports_dir, filename)

            # Prepare PDF document (landscape A4)
            doc = SimpleDocTemplate(filepath, pagesize=landscape(A4), leftMargin=0.5*inch, rightMargin=0.5*inch, topMargin=0.5*inch, bottomMargin=0.5*inch)
            styles = getSampleStyleSheet()
            company_info = self.get_company_info()
            story = self.create_cover_page(company_info, report_type, start_date, end_date, 'ageing_summary')

            # Prepare formatting helper for tables
            def fmt(v):
                try:
                    return f"${float(v):,.2f}"
                except Exception:
                    return v

            # Add Deposit table first
            try:
                if deposit_df is None:
                    deposit_df = pd.DataFrame()
                table_data = [list(deposit_df.columns)] if not deposit_df.empty else [['Project','Totals']]
                if not deposit_df.empty:
                    for _, row in deposit_df.iterrows():
                        table_data.append([row.get(c, '') for c in deposit_df.columns])
                for r_idx, row in enumerate(table_data):
                    if r_idx > 0:
                        table_data[r_idx] = [fmt(val) for val in row]
                tbl = Table(table_data, hAlign='LEFT')
                tbl.setStyle(TableStyle([
                    ('GRID',(0,0),(-1,-1),0.5,colors.grey),
                    ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0F3559')),
                    ('TEXTCOLOR',(0,0),(-1,0),colors.white)
                ]))
                story.append(Paragraph('Deposit Summary by Project', styles['Heading3']))
                story.append(tbl)
                story.append(Spacer(1,12))
            except Exception as e:
                print(f"Warning: could not add deposit table: {e}")

            # Add Instalments table
            try:
                if instal_df is None:
                    instal_df = pd.DataFrame()
                table_data2 = [list(instal_df.columns)] if not instal_df.empty else [['Project','Totals']]
                if not instal_df.empty:
                    for _, row in instal_df.iterrows():
                        table_data2.append([row.get(c, '') for c in instal_df.columns])
                for r_idx, row in enumerate(table_data2):
                    if r_idx > 0:
                        table_data2[r_idx] = [fmt(val) for val in row]
                tbl2 = Table(table_data2, hAlign='LEFT')
                tbl2.setStyle(TableStyle([
                    ('GRID',(0,0),(-1,-1),0.5,colors.grey),
                    ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0F3559')),
                    ('TEXTCOLOR',(0,0),(-1,0),colors.white)
                ]))
                story.append(Paragraph('Instalments Summary by Project', styles['Heading3']))
                story.append(tbl2)
                story.append(Spacer(1,12))
            except Exception as e:
                print(f"Warning: could not add instalments table: {e}")

            # Add Debtors Summary table (total debtors balance and client count)
            try:
                if debtors_df is None:
                    debtors_df = pd.DataFrame()
                table_data3 = [list(debtors_df.columns)] if not debtors_df.empty else [['Project','Debtors Balance','Clients']]
                if not debtors_df.empty:
                    for _, row in debtors_df.iterrows():
                        table_data3.append([row.get(c, '') for c in debtors_df.columns])
                # Format balance column while preserving client count
                for r_idx, row in enumerate(table_data3):
                    if r_idx > 0 and len(row) >= 2:
                        formatted_row = list(row)
                        # Format the balance column (index 1)
                        formatted_row[1] = fmt(formatted_row[1])
                        table_data3[r_idx] = formatted_row
                tbl3 = Table(table_data3, hAlign='LEFT')
                tbl3.setStyle(TableStyle([
                    ('GRID',(0,0),(-1,-1),0.5,colors.grey),
                    ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0F3559')),
                    ('TEXTCOLOR',(0,0),(-1,0),colors.white)
                ]))
                story.append(Paragraph('Debtors Summary by Project', styles['Heading3']))
                story.append(tbl3)
                story.append(PageBreak())
            except Exception as e:
                print(f"Warning: could not add debtors summary table: {e}")

            # Add Project Financials table (stand value, deposit paid, clients, customer payments, book value)
            try:
                if project_financials_df is None:
                    project_financials_df = pd.DataFrame()
                pf = project_financials_df.copy()
                # Ensure columns appear in expected order
                expected_cols = ['project_name','total_stand_value','total_deposit_paid','num_clients','customerpayments','total_book_value']
                cols = [c for c in expected_cols if c in pf.columns]
                table_data_pf = [cols] if not pf.empty else [['Project','Total Stand Value','Deposit Paid','Clients','Customer Payments','Book Value']]
                if not pf.empty:
                    for _, row in pf.iterrows():
                        table_data_pf.append([row.get(c, '') for c in cols])
                # Format monetary columns
                for r_idx, row in enumerate(table_data_pf):
                    if r_idx > 0:
                        formatted = []
                        for i, val in enumerate(row):
                            colname = cols[i]
                            if colname in ['total_stand_value','total_deposit_paid','customerpayments','total_book_value']:
                                formatted.append(fmt(val))
                            else:
                                formatted.append(val)
                        table_data_pf[r_idx] = formatted
                tbl_pf = Table(table_data_pf, hAlign='LEFT')
                tbl_pf.setStyle(TableStyle([
                    ('GRID',(0,0),(-1,-1),0.5,colors.grey),
                    ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0F3559')),
                    ('TEXTCOLOR',(0,0),(-1,0),colors.white)
                ]))
                story.append(Paragraph('Project Financials Summary', styles['Heading3']))
                story.append(tbl_pf)
                story.append(Spacer(1,12))
            except Exception as e:
                print(f"Warning: could not add project financials table: {e}")

            # Create aggregate ageing bracket chart (sums across projects)
            try:
                agg = pd.DataFrame()
                if not deposit_df.empty:
                    agg = deposit_df.copy()
                if not instal_df.empty and agg.empty:
                    agg = instal_df.copy()
                if agg.empty:
                    combined = pd.concat([
                        deposit_df.drop(columns=[c for c in ['total_deposit','total_instalments'] if c in deposit_df.columns], errors='ignore'),
                        instal_df.drop(columns=[c for c in ['total_deposit','total_instalments'] if c in instal_df.columns], errors='ignore')
                    ], ignore_index=True, sort=False)
                    agg = combined
                bracket_cols = [c for c in ['bal_120_plus','bal_120','bal_90','bal_60','bal_30'] if c in agg.columns]
                if bracket_cols:
                    totals = agg[bracket_cols].sum()
                    fig, ax = plt.subplots(figsize=(8,4))
                    bars = ax.bar([col.replace('bal_','').replace('_','+ ') for col in bracket_cols], totals.values, color='#4facfe')
                    ax.set_title('Total by Ageing Bracket')
                    ax.set_ylabel('Amount ($)')
                    for bar, val in zip(bars, totals.values):
                        ax.text(bar.get_x()+bar.get_width()/2, val, f"${val:,.0f}", ha='center', va='bottom', fontsize=8)
                    img_buf = io.BytesIO()
                    plt.savefig(img_buf, format='png', bbox_inches='tight', dpi=200)
                    plt.close(fig)
                    img_buf.seek(0)
                    story.append(Image(img_buf, width=6*inch, height=3*inch))
                    story.append(Spacer(1,12))
            except Exception as e:
                print(f"Warning: could not build ageing bracket chart: {e}")

            # Create deposits vs instalments chart per project
            try:
                if 'totals' in deposit_df.columns:
                    deposit_chart = deposit_df[deposit_df['project_name'] != 'Totals'][['project_name','totals']].copy()
                    deposit_chart.rename(columns={'totals':'Deposit'}, inplace=True)
                else:
                    deposit_chart = pd.DataFrame(columns=['project_name','Deposit'])
                if 'totals' in instal_df.columns:
                    instal_chart = instal_df[instal_df['project_name'] != 'Totals'][['project_name','totals']].copy()
                    instal_chart.rename(columns={'totals':'Instalments'}, inplace=True)
                else:
                    instal_chart = pd.DataFrame(columns=['project_name','Instalments'])

                merged = pd.merge(deposit_chart, instal_chart, on='project_name', how='outer').fillna(0)
                if not merged.empty:
                    merged['total_sum'] = merged[['Deposit','Instalments']].sum(axis=1)
                    merged = merged.sort_values('total_sum', ascending=False).head(10)
                    fig2, ax2 = plt.subplots(figsize=(10,4))
                    x = range(len(merged))
                    width = 0.35
                    ax2.bar([i-width/2 for i in x], merged['Deposit'], width=width, label='Deposits', color='#17A2B8')
                    ax2.bar([i+width/2 for i in x], merged['Instalments'], width=width, label='Instalments', color='#4facfe')
                    ax2.set_xticks(x)
                    ax2.set_xticklabels(merged['project_name'], rotation=45, ha='right')
                    ax2.set_title('Deposits vs Instalments (Top Projects)')
                    ax2.legend()
                    img2 = io.BytesIO()
                    plt.savefig(img2, format='png', bbox_inches='tight', dpi=200)
                    plt.close(fig2)
                    img2.seek(0)
                    story.append(Image(img2, width=7*inch, height=3*inch))
            except Exception as e:
                print(f"Warning: could not build deposit/instalment chart: {e}")

            # Build PDF
            try:
                doc.build(story)
            except Exception as e:
                print(f"Error building ageing summary PDF: {e}")
                return None, str(e)

            # Store metadata
            try:
                summary = {
                    'total_deposit': float(deposit_df['totals'].replace(r'[\$,]', '', regex=True).astype(float).sum()) if (not deposit_df.empty and 'totals' in deposit_df.columns) else 0,
                    'total_instalments': float(instal_df['totals'].replace(r'[\$,]', '', regex=True).astype(float).sum()) if (not instal_df.empty and 'totals' in instal_df.columns) else 0
                }
                self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, summary, 'ageing_summary')
            except Exception:
                pass

            return filepath, None
        except Exception as e:
            print(f"Error generating ageing summary PDF: {e}")
            return None, str(e)

    def generate_collections_report(self, start_date, end_date, report_type="custom", phase_grouping="class_category"):
        """Generate Collections Report: summary, project breakdown (deposits/installments/stands/values/amount due), and collections by agent"""
        try:
            # Ensure dates
            if not self.db_connection_string:
                return None, "No database connection"

            # Get base custom data for summary
            data = self.get_custom_data(start_date, end_date, report_type, phase_grouping)
            if not data:
                return None, "No data available for the selected period"

            # Format dates
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')

            engine = create_engine(self.db_connection_string)

            # Project level breakdown: deposits, installments, stands sold, total value
            project_query = f"""
            SELECT
                p.id AS project_id,
                p.name AS project_name,
                COALESCE(SUM(CASE WHEN cai.description = 'Deposit' THEN cai.amount ELSE 0 END), 0) AS total_deposit,
                COALESCE(SUM(CASE WHEN cai.description = 'Instalment' THEN cai.amount ELSE 0 END), 0) AS total_installment,
                COUNT(DISTINCT ca.id) AS stands_sold,
                COALESCE(SUM(ca.stand_value), 0) AS total_stands_value
            FROM customer_accounts ca
            INNER JOIN Projects p ON ca.project_id = p.id
            LEFT JOIN customer_account_invoices cai ON cai.customer_account_id = ca.id AND cai.deleted = 0
            WHERE DATE(ca.registration_date) BETWEEN '{start_str}' AND '{end_str}'
                AND ca.deleted = 0
                AND ca.sale_type_id != 3
            GROUP BY p.id, p.name
            ORDER BY (total_deposit + total_installment) DESC
            """

            project_df = cache_utils.cached_read_sql(session.get('user_id'), engine, project_query)

            # Compute amount due per project
            if not project_df.empty:
                project_df['total_collections'] = project_df['total_deposit'].fillna(0) + project_df['total_installment'].fillna(0)
                project_df['amount_due'] = project_df['total_stands_value'].fillna(0) - project_df['total_collections']
            else:
                project_df = pd.DataFrame(columns=['project_id','project_name','total_deposit','total_installment','stands_sold','total_stands_value','total_collections','amount_due'])

            # Agent level collections breakdown
            agent_query = f"""
            SELECT
                COALESCE(ca.agent_name, 'Unassigned') AS agent_name,
                COALESCE(SUM(CASE WHEN cai.description = 'Deposit' THEN cai.amount ELSE 0 END), 0) AS total_deposit,
                COALESCE(SUM(CASE WHEN cai.description = 'Instalment' THEN cai.amount ELSE 0 END), 0) AS total_installment,
                COUNT(DISTINCT ca.id) AS stands_sold,
                COALESCE(SUM(ca.stand_value), 0) AS total_stands_value
            FROM customer_accounts ca
            LEFT JOIN customer_account_invoices cai ON cai.customer_account_id = ca.id AND cai.deleted = 0
            WHERE DATE(ca.registration_date) BETWEEN '{start_str}' AND '{end_str}'
                AND ca.deleted = 0
                AND ca.sale_type_id != 3
            GROUP BY ca.agent_name
            ORDER BY (total_deposit + total_installment) DESC
            """

            agent_df = cache_utils.cached_read_sql(session.get('user_id'), engine, agent_query)
            if not agent_df.empty:
                agent_df['total_collections'] = agent_df['total_deposit'].fillna(0) + agent_df['total_installment'].fillna(0)
                agent_df['amount_due'] = agent_df['total_stands_value'].fillna(0) - agent_df['total_collections']
            else:
                agent_df = pd.DataFrame(columns=['agent_name','total_deposit','total_installment','stands_sold','total_stands_value','total_collections','amount_due'])

            # Summary numbers
            summary = data.get('summary', {})
            total_deposit = float(summary.get('total_deposit', 0) or 0)
            total_installment = float(summary.get('total_installment', 0) or 0)
            total_collections = total_deposit + total_installment
            total_sales_done = float(summary.get('total_stand_value', 0) or 0)
            total_amount_due = total_sales_done - total_collections

            # Build PDF
            company_info = self.get_company_info()
            filename = f"collections_report_{self.user_id}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}_{report_type}.pdf"
            filepath = os.path.join(self.reports_dir, filename)
            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []

            # Cover
            story.extend(self.create_cover_page(company_info, report_type, start_date, end_date, 'collections'))

            # Summary section
            story.append(Paragraph(company_info['company_name'], styles['Heading1']))
            story.append(Paragraph("Collections Report", styles['Heading2']))
            story.append(Spacer(1, 12))

            summary_table = [
                ['Metric', 'Amount'],
                ['Total Collections', f"${total_collections:,.2f}" ],
                ['Total Sales (Stand Value)', f"${total_sales_done:,.2f}" ],
                ['Total Amount Due', f"${total_amount_due:,.2f}" ]
            ]
            t = Table(summary_table, hAlign='LEFT')
            t.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0D70E1')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0,0), (-1,0), 8),
                ('GRID', (0,0), (-1,-1), 0.25, colors.grey)
            ]))
            story.append(t)
            story.append(Spacer(1, 12))

            # Per-project breakdown (wrapped cells, small font, fixed column widths)
            story.append(Paragraph("Collections by Project", styles['Heading3']))
            from reportlab.lib.styles import ParagraphStyle
            cell_style = ParagraphStyle('TableCell', fontSize=8, leading=10)
            header_style = ParagraphStyle('TableHeader', fontSize=9, leading=11)

            # Column widths (sum approx within A4 usable width)
            col_widths = [110, 60, 60, 60, 40, 70, 50]

            # Build header row with Paragraphs
            header = [Paragraph('<b>Project</b>', header_style), Paragraph('<b>Deposits</b>', header_style), Paragraph('<b>Installments</b>', header_style), Paragraph('<b>Collections</b>', header_style), Paragraph('<b>Stands Sold</b>', header_style), Paragraph('<b>Stands Value</b>', header_style), Paragraph('<b>Amount Due</b>', header_style)]

            proj_table_data = [header]
            for _, r in project_df.iterrows():
                proj_table_data.append([
                    Paragraph(str(r.get('project_name', '')), cell_style),
                    Paragraph(f"${float(r.get('total_deposit',0)):,.2f}", cell_style),
                    Paragraph(f"${float(r.get('total_installment',0)):,.2f}", cell_style),
                    Paragraph(f"${float(r.get('total_collections',0)):,.2f}", cell_style),
                    Paragraph(f"{int(r.get('stands_sold',0))}", cell_style),
                    Paragraph(f"${float(r.get('total_stands_value',0)):,.2f}", cell_style),
                    Paragraph(f"${float(r.get('amount_due',0)):,.2f}", cell_style)
                ])

            proj_table = Table(proj_table_data, colWidths=col_widths, hAlign='LEFT', repeatRows=1)
            proj_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#073c5d')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('ALIGN', (1,1), (-1,-1), 'RIGHT'),
                ('FONTSIZE', (0,0), (-1,-1), 8),
                ('LEFTPADDING', (0,0), (-1,-1), 6),
                ('RIGHTPADDING', (0,0), (-1,-1), 6),
                ('TOPPADDING', (0,0), (-1,-1), 4),
                ('BOTTOMPADDING', (0,0), (-1,-1), 4),
                ('GRID', (0,0), (-1,-1), 0.25, colors.grey)
            ]))
            story.append(proj_table)
            story.append(PageBreak())

            # Agent collections
            story.append(Paragraph("Collections by Agent", styles['Heading3']))
            # Agent table using same styles and widths
            agent_table_data = [ [Paragraph('<b>Agent</b>', header_style), Paragraph('<b>Deposits</b>', header_style), Paragraph('<b>Installments</b>', header_style), Paragraph('<b>Collections</b>', header_style), Paragraph('<b>Stands Sold</b>', header_style), Paragraph('<b>Stands Value</b>', header_style), Paragraph('<b>Amount Due</b>', header_style)] ]
            for _, r in agent_df.iterrows():
                agent_table_data.append([
                    Paragraph(str(r.get('agent_name','')), cell_style),
                    Paragraph(f"${float(r.get('total_deposit',0)):,.2f}", cell_style),
                    Paragraph(f"${float(r.get('total_installment',0)):,.2f}", cell_style),
                    Paragraph(f"${float(r.get('total_collections',0)):,.2f}", cell_style),
                    Paragraph(f"{int(r.get('stands_sold',0))}", cell_style),
                    Paragraph(f"${float(r.get('total_stands_value',0)):,.2f}", cell_style),
                    Paragraph(f"${float(r.get('amount_due',0)):,.2f}", cell_style)
                ])

            ag_table = Table(agent_table_data, colWidths=col_widths, hAlign='LEFT', repeatRows=1)
            ag_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#073c5d')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('ALIGN', (1,1), (-1,-1), 'RIGHT'),
                ('FONTSIZE', (0,0), (-1,-1), 8),
                ('LEFTPADDING', (0,0), (-1,-1), 6),
                ('RIGHTPADDING', (0,0), (-1,-1), 6),
                ('TOPPADDING', (0,0), (-1,-1), 4),
                ('BOTTOMPADDING', (0,0), (-1,-1), 4),
                ('GRID', (0,0), (-1,-1), 0.25, colors.grey)
            ]))
            story.append(ag_table)

            try:
                doc.build(story)
            except Exception as e:
                engine.dispose()
                return None, f"Failed to build collections PDF: {e}"

            # Save metadata (best effort)
            self.store_report_and_metadata(filepath, filename, start_date, end_date, report_type, {'total_collections': total_collections}, 'collections')

            engine.dispose()
            return filepath, None
        except Exception as e:
            return None, f"Error generating collections report: {e}"
    
    def generate_pdf_report(self, start_date, end_date, report_type="custom", report_category=None, phase_grouping="class_category"):
        """Generate PDF report based on category - returns filepath or None"""
        try:
            # Handle backward compatibility - if no category specified, use combined
            if report_category is None:
                report_category = "combined"
            
            if report_category == 'sales':
                filepath, error = self.generate_sales_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'collections':
                filepath, error = self.generate_collections_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'stands':
                filepath, error = self.generate_stands_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'customer':
                filepath, error = self.generate_customer_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'agent':
                filepath, error = self.generate_agent_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'cancellations':
                filepath, error = self.generate_cancellations_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'timeline':
                filepath, error = self.generate_timeline_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'developed_stands':
                filepath, error = self.generate_developed_stands_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'debtors':
                filepath, error = self.generate_debtors_report(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'debtors_summary':
                filepath, error = self.generate_debtors_summary_pdf(start_date, end_date, report_type, phase_grouping)
            elif report_category == 'ageing_summary':
                filepath, error = self.generate_ageing_summary_pdf(start_date, end_date, report_type, phase_grouping)
            else:  # combined or any other value
                filepath, error = self.generate_combined_report(start_date, end_date, report_type, phase_grouping)
            
            if error:
                print(f"Report generation error: {error}")
                return None
            return filepath
        except Exception as e:
            print(f"Error in generate_pdf_report: {e}")
            return None
    
    def ensure_reports_table_structure(self, engine):
        """Ensure the reports table has the correct structure with report_category column"""
        try:
            # First, check if the table exists and get its structure
            check_table_query = text("""
            SELECT COLUMN_NAME 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
            AND TABLE_NAME = 'aibesanalytics_reports'
            AND COLUMN_NAME = 'report_category'
            """)
            
            result = cache_utils.cached_read_sql(session.get('user_id'), engine, check_table_query)
            
            # If report_category column doesn't exist, add it
            if result.empty:
                add_column_query = text("""
                ALTER TABLE aibesanalytics_reports 
                ADD COLUMN report_category VARCHAR(50) DEFAULT 'combined' AFTER report_type
                """)
                
                with engine.connect() as conn:
                    trans = conn.begin()
                    try:
                        conn.execute(add_column_query)
                        trans.commit()
                        logger.info("Added report_category column to aibesanalytics_reports table")
                    except Exception as e:
                        trans.rollback()
                        logger.warning(f"Could not add report_category column: {e}")
            
            return True
        except Exception as e:
            logger.warning(f"Error ensuring reports table structure: {e}")
            return False
    
    def store_report_and_metadata(self, filepath, filename, start_date, end_date, report_type, summary_data, report_category="combined"):
        """Store both report file metadata and file content in database after generating PDF"""
        try:
            logger.info("Report metadata storage to database is disabled; report saved to disk only.")
        except Exception as e:
            logger.error(f"Error in store_report_and_metadata: {e}")
    
    def store_report_info_db(self, filename, start_date, end_date, report_type, summary_data, report_category="combined", file_content=None):
        """Database report storage is disabled. Reports are stored locally on disk only."""
        logger.info("Skipping report metadata storage in database; using local disk storage only.")
    
    def get_generated_reports(self):
        """Get list of generated reports from the local generated reports directory"""
        try:
            if not os.path.exists(self.reports_dir):
                return []
            pdf_files = [
                f for f in os.listdir(self.reports_dir)
                if os.path.isfile(os.path.join(self.reports_dir, f)) and f.lower().endswith('.pdf')
            ]
            reports = []
            for filename in sorted(
                pdf_files,
                key=lambda f: os.path.getmtime(os.path.join(self.reports_dir, f)),
                reverse=True
            ):
                filepath = os.path.join(self.reports_dir, filename)
                stat = os.stat(filepath)
                generated_date = datetime.fromtimestamp(stat.st_mtime)
                date_str = generated_date.strftime('%Y-%m-%d %H:%M:%S')
                reports.append({
                    'filename': filename,
                    'start_date': date_str.split()[0],
                    'end_date': date_str.split()[0],
                    'report_type': '',
                    'report_category': 'combined',
                    'date': date_str,
                    'total_stand_value': 0,
                    'total_stands_sold': 0,
                    'total_stands_available': 0,
                    'total_stands_reserved': 0
                })
            return reports
        except Exception as e:
            print(f"Error fetching reports: {e}")
            return []

    # NEW METHODS FOR CHATBOT INTEGRATION
    def parse_report_request(self, user_message):
        """Parse natural language report requests and extract parameters"""
        # Convert to lowercase for easier matching
        message = user_message.lower()
        
        # Default values
        report_category = "combined"  # default to combined
        report_type = "weekly"       # default to weekly
        start_date = date.today() - timedelta(days=7)
        end_date = date.today()
        
        # Report category detection
        if "sale" in message or "performance" in message:
            report_category = "sales"
        elif "stand" in message or "inventory" in message:
            report_category = "stands"
        elif "customer" in message or "account" in message:
            report_category = "customer"
        elif "agent" in message:
            report_category = "agent"
        elif "cancel" in message or "termination" in message or "terminated" in message:
            report_category = "cancellations"
        
        # Report type detection
        if "daily" in message:
            report_type = "daily"
            start_date = end_date
        elif "weekly" in message:
            report_type = "weekly"
            start_date = end_date - timedelta(days=7)
        elif "monthly" in message:
            report_type = "monthly"
            start_date = end_date - relativedelta(months=1)
        elif "yearly" in message or "annual" in message:
            report_type = "yearly"
            start_date = end_date - relativedelta(years=1)
        elif "custom" in message or "range" in message:
            report_type = "custom"
        
        # Date range detection using regex
        date_patterns = [
            r'from (\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})',
            r'between (\d{4}-\d{2}-\d{2}) and (\d{4}-\d{2}-\d{2})',
            r'(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, message)
            if match:
                try:
                    start_date = datetime.strptime(match.group(1), '%Y-%m-%d').date()
                    end_date = datetime.strptime(match.group(2), '%Y-%m-%d').date()
                    report_type = "custom"
                    break
                except ValueError:
                    continue
        
        # Last X days/weeks/months detection
        if "last" in message:
            if "day" in message:
                match = re.search(r'last (\d+) day', message)
                if match:
                    days = int(match.group(1))
                    start_date = end_date - timedelta(days=days-1)
                    report_type = "custom"
            elif "week" in message:
                match = re.search(r'last (\d+) week', message)
                if match:
                    weeks = int(match.group(1))
                    start_date = end_date - timedelta(weeks=weeks)
                    report_type = "custom"
            elif "month" in message:
                match = re.search(r'last (\d+) month', message)
                if match:
                    months = int(match.group(1))
                    start_date = end_date - relativedelta(months=months)
                    report_type = "custom"
        
        return {
            "report_category": report_category,
            "report_type": report_type,
            "start_date": start_date,
            "end_date": end_date
        }

    def generate_report_from_chat(self, user_message):
        """Generate a report based on natural language input"""
        try:
            # Parse the request
            params = self.parse_report_request(user_message)
            
            # Generate the report
            filepath = self.generate_pdf_report(
                params["start_date"], 
                params["end_date"], 
                params["report_type"], 
                params["report_category"]
            )
            
            if filepath and os.path.exists(filepath):
                filename = os.path.basename(filepath)
                
                # Create a user-friendly response
                category_names = {
                    'sales': 'Sales Performance',
                    'stands': 'Stands Inventory',
                    'customer': 'Customer Accounts',
                    'agent': 'Agent Performance',
                    'combined': 'Combined'
                }
                
                category_name = category_names.get(params["report_category"], "Report")
                type_name = params["report_type"].title()
                
                response = f"I've generated a {category_name} {type_name} report for the period {params['start_date']} to {params['end_date']}."
                response += f"\n\nFile: {filename}"
                response += f"\n\nYou can download this report from the Reports section."
                
                return response, filename, filepath
            else:
                return "Sorry, I couldn't generate the report. Please check if you're connected to the database.", None, None
                
        except Exception as e:
            print(f"Error generating report from chat: {e}")
            return f"Sorry, I encountered an error generating the report: {str(e)}", None, None

class EmailAutomationManager:
    """Manages automated report generation and emailing with schedule recovery"""
    
    def __init__(self, db_connection_string):
        """Initialize the automation manager
        
        Args:
            db_connection_string: Database connection string for report generation
        """
        self.db_connection_string = db_connection_string
        self.report_generator = ReportGenerator(db_connection_string)
        self.settings_db_path = None
        logger.info("EmailAutomationManager initialized")
    
    def log_execution(self, automation_id, status, report_file=None, recipients_count=0, error_message=None, execution_time_ms=0):
        """Log automation execution to history table for auditing
        
        Args:
            automation_id: ID of the automation
            status: Execution status ('success', 'failure', 'partial')
            report_file: Name of generated report file (if successful)
            recipients_count: Number of recipients report was sent to
            error_message: Error message if execution failed
            execution_time_ms: Time taken to execute in milliseconds
        """
        try:
            import sqlite3
            from datetime import datetime
            import os
            
            if not self.settings_db_path:
                self.settings_db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "settings.db")
            
            conn = sqlite3.connect(self.settings_db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO email_automation_history 
                (automation_id, run_time, status, report_file, recipients_count, error_message, execution_time_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (automation_id, datetime.now(), status, report_file, recipients_count, error_message, execution_time_ms))
            
            conn.commit()
            conn.close()
            
            logger.info(f"📝 Logged execution for automation {automation_id}: {status}")
            
        except Exception as e:
            logger.error(f"Error logging execution history: {e}", exc_info=True)
    
    def get_execution_history(self, automation_id, limit=50, status_filter=None):
        """Retrieve execution history for an automation
        
        Args:
            automation_id: ID of the automation
            limit: Maximum number of records to return
            status_filter: Filter by status ('success', 'failure', 'partial'), or None for all
            
        Returns:
            list: List of execution history records (dicts)
        """
        try:
            import sqlite3
            import os
            
            if not self.settings_db_path:
                self.settings_db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "settings.db")
            
            conn = sqlite3.connect(self.settings_db_path)
            cursor = conn.cursor()
            
            if status_filter:
                cursor.execute('''
                    SELECT id, automation_id, run_time, status, report_file, recipients_count, error_message, execution_time_ms
                    FROM email_automation_history
                    WHERE automation_id = ? AND status = ?
                    ORDER BY run_time DESC
                    LIMIT ?
                ''', (automation_id, status_filter, limit))
            else:
                cursor.execute('''
                    SELECT id, automation_id, run_time, status, report_file, recipients_count, error_message, execution_time_ms
                    FROM email_automation_history
                    WHERE automation_id = ?
                    ORDER BY run_time DESC
                    LIMIT ?
                ''', (automation_id, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            # Convert to list of dicts
            history = []
            for row in rows:
                history.append({
                    'id': row[0],
                    'automation_id': row[1],
                    'run_time': row[2],
                    'status': row[3],
                    'report_file': row[4],
                    'recipients_count': row[5],
                    'error_message': row[6],
                    'execution_time_ms': row[7]
                })
            
            return history
            
        except Exception as e:
            logger.error(f"Error retrieving execution history: {e}", exc_info=True)
            return []
    
    def get_automation_stats(self, automation_id, days=30):
        """Get statistics for an automation over a period
        
        Args:
            automation_id: ID of the automation
            days: Number of days to look back
            
        Returns:
            dict: Statistics including success/failure counts, average execution time
        """
        try:
            import sqlite3
            import os
            from datetime import datetime, timedelta
            
            if not self.settings_db_path:
                self.settings_db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "settings.db")
            
            conn = sqlite3.connect(self.settings_db_path)
            cursor = conn.cursor()
            
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            
            # Get success/failure counts
            cursor.execute('''
                SELECT status, COUNT(*) as count
                FROM email_automation_history
                WHERE automation_id = ? AND run_time >= ?
                GROUP BY status
            ''', (automation_id, cutoff_date))
            
            status_counts = {}
            for row in cursor.fetchall():
                status_counts[row[0]] = row[1]
            
            # Get average execution time
            cursor.execute('''
                SELECT AVG(execution_time_ms), MAX(execution_time_ms), MIN(execution_time_ms)
                FROM email_automation_history
                WHERE automation_id = ? AND run_time >= ? AND execution_time_ms > 0
            ''', (automation_id, cutoff_date))
            
            exec_row = cursor.fetchone()
            
            conn.close()
            
            return {
                'total_success': status_counts.get('success', 0),
                'total_failure': status_counts.get('failure', 0),
                'total_partial': status_counts.get('partial', 0),
                'avg_execution_ms': int(exec_row[0]) if exec_row[0] else 0,
                'max_execution_ms': exec_row[1] if exec_row[1] else 0,
                'min_execution_ms': exec_row[2] if exec_row[2] else 0,
                'period_days': days
            }
            
        except Exception as e:
            logger.error(f"Error getting automation stats: {e}", exc_info=True)
            return {}
    
    def calculate_report_date_range(self, frequency):
        """Calculate the appropriate date range for the automation frequency
        
        Args:
            frequency: One of 'daily', 'weekly_monday', 'weekly_friday', 'monthly_1st', 'monthly_15th'
            
        Returns:
            tuple: (start_date, end_date) as datetime.date objects
        """
        today = date.today()
        
        if frequency == 'daily':
            # Report for previous day
            end_date = today - timedelta(days=1)
            start_date = end_date
            
        elif frequency in ['weekly_monday', 'weekly_friday']:
            # Report for previous week (Monday to Sunday)
            end_date = today - timedelta(days=1)
            # Find the Monday of the week containing end_date
            days_since_monday = (end_date.weekday())
            start_date = end_date - timedelta(days=days_since_monday)
            
        elif frequency == 'monthly_1st':
            # Report for previous month
            end_date = today.replace(day=1) - timedelta(days=1)
            start_date = end_date.replace(day=1)
            
        elif frequency == 'monthly_15th':
            # Report for the period ending on the 15th
            if today.day >= 15:
                # Use previous month's 15th to this month's 14th
                if today.month == 1:
                    start_date = (today.replace(year=today.year-1, month=12, day=15))
                else:
                    start_date = today.replace(month=today.month-1, day=15)
                
                if today.month == 1:
                    end_date = today.replace(month=12, year=today.year-1, day=1) - timedelta(days=1)
                else:
                    end_date = today.replace(month=today.month-1, day=1) - timedelta(days=1)
            else:
                # Use 2 months ago 15th to last month 14th
                if today.month <= 2:
                    start_date = today.replace(year=today.year-1, month=today.month+10, day=15)
                    end_date = today.replace(year=today.year-1, month=today.month+11, day=1) - timedelta(days=1)
                else:
                    start_date = today.replace(month=today.month-2, day=15)
                    end_date = today.replace(month=today.month-1, day=1) - timedelta(days=1)
        else:
            # Default to today
            start_date = today
            end_date = today
        
        logger.info(f"Date range for {frequency}: {start_date} to {end_date}")
        return start_date, end_date
    
    def generate_and_send_automation_report(self, automation_id, automation_data):
        """Generate a report based on automation settings and send it via email
        
        Args:
            automation_id: ID of the automation in the database
            automation_data: Dict containing automation settings from database
                - frequency: Automation frequency
                - report_type: Type of report (sales_analysis, land_bank_analysis, custom_analysis, full_report)
                - recipient_emails: Comma-separated list of recipients
                - email_subject: Subject line for the email
                - email_message: Message body for the email
                - next_scheduled_date: When this was scheduled to run
                
        Returns:
            tuple: (success: bool, message: str)
        """
        import time
        start_time = time.time()
        execution_time_ms = 0
        recipients_count = 0
        report_filename = None
        
        try:
            logger.info(f"🔄 generate_and_send_automation_report started for automation {automation_id}")
            
            frequency = automation_data.get('frequency', 'daily')
            report_type = automation_data.get('report_type', 'sales_analysis')
            recipients_str = automation_data.get('recipient_emails', '')
            subject = automation_data.get('email_subject', '')
            message = automation_data.get('email_message', '')
            
            logger.info(f"📋 Report type: {report_type}, Frequency: {frequency}")
            
            # Parse recipients
            recipients = [r.strip() for r in recipients_str.split(',') if r.strip()]
            if not recipients:
                logger.warning(f"⚠️ No recipients for automation {automation_id}")
                return False, "No recipient emails configured"
            
            logger.info(f"📧 Recipients: {recipients}")
            
            # Calculate the date range for this report
            start_date, end_date = self.calculate_report_date_range(frequency)
            logger.info(f"📅 Date range: {start_date} to {end_date}")
            
            logger.info(f"🔨 Generating {report_type} report from {start_date} to {end_date} for automation {automation_id}")
            
            # Generate the appropriate report based on report_type
            filepath = None
            report_filename = None
            
            if report_type == 'combined':
                logger.debug("📄 Generating combined report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'combined'
                )
                report_filename = os.path.basename(filepath) if filepath else "combined_report.pdf"
                
            elif report_type == 'sales':
                logger.debug("📄 Generating sales report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'sales'
                )
                report_filename = os.path.basename(filepath) if filepath else "sales_report.pdf"
                
            elif report_type == 'stands':
                logger.debug("📄 Generating stands report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'stands'
                )
                report_filename = os.path.basename(filepath) if filepath else "stands_report.pdf"
                
            elif report_type == 'customer':
                logger.debug("📄 Generating customer report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'customer'
                )
                report_filename = os.path.basename(filepath) if filepath else "customer_report.pdf"
                
            elif report_type == 'agent':
                logger.debug("📄 Generating agent report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'agent'
                )
                report_filename = os.path.basename(filepath) if filepath else "agent_report.pdf"
                
            elif report_type == 'cancellations':
                logger.debug("📄 Generating cancellations report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'cancellations'
                )
                report_filename = os.path.basename(filepath) if filepath else "cancellations_report.pdf"
                
            elif report_type == 'timeline':
                logger.debug("📄 Generating timeline report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'timeline'
                )
                report_filename = os.path.basename(filepath) if filepath else "timeline_report.pdf"
                
            elif report_type == 'developed_stands':
                logger.debug("📄 Generating developed_stands report...")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'developed_stands'
                )
                report_filename = os.path.basename(filepath) if filepath else "developed_stands_report.pdf"
            else:
                # Default to combined if unknown type
                logger.warning(f"⚠️ Unknown report type: {report_type}, defaulting to combined")
                filepath = self.report_generator.generate_pdf_report(
                    start_date, end_date, 'custom', 'combined'
                )
                report_filename = os.path.basename(filepath) if filepath else "report.pdf"
            
            if not filepath or not os.path.exists(filepath):
                error_msg = f"Failed to generate {report_type} report - file not created or doesn't exist"
                logger.error(f"❌ {error_msg}")
                return False, error_msg
            
            logger.info(f"✅ Report generated: {filepath}")
            
            # Send via email
            default_subject = subject or f"Automated {report_type.replace('_', ' ').title()} Report - {datetime.now().strftime('%B %d, %Y')}"
            default_message = message or f"Attached is your automated {report_type.replace('_', ' ').title()} report for {start_date} to {end_date}."
            
            logger.info(f"📧 Sending report via email to {len(recipients)} recipient(s)")
            success, email_message = self.report_generator.send_report_via_email(
                filepath, recipients, default_subject, default_message
            )
            
            if success:
                recipients_count = len(recipients)
                execution_time_ms = int((time.time() - start_time) * 1000)
                report_filename = os.path.basename(filepath) if filepath else None
                self.log_execution(
                    automation_id,
                    status='success',
                    report_file=report_filename,
                    recipients_count=recipients_count,
                    execution_time_ms=execution_time_ms
                )
                logger.info(f"✅ Automation {automation_id} report sent to {len(recipients)} recipient(s)")
                return True, f"Report generated and sent to {len(recipients)} recipient(s)"
            else:
                execution_time_ms = int((time.time() - start_time) * 1000)
                self.log_execution(
                    automation_id,
                    status='failure',
                    error_message=email_message,
                    execution_time_ms=execution_time_ms
                )
                logger.error(f"❌ Failed to send automation {automation_id} report: {email_message}")
                return False, email_message
                
        except Exception as e:
            error_msg = f"Error in automation {automation_id}: {str(e)}"
            execution_time_ms = int((time.time() - start_time) * 1000)
            self.log_execution(
                automation_id,
                status='failure',
                error_message=error_msg,
                execution_time_ms=execution_time_ms
            )
            logger.error(f"💥 {error_msg}", exc_info=True)
            return False, error_msg
    
    def check_and_recover_missed_schedules(self, engine):
        """Check for missed automation schedules and execute them
        
        This method is called when the system starts to catch up on any missed
        automated report generations. It updates next_scheduled_date for caught-up automations.
        
        Args:
            engine: SQLAlchemy engine for database access
            
        Returns:
            dict: Results of recovery {'recovered': int, 'errors': int, 'checked': int}
        """
        try:
            from sqlalchemy import create_engine, text
            
            return {'recovered': 0, 'errors': 0, 'checked': 0}
            
            for automation in automations:
                try:
                    automation_id = automation[0]
                    frequency = automation[1]
                    scheduled_date = automation[6]
                    
                    automation_data = {
                        'frequency': frequency,
                        'report_type': automation[2],
                        'recipient_emails': automation[3],
                        'email_subject': automation[4],
                        'email_message': automation[5],
                        'next_scheduled_date': scheduled_date
                    }
                    
                    logger.info(f"📤 [AUTOMATION {automation_id}] Starting execution - Was due at {scheduled_date}")
                    
                    # Generate and send the report
                    success, message = self.generate_and_send_automation_report(
                        automation_id, automation_data
                    )
                    
                    if success:
                        results['recovered'] += 1
                        
                        # Update next_scheduled_date in database
                        self._calculate_and_update_next_schedule(engine, automation_id, frequency)
                        
                        logger.info(f"✅ [AUTOMATION {automation_id}] Successfully executed: {message}")
                    else:
                        results['errors'] += 1
                        logger.error(f"❌ [AUTOMATION {automation_id}] Failed to execute: {message}")
                        
                except Exception as e:
                    results['errors'] += 1
                    logger.error(f"Error processing automation: {str(e)}", exc_info=True)
            
            return results
            
        except Exception as e:
            logger.error(f"Error in check_and_recover_missed_schedules: {str(e)}", exc_info=True)
            return {'recovered': 0, 'errors': 0, 'checked': 0}
    
    def _calculate_and_update_next_schedule(self, engine, automation_id, frequency, schedule_time=None):
        """Calculate and update the next scheduled date for an automation
        
        Args:
            engine: SQLAlchemy engine
            automation_id: ID of the automation
            frequency: Automation frequency
            schedule_time: Time in HH:MM format (e.g., '09:00'). If None, fetches from DB
        """
        try:
            from dateutil.relativedelta import relativedelta as rel_delta
            
            # Get schedule_time if not provided
            if not schedule_time:
                query = "SELECT schedule_time FROM aibes_analysis_email_automation WHERE id = :id"
                with engine.connect() as conn:
                    result = conn.execute(text(query), {'id': automation_id}).fetchone()
                schedule_time = str(result[0]) if result and result[0] else '00:00'
            
            # Parse schedule_time
            try:
                # Handle both HH:MM and HH:MM:SS formats safely
                time_parts = str(schedule_time).split(':')
                hour, minute = int(time_parts[0]), int(time_parts[1])
            except (ValueError, AttributeError, TypeError, IndexError):
                hour, minute = 0, 0
            
            next_date = datetime.now()
            
            if frequency == 'daily':
                # Today at scheduled time if not yet passed, else tomorrow
                scheduled_time_today = next_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if scheduled_time_today > next_date:
                    next_date = scheduled_time_today
                else:
                    next_date = (next_date + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            elif frequency == 'weekly_monday':
                days_until_monday = (7 - next_date.weekday()) % 7
                if days_until_monday == 0:
                    # Today is Monday
                    scheduled_time_today = next_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    if scheduled_time_today > next_date:
                        next_date = scheduled_time_today
                    else:
                        days_until_monday = 7
                        next_date = (next_date + timedelta(days=days_until_monday)).replace(hour=hour, minute=minute, second=0, microsecond=0)
                else:
                    next_date = (next_date + timedelta(days=days_until_monday)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            elif frequency == 'weekly_friday':
                days_until_friday = (4 - next_date.weekday()) % 7
                if days_until_friday == 0:
                    # Today is Friday
                    scheduled_time_today = next_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    if scheduled_time_today > next_date:
                        next_date = scheduled_time_today
                    else:
                        days_until_friday = 7
                        next_date = (next_date + timedelta(days=days_until_friday)).replace(hour=hour, minute=minute, second=0, microsecond=0)
                else:
                    next_date = (next_date + timedelta(days=days_until_friday)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            elif frequency == 'monthly_1st':
                scheduled_date = next_date.replace(day=1, hour=hour, minute=minute, second=0, microsecond=0)
                if scheduled_date > next_date:
                    next_date = scheduled_date
                else:
                    if next_date.month == 12:
                        next_date = next_date.replace(year=next_date.year+1, month=1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
                    else:
                        next_date = next_date.replace(month=next_date.month+1, day=1, hour=hour, minute=minute, second=0, microsecond=0)
            elif frequency == 'monthly_15th':
                scheduled_date = next_date.replace(day=15, hour=hour, minute=minute, second=0, microsecond=0)
                if scheduled_date > next_date:
                    next_date = scheduled_date
                else:
                    if next_date.month == 12:
                        next_date = next_date.replace(year=next_date.year+1, month=1, day=15, hour=hour, minute=minute, second=0, microsecond=0)
                    else:
                        next_date = next_date.replace(month=next_date.month+1, day=15, hour=hour, minute=minute, second=0, microsecond=0)
            
            # Update database
            update_query = """
            UPDATE aibes_analysis_email_automation 
            SET last_sent_date = :now, next_scheduled_date = :next_date
            WHERE id = :id
            """
            
            with engine.connect() as conn:
                trans = conn.begin()
                try:
                    conn.execute(text(update_query), {
                        'now': datetime.now(),
                        'next_date': next_date,
                        'id': automation_id
                    })
                    trans.commit()
                    logger.info(f"Updated next schedule for automation {automation_id} to {next_date}")
                except Exception as e:
                    trans.rollback()
                    logger.error(f"Error updating schedule: {e}")
                    
        except Exception as e:
            logger.error(f"Error calculating next schedule: {e}")


# Global report generator instance management
_report_generator_instance = None
_email_automation_manager_instance = None

def initialize_report_generator(db_connection_string):
    """Initialize the global report generator with user isolation"""
    global _report_generator_instance
    _report_generator_instance = ReportGenerator(db_connection_string)
    return _report_generator_instance

def get_report_generator():
    """Get the global report generator instance"""
    global _report_generator_instance
    return _report_generator_instance

def initialize_email_automation_manager(db_connection_string):
    """Initialize the email automation manager"""
    global _email_automation_manager_instance
    _email_automation_manager_instance = EmailAutomationManager(db_connection_string)
    return _email_automation_manager_instance

def get_email_automation_manager():
    """Get the email automation manager instance"""
    global _email_automation_manager_instance
    return _email_automation_manager_instance