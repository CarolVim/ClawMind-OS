#!/usr/bin/env python3
"""Test Neo4j connection"""

from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

# Load environment variables from project root
load_dotenv('.env')

uri = os.getenv('NEO4J_URI')
user = os.getenv('NEO4J_USER')
password = os.getenv('NEO4J_PASSWORD')
database = os.getenv('NEO4J_DATABASE')

print(f"Connecting to {uri}")
print(f"User: {user}")
print(f"Database: {database}")

try:
    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()
    print("✅ Connection successful!")
    
    # Test a simple query
    with driver.session(database=database) as session:
        result = session.run("RETURN 1 as n")
        n = result.single()['n']
        print(f"✅ Query test passed: got {n}")
    
    driver.close()
    
except Exception as e:
    print(f"❌ Connection failed: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
