#!/usr/bin/env python3
from neo4j import GraphDatabase
import sys
sys.path.insert(0, '/Users/chanchen/Projects/clawmind-v2/backend')
from app.core.config import settings

driver = GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD))

def check_schema():
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        # Get a sample memory node and see its properties
        result = session.run("MATCH (m:Memory) RETURN m LIMIT 1")
        record = result.single()
        if record:
            node = record["m"]
            print(f"Memory node properties: {list(node.keys())}")
            print(f"\nFull node: {dict(node)}")

if __name__ == "__main__":
    check_schema()
    driver.close()
