"""后端集成测试：验证 progress 函数、种子数据、CRUD 端点。"""
import sys
import json

def run_tests():
    errors = []
    passed = 0
    total = 0

    def test(name, condition, detail=""):
        nonlocal passed, total
        total += 1
        if condition:
            passed += 1
            print(f"  PASS: {name}")
        else:
            errors.append(f"FAIL: {name} - {detail}")
            print(f"  FAIL: {name} - {detail}")

    print("=" * 60)
    print("TEST 1: 种子数据完整性")
    print("=" * 60)
    from app.store import store
    modules = store.module_names()
    test("20个模块已注册", len(modules) == 20, f"实际: {len(modules)}")

    required_modules = [
        "daily_log", "material_in", "equipment", "inspection", "safety",
        "worker", "concrete", "rebar", "formwork", "test_report",
        "change_order", "weather_log", "material_out", "milestone", "photo_log",
        "subcontractor", "tooling", "water_stop", "rectify", "completion"
    ]
    for mod in required_modules:
        test(f"模块 {mod} 存在", mod in modules)

    for mod in required_modules:
        rows = store.rows(mod)
        test(f"{mod} 有3条种子数据", len(rows) == 3, f"实际: {len(rows)}")

    print("\n" + "=" * 60)
    print("TEST 2: 种子数据跨模块关联")
    print("=" * 60)

    # 检查 inspection 有不通过记录
    insp_rows = store.rows("inspection")
    failed = [r for r in insp_rows if r.get("验收结果") == "不通过"]
    test("inspection 有不通过验收记录", len(failed) >= 1, f"实际: {len(failed)}")

    # 检查 safety 有隐患
    safety_rows = store.rows("safety")
    confirmed_hazards = [r for r in safety_rows
                        if r.get("status") == "已确认"
                        and r.get("隐患描述")
                        and str(r.get("隐患描述", "")) not in ("无", "正常", "")]
    test("safety 有已确认隐患记录", len(confirmed_hazards) >= 1, f"实际: {len(confirmed_hazards)}")

    # 检查 rectify 关联
    rectify_rows = store.rows("rectify")
    test("rectify 有记录", len(rectify_rows) > 0, f"实际: {len(rectify_rows)}")

    # 检查 material_in 进场数量为数字
    mat_in_rows = store.rows("material_in")
    for r in mat_in_rows:
        qty = r.get("进场数量", 0)
        test(f"material_in id={r['id']} 进场数量为数字", isinstance(qty, (int, float)),
             f"实际类型: {type(qty).__name__}")

    # 检查 milestone 有延期节点
    milestone_rows = store.rows("milestone")
    from datetime import date
    delayed = 0
    today = date.today()
    for r in milestone_rows:
        try:
            from datetime import datetime
            planned = datetime.strptime(str(r.get("计划日期", ""))[:10], "%Y-%m-%d").date()
            actual_raw = r.get("实际日期")
            if actual_raw:
                actual = datetime.strptime(str(actual_raw)[:10], "%Y-%m-%d").date()
            else:
                actual = today
            if actual > planned:
                delayed += 1
        except (ValueError, TypeError):
            pass
    test("milestone 有延期节点", delayed >= 1, f"延期数: {delayed}")

    print("\n" + "=" * 60)
    print("TEST 3: Progress 函数")
    print("=" * 60)

    from app.services.progress import (
        progress_chain, milestone_deviation, safety_quality_status,
        material_inventory, completion_condition_check, cross_module_status
    )

    # progress_chain
    chain = progress_chain()
    test("progress_chain 返回施工日志数", "施工日志数" in chain)
    test("progress_chain 返回施工链路", "施工链路" in chain and len(chain["施工链路"]) > 0)
    test("progress_chain 返回砼浇筑模板检查", "砼浇筑模板检查" in chain)
    test("progress_chain 返回钢筋浇筑关联", "钢筋浇筑关联" in chain)

    # milestone_deviation
    dev = milestone_deviation()
    test("milestone_deviation 返回节点详情", "节点详情" in dev and len(dev["节点详情"]) > 0)
    test("milestone_deviation 有偏差天数计算", any(n.get("偏差天数") is not None for n in dev.get("节点详情", [])))

    # safety_quality_status
    safety = safety_quality_status()
    test("safety_quality_status 有安全隐患数", "安全隐患数" in safety)
    test("safety_quality_status 有未通过验收数", "未通过验收数" in safety)
    test("safety_quality_status 有未关闭整改", "未关闭整改" in safety)

    # material_inventory
    inv = material_inventory()
    test("material_inventory 有材料库存", "材料库存" in inv and len(inv["材料库存"]) > 0)
    test("material_inventory 有工器具追踪", "工器具追踪" in inv)

    # completion_condition_check
    comp = completion_condition_check()
    test("completion_condition_check 有可竣工字段", "可竣工" in comp)
    test("completion_condition_check 有缺失条件", "缺失条件" in comp)

    # cross_module_status
    xmod = cross_module_status()
    test("cross_module_status 有气象施工影响", "气象施工影响" in xmod)
    test("cross_module_status 有分包关联", "分包关联" in xmod)
    test("cross_module_status 有变更影响", "变更影响" in xmod)
    test("cross_module_status 有止水关联", "止水关联" in xmod)
    test("cross_module_status 有现场影像关联", "现场影像关联" in xmod)

    print("\n" + "=" * 60)
    print("TEST 4: Store Overview 增强")
    print("=" * 60)
    ov = store.overview()
    cards = {c["label"]: c["value"] for c in ov["cards"]}
    test("概览有安全隐患数卡片", "安全隐患数" in cards)
    test("概览有未关闭整改卡片", "未关闭整改" in cards)
    test("概览有延期节点数卡片", "延期节点数" in cards)
    test("概览有材料种类卡片", "材料种类" in cards)

    print("\n" + "=" * 60)
    print("TEST 5: CRUD 端点 (service 层)")
    print("=" * 60)
    from app.services import service_for

    # daily_log CRUD
    svc = service_for("daily_log")
    items, total = svc.list_entries()
    test("daily_log list_entries 正常", total > 0, f"total: {total}")

    entry = svc.get_entry(1)
    test("daily_log get_entry(1) 正常", entry is not None and entry["id"] == 1)

    new_entry, missing = svc.create_entry({
        "施工日期": "2026-11-30", "施工部位": "测试部位", "作业内容": "测试内容"
    })
    test("daily_log create_entry 正常", new_entry is not None and new_entry["id"] == 4,
         f"new_id: {new_entry.get('id') if new_entry else None}")

    if new_entry:
        result, msg = svc.run_action(4, "提交日志")
        test("daily_log 提交日志动作正常", result is not None and result["status"] == "已确认",
             f"status: {result.get('status') if result else msg}")

    # material_in CRUD
    svc2 = service_for("material_in")
    new_entry2, missing2 = svc2.create_entry({
        "材料名称": "测试水泥", "规格型号": "P.O42.5", "进场数量": 100
    })
    test("material_in create_entry 正常", new_entry2 is not None,
         f"new_id: {new_entry2.get('id') if new_entry2 else None}")

    if new_entry2:
        result2, msg2 = svc2.run_action(new_entry2["id"], "确认进场")
        test("material_in 确认进场动作正常", result2 is not None and result2["status"] == "已确认")

    # milestone CRUD
    svc3 = service_for("milestone")
    new_entry3, missing3 = svc3.create_entry({
        "节点名称": "测试节点", "计划日期": "2026-12-01", "实际日期": "2026-12-03"
    })
    test("milestone create_entry 正常", new_entry3 is not None)

    if new_entry3:
        result3, msg3 = svc3.run_action(new_entry3["id"], "确认节点")
        test("milestone 确认节点动作正常", result3 is not None and result3["status"] == "已确认")

    print("\n" + "=" * 60)
    print(f"结果: {passed}/{total} 通过, {len(errors)} 失败")
    print("=" * 60)

    if errors:
        print("\n失败详情:")
        for e in errors:
            print(f"  {e}")

    return len(errors) == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)