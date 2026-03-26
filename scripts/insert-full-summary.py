#!/usr/bin/env python3
"""
Insert full architect summary into ClawMind Neo4j
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from datetime import datetime
from neo4j import GraphDatabase
from app.core.config import settings


def insert_full_summary():
    driver = GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )

    content = open("./docs/SUMMARY.md", "r").read()
    title = "ClawMind 完整架构汇总"
    doc_id = "full-architect-summary-2026-03-26"

    today = datetime.utcnow()
    # Insert into neo4j
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        session.run(
            """
            MERGE (d:Document {id: $id})
            SET d.title = $title
            SET d.content = $content
            SET d.created_at = $created_at
            SET d.updated_at = $updated_at
            SET d.type = 'full_summary'
            """,
            {
                "id": doc_id,
                "title": title,
                "content": content,
                "created_at": int(today.timestamp()),
                "updated_at": int(today.timestamp()),
            }
        )
        # Link to today's devlog and test report
        session.run(
            """
            MATCH (d:Document {id: $id})
            MATCH (dl:Document {id: 'devlog-2026-03-26'})
            MERGE (d)-[:RELATES]->(dl)
            """,
            {
                "id": doc_id,
            }
        )
        session.run(
            """
            MATCH (d:Document {id: $id})
            MATCH (tr:Document {id: 'test-report-2026-03-26'})
            MERGE (d)-[:RELATES]->(tr)
            """,
            {
                "id": doc_id,
            }
        )
        print("✅ Full architecture summary saved to Neo4j:")
        print(f"   ID: {doc_id}")
        print(f"   Title: {title}")


if __name__ == "__main__":
    insert_full_summary()
