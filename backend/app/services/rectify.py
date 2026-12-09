"""整改记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RectifyService(BaseModuleService):
    MODULE = "rectify"
    ENTITY = "整改记录"
    OPERATION_TERM = "确认整改"
    ACTION_HOLD = None
    # 验收编号（inspection.登记编号，如 JY-21）是整改与工序验收之间的唯一关联键；
    # 来源申请编号/关联验收ID 记录本次办理的来处，禁止只按工序名称串联。
    LIST_FIELDS = ["验收编号", "整改事项", "责任班组", "整改期限", "复核结果", "登记编号",
                   "负责人", "附注", "来源申请编号", "关联验收ID"]
    REQUIRED_FIELDS = ["整改事项", "责任班组", "整改期限"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认整改": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
