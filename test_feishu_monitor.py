#!/usr/bin/env python3
"""
测试飞书连通性监测服务
用法: python test_feishu_monitor.py
需要先在环境变量中设置：
export FEISHU_APP_ID="your_app_id"
export FEISHU_APP_SECRET="your_app_secret"
export FEISHU_WEBHOOK_URL="https://open.feishu.cn/open-apis/bot/v2/hook/xxx"
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your_password"
export NEO4J_DATABASE="clawmind"
"""

import os
import sys
from dotenv import load_dotenv

# 尝试加载.env文件
load_dotenv()

from app.services.neo4j_service import Neo4jService
from app.services.feishu_monitor import FeishuConnectivityMonitor
from app.core.config import settings


def main():
    print("=== 飞书连通性监测测试 ===\n")
    
    # 检查环境变量
    required_env = ["FEISHU_APP_ID", "FEISHU_APP_SECRET", "FEISHU_WEBHOOK_URL"]
    missing = [var for var in required_env if not os.getenv(var)]
    
    if missing:
        print(f"❌ 缺少环境变量: {', '.join(missing)}")
        print("\n请设置以下环境变量:")
        for var in required_env:
            print(f"  export {var}=your_{var.lower()}")
        print("\n或者把它们写在 backend/.env 文件中")
        sys.exit(1)
    
    # 初始化Neo4j
    print("🔌 连接Neo4j...")
    neo4j = Neo4jService()
    try:
        neo4j.initialize()
        print("✅ Neo4j连接成功\n")
    except Exception as e:
        print(f"❌ Neo4j连接失败: {e}")
        sys.exit(1)
    
    # 创建monitor
    monitor = FeishuConnectivityMonitor(
        app_id=os.getenv("FEISHU_APP_ID"),
        app_secret=os.getenv("FEISHU_APP_SECRET"),
        webhook_url=os.getenv("FEISHU_WEBHOOK_URL"),
        neo4j=neo4j
    )
    
    # 1. 测试认证
    print("🔑 测试飞书认证...")
    auth_ok, result = monitor.get_tenant_access_token()
    if auth_ok:
        print("✅ 认证成功\n")
    else:
        print(f"❌ 认证失败: {result}")
        print("\n请检查app_id/app_secret是否正确")
        neo4j.close()
        sys.exit(1)
    
    # 2. 测试webhook
    print("📡 测试webhook连通性...")
    print("正在发送测试消息到飞书...")
    webhook_ok, webhook_result = monitor.test_webhook()
    if webhook_ok:
        print(f"✅ webhook测试成功，耗时 {webhook_result}")
        print("请检查飞书是否收到测试消息\n")
    else:
        print(f"❌ webhook测试失败: {webhook_result}")
        print("\n请检查webhook_url是否正确")
        neo4j.close()
        sys.exit(1)
    
    # 3. 完整检查
    print("🧪 运行完整检查（包含统计）...")
    alert_webhook = os.getenv("FEISHU_ALERT_WEBHOOK_URL", os.getenv("FEISHU_WEBHOOK_URL"))
    result = monitor.check_and_alert(alert_webhook=alert_webhook, fail_threshold=0.2)
    
    if result["success"]:
        print(f"✅ 完整检查完成")
        print(f"   认证: {'✅ 通过' if result['authentication_ok'] else '❌ 失败'}")
        print(f"   webhook: {'✅ 通过' if result['webhook_ok'] else '❌ 失败'}")
        print(f"   24小时成功率: {result['success_rate_24h']:.1%}")
        print()
    else:
        print(f"❌ 完整检查失败，步骤: {result['step']}, 错误: {result['error']}")
        neo4j.close()
        sys.exit(1)
    
    # 4. 获取日报
    print("📊 获取日报...")
    report = monitor.get_daily_report(hours=24)
    print("\n" + report + "\n")
    
    # 完成
    print("🎉 所有测试通过！")
    print("飞书连通性监测服务工作正常。")
    print("\n建议配置:")
    print("  1. 在OpenClaw Cron中添加每分钟检查:")
    print("     cron表达式: */1 * * * *")
    print("  2. 每天8点获取日报:")
    print("     cron表达式: 0 20 * * *")
    print("\n现在一旦连接断开，每分钟检查就能发现，会立即自动尝试重连并通知你！🚀")
    
    neo4j.close()


if __name__ == "__main__":
    main()
