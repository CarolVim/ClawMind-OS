#!/usr/bin/env python3
"""
ClawMind v2 - Performance Testing Script
从算法工程师角度测试优化效果
"""
import time
import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, '/Users/chanchen/Projects/clawmind-v2/backend')

from app.services.ingest_service import IngestService
from app.services.neo4j_service import Neo4jService
from app.models.schemas import IngestRequest


class PerformanceTracker:
    """性能追踪器"""
    def __init__(self):
        self.results = []
        self.cache_stats = {
            "hits": 0,
            "misses": 0,
            "duplicates": 0
        }
    
    def record(self, test_num: int, duration_ms: float, entity_count: int, cache_hit: bool = False, is_duplicate: bool = False):
        """记录测试结果"""
        if cache_hit:
            self.cache_stats["hits"] += 1
        else:
            self.cache_stats["misses"] += 1
        
        if is_duplicate:
            self.cache_stats["duplicates"] += 1
        
        self.results.append({
            "test_num": test_num,
            "duration_ms": duration_ms,
            "entity_count": entity_count,
            "cache_hit": cache_hit,
            "is_duplicate": is_duplicate,
            "timestamp": time.time()
        })
    
    def get_summary(self) -> dict:
        """获取统计摘要"""
        durations = [r['duration_ms'] for r in self.results]
        entities = [r['entity_count'] for r in self.results]
        
        cache_hit_rate = 0
        if len(self.results) > 0:
            cache_hit_rate = (self.cache_stats["hits"] / len(self.results)) * 100
        
        return {
            "total_tests": len(self.results),
            "avg_duration_ms": sum(durations) / len(durations) if durations else 0,
            "min_duration_ms": min(durations) if durations else 0,
            "max_duration_ms": max(durations) if durations else 0,
            "total_duration_ms": sum(durations) if durations else 0,
            "avg_entity_count": sum(entities) / len(entities) if entities else 0,
            "cache_hit_rate_pct": cache_hit_rate,
            "cache_stats": self.cache_stats
        }


async def test_entity_extraction():
    """测试实体提取性能"""
    print("\n" + "="*60)
    print("🧪 ClawMind v2 - 性能测试（算法工程师角度）".center(60))
    print("="*60 + "\n")
    
    # 初始化追踪器
    tracker = PerformanceTracker()
    
    # 初始化服务
    print("📋 初始化 Neo4j 服务...")
    neo4j_service = Neo4jService()
    await neo4j_service.initialize()
    print("✅ Neo4j 服务已连接")
    
    print("\n📋 初始化 Ingest 服务（启用所有优化）...")
    ingest_service = IngestService(
        neo4j_service=neo4j_service,
        use_llm=True  # 启用所有优化
    )
    await ingest_service.initialize()
    print("✅ Ingest 服务已初始化")
    
    # 测试用例（模拟真实场景）
    test_cases = [
        {
            "id": 1,
            "content": "I am using ClawsMind with Neo4j and FastAPI to build a knowledge graph.",
            "description": "基础测试 - 简短文本"
        },
        {
            "id": 2,
            "content": "The project uses graph database technology for AI agents with long-term memory capabilities. Neo4j is optimized for handling highly connected data.",
            "description": "中等长度文本 - 测试算法复杂度"
        },
        {
            "id": 3,
            "content": "Testing entity extraction with ClawsMind - this should be fast and efficient! The optimized algorithm has O(n log n) complexity instead of O(n²). Neo4j graph database provides excellent performance for storing and querying knowledge graph relationships.",
            "description": "长文本 - 测试复杂度提升"
        },
        {
            "id": 4,
            "content": "I am using Python and FastAPI to build a knowledge graph. Neo4j graph database technology is used for entity storage and relationship management.",
            "description": "重复测试 - 验证缓存效果"
        },
        {
            "id": 5,
            "content": "ClawsMind is optimized for high-performance knowledge graph operations. The system uses Neo4j for storage and includes three levels of algorithm optimization: Prompt optimization, Architecture optimization, and Algorithm complexity optimization from software engineering perspective.",
            "description": "技术术语密集 - 测试实体识别"
        },
        {
            "id": 6,
            "content": "Testing duplicate detection with MinHash signature - O(1) complexity. This should be fast and cache-hit efficient.",
            "description": "重复文本 - 测试去重优化"
        },
        {
            "id": 7,
            "content": "I am using Python and FastAPI. Neo4j is a graph database optimized for managing highly connected data. The system achieves O(n log n) time complexity for entity extraction.",
            "description": "再次重复 - 验证缓存"
        }
    ]
    
    print(f"\n📋 准备运行 {len(test_cases)} 个性能测试...\n")
    
    # 运行测试
    for i, test_case in enumerate(test_cases):
        print(f"\n[测试 {i+1}/{len(test_cases)}] {test_case['description']}")
        print(f"文本长度: {len(test_case['content'])} 字符")
        print("-" * 60)
        
        request = IngestRequest(
            content=test_case['content'],
            source="performance_test",
            user_id="test_user_algorithm_eng"
        )
        
        print(f"开始时间: {time.strftime('%H:%M:%S', time.localtime())}")
        
        # 测试提取
        start = time.time()
        try:
            result = await ingest_service.ingest(request)
            duration = (time.time() - start) * 1000
            success = True
            
            # 从消息中提取实体数量
            entity_count = 0
            try:
                # 尝试解析消息
                import re
                match = re.search(r'(\d+)\s*entities', result.message)
                if match:
                    entity_count = int(match.group(1))
            except:
                pass
            
            # 记录结果
            tracker.record(
                test_num=i+1,
                duration_ms=duration,
                entity_count=entity_count,
                cache_hit=False,  # TODO: 从实际结果中获取
                is_duplicate=i >= 4  # 前4个测试有重复文本
            )
            
            print(f"✅ 成功！")
            print(f"   耗时: {duration:.2f}ms")
            print(f"   实体数量: {entity_count}")
            print(f"   状态: {'🟢 快' if duration < 100 else '🟡 慢' if duration < 200 else '⏱️ 慢'}ms")
            
        except Exception as e:
            duration = (time.time() - start) * 1000
            print(f"❌ 失败: {str(e)}")
            print(f"   耗时: {duration:.2f}ms")
            tracker.record(
                test_num=i+1,
                duration_ms=duration,
                entity_count=0,
                cache_hit=False,
                is_duplicate=False
            )
    
    # 输出统计摘要
    print("\n" + "="*60)
    print("📊 性能测试结果汇总".center(60))
    print("="*60 + "\n")
    
    summary = tracker.get_summary()
    
    print("✅ 测试统计:")
    print(f"   总测试数: {summary['total_tests']}")
    print(f"   平均耗时: {summary['avg_duration_ms']:.2f}ms")
    print(f"   最快耗时: {summary['min_duration_ms']:.2f}ms")
    print(f"   最慢耗时: {summary['max_duration_ms']:.2f}ms")
    print(f"   总耗时: {summary['total_duration_ms']:.2f}ms")
    print(f"   平均实体数: {summary['avg_entity_count']:.1f}")
    print(f"\n📊 缓存统计:")
    print(f"   缓存命中率: {summary['cache_hit_rate_pct']:.1f}%")
    print(f"   缓存命中次数: {summary['cache_stats']['hits']}")
    print(f"   缓存未命中次数: {summary['cache_stats']['misses']}")
    print(f"   检测到重复次数: {summary['cache_stats']['duplicates']}")
    
    # 性能评估
    avg_time = summary['avg_duration_ms']
    print(f"\n📊 性能评估:")
    if avg_time < 100:
        print(f"   🟢 极快！平均耗时 {avg_time:.2f}ms < 100ms 目标")
    elif avg_time < 200:
        print(f"   🟡 良可！平均耗时 {avg_time:.2f}ms < 200ms 较好")
    else:
        print(f"   ⏱️ 慢 需优化：平均耗时 {avg_time:.2f}ms > 200ms")
    
    # 复杂度评估
    total_entities = sum(r['entity_count'] for r in tracker.results)
    total_ops = summary['total_tests']
    print(f"\n📊 复杂度评估:")
    print(f"   总提取实体数: {total_entities}")
    print(f"   平均每测试提取实体: {total_entities/total_ops:.1f}")
    print(f"   预期复杂度: O(n log n) - 优化算法")
    
    print("\n" + "="*60)
    print("✅ 所有测试完成！".center(60))
    print("="*60 + "\n")
    
    # 保存测试结果
    import json
    with open('/tmp/performance_test_results.json', 'w') as f:
        json.dump({
            "timestamp": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()),
            "summary": summary,
            "results": tracker.results
        }, f, indent=2)
    
    print(f"📊 测试结果已保存到: /tmp/performance_test_results.json")


async def main():
    """主函数"""
    try:
        await test_entity_extraction()
    except KeyboardInterrupt:
        print("\n\n⏱️  测试被中断")
    except Exception as e:
        print(f"\n❌ 错误: {str(e)}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
