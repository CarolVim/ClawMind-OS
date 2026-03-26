"""
ClawMind v2 - Feishu Connectivity Monitoring Service
飞书连通性监测服务 - 解决"老是收不到消息"问题

功能：
1. 定期检查飞书API认证是否有效（token是否过期）
2. 定期测试webhook连通性
3. 统计成功率，失败率超过阈值自动报警
4. 所有检查记录存入ClawMind知识图谱，可以追溯分析
5. 有问题自动通过飞书（或其他渠道）报警
"""
import requests
import time
from datetime import datetime, timedelta
from typing import Tuple, Optional, Dict, Any

from app.services.neo4j_service import Neo4jService
import logging

logger = logging.getLogger(__name__)


class FeishuConnectivityMonitor:
    """
    飞书连通性监测器
    
    用法:
        monitor = FeishuConnectivityMonitor(
            app_id="your_app_id",
            app_secret="your_app_secret",
            webhook_url="https://open.feishu.cn/open-apis/bot/v2/hook/xxx",
            neo4j=neo4j_service
        )
        result = monitor.check_and_alert(alert_webhook="https://...")
    """
    
    def __init__(
        self,
        app_id: str,
        app_secret: str,
        webhook_url: str,
        neo4j: Neo4jService
    ):
        self.app_id = app_id
        self.app_secret = app_secret
        self.webhook_url = webhook_url
        self.neo4j = neo4j
    
    def get_tenant_access_token(self) -> Tuple[bool, Optional[str]]:
        """
        获取飞书tenant_access_token，验证认证是否有效
        
        Returns:
            (success, token_or_error_message)
        """
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        
        try:
            r = requests.post(url, json=payload, timeout=10)
            data = r.json()
            
            if data.get("code") == 0:
                token = data.get("tenant_access_token")
                logger.info("✅ Feishu token obtained successfully")
                return True, token
            else:
                error_msg = data.get("msg", "Unknown error")
                logger.error(f"❌ Feishu token failed: {error_msg}")
                return False, error_msg
                
        except Exception as e:
            logger.error(f"❌ Feishu token request exception: {e}")
            return False, str(e)
    
    def test_webhook(self) -> Tuple[bool, str]:
        """
        测试webhook能否正常接收消息
        
        Returns:
            (success, message)
            success=True → message = "OK {elapsed}ms"
        """
        test_message = {
            "msg_type": "text",
            "content": {
                "text": f"🔍 ClawMind飞书连通性测试\n\n如果你收到这条消息，说明webhook配置正常 ✅\n时间: {datetime.utcnow().isoformat()} UTC"
            }
        }
        
        try:
            start_time = time.time()
            r = requests.post(self.webhook_url, json=test_message, timeout=10)
            elapsed_ms = int((time.time() - start_time) * 1000)
            
            if r.status_code == 200:
                data = r.json()
                if data.get("code") == 0:
                    logger.info(f"✅ Feishu webhook test passed in {elapsed_ms}ms")
                    return True, f"OK {elapsed_ms}ms"
                else:
                    error_msg = f"code={data.get('code')}, msg={data.get('msg', 'Unknown')}"
                    logger.error(f"❌ Feishu webhook failed: {error_msg}")
                    return False, error_msg
            else:
                error_msg = f"HTTP {r.status_code}: {r.text}"
                logger.error(f"❌ Feishu webhook HTTP error: {error_msg}")
                return False, error_msg
                
        except Exception as e:
            logger.error(f"❌ Feishu webhook exception: {e}")
            return False, str(e)
    
    def check_and_alert(
        self,
        alert_webhook: str,
        fail_threshold: float = 0.2
    ) -> Dict[str, Any]:
        """
        完整检查：认证 → webhook → 统计 → 报警
        
        Args:
            alert_webhook: 报警消息发往这个webhook
            fail_threshold: 失败率超过这个比例就报警 (0.2 = 20%)
        
        Returns:
            检查结果字典
        """
        timestamp = datetime.utcnow().isoformat()
        
        # 1. 检查认证
        auth_ok, auth_result = self.get_tenant_access_token()
        if not auth_ok:
            # 🔄 尝试自动重连
            auto_recovered = self.auto_reconnect_if_needed()
            if auto_recovered:
                # 自动恢复成功，重新检查
                auth_ok, auth_result = self.get_tenant_access_token()
        
        self._save_check("authentication", auth_ok, auth_result if not auth_ok else "OK", 0)
        
        if not auth_ok:
            error_msg = (
                "⚠️ **飞书认证失败，自动恢复不成功**\n\n"
                f"错误: {auth_result}\n\n"
                "请手动检查:\n"
                "1. app_id/app_secret 是否正确\n"
                "2. 令牌是否已过期，需要重新获取\n"
                "3. 网络能否正常访问open.feishu.cn"
            )
            self._send_alert(alert_webhook, error_msg)
            logger.error(f"Authentication failed after auto-reconnect: {auth_result}")
            return {
                "success": False,
                "step": "authentication",
                "auto_reconnect_attempted": True,
                "auto_recovered": False,
                "error": auth_result,
                "timestamp": timestamp
            }
        
        # 2. 测试webhook
        webhook_ok, webhook_result = self.test_webhook()
        response_time_ms = int(webhook_result.split()[1].replace("ms", "")) if webhook_ok else 0
        self._save_check("webhook", webhook_ok, webhook_result if not webhook_ok else "OK", response_time_ms)
        
        # 3. 统计最近24小时成功率
        stats = self._get_statistics(hours=24)
        
        # 4. 如果失败率超过阈值，发送报警
        if stats["total_checks"] >= 4:  # 至少有4次检查再统计
            success_rate = stats["success_rate"]
            if success_rate < (1 - fail_threshold):
                alert_msg = (
                    f"🚨 飞书连接异常告警\n\n"
                    f"统计周期: 最近24小时\n"
                    f"总检查: {stats['total_checks']} 次\n"
                    f"成功: {stats['success_count']} 次\n"
                    f"失败: {stats['fail_count']} 次\n"
                    f"成功率: {success_rate:.1%}\n\n"
                    f"失败率超过阈值 {(1-fail_threshold):.0%}，请检查配置!\n\n"
                    f"提示：常见原因\n"
                    f"1. app_secret过期 → 需要重新获取\n"
                    f"2. webhook地址变更 → 需要更新配置\n"
                    f"3. 网络问题 → Gateway无法连接飞书API\n"
                    f"4. 路由配置错误 → 消息没有转发到正确session"
                )
                self._send_alert(alert_webhook, alert_msg)
                logger.warning(f"Alert sent: success rate {success_rate:.1%} below threshold")
        
        logger.info(
            f"✅ Feishu check completed: auth={auth_ok}, webhook={webhook_ok}, "
            f"success_rate_24h={stats['success_rate']:.1%}"
        )
        
        return {
            "success": True,
            "authentication_ok": auth_ok,
            "webhook_ok": webhook_ok,
            "success_rate_24h": stats["success_rate"],
            "total_checks_24h": stats["total_checks"],
            "timestamp": timestamp
        }
    
    def _save_check(
        self,
        check_type: str,
        status: bool,
        error_message: str,
        response_time_ms: int
    ):
        """保存检查记录到知识图谱"""
        query = """
        MERGE (p:Plugin {name: 'feishu'})
        CREATE (p)-[:HAS_CHECK]->(c:FeishuConnectivityCheck {
            type: $type,
            timestamp: $timestamp,
            status: $status,
            error_message: $error,
            response_time_ms: $rt
        })
        """
        
        self.neo4j.run_query(query, {
            "type": check_type,
            "timestamp": datetime.utcnow().isoformat(),
            "status": status,
            "error": error_message,
            "rt": response_time_ms
        })
        
        logger.debug(f"Check saved: {check_type} status={status}")
    
    def _get_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """获取指定时间段的统计数据"""
        since = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        
        query = """
        MATCH (p:Plugin {name: 'feishu'})-[:HAS_CHECK]->(c:FeishuConnectivityCheck)
        WHERE c.timestamp > $since
        RETURN 
            count(c) as total_checks,
            sum(case when c.status = true then 1 else 0 end) as success_count,
            sum(case when c.status = false then 1 else 0 end) as fail_count
        """
        
        result = self.neo4j.run_query(query, {"since": since})
        
        if result and len(result) > 0:
            row = result[0]
            total = row.get("total_checks", 0)
            success = row.get("success_count", 0)
            fail = row.get("fail_count", 0)
            
            return {
                "total_checks": total,
                "success_count": success,
                "fail_count": fail,
                "success_rate": success / total if total > 0 else 0.0
            }
        
        return {
            "total_checks": 0,
            "success_count": 0,
            "fail_count": 0,
            "success_rate": 0.0
        }
    
    def _send_alert(self, webhook_url: str, text: str):
        """发送报警通知到指定飞书webhook"""
        message = {
            "msg_type": "text",
            "content": {"text": text}
        }
        
        try:
            r = requests.post(webhook_url, json=message, timeout=10)
            if r.status_code == 200 and r.json().get("code") == 0:
                logger.info("✅ Alert sent successfully")
            else:
                logger.error(f"❌ Failed to send alert: HTTP {r.status_code}, {r.text}")
        except Exception as e:
            logger.error(f"❌ Alert send exception: {e}")
    
    def auto_reconnect_if_needed(self) -> bool:
        """
        检查连接，如果断了自动尝试重连
        
        Returns:
            True → 连接正常或已自动恢复成功
            False → 自动恢复失败，需要人工处理
        """
        # 1. 检查当前认证
        auth_ok, _ = self.get_tenant_access_token()
        if auth_ok:
            # 已经正常，不需要重连
            logger.debug("✅ Feishu authentication is OK, no reconnect needed")
            return True
        
        # 2. 认证失败，尝试自动重连
        logger.warning("🔄 Feishu authentication failed, attempting automatic reconnect...")
        
        # 等待几秒重试，清除可能的连接状态缓存
        import time
        time.sleep(2)
        
        # 第二次尝试
        auth_ok, _ = self.get_tenant_access_token()
        
        if auth_ok:
            # 重连成功
            logger.info("✅ Automatic reconnect to Feishu succeeded!")
            alert_text = (
                "✅ **飞书连接断开已自动恢复**\n\n"
                "之前认证失败，已经自动重新获取token成功\n"
                "连接恢复正常啦 🎉"
            )
            alert_webhook = os.getenv("FEISHU_ALERT_WEBHOOK_URL", self.webhook_url)
            self._send_alert(alert_webhook, alert_text)
            return True
        
        # 还是失败，需要人工处理
        logger.error("❌ Automatic reconnect failed, needs manual intervention")
        return False
    
    def get_daily_report(self, hours: int = 24) -> str:
        """生成日报文本"""
        stats = self._get_statistics(hours=hours)
        
        lines = [
            "📊 **飞书连通性日报**",
            "",
            f"统计周期: 最近 {hours} 小时",
            f"总检查次数: {stats['total_checks']}",
            f"成功次数: {stats['success_count']}",
            f"失败次数: {stats['fail_count']}",
            f"成功率: **{stats['success_rate']:.1%}**",
            "",
        ]
        
        if stats["success_rate"] > 0.95:
            lines.append("✅ 状态: 一切正常")
        elif stats["success_rate"] > 0.8:
            lines.append("⚠️ 状态: 有少量失败，建议观察")
        else:
            lines.append("🚨 状态: 成功率偏低，请检查配置")
        
        return "\n".join(lines)
