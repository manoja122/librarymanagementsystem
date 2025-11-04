import sqlite3
import os  # We'll use this to check if the file exists

# --- New Diagnostic Code ---
schema_filename = 'schema.sql'
database_filename = 'library.db'

print("--- Starting database script ---")

# 1. Check if schema.sql exists
print(f"Looking for: '{schema_filename}'...")
if not os.path.exists(schema_filename):
    print(f"\n--- FATAL ERROR ---")
    print(f"File not found: '{schema_filename}'")
    print(f"Please make sure this file exists in the same folder as database.py.")
    print("-----------------------\n")
    exit()  # Stop the script

print(f"Found '{schema_filename}' successfully.")

# 2. Try to connect and execute the SQL
try:
    print(f"Connecting to database: '{database_filename}'...")
    connection = sqlite3.connect(database_filename)
    
    print("Reading SQL from schema file...")
    with open(schema_filename) as f:
        sql_commands = f.read()
    
    print("Executing SQL commands...")
    connection.executescript(sql_commands)

    connection.commit()
    connection.close()
    
    print("\n--- SUCCESS ---")
    print(f"Database '{database_filename}' created successfully with sample data.")
    print("-----------------\n")

except Exception as e:
    print("\n--- AN ERROR OCCURRED ---")
    print(f"Python reported an error: {e}")
    print("Database creation FAILED.")
    print("-------------------------\n")