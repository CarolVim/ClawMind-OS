"""
ClawMind v2 - Thinking Layer Models
🧠 Cognitive Graph - 思维图谱数据模型
设计：存储结构化思维模式，强制执行步骤

层级:
Layer 3 — Thinking Layer
   ↑
Layer 2 — Agent Layer
   ↑
Layer 1 — Execution Layer (已完成)
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ThinkingStep(BaseModel):
    """🧩 思维步骤 - 思维模式的一个步骤"""
    name: str = Field(..., description="步骤名称，例如'澄清目标'")
    description: str = Field("", description="步骤说明")
    order: int = Field(..., description="排序顺序，从0开始")
    instructions: str = Field("", description="具体操作指导")
    required: bool = Field(default=True, description="是否必需步骤，跳过会被Guard拦截")
    example: Optional[str] = Field(default=None, description="该步骤的示例")


class ThinkingPattern(BaseModel):
    """🎯 思维模式 - 完整的结构化思考模板
    
    例如：问题拆解、科学方法、Debug排查、SWOT分析...
    """
    name: str = Field(..., description="思维模式名称")
    description: str = Field("", description="这个思维模式用于解决什么问题")
    category: str = Field(..., description="分类：problem_solving / research / design / debug / decision / analysis")
    steps: List[ThinkingStep] = Field(default_factory=list, description="有序的思维步骤列表")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    author: str = Field(default="user", description="创建者")
    examples: List[str] = Field(default_factory=list, description="使用示例（问题描述）")
    popularity: float = Field(default=1.0, description="popularity 排序权重")
    is_system: bool = Field(default=False, description="是否是系统内置思维模式")
    
    def get_required_steps(self) -> List[ThinkingStep]:
        """获取所有必需步骤"""
        return [step for step in self.steps if step.required]
    
    def get_step_names(self) -> List[str]:
        """获取所有步骤名称"""
        return [step.name for step in self.steps]
    
    def sort_steps(self) -> None:
        """按 order 排序步骤"""
        self.steps.sort(key=lambda x: x.order)
    
    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()


# =============
# 系统内置思维模式
# =============

def get_builtin_patterns() -> List[ThinkingPattern]:
    """获取系统内置的标准思维模式"""
    patterns = [
        
        # 1. 问题拆解
        ThinkingPattern(
            name="问题拆解",
            description="将复杂问题拆解为可解决的子问题",
            category="problem_solving",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="澄清目标",
                    description="明确真正要解决的问题是什么",
                    order=0,
                    required=True,
                    instructions="回答：这个问题到底要解决什么？不要跑题。"
                ),
                ThinkingStep(
                    name="列出约束",
                    description="明确有哪些限制条件",
                    order=1,
                    required=True,
                    instructions="列出已知的约束条件：时间、资源、技术限制..."
                ),
                ThinkingStep(
                    name="拆解子问题",
                    description="把大问题拆成可以逐个解决的小问题",
                    order=2,
                    required=True,
                    instructions="拆解为独立的子问题，每个子问题可以单独解决"
                ),
                ThinkingStep(
                    name="优先级排序",
                    description="确定解决顺序，先解决关键问题",
                    order=3,
                    required=True,
                    instructions="按重要性排序，先解决影响最大的问题"
                ),
                ThinkingStep(
                    name="方案测试",
                    description="解决后验证是否真正解决了问题",
                    order=4,
                    required=True,
                    instructions="验证解决方案是否满足原问题目标"
                ),
            ]
        ),
        
        # 2. 科学方法
        ThinkingPattern(
            name="科学研究",
            description="科学方法验证假设",
            category="research",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="观察现象",
                    description="观察并描述现象",
                    order=0,
                    required=True
                ),
                ThinkingStep(
                    name="提出假设",
                    description="提出可验证的假设",
                    order=1,
                    required=True
                ),
                ThinkingStep(
                    name="设计实验",
                    description="设计实验来验证假设",
                    order=2,
                    required=True
                ),
                ThinkingStep(
                    name="分析结果",
                    description="分析实验数据，得出结论",
                    order=3,
                    required=True
                ),
                ThinkingStep(
                    name="结论发表",
                    description="总结结论，记录可重复方法",
                    order=4,
                    required=True
                ),
            ]
        ),
        
        # 3. Debug 排查
        ThinkingPattern(
            name="Bug 排查",
            description="系统化排查程序 Bug",
            category="debug",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="复现问题",
                    description="稳定复现问题，确认环境和触发条件",
                    order=0,
                    required=True
                ),
                ThinkingStep(
                    name="定位范围",
                    description="缩小范围，确定问题大致位置",
                    order=1,
                    required=True
                ),
                ThinkingStep(
                    name="假设原因",
                    description="提出可能的原因",
                    order=2,
                    required=True
                ),
                ThinkingStep(
                    name="逐一验证",
                    description="逐个假设验证，排除不可能",
                    order=3,
                    required=True
                ),
                ThinkingStep(
                    name="修复验证",
                    description="修复后验证问题是否真正解决",
                    order=4,
                    required=True
                ),
                ThinkingStep(
                    name="总结预防",
                    description="总结经验，如何避免同类问题",
                    order=5,
                    required=False,
                    instructions="记录到知识图谱，下次遇到更快解决"
                ),
            ]
        ),
        
        # 4. 产品设计
        ThinkingPattern(
            name="产品设计",
            description="产品设计流程",
            category="design",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="用户痛点",
                    description="明确用户真实痛点是什么",
                    order=0,
                    required=True
                ),
                ThinkingStep(
                    name="需求定义",
                    description="定义清晰的需求范围",
                    order=1,
                    required=True
                ),
                ThinkingStep(
                    name="方案脑暴",
                    description="发散思考不同方案",
                    order=2,
                    required=True
                ),
                ThinkingStep(
                    name="原型实现",
                    description="实现最小可行原型",
                    order=3,
                    required=True
                ),
                ThinkingStep(
                    name="用户测试",
                    description="测试验证，收集反馈",
                    order=4,
                    required=True
                ),
                ThinkingStep(
                    name="迭代优化",
                    description="根据反馈迭代改进",
                    order=5,
                    required=True
                ),
            ]
        ),
        
        # 5. SWOT 分析
        ThinkingPattern(
            name="SWOT 分析",
            description="分析优势劣势机会威胁",
            category="analysis",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="优势",
                    description="列出内部优势",
                    order=0,
                    required=True
                ),
                ThinkingStep(
                    name="劣势",
                    description="列出内部劣势",
                    order=1,
                    required=True
                ),
                ThinkingStep(
                    name="机会",
                    description="列出外部机会",
                    order=2,
                    required=True
                ),
                ThinkingStep(
                    name="威胁",
                    description="列出外部威胁",
                    order=3,
                    required=True
                ),
                ThinkingStep(
                    name="策略制定",
                    description="基于分析制定策略",
                    order=4,
                    required=True
                ),
            ]
        ),
        
        # 6. 决策分析
        ThinkingPattern(
            name="决策分析",
            description="多个选项中做决策",
            category="decision",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="明确目标",
                    description="明确决策要达到什么目标",
                    order=0,
                    required=True
                ),
                ThinkingStep(
                    name="列出选项",
                    description="列出所有可选方案",
                    order=1,
                    required=True
                ),
                ThinkingStep(
                    name="评估标准",
                    description="确定评估维度和权重",
                    order=2,
                    required=True
                ),
                ThinkingStep(
                    name="打分排序",
                    description="每个选项按标准打分排序",
                    order=3,
                    required=True
                ),
                ThinkingStep(
                    name="做出决策",
                    description="选择最优选项，确定行动方案",
                    order=4,
                    required=True
                ),
            ]
        ),
        
        # 7. Five Whys 根因分析
        ThinkingPattern(
            name="Five Whys 五问法",
            description="连续追问五个为什么，找到根本原因",
            category="analysis",
            is_system=True,
            steps=[
                ThinkingStep(
                    name="第一个为什么",
                    description="为什么会发生这个问题？",
                    order=0,
                    required=True
                ),
                ThinkingStep(
                    name="第二个为什么",
                    description="为什么这个原因会存在？",
                    order=1,
                    required=True
                ),
                ThinkingStep(
                    name="第三个为什么",
                    description="继续追问根本原因",
                    order=2,
                    required=True
                ),
                ThinkingStep(
                    name="第四个为什么",
                    description="继续追问",
                    order=3,
                    required=True
                ),
                ThinkingStep(
                    name="第五个为什么",
                    description="找到根本原因",
                    order=4,
                    required=True
                ),
                ThinkingStep(
                    name="解决方案",
                    description="针对根本原因制定解决方案",
                    order=5,
                    required=True
                ),
            ]
        ),
        
    ]
    
    # 对每个pattern排序
    for p in patterns:
        p.sort_steps()
    
    return patterns
