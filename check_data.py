#!/usr/bin/env python3
from neo4j import GraphDatabase
from app.core.config import settings

driver = GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD))

def count_nodes():
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        result = session.run("MATCH (n) RETURN count(n) as count")
        count = result.single()["count"]
        print(f"Total nodes in database: {count}")
        
        result = session.run("MATCH (m:Memory) RETURN count(m) as count")
        count = result.single()["count"]
        print(f"Memory nodes: {count}")
        
        result = session.run("MATCH (e:Entity) RETURN count(e) as count")
        count = result.single()["count"]
        print(f"Entity nodes: {count}")
        
        # Get a sample memory
        print("\nLatest 5 memories:")
        result = session.run("MATCH (m:Memory) RETURN m.text ORDER BY m.created_at DESC LIMIT 5")
        for i, record in enumerate(result):
            text = record["m.text"]
            if len(text) > 100:
                text = text[:100] + "..."
            print(f"  {i+1}. {text}")

if __name__ == "__main__":
    count_nodes()
    driver.close()
