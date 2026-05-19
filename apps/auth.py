import hashlib
import logging
from datetime import datetime
import uuid
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def hash_password(password):
    """Hash a password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()


def initialize_auth_table(engine):
    """Initialize the aibes_analytics_user table in the connected MySQL database with default admin user"""
    try:
        with engine.connect() as connection:
            try:
                # Create aibes_analytics_user table if it doesn't exist
                create_table_query = """
                CREATE TABLE IF NOT EXISTS aibes_analytics_user (
                    id VARCHAR(36) PRIMARY KEY,
                    username VARCHAR(255) UNIQUE NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    first_name VARCHAR(255),
                    last_name VARCHAR(255),
                    user_role VARCHAR(50) DEFAULT 'user',
                    profile_picture LONGBLOB,
                    profile_picture_filename VARCHAR(255),
                    created_at DATETIME NULL,
                    last_login DATETIME NULL,
                    is_active INT DEFAULT 1,
                    INDEX idx_username (username),
                    INDEX idx_email (email)
                )
                """
                
                connection.execute(text(create_table_query))
                connection.commit()
                logger.info("aibes_analytics_user table initialized successfully in MySQL database")
                
            except Exception as e:
                logger.error(f"Error creating aibes_analytics_user table: {e}")
                return False
            
            # Now create default admin user if it doesn't exist
            try:
                # Check if default admin already exists
                check_admin_query = text("SELECT id FROM aibes_analytics_user WHERE username = :username")
                result = connection.execute(check_admin_query, {"username": "aibes_analytic_admin"})
                admin_exists = result.fetchone()
                
                if not admin_exists:
                    # Create default admin user
                    admin_id = str(uuid.uuid4())
                    admin_password_hash = hash_password("a1b35@u")
                    
                    insert_admin_query = text("""
                    INSERT INTO aibes_analytics_user 
                    (id, username, email, password_hash, first_name, last_name, user_role, is_active)
                    VALUES (:id, :username, :email, :password_hash, :first_name, :last_name, :user_role, :is_active)
                    """)
                    
                    connection.execute(insert_admin_query, {
                        "id": admin_id,
                        "username": "aibes_analytic_admin",
                        "email": "admin@aibes.local",
                        "password_hash": admin_password_hash,
                        "first_name": "AIBES",
                        "last_name": "Admin",
                        "user_role": "admin",
                        "is_active": 1
                    })
                    connection.commit()
                    logger.info("Default admin user 'aibes_analytic_admin' created successfully with password 'a1b35@u'")
                else:
                    logger.info("Default admin user 'aibes_analytic_admin' already exists")
                
                return True
                
            except Exception as e:
                logger.error(f"Error creating default admin user: {e}")
                connection.rollback()
                return False
    
    except Exception as e:
        logger.error(f"Error initializing auth table: {e}")
        return False


def register_user(engine, username, email, password, first_name="", last_name="", user_role="user"):
    """
    Register a new user in the connected MySQL database
    
    Args:
        engine: SQLAlchemy engine for the connected database
        username: Username for the account
        email: Email address
        password: Password (will be hashed)
        first_name: Optional first name
        last_name: Optional last name
        user_role: Role for the user (default: 'user')
    
    Returns:
        dict: {'success': bool, 'message': str, 'user_id': str or None}
    """
    try:
        # Validate inputs
        if not username or not email or not password:
            return {'success': False, 'message': 'All fields are required'}
        
        if len(password) < 6:
            return {'success': False, 'message': 'Password must be at least 6 characters'}
        
        if len(username) < 3:
            return {'success': False, 'message': 'Username must be at least 3 characters'}
        
        # Ensure the table exists before proceeding
        initialize_auth_table(engine)
        
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                # Check if username or email already exists
                check_query = "SELECT id FROM aibes_analytics_user WHERE username = :username OR email = :email"
                result = connection.execute(text(check_query), {"username": username, "email": email})
                if result.fetchone():
                    trans.rollback()
                    return {'success': False, 'message': 'Username or email already exists'}
                
                # Hash password and create user
                user_id = str(uuid.uuid4())
                password_hash = hash_password(password)
                
                insert_query = """
                INSERT INTO aibes_analytics_user (id, username, email, password_hash, first_name, last_name, user_role)
                VALUES (:id, :username, :email, :password_hash, :first_name, :last_name, :user_role)
                """
                
                connection.execute(text(insert_query), {
                    "id": user_id,
                    "username": username,
                    "email": email,
                    "password_hash": password_hash,
                    "first_name": first_name,
                    "last_name": last_name,
                    "user_role": user_role
                })
                
                trans.commit()
                logger.info(f"User registered successfully: {username}")
                return {'success': True, 'message': 'User registered successfully', 'user_id': user_id}
            
            except SQLAlchemyError as e:
                trans.rollback()
                logger.error(f"Database error during registration: {e}")
                return {'success': False, 'message': 'Database error occurred'}
    
    except Exception as e:
        logger.error(f"Error registering user: {e}")
        return {'success': False, 'message': f'Registration error: {str(e)}'}


def login_user(engine, username, password):
    """
    Authenticate a user in the connected MySQL database
    
    Args:
        engine: SQLAlchemy engine for the connected database
        username: Username to login with
        password: Password to verify
    
    Returns:
        dict: {'success': bool, 'message': str, 'user_id': str or None, 'user_data': dict or None}
    """
    try:
        if not username or not password:
            return {'success': False, 'message': 'Username and password are required'}
        
        # Ensure the table exists before proceeding
        initialize_auth_table(engine)
        
        with engine.connect() as connection:
            password_hash = hash_password(password)
            
            query = """
            SELECT id, username, email, first_name, last_name, is_active, created_at, user_role
            FROM aibes_analytics_user
            WHERE (username = :username OR email = :username) AND password_hash = :password_hash AND is_active = 1
            """
            
            result = connection.execute(text(query), {
                "username": username,
                "password_hash": password_hash
            })
            
            user = result.fetchone()
            
            if not user:
                return {'success': False, 'message': 'Invalid username or password'}
            
            user_id = user[0]
            
            # Update last_login timestamp
            update_query = "UPDATE aibes_analytics_user SET last_login = :last_login WHERE id = :id"
            connection.execute(text(update_query), {
                "last_login": datetime.now(),
                "id": user_id
            })
            connection.commit()
            
            user_data = {
                'id': user[0],
                'username': user[1],
                'email': user[2],
                'first_name': user[3],
                'last_name': user[4],
                'is_active': user[5],
                'created_at': user[6],
                'role': user[7]
            }
            
            logger.info(f"User logged in successfully: {username}")
            return {'success': True, 'message': 'Login successful', 'user_id': user_id, 'user_data': user_data}
    
    except Exception as e:
        logger.error(f"Error logging in user: {e}")
        return {'success': False, 'message': f'Login error: {str(e)}'}


def get_user_by_id(engine, user_id):
    """Get user information by user ID from the connected MySQL database"""
    try:
        with engine.connect() as connection:
            query = text("""
            SELECT * FROM aibesleengate.aibes_analytics_user
            WHERE id = :id
            """)
            
            result = connection.execute(query, {"id": user_id})
            row = result.fetchone()
            
            if row:
                user_dict = dict(zip(result.keys(), row))
                # Ensure role is available with proper naming
                if 'user_role' in user_dict and 'role' not in user_dict:
                    user_dict['role'] = user_dict['user_role']
                return user_dict
            return None
    
    except Exception as e:
        logger.error(f"Error getting user: {e}")
        return None


def update_user_profile(engine, user_id, first_name=None, last_name=None, email=None):
    """Update user profile information in the connected MySQL database"""
    try:
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                updates = []
                params = {}
                
                if first_name is not None:
                    updates.append('first_name = :first_name')
                    params['first_name'] = first_name
                
                if last_name is not None:
                    updates.append('last_name = :last_name')
                    params['last_name'] = last_name
                
                if email is not None:
                    # Check if email already exists for another user
                    check_query = "SELECT id FROM aibes_analytics_user WHERE email = :email AND id != :user_id"
                    result = connection.execute(text(check_query), {"email": email, "user_id": user_id})
                    if result.fetchone():
                        trans.rollback()
                        return {'success': False, 'message': 'Email already in use'}
                    updates.append('email = :email')
                    params['email'] = email
                
                if not updates:
                    return {'success': True, 'message': 'No updates provided'}
                
                params['user_id'] = user_id
                query = f"UPDATE aibes_analytics_user SET {', '.join(updates)} WHERE id = :user_id"
                connection.execute(text(query), params)
                trans.commit()
                
                return {'success': True, 'message': 'Profile updated successfully'}
            
            except Exception as e:
                trans.rollback()
                logger.error(f"Error updating user profile: {e}")
                return {'success': False, 'message': f'Update error: {str(e)}'}
    
    except Exception as e:
        logger.error(f"Error updating user profile: {e}")
        return {'success': False, 'message': f'Update error: {str(e)}'}


def update_username(engine, user_id, new_username):
    """Update user's username in the connected MySQL database"""
    try:
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                # Check if username already exists for another user
                check_query = "SELECT id FROM aibes_analytics_user WHERE username = :username AND id != :user_id"
                result = connection.execute(text(check_query), {"username": new_username, "user_id": user_id})
                if result.fetchone():
                    trans.rollback()
                    return {'success': False, 'message': 'Username already in use'}
                
                # Update username
                query = "UPDATE aibes_analytics_user SET username = :username WHERE id = :user_id"
                connection.execute(text(query), {"username": new_username, "user_id": user_id})
                trans.commit()
                
                return {'success': True, 'message': 'Username updated successfully'}
            
            except Exception as e:
                trans.rollback()
                logger.error(f"Error updating username: {e}")
                return {'success': False, 'message': f'Update error: {str(e)}'}
    
    except Exception as e:
        logger.error(f"Error updating username: {e}")
        return {'success': False, 'message': f'Update error: {str(e)}'}


def update_profile_picture(engine, user_id, picture_data, filename):
    """Update user's profile picture in the connected MySQL database"""
    logger.info(f"[UPDATE_PICTURE] Starting update for user {user_id}, filename: {filename}, data size: {len(picture_data) if picture_data else 0} bytes")
    try:
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                # Use proper parameter binding for BLOB data
                if picture_data is None:
                    # Remove picture
                    logger.info(f"[UPDATE_PICTURE] Removing picture for user {user_id}")
                    query = "UPDATE aibes_analytics_user SET profile_picture = NULL, profile_picture_filename = NULL WHERE id = :user_id"
                    result = connection.execute(text(query), {"user_id": user_id})
                    logger.info(f"[UPDATE_PICTURE] Rows affected (remove): {result.rowcount}")
                else:
                    # Update with new picture - use raw SQL with proper binary handling
                    logger.info(f"[UPDATE_PICTURE] Updating picture for user {user_id}")
                    query = "UPDATE aibes_analytics_user SET profile_picture = :picture, profile_picture_filename = :filename WHERE id = :user_id"
                    result = connection.execute(text(query), {
                        "picture": picture_data,
                        "filename": filename,
                        "user_id": user_id
                    })
                    logger.info(f"[UPDATE_PICTURE] Rows affected (update): {result.rowcount}")
                    
                    if result.rowcount == 0:
                        logger.warning(f"[UPDATE_PICTURE] No rows updated for user {user_id} - user may not exist")
                
                trans.commit()
                logger.info(f"[UPDATE_PICTURE] Transaction committed successfully for user {user_id}")
                return {'success': True, 'message': 'Profile picture updated successfully'}
            
            except Exception as e:
                trans.rollback()
                logger.error(f"[UPDATE_PICTURE] Error updating profile picture: {e}", exc_info=True)
                return {'success': False, 'message': f'Update error: {str(e)}'}
    
    except Exception as e:
        logger.error(f"[UPDATE_PICTURE] Connection error: {e}", exc_info=True)
        return {'success': False, 'message': f'Update error: {str(e)}'}


def get_profile_picture(engine, user_id):
    """Get user's profile picture from the connected MySQL database"""
    try:
        with engine.connect() as connection:
            query = "SELECT profile_picture, profile_picture_filename FROM aibes_analytics_user WHERE id = :id"
            result = connection.execute(text(query), {"id": user_id})
            row = result.fetchone()
            
            if row:
                return {
                    'picture': row[0],
                    'filename': row[1]
                }
            return None
    
    except Exception as e:
        logger.error(f"Error getting profile picture: {e}")
        return None


def get_all_users(engine):
    """Get all users from the connected database (Admin only) - queries aibes_analytics_user table"""
    try:
        with engine.connect() as connection:
            # Query from connected database, not hardcoded database name
            query = text("""
            SELECT id, username, email, first_name, last_name, user_role, 
                   created_at, last_login, is_active, profile_picture_filename
            FROM aibes_analytics_user
            ORDER BY created_at DESC
            """)
            result = connection.execute(query)
            rows = result.fetchall()
            users = []
            for row in rows:
                user_dict = dict(zip(result.keys(), row))
                users.append(user_dict)
            logger.info(f"Retrieved {len(users)} users from aibes_analytics_user table")
            return users
    except Exception as e:
        logger.error(f"Error getting all users from aibes_analytics_user: {e}")
        return []


def delete_user(engine, user_id):
    """Delete a user from the connected database (Admin only)"""
    try:
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                query = text("DELETE FROM aibes_analytics_user WHERE id = :id")
                connection.execute(query, {"id": user_id})
                trans.commit()
                logger.info(f"Deleted user {user_id} from aibes_analytics_user table")
                return {'success': True, 'message': 'User deleted successfully'}
            except Exception as e:
                trans.rollback()
                logger.error(f"Error deleting user {user_id}: {e}")
                return {'success': False, 'message': str(e)}
    except Exception as e:
        logger.error(f"Error in delete_user: {e}")
        return {'success': False, 'message': str(e)}


def update_user_role(engine, user_id, new_role):
    """Update a user's role from connected database (Admin only)"""
    try:
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                query = text("UPDATE aibes_analytics_user SET user_role = :role WHERE id = :id")
                connection.execute(query, {"role": new_role, "id": user_id})
                trans.commit()
                logger.info(f"Updated user {user_id} role to {new_role} in aibes_analytics_user table")
                return {'success': True, 'message': 'User role updated successfully'}
            except Exception as e:
                trans.rollback()
                logger.error(f"Error updating user role for {user_id}: {e}")
                return {'success': False, 'message': str(e)}
    except Exception as e:
        logger.error(f"Error in update_user_role: {e}")
        return {'success': False, 'message': str(e)}


def admin_reset_password(engine, user_id, new_password):
    """Reset a user's password in connected database (Admin only)"""
    try:
        password_hash = hash_password(new_password)
        with engine.connect() as connection:
            trans = connection.begin()
            try:
                query = text("UPDATE aibes_analytics_user SET password_hash = :hash WHERE id = :id")
                connection.execute(query, {"hash": password_hash, "id": user_id})
                trans.commit()
                logger.info(f"Reset password for user {user_id} in aibes_analytics_user table")
                return {'success': True, 'message': 'Password reset successfully'}
            except Exception as e:
                trans.rollback()
                logger.error(f"Error resetting password for {user_id}: {e}")
                return {'success': False, 'message': str(e)}
    except Exception as e:
        logger.error(f"Error in admin_reset_password: {e}")
        return {'success': False, 'message': str(e)}
