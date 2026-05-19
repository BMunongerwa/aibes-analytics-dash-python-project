import os
import pandas as pd
from sqlalchemy import create_engine

# Assuming the connection string is in environment or known
# For testing, replace with actual connection string
connection_string = "mysql+pymysql://username:password@localhost/database"  # Replace with actual

engine = create_engine(connection_string)

try:
    # Query ageing_analyses
    aa_df = pd.read_sql("SELECT * FROM ageing_analyses LIMIT 10", engine)
    print("Ageing analyses sample:")
    print(aa_df)

    # Query debtors with join
    query = """
    SELECT d.customer_account_id, aa.bal_120_plus, aa.bal_120, aa.bal_90, aa.bal_60, aa.bal_30
    FROM debtors d
    LEFT JOIN ageing_analyses aa ON d.customer_account_id = aa.customer_account_id
    LIMIT 10
    """
    df = pd.read_sql(query, engine)
    print("Debtors with ageing join sample:")
    print(df)

except Exception as e:
    print(f"Error: {e}")
finally:
    engine.dispose()