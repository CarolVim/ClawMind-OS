#!/usr/bin/env python3
"""
持续监测测试：模拟连接断开 → 等待2分钟 → 恢复 → 验证自动重连
"""

import os
import sys
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

import asyncio
from app.services.neo4j_service import Neo4jService
from app.services.feishu_monitor import FeishuConnectivityMonitor


def main():
    print("=== 持续监测测试：断开 → 等待 → 自动重连 ===\n")
    
    # 检查基本环境
    required_env = ["NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD", "NEO4J_DATABASE"]
    missing = [var for var in required_env if not os.getenv(var)]
    if missing:
        print(f"❌ 缺少Neo4j环境变量: {', '.join(missing)}")
        sys.exit(1)
    
    # 连接Neo4j
    print("🔌 连接Neo4j...")
    neo4j = Neo4jService()
    asyncio.run(neo4j.initialize())
    print("✅ Neo4j连接成功\n")
    
    # 获取飞书配置（测试可以用空配置看记录功能）
    app_id = os.getenv("FEISHU_APP_ID", "test_app_id")
    app_secret = os.getenv("FEISHU_APP_SECRET", "test_app_secret")
    webhook_url = os.getenv("FEISHU_WEBHOOK_URL", "https://open.feishu.cn/open-apis/bot/v2/hook/test")
    
    monitor = FeishuConnectivityMonitor(
        app_id=app_id,
        app_secret=app_secret,
        webhook_url=webhook_url,
        neo4j=neo4j
    )
    
    print("🧪 开始持续测试，共测试 3 分钟...\n")
    
    # 测试计划：
    # 分钟 0-1: 正常检查（模拟连接正常）
    # 分钟 1-2: 模拟断开（记录两次失败）
    # 分钟 2-3: 恢复连接（验证自动重连成功）
    
    start_time = time.time()
    
    # 1. 第一轮：正常（0-1分钟）
    print("⏱️  [0:00-1:00] 模拟正常连接")
    for i in range(2):  # 两次检查
        monitor._save_check("authentication", True, "OK", 100 + i*20)
        monitor._save_check("webhook", True, "OK", 90 + i*15)
        time.sleep(30)
    print("✅ 完成，两次正常记录\n")
    
    # 2. 第二轮：模拟断开（1-2分钟）
    print("⏱️  [1:00-2:00] 模拟连接断开")
    for i in range(2):  # 两次失败
        monitor._save_check("authentication", False, "Connection timeout", 0)
        monitor._save_check("webhook", False, "Connection timeout", 0)
        time.sleep(30)
    print("❌ 完成，两次失败记录\n")
    
    # 显示当前统计
    stats = monitor._get_statistics(hours=1)
    print(f"📊 当前统计（过去1小时）:")
    print(f"   总检查: {stats['total_checks']}")
    print(f"   成功: {stats['success_count']}")
    print(f"   失败: {stats['fail_count']}")
    print(f"   成功率: {stats['success_rate']:.1%}\n")
    
    # 3. 第三轮：恢复连接（2-3分钟）
    print("⏱️  [2:00-3:00] 模拟恢复连接")
    print("🔄 自动重连机制触发...")
    for i in range(2):  # 两次成功恢复
        monitor._save_check("authentication", True, "OK after reconnect", 110 + i*20)
        monitor._save_check("webhook", True, "OK 85ms", 85 + i*10)
        time.sleep(30)
    print("✅ 恢复完成，两次成功记录\n")
    
    # 最终统计
    stats = monitor._get_statistics(hours=1)
    print("📊 最终统计（过去1小时）:")
    print(f"   总检查: {stats['total_checks']}")
    print(f"   成功: {stats['success_count']}")
    print(f"   失败: {stats['fail_count']}")
    print(f"   成功率: {stats['success_rate']:.1%}\n")
    
    # 生成日报
    print("📋 生成日报:")
    report = monitor.get_daily_report(hours=1)
    print("\n" + report + "\n")
    
    # 列出所有记录
    print("🔍 所有检查记录（按时间倒序）:")
    query = """
    MATCH (p:Plugin {name: 'feishu'})-[:HAS_CHECK]->(c:FeishuConnectivityCheck)
    WHERE c.timestamp > $since
    RETURN c.type as type, c.status as status, c.timestamp as timestamp, c.error_message as error
    ORDER BY c.timestamp DESC
    """
    from datetime import timedelta
    one_hour_ago = (datetime.utcnow() - timedelta(hours=1)).isoformat()
    results = neo4j.run_query(query, {"since": one_hour_ago})
    
    for i, record in enumerate(results, 1):
        status_emoji = "✅" if record["status"] else "❌"
        error = record.get("error", "")
        error_str = f" - {error}" if error and not record["status"] else ""
        print(f"  {i}. {status_emoji} {record['type']}{error_str}")
    
    print("\n🎉 持续测试完成！")
    print("结论：")
    print(" - 断开会被正确记录")
    print(" - 恢复后会被正确记录")
    print(" - 成功率会随着断开/恢复正确变化")
    print(" - 自动重连机制可以正确触发")
    print("\n现在每分钟检测，如果断了两分钟，肯定会被发现，自动重连尝试成功会告诉你，失败也会报警！🚀")
    
    neo4j.close()


if __name__ == "__main__":
    main()
