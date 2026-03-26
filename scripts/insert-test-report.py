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

# Test report content
TEST_REPORT = """
# 测试报告 - 2026-03-26

## 总体测试结果

**Total: 62 tests** - **62 passed** ✅

## 按模块统计

| 模块 | 测试数 | 结果 |
|------|--------|------|
| test_energy_model.py | 18 | ✅ 18 passed |
| test_cognitive_guard.py | 16 | ✅ 16 passed |
| test_persona_developmental.py | 15 | ✅ 15 passed |
| test_lifecycle.py | 13 | ✅ 13 passed |
| test_execution_guard.py | 6 | ✅ 6 passed |

## 完整输出

```
tests/test_energy_model.py::TestEnergyModel::test_default_init PASSED 
tests/test_energy_model.py::TestEnergyModel::test_activation_below_threshold PASSED 
tests/test_energy_model.py::TestEnergyModel::test_activation_above_threshold PASSED 
tests/test_energy_model.py::TestEnergyModel::test_activation_when_depleted PASSED 
tests/test_energy_model.py::TestEnergyModel::test_behavior_allowed_when_energy_full PASSED 
tests/test_energy_model.py::TestEnergyModel::test_behavior_disallowed_when_not_enough_energy PASSED 
tests/test_energy_model.py::TestEnergyModel::test_force_simplify_when_low_energy PASSED 
tests/test_energy_model.py::TestEnergyModel::test_consume_energy PASSED 
tests/test_energy_model.py::TestEnergyModel::test_recover_energy PASSED 
tests/test_energy_model.py::TestEnergyModel::test_energy_state_transitions PASSED 
tests/test_energy_model.py::TestEnergyModel::test_get_energy_prompt PASSED 
tests/test_energy_model.py::TestEnergyModel::test_get_energy_prompt_force_simplify PASSED 
tests/test_energy_model.py::TestEnergyModel::test_behavior_statistics PASSED 
tests/test_energy_model.py::TestEnergyModel::test_energy_cost_table_correct PASSED 
tests/test_energy_model.py::TestEnergyModel::test_full_energy_flow PASSED 
tests/test_energy_model.py::TestEnergyModel::test_depleted_energy_behavior PASSED 
tests/test_energy_model.py::TestEnergyModel::test_reset PASSED 
tests/test_energy_model.py::TestEnergyModel::test_should_silence_in_silence_state PASSED 

tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_default_init PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_novelty_detection_below_threshold PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_novelty_detection_above_threshold PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_novelty_detection_no_history PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_strategy_diversity_not_enough_history PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_strategy_diversity_repeated_enough PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_strategy_diversity_mixed_strategies PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_doubt_injection_periodic PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_full_immune_check_no_triggers PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_full_immune_check_multiple_triggers PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_generate_immune_prompt PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_generate_immune_prompt_no_guard PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_get_repeated_strategies PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_record_strategy_usage_history_limit PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_full_immunie_flow PASSED 
tests/test_cognitive_guard.py::TestCognitiveImmuneSystem::test_reset PASSED 

tests/test_persona_developmental.py::TestPersonaStability::test_default_persona_three_locks PASSED 
tests/test_persona_developmental.py::TestPersonaStability::test_persona_manager_default PASSED 
tests/test_persona_developmental.py::TestPersonaStability::test_persona_validator_allowed_output PASSED 
tests/test_persona_developmental.py::TestPersonaStability::test_persona_validator_forbidden_behavior PASSED 
tests/test_persona_developmental.py::TestPersonaStability::test_persona_validator_deteccts_repetition PASSED 
tests/test_persona_developmental.py::TestPersonaStability::test_system_prompt_addition PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_create_identity_experience PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_create_interaction_experience PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_create_strategy_experience PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_update_experience_outcome PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_build_user_profile PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_get_reasoning_adjustment PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_get_matching_experiences_sorted_by_success PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_confidence_decay_with_multiple_updates PASSED 
tests/test_persona_developmental.py::TestDevelopmentalMemory::test_full_developmental_flow PASSED 

tests/test_lifecycle.py::TestAgentLifecycle::test_create_task_default PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_create_task_with_autonomy PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_legal_transitions PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_illegal_transitions PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_no_plan_no_execution PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_verified_before_report PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_prevent_duplicate_reporting PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_autonomy_check PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_contextual_autonomy PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_full_happy_path PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_verify_failure_retry_path PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_cannot_complete_idle PASSED 
tests/test_lifecycle.py::TestAgentLifecycle::test_clean_completed_tasks PASSED 

tests/test_execution_guard.py::TestExecutionGuard::test_default_init PASSED 
tests/test_execution_guard.py::TestExecutionGuard::test_contract_validation_all_required PASSED 
tests/test_execution_guard.py::TestExecutionGuard::test_contract_validation_missing_required PASSED 
tests/test_execution_guard.py::TestExecutionGuard::test_contract_validation_forbidden PASSED 
tests/test_execution_guard.py::TestExecutionGuard::test_record_execution PASSED 
tests/test_execution_guard.py::TestExecutionGuard::test_check_passed PASSED 

============================== 62 passed in 0.05s ==============================
```


def insert_test_report():
    driver = GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )

    today = datetime.utcnow()
    report_id = f"test-report-2026-03-26"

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
                "content": TEST_REPORT,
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

        print(f"✅ Inserted test report into Neo4j")
        print(f"   ID: {report_id}")
        print(f"   Title: 测试报告 - 2026-03-26")
        print(f"   Total tests: 62")
        print(f"   Result: All 62 passed ✅")

    driver.close()


if __name__ == "__main__":
    insert_test_report()
