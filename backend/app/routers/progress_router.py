"""施工进度相关 API 端点：施工链状态、进度偏差、质量安全、材料库存、跨模块联动。"""
from __future__ import annotations

from fastapi import APIRouter

from app.services import progress

router = APIRouter(prefix="/api/progress", tags=["施工进度"])


@router.get("/chain")
def chain_view() -> dict:
    """施工协同闭环：daily_log→worker→material→equipment→concrete→rebar→formwork→inspection→completion。"""
    return progress.progress_chain()


@router.get("/deviation")
def deviation_view() -> dict:
    """进度偏差：milestone 节点计划与实际对比，自动计算偏差天数。"""
    return progress.milestone_deviation()


@router.get("/completion-check")
def completion_check_view() -> dict:
    """竣工条件检查：所有 inspection 通过 + test_report 合格。"""
    return progress.completion_condition_check()


@router.get("/safety-quality")
def safety_quality_view() -> dict:
    """质量安全联动：inspection 不通过→rectify, safety 隐患→rectify。"""
    return progress.safety_quality_status()


@router.get("/inventory")
def inventory_view() -> dict:
    """材料库存：material_in 进场/material_out 退场，设备调度，工器具追踪。"""
    return progress.material_inventory()


@router.get("/cross-module")
def cross_module_view() -> dict:
    """跨模块联动：气象影响、分包关联、变更影响、止水关联、现场影像。"""
    return progress.cross_module_status()