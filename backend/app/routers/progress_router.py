"""施工进度相关 API 端点：施工链状态、进度偏差、质量安全、材料库存、跨模块联动。"""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException, Query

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
def safety_quality_view(
    delay_ms: int = Query(default=0, ge=0, le=10_000,
                          description="故障演练：人为延迟质量安全报告毫秒数"),
    fail: int | None = Query(default=None, ge=1, le=1,
                             description="故障演练：传 1 时报告加载失败（503）"),
) -> dict:
    """质量安全联动：inspection 不通过→rectify, safety 隐患→rectify。

    delay_ms / fail 仅用于加载韧性演练（前端不应依赖）；正常调用不带参数。
    """
    if fail:
        raise HTTPException(status_code=503, detail="质量安全报告加载中断（故障演练）")
    if delay_ms:
        time.sleep(delay_ms / 1000.0)
    return progress.safety_quality_status()


@router.get("/inventory")
def inventory_view() -> dict:
    """材料库存：material_in 进场/material_out 退场，设备调度，工器具追踪。"""
    return progress.material_inventory()


@router.get("/cross-module")
def cross_module_view() -> dict:
    """跨模块联动：气象影响、分包关联、变更影响、止水关联、现场影像。"""
    return progress.cross_module_status()