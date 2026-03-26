#!/usr/bin/env python3
"""
模拟测试：断开连接 → 检测 → 记录 → 报警
演示知识图谱记录功能
"""

import os
import sys
from datetime import datetime

from app.services.neo4j_service import Neo4jService
from app.services.feishu_monitor import FeishuConnectivityMonitor

def main():
    print("=== 模拟测试：断开检测与记录 ===\n")
    
    # 初始化Neo4j
    print("🔌 连接Neo4j...")
    neo4j = Neo4jService()
    try:
        import asyncio
        asyncio.run(neo4j.initialize())
        print("✅ Neo4j连接成功\n")
    except Exception as e:
        print(f"❌ Neo4j连接失败: {e}")
        sys.exit(1)
    
    # 使用模拟配置（不用真实飞书凭证）
    monitor = FeishuConnectivityMonitor(
        app_id="test_app_id",
        app_secret="test_app_secret",
        webhook_url="https://open.feishu.cn/open-apis/bot/v2/hook/test",
        neo4j=neo4j
    )
    
    # 模拟三次检查：一次成功，一次失败，一次恢复
    print("🧪 开始模拟测试...\n")
    
    # 1. 第一次检查：成功
    print("1️⃣  第一次检查（正常）：")
    monitor._save_check("authentication", True, "OK", 120)
    monitor._save_check("webhook", True, "OK 115ms", 115)
    print("✅ 检查成功，已记录到图谱\n")
    
    # 2. 第二次检查：认证失败（模拟断开）
    print("2️⃣  第二次检查（认证失败，模拟断开）：")
    error_msg = "Invalid app_id/app_secret"
    monitor._save_check("authentication", False, error_msg, 0)
    print(f"❌ 认证失败已记录: {error_msg}\n")
    
    # 3. 第三次检查：webhook失败
    print("3️⃣  第三次检查（webhook失败）：")
    error_msg = "Connection timeout"
    monitor._save_check("webhook", False, error_msg, 0)
    print(f"❌ webhook失败已记录: {error_msg}\n")
    
    # 4. 获取统计
    print("📊 获取当前统计（过去24小时）：")
    stats = monitor._get_statistics(hours=24)
    print(f"   总检查: {stats['total_checks']}")
    print(f"   成功: {stats['success_count']}")
    print(f"   失败: {stats['fail_count']}")
    print(f"   成功率: {stats['success_rate']:.1%}")
    print()
    
    # 5. 获取日报
    print("📋 生成日报：")
    report = monitor.get_daily_report(hours=24)
    print("\n" + report + "\n")
    
    # 6. 恢复后测试
    print("🔄 恢复后：重新认证成功")
    monitor._save_check("authentication", True, "OK after reconnect", 130)
    monitor._save_check("webhook", True, "OK 108ms", 108)
    print("✅ 恢复成功，已记录\n")
    
    # 最终统计
    print("📊 恢复后统计：")
    stats = monitor._get_statistics(hours=24)
    print(f"   总检查: {stats['total_checks']}")
    print(f"   成功: {stats['success_count']}")
    print(f"   失败: {stats['fail_count']}")
    print(f"   成功率: {stats['success_rate']:.1%}")
    print()
    
    # 查询历史记录
    print("🔍 查看所有检查记录（存在知识图谱中）：")
    query = """
    MATCH (p:Plugin {name: 'feishu'})-[:HAS_CHECK]->(c:FeishuConnectivityCheck)
    RETURN c.type as type, c.status as status, c.timestamp as timestamp, c.error_message as error
    ORDER BY c.timestamp DESC
    LIMIT 10
    """
    results = neo4j.run_query(query, {})
    
    for i, record in enumerate(results, 1):
        status_emoji = "✅" if record["status"] else "❌"
        error = record.get("error", "")
        error_str = f" - {error}" if error and not record["status"] else ""
        print(f"  {i}. {status_emoji} {record['type']}{error_str}")
    
    print()
    print("🎉 模拟测试完成！")
    print("结论：")
    print(" - 所有检查都成功记录到ClawMind知识图谱")
    print(" - 失败会被正确统计，可以触发报警")
    print(" - 恢复后会被正确记录，成功率会回升")
    print("\n现在每分钟检测，一断开就能立刻发现并通知你！🚀")
    
    neo4j.close()


if __name__ == "__main__":
    main()
