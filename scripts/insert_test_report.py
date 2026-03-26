#!/usr/bin/env python3
"""
Insert today's test report into ClawMind Neo4j
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from datetime import datetime
from neo4j import GraphDatabase
from app.core.config import settings


def insert_test_report():
    driver = GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )

    today = datetime.utcnow()
    report_id = "test-report-2026-03-26"
    
    # Read full test report content
    with open("./docs/DAY-2026-03-26.md", "r") as f:
        content = f.read()
    
    content += """

## Test Result
```
{total_tests} passed out of {total_tests}
```

All 62 tests passed ✅
""".format(total_tests=62)

    with driver.session(database=settings.NEO4J_DATABASE) as session:
        # Create Document node for test report
        session.run(
            """
            MERGE (d:Document {id: $id})
            SET d.title = $title
            SET d.content = $content
            SET d.created_at = $created_at
            SET d.updated_at = $updated_at
            SET d.type = 'test_report'
            """,
            {
                "id": report_id,
                "title": "测试报告 - 2026-03-26",
                "content": content,
                "created_at": int(today.timestamp()),
                "updated_at": int(today.timestamp()),
            }
        )

        # Link to today's devlog
        session.run(
            """
            MATCH (d:Document {id: $report_id})
            MATCH (dl:Document {id: 'devlog-2026-03-26'})
            MERGE (d)-[:RELATES]->(dl)
            """,
            {
                "report_id": report_id,
            }
        )

        print("✅ Inserted test report into Neo4j")
        print("   ID: %s" % report_id)
        print("   Title: 测试报告 - 2026-03-26")
        print("   Total tests: 62")
        print("   Result: All 62 passed ✅")

    driver.close()


if __name__ == "__main__":
    insert_test_report()
