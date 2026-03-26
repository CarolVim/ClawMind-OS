"""
ClawMind v2 - Energy Model API Endpoints
能量模型API端点 - 查询能量状态、控制能量调度
"""
from fastapi import APIRouter, Depends, Body, HTTPException
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

from app.services.energy_model import (
    EnergyModel,
    EnergyState,
    EnergyDecision,
    BehaviorType,
    get_energy_model,
    ENERGY_COST
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/energy", tags=["energy-model"])


# ============= Dependencies =============

def get_model() -> EnergyModel:
    """Dependency: Get energy model instance"""
    return get_energy_model()


# ============= API Endpoints =============

@router.get(
    "/status",
    summary="Get current energy status",
    description="Get current energy state, remaining energy, and statistics"
)
async def get_status(
    model: EnergyModel = Depends(get_model)
):
    """获取当前能量状态"""
    stats = model.get_behavior_statistics()
    
    return {
        "status": "ok",
        "current_state": model.current_state,
        "remaining_energy": model.remaining_energy,
        "initial_energy": model.initial_energy,
        "low_threshold": model.low_energy_threshold,
        "activation_threshold": model.activation_threshold,
        "total_consumed": model.get_total_consumed(),
        "behavior_statistics": stats,
        "should_silence": model.should_silence(),
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post(
    "/check-activation",
    summary="Check if should activate based on importance",
    description="Check whether the system should activate for an incoming query based on importance score"
)
async def check_activation(
    importance_score: float = Body(..., embed=True),
    model: EnergyModel = Depends(get_model)
):
    """检查是否应该激活系统"""
    
    if importance_score < 0 or importance_score > 1:
        raise HTTPException(
            status_code=400,
            detail="importance_score must be between 0 and 1"
        )
    
    should_activate, reason = model.check_activation(importance_score)
    
    return {
        "should_activate": should_activate,
        "reason": reason,
        "current_state": model.current_state,
        "remaining_energy": model.remaining_energy
    }


@router.post(
    "/check-behavior",
    summary="Check if a behavior is allowed (has enough energy)",
    description="Check whether a specific behavior is allowed based on current energy"
)
async def check_behavior(
    behavior_type: BehaviorType = Body(..., embed=True),
    importance_score: float = Body(0.5, embed=True),
    model: EnergyModel = Depends(get_model)
):
    """检查某个行为是否被允许"""
    
    decision = model.check_behavior_allowed(behavior_type, importance_score)
    
    return {
        "should_activate": decision.should_activate,
        "should_allow_behavior": decision.should_allow_behavior,
        "current_state": decision.current_state,
        "remaining_energy": decision.remaining_energy,
        "energy_cost": decision.energy_cost,
        "recommendation": decision.recommendation,
        "force_simplify": decision.force_simplify,
        "energy_prompt": model.get_energy_prompt(decision) if decision.should_allow_behavior else None
    }


@router.post(
    "/consume",
    summary="Consume energy for a behavior",
    description="Consume energy after completing a behavior"
)
async def consume(
    behavior_type: BehaviorType = Body(..., embed=True),
    model: EnergyModel = Depends(get_model)
):
    """消耗能量"""
    
    remaining = model.consume_energy(behavior_type)
    cost = ENERGY_COST.get(behavior_type, 10)
    
    logger.info(f"[EnergyModel] Consumed {cost} for {behavior_type}, remaining={remaining}")
    
    return {
        "status": "ok",
        "behavior_type": behavior_type,
        "cost": cost,
        "remaining_energy": remaining,
        "current_state": model.current_state
    }


@router.post(
    "/recover",
    summary="Recover energy",
    description="Recover energy (typically called on new session or high-priority event)"
)
async def recover(
    amount: Optional[int] = Body(None, embed=True),
    model: EnergyModel = Depends(get_model)
):
    """恢复能量"""
    
    remaining = model.recover_energy(amount)
    recovered = amount if amount else model.energy_recovery_on_new_session
    
    logger.info(f"[EnergyModel] Recovered {recovered}, remaining={remaining}")
    
    return {
        "status": "ok",
        "recovered": recovered,
        "remaining_energy": remaining,
        "current_state": model.current_state
    }


@router.post(
    "/reset",
    summary="Reset energy model",
    description="Reset energy model to initial state (full energy, clear history)"
)
async def reset(
    initial_energy: Optional[int] = Body(None, embed=True),
    model: EnergyModel = Depends(get_model)
):
    """重置能量模型"""
    
    model.reset(initial_energy)
    
    logger.info("[EnergyModel] Reset to initial state")
    
    return {
        "status": "ok",
        "reset": True,
        "remaining_energy": model.remaining_energy,
        "current_state": model.current_state
    }


@router.post(
    "/new-session",
    summary="Start new session (reset + full recover)",
    description="Convenient endpoint for new session: reset history and recover to full energy"
)
async def new_session(
    model: EnergyModel = Depends(get_model)
):
    """
    新会话开始：
    1. 清空行为历史
    2. 恢复满能量
    3. 重置为 silence 状态
    """
    model.reset()
    
    logger.info("[EnergyModel] New session started, reset and full energy recovered")
    
    return {
        "status": "ok",
        "message": "New session ready",
        "remaining_energy": model.remaining_energy,
        "current_state": model.current_state,
        "should_silence": model.should_silence()
    }


@router.get(
    "/cost-table",
    summary="Get energy cost table",
    description="Get the standard energy cost for each behavior type"
)
async def get_cost_table():
    """获取能量消耗表"""
    
    cost_dict = {k.value: v for k, v in ENERGY_COST.items()}
    
    return {
        "status": "ok",
        "energy_costs": cost_dict
    }


@router.get(
    "",
    summary="Get energy status and recover full energy (OpenClaw command style)",
    description="OpenClaw-style command: get energy status AND recover to full energy. "
                "Usage: just GET /energy, it will recover full energy and return the status."
)
async def get_summary_and_recover(
    model: EnergyModel = Depends(get_model)
):
    """
    OpenClaw 命令风格 → /energy
    - 自动恢复满能量
    - 返回完整状态汇总
    就像 OpenClaw 的 /models 一样，直接调用一键恢复
    """
    # GET /energy → 恢复满能量 + 返回状态
    model.recover_energy(model.initial_energy)
    
    stats = model.get_behavior_statistics()
    cost_dict = {k: v for k, v in ENERGY_COST.items()}
    
    logger.info("[EnergyModel] GET /energy called → full energy recovered")
    
    return {
        "status": "ok",
        "action": "full_energy_recovered",
        "summary": {
            "current_state": model.current_state,
            "remaining_energy": model.remaining_energy,
            "initial_energy": model.initial_energy,
            "low_threshold": model.low_energy_threshold,
            "activation_threshold": model.activation_threshold,
            "total_consumed": model.get_total_consumed(),
            "should_silence": model.should_silence(),
            "behavior_statistics": stats
        },
        "energy_costs": cost_dict,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get(
    "/health",
    summary="Health check",
    description="Check if energy model is healthy"
)
async def health_check(
    model: EnergyModel = Depends(get_model)
):
    """健康检查"""
    
    return {
        "status": "healthy",
        "service": "energy-model",
        "initialized": True,
        "current_state": model.current_state,
        "remaining_energy": model.remaining_energy,
        "timestamp": datetime.utcnow().isoformat()
    }
