"""施工进度引擎：跨模块业务链计算服务。
提供施工链状态、进度偏差、质量安全联动、材料库存和竣工条件检查。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.store import store


def _parse_date(val: Any) -> date | None:
    """将字符串或 date 转为 date，无法解析时返回 None。"""
    if val is None:
        return None
    if isinstance(val, date):
        return val
    if isinstance(val, datetime):
        return val.date()
    try:
        return datetime.strptime(str(val)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _days_between(d1: Any, d2: Any) -> int | None:
    """计算两个日期之间的天数差 d1 - d2。"""
    a = _parse_date(d1)
    b = _parse_date(d2)
    if a is None or b is None:
        return None
    return (a - b).days


# ── 施工进度引擎 ──────────────────────────────────────────────

def progress_chain() -> dict[str, Any]:
    """施工协同闭环状态：展示各模块关联和进度。"""
    daily_list = store.rows("daily_log")
    worker_list = store.rows("worker")
    material_in_list = store.rows("material_in")
    equipment_list = store.rows("equipment")
    concrete_list = store.rows("concrete")
    rebar_list = store.rows("rebar")
    formwork_list = store.rows("formwork")
    inspection_list = store.rows("inspection")
    test_report_list = store.rows("test_report")
    completion_list = store.rows("completion")
    milestone_list = store.rows("milestone")

    today = date.today()

    # 施工闭环链路
    chain = []
    for entry in daily_list:
        log_date = entry.get("施工日期", "")
        position = entry.get("施工部位", "")
        # 查找同日期/同部位关联的班组
        related_workers = [
            w for w in worker_list
            if w.get("值班日期") and str(w.get("值班日期", ""))[:10] == str(log_date)[:10]
        ]
        # 查找同部位关联的材料进场
        related_materials = [
            m for m in material_in_list
            if m.get("规格型号") and m["规格型号"] in position
        ]
        # 查找同部位关联的设备调度
        related_equipment = [
            e for e in equipment_list
            if e.get("调度时间") and str(e.get("调度时间", ""))[:10] == str(log_date)[:10]
        ]
        chain.append({
            "id": entry["id"],
            "施工日期": log_date,
            "施工部位": position,
            "状态": entry.get("status", ""),
            "关联班组数": len(related_workers),
            "关联材料数": len(related_materials),
            "关联设备数": len(related_equipment),
        })

    # 砼浇筑→模板拆除养护天数检查
    concrete_formwork_checks = []
    for c in concrete_list:
        if c.get("status") == "已确认":
            pour_position = c.get("浇筑部位", "")
            related_fw = [
                f for f in formwork_list
                if f.get("拆除部位") and f["拆除部位"] in pour_position
            ]
            for fw in related_fw:
                curing_days = _days_between(
                    fw.get("浇筑日期"), c.get("浇筑日期", "")
                )
                concrete_formwork_checks.append({
                    "浇筑记录ID": c["id"],
                    "浇筑部位": pour_position,
                    "拆除记录ID": fw["id"],
                    "拆除部位": fw.get("拆除部位", ""),
                    "养护天数": curing_days,
                    "达标": curing_days is not None and curing_days >= 7,
                    "拆除结果": fw.get("拆除结果", ""),
                })

    # 钢筋→砼浇筑前置检查
    rebar_concrete_checks = []
    for r in rebar_list:
        if r.get("status") == "已确认":
            rebar_position = r.get("验收部位", "")
            related_concrete = [
                c for c in concrete_list
                if c.get("浇筑部位") and c["浇筑部位"] in rebar_position
            ]
            rebar_concrete_checks.append({
                "钢筋记录ID": r["id"],
                "验收部位": rebar_position,
                "钢筋状态": r.get("status"),
                "关联浇筑数": len(related_concrete),
                "可浇筑": len(related_concrete) > 0,
            })

    return {
        "施工日志数": len(daily_list),
        "施工链路": chain,
        "砼浇筑模板检查": concrete_formwork_checks,
        "钢筋浇筑关联": rebar_concrete_checks,
    }


def milestone_deviation() -> dict[str, Any]:
    """计算节点计划与实际的偏差天数。"""
    milestone_list = store.rows("milestone")
    items = []
    delayed = 0
    on_time = 0
    today = date.today()

    for m in milestone_list:
        planned = _parse_date(m.get("计划日期"))
        actual = _parse_date(m.get("实际日期"))
        deviation = None
        if planned and actual:
            deviation = (actual - planned).days
        elif planned:
            # 用今天估算
            deviation = (today - planned).days

        status = "正常"
        if deviation is not None:
            if deviation > 0:
                status = f"延期{deviation}天"
                delayed += 1
            elif deviation < 0:
                status = f"提前{abs(deviation)}天"
            else:
                status = "按期完成"
                on_time += 1

        items.append({
            "id": m["id"],
            "节点名称": m.get("节点名称", ""),
            "计划日期": str(m.get("计划日期", "")),
            "实际日期": str(m.get("实际日期", "")),
            "偏差天数": deviation,
            "状态描述": status,
            "当前状态": m.get("status", ""),
        })

    return {
        "总节点数": len(milestone_list),
        "延期节点数": delayed,
        "按期节点数": on_time,
        "节点详情": items,
    }


def completion_condition_check() -> dict[str, Any]:
    """竣工条件检查：所有 inspection 通过 + test_report 合格。"""
    inspection_list = store.rows("inspection")
    test_report_list = store.rows("test_report")
    completion_list = store.rows("completion")

    # 检查所有已确认的 inspection
    confirmed_inspections = [i for i in inspection_list if i.get("status") == "已确认"]
    failed_inspections = [
        i for i in confirmed_inspections
        if i.get("验收结果") and "不通过" in str(i.get("验收结果", ""))
    ]

    # 检查检测报告
    confirmed_reports = [t for t in test_report_list if t.get("status") == "已确认"]
    unqualified_reports = [
        t for t in confirmed_reports
        if t.get("检测结果") and "不合格" in str(t.get("检测结果", ""))
    ]

    all_passed = len(failed_inspections) == 0 and len(unqualified_reports) == 0
    has_all_required = len(confirmed_inspections) >= len(inspection_list) * 0.5

    return {
        "可竣工": all_passed and has_all_required,
        "验收总数": len(inspection_list),
        "已确认验收": len(confirmed_inspections),
        "未通过验收": len(failed_inspections),
        "未通过明细": [
            {"id": i["id"], "工序名称": i.get("工序名称", ""), "验收结果": i.get("验收结果", "")}
            for i in failed_inspections
        ],
        "检测报告总数": len(test_report_list),
        "已确认报告": len(confirmed_reports),
        "不合格报告": len(unqualified_reports),
        "不合格明细": [
            {"id": t["id"], "检测项目": t.get("检测项目", ""), "检测结果": t.get("检测结果", "")}
            for t in unqualified_reports
        ],
        "竣工移交记录": [
            {"id": c["id"], "移交项目": c.get("移交项目", ""), "状态": c.get("status", "")}
            for c in completion_list
        ],
        "缺失条件": (
            []
            if all_passed and has_all_required
            else (
                (["存在未通过验收"] if failed_inspections else []) +
                (["存在不合格检测报告"] if unqualified_reports else []) +
                (["验收确认不足"] if not has_all_required else [])
            )
        ),
    }


# ── 质量安全联动 ────────────────────────────────────────────

def safety_quality_status() -> dict[str, Any]:
    """质量安全联动状态：inspection→rectify, safety→rectify 关系。

    关联优先级：整改记录上的「验收编号 / 关联验收ID」是唯一可靠键；
    仅对没有编号的历史种子数据回退到事项关键词匹配。同名不同编号
    （如 JY-21 / JY-22）绝不会因工序名称相同而串单。
    """
    inspection_list = store.rows("inspection")
    safety_list = store.rows("safety")
    rectify_list = store.rows("rectify")

    # 检查未通过的 inspection
    failed_inspections = [
        i for i in inspection_list
        if i.get("status") == "已确认"
        and i.get("验收结果") and "不通过" in str(i.get("验收结果", ""))
    ]

    # 检查有隐患描述的安全检查
    hazard_checks = [
        s for s in safety_list
        if s.get("status") == "已确认"
        and s.get("隐患描述") and s["隐患描述"] not in ("无", "正常")
    ]

    def _rectify_for_inspection(insp: dict) -> list[dict]:
        """按验收编号/验收ID精确关联整改记录；无编号的旧数据再回退名称匹配。"""
        no = str(insp.get("登记编号", "") or "").strip()
        insp_id = insp.get("id")
        explicit = [
            r for r in rectify_list
            if (no and str(r.get("验收编号", "") or "").strip() == no)
            or (insp_id is not None and r.get("关联验收ID") == insp_id)
        ]
        if explicit:
            return explicit
        name = str(insp.get("工序名称") or "")
        return [r for r in rectify_list if name and name in str(r.get("整改事项", ""))]

    def _match_rectify(item: dict, source_type: str) -> list[dict]:
        item_name = item.get("工序名称") or item.get("检查部位") or ""
        return [
            r for r in rectify_list
            if item_name and item_name in str(r.get("整改事项", ""))
        ]

    inspection_rectify = []
    for insp in failed_inspections:
        related = _rectify_for_inspection(insp)
        inspection_rectify.append({
            "验收ID": insp["id"],
            "验收编号": insp.get("登记编号", ""),
            "工序名称": insp.get("工序名称", ""),
            "验收结果": insp.get("验收结果", ""),
            "验收状态": insp.get("status", ""),
            "关联整改": len(related),
            "关联整改编号": [r.get("登记编号", "") for r in related],
            "整改已确认": sum(1 for r in related if r.get("status") == "已确认"),
        })

    safety_rectify = []
    for s in hazard_checks:
        related = _match_rectify(s, "safety")
        safety_rectify.append({
            "检查ID": s["id"],
            "检查部位": s.get("检查部位", ""),
            "隐患描述": s.get("隐患描述", ""),
            "关联整改": len(related),
            "整改已确认": sum(1 for r in related if r.get("status") == "已确认"),
        })

    # 在途整改申请只读核对：报告恢复本身不受理申请，只回传当前回执状态。
    try:
        from app.services.rectify_flow import rectify_flow
        applications = rectify_flow.safety_readonly_summary()
    except Exception:  # pragma: no cover - 流程表未初始化时不应拖垮报告
        applications = []

    pending_applications = [a for a in applications if a.get("受理结论") is None]

    return {
        "安全隐患数": len(hazard_checks),
        "未通过验收数": len(failed_inspections),
        "整改记录总数": len(rectify_list),
        "验收整改联动": inspection_rectify,
        "安全检查联动": safety_rectify,
        "整改申请": applications,
        "在途申请数": len(pending_applications),
        "未关闭整改": sum(
            1 for r in rectify_list
            if r.get("status") != "已确认" and r.get("status") != "已撤回"
        ),
    }


# ── 材料库存管理 ────────────────────────────────────────────

def material_inventory() -> dict[str, Any]:
    """材料库存：material_in 进场增加库存，material_out 退场减少库存。"""
    material_in_list = store.rows("material_in")
    material_out_list = store.rows("material_out")
    equipment_list = store.rows("equipment")
    tooling_list = store.rows("tooling")

    # 按材料名汇总进场
    in_summary: dict[str, dict] = {}
    for m in material_in_list:
        if m.get("status") != "已撤回":
            name = m.get("材料名称", "未知")
            qty = int(m.get("进场数量", 0) or 0)
            if name not in in_summary:
                in_summary[name] = {"材料名称": name, "进场总量": 0, "退场总量": 0}
            in_summary[name]["进场总量"] += qty

    # 按材料名汇总退场
    for m in material_out_list:
        if m.get("status") != "已撤回":
            name = m.get("材料名称", "未知")
            qty = int(m.get("退场数量", 0) or 0)
            if name not in in_summary:
                in_summary[name] = {"材料名称": name, "进场总量": 0, "退场总量": 0}
            in_summary[name]["退场总量"] += qty

    materials = []
    for name, data in in_summary.items():
        net = data["进场总量"] - data["退场总量"]
        materials.append({
            **data,
            "净库存": net,
            "库存状态": "充足" if net > 50 else ("紧张" if net > 0 else "缺货"),
        })

    # 设备调度汇总
    equipment_summary = []
    for e in equipment_list:
        if e.get("status") != "已撤回":
            equipment_summary.append({
                "id": e["id"],
                "设备名称": e.get("设备名称", ""),
                "设备型号": e.get("设备型号", ""),
                "调度时间": str(e.get("调度时间", "")),
                "操作人员": e.get("操作人员", ""),
                "状态": e.get("status", ""),
            })

    # 工器具领用归还追踪
    tooling_status = []
    for t in tooling_list:
        return_date = _parse_date(t.get("归还日期"))
        is_overdue = return_date and return_date < date.today()
        tooling_status.append({
            "id": t["id"],
            "工具名称": t.get("工具名称", ""),
            "领用数量": t.get("领用数量", 0),
            "归还日期": str(t.get("归还日期", "")),
            "已过期": is_overdue,
            "状态": t.get("status", ""),
        })

    return {
        "材料库存": materials,
        "材料总类": len(materials),
        "缺货材料数": sum(1 for m in materials if m["净库存"] <= 0),
        "设备调度": equipment_summary,
        "设备调度总数": len(equipment_summary),
        "工器具追踪": tooling_status,
        "工器具过期数": sum(1 for t in tooling_status if t["已过期"]),
    }


# ── 跨模块联动汇总 ──────────────────────────────────────────

def cross_module_status() -> dict[str, Any]:
    """跨模块联动汇总视图。"""
    weather_list = store.rows("weather_log")
    daily_list = store.rows("daily_log")
    subcontractor_list = store.rows("subcontractor")
    worker_list = store.rows("worker")
    material_in_list = store.rows("material_in")
    change_order_list = store.rows("change_order")
    milestone_list = store.rows("milestone")
    water_stop_list = store.rows("water_stop")
    concrete_list = store.rows("concrete")
    formwork_list = store.rows("formwork")
    photo_log_list = store.rows("photo_log")

    # weather_log 影响 daily_log 施工条件
    weather_impact = []
    confirmed_weather = [w for w in weather_list if w.get("status") == "已确认"]
    for w in confirmed_weather[:5]:
        wind = str(w.get("风速等级", ""))
        temp = str(w.get("温度读数", ""))
        construction_ok = True
        restrictions = []
        try:
            wind_num = float(wind) if wind else 0
            if wind_num >= 6:
                construction_ok = False
                restrictions.append("风速过大，禁止高空作业")
        except ValueError:
            pass
        try:
            temp_num = float(temp) if temp else 0
            if temp_num < 0:
                construction_ok = False
                restrictions.append("低温，禁止混凝土浇筑")
            elif temp_num > 40:
                restrictions.append("高温，注意防暑")
        except ValueError:
            pass

        # 查找同日施工日志
        same_day_logs = [
            d for d in daily_list
            if str(d.get("施工日期", ""))[:10] == str(w.get("观测时间", ""))[:10]
        ]
        weather_impact.append({
            "观测ID": w["id"],
            "观测时间": str(w.get("观测时间", "")),
            "温度": temp,
            "风速": wind,
            "可施工": construction_ok,
            "限制条件": restrictions,
            "当日日志数": len(same_day_logs),
        })

    # subcontractor 关联 worker/material_in
    sub_relations = []
    for s in subcontractor_list:
        if s.get("status") == "已确认":
            unit = s.get("分包单位", "")
            related_workers = [
                w for w in worker_list
                if unit and unit in str(w.get("工作内容", ""))
            ]
            related_materials = [
                m for m in material_in_list
                if unit and (unit in str(m.get("供应商", "")) or unit in str(m.get("附注", "")))
            ]
            sub_relations.append({
                "分包ID": s["id"],
                "分包单位": unit,
                "承包范围": s.get("承包范围", ""),
                "关联班组": len(related_workers),
                "关联材料": len(related_materials),
            })

    # change_order 变更影响 milestone
    change_impact = []
    confirmed_changes = [c for c in change_order_list if c.get("status") == "已确认"]
    for ch in confirmed_changes[:5]:
        change_content = ch.get("变更内容", "")
        affected_milestones = [
            m for m in milestone_list
            if m.get("节点名称") and m["节点名称"] in change_content
        ]
        change_impact.append({
            "变更ID": ch["id"],
            "变更内容": change_content,
            "工程量增减": ch.get("工程量增减", ""),
            "影响节点数": len(affected_milestones),
            "影响节点": [m.get("节点名称", "") for m in affected_milestones],
        })

    # water_stop 止水关联
    water_stop_relations = []
    for ws in water_stop_list:
        if ws.get("status") == "已确认":
            ws_position = ws.get("节点部位", "")
            related_concrete = [
                c for c in concrete_list
                if c.get("浇筑部位") and ws_position in c["浇筑部位"]
            ]
            related_formwork = [
                f for f in formwork_list
                if f.get("拆除部位") and ws_position in f["拆除部位"]
            ]
            water_stop_relations.append({
                "止水ID": ws["id"],
                "节点部位": ws_position,
                "閉水結果": ws.get("閉水結果") or ws.get("闭水结果", ""),
                "关联浇筑": len(related_concrete),
                "关联模板拆除": len(related_formwork),
            })

    # photo_log 关联 daily_log/inspection
    photo_relations = []
    for p in photo_log_list[:5]:
        part = p.get("拍摄部位", "")
        related_daily = [
            d for d in daily_list
            if part and part in str(d.get("施工部位", ""))
        ]
        related_insp = [
            i for i in store.rows("inspection")
            if part and part in str(i.get("工序名称", ""))
        ]
        photo_relations.append({
            "影像ID": p["id"],
            "拍摄日期": str(p.get("拍摄日期", "")),
            "拍摄部位": part,
            "关联日志": len(related_daily),
            "关联验收": len(related_insp),
        })

    return {
        "气象施工影响": weather_impact,
        "分包关联": sub_relations,
        "变更影响": change_impact,
        "止水关联": water_stop_relations,
        "现场影像关联": photo_relations,
    }