#!/usr/bin/env python3
"""
Insert today's final report into ClawMind Neo4j
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from datetime import datetime
from neo4j import GraphDatabase
from app.core.config import settings


def insert_final_report():
    driver = GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )

    today = datetime.utcnow()
    report_id = "final-report-2026-03-26"
    
    # Read report content
    with open("./docs/END-REPORT-2026-03-26.md", "r") as f:
        content = f.read()

    with driver.session(database=settings.NEO4J_DATABASE) as session:
        # Create Document node for final report
        session.run(
            """
            MERGE (d:Document {id: $id})
            SET d.title = $title
            SET d.content = $content
            SET d.created_at = $created_at
            SET d.updated_at = $updated_at
            SET d.type = 'final_report'
            """,
            {
                "id": report_id,
                "title": "ClawMind v2.0 架构升级完成汇报 - 2026-03-26",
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
                "id": report_id,
            }
        )
        
        session.run(
            """
            MATCH (d:Document {id: $id})
            MATCH (tr:Document {id: 'test-report-2026-03-26'})
            MERGE (d)-[:RELATES]->(tr)
            """,
            {
                "id": report_id,
            }
        )

        print("✅ Inserted final report into Neo4j")
        print("   ID: %s" % report_id)
        print("   Title: ClawMind v2.0 架构升级完成汇报 - 2026-03-26")
        print("   Result: All 62 tests passed ✓ 核心架构完成")

    driver.close()


if __name__ == "__main__":
    insert_final_report()
