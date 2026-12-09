"""整改申请 / 受理回执 / 凭原申请继续办理 接口。

路径同时提供两种写法，便于工作台与外部受理渠道对接：
- /api/rectify-applications[...]
- /api/rectify/applications[...]
所有写操作的业务规则都在 app.services.rectify_flow 中，路由层不做判断。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.rectify_flow import rectify_flow

router = APIRouter(prefix="/api", tags=["整改申请流程"])


class ApplicationCreatePayload(BaseModel):
    # 验收编号（inspection.登记编号，如 JY-21）是首选关联键；也兼容验收ID。
    验收编号: str | None = None
    登记编号: str | None = None
    inspection_no: str | None = None
    验收ID: int | None = None
    inspection_id: int | None = None
    整改事项: str | None = None
    责任班组: str | None = None
    整改期限: str | None = None
    负责人: str | None = None
    remark: str | None = None


class ReceiptPayload(BaseModel):
    结论: str | None = None
    受理结论: str | None = None
    conclusion: str | None = None
    message: str | None = None
    消息: str | None = None
    remark: str | None = None


def _payload_values(payload: BaseModel) -> dict[str, Any]:
    return payload.model_dump(exclude_none=True)


def _create_application(values: dict[str, Any]) -> dict[str, Any]:
    app, message = rectify_flow.create_application(values)
    if app is None:
        # 业务条件不满足（编号不存在 / 非不通过 / 已撤回）返回 409，前端可直接展示。
        raise HTTPException(status_code=409, detail=message)
    return {"ok": True, "message": message, "application": app, "entry": app}


def _deliver_receipt(app_no: str, payload: ReceiptPayload) -> dict[str, Any]:
    values = _payload_values(payload)
    conclusion = values.get("结论") or values.get("受理结论") or values.get("conclusion")
    message = values.get("message") or values.get("消息") or values.get("remark")
    app, message_text = rectify_flow.deliver_receipt(app_no, conclusion, message)
    if app is None:
        raise HTTPException(status_code=409, detail=message_text)
    return {"ok": True, "message": message_text, "application": app, "entry": app}


def _continue(app_no: str) -> dict[str, Any]:
    app, message = rectify_flow.continue_application(app_no)
    if app is None:
        raise HTTPException(status_code=409, detail=message)
    return {"ok": True, "message": message, "application": app, "entry": app}


def _list(验收编号: str | None = None, 状态: str | None = None) -> dict[str, Any]:
    items = rectify_flow.list_applications(inspection_no=验收编号, status=状态)
    return {"ok": True, "items": items, "total": len(items)}


def _get(app_no: str) -> dict[str, Any]:
    app = rectify_flow.get_application(app_no)
    if app is None:
        raise HTTPException(status_code=404, detail=f"整改申请 {app_no} 不存在")
    return {"ok": True, "application": app, "entry": app}


# ── 主路径：/api/rectify-applications ─────────────────────
@router.get("/rectify-applications")
def list_rectify_applications(验收编号: str | None = None, 状态: str | None = None) -> dict[str, Any]:
    return _list(验收编号, 状态)


@router.post("/rectify-applications")
def create_rectify_application(payload: ApplicationCreatePayload) -> dict[str, Any]:
    return _create_application(_payload_values(payload))


@router.get("/rectify-applications/{app_no}")
def get_rectify_application(app_no: str) -> dict[str, Any]:
    return _get(app_no)


@router.post("/rectify-applications/{app_no}/receipt")
def deliver_rectify_receipt(app_no: str, payload: ReceiptPayload) -> dict[str, Any]:
    return _deliver_receipt(app_no, payload)


@router.post("/rectify-applications/{app_no}/continue")
def continue_rectify_application(app_no: str) -> dict[str, Any]:
    return _continue(app_no)


# ── 别名路径：/api/rectify/applications ──────────────────
@router.get("/rectify/applications")
def list_rectify_applications_alias(验收编号: str | None = None, 状态: str | None = None) -> dict[str, Any]:
    return _list(验收编号, 状态)


@router.post("/rectify/applications")
def create_rectify_application_alias(payload: ApplicationCreatePayload) -> dict[str, Any]:
    return _create_application(_payload_values(payload))


@router.get("/rectify/applications/{app_no}")
def get_rectify_application_alias(app_no: str) -> dict[str, Any]:
    return _get(app_no)


@router.post("/rectify/applications/{app_no}/receipt")
def deliver_rectify_receipt_alias(app_no: str, payload: ReceiptPayload) -> dict[str, Any]:
    return _deliver_receipt(app_no, payload)


@router.post("/rectify/applications/{app_no}/continue")
def continue_rectify_application_alias(app_no: str) -> dict[str, Any]:
    return _continue(app_no)
