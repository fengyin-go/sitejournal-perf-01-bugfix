"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active = ContextVar("workbench_transaction", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, module):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            records = self.read(db, module)
            token = self.active.set((db, module, records))
            try:
                yield
                db.execute(
                    "UPDATE modules SET records=? WHERE name=?",
                    (json.dumps(records, ensure_ascii=False), module),
                )
            finally:
                self.active.reset(token)

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.active.get()
        if active:
            db, current, records = active
            return records if module == current else self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            extra: dict[str, dict] = {}
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
                # 提取额外业务数据用于进度概览
                if key == "safety":
                    extra["safety_hazard"] = sum(
                        1 for r in rows
                        if r.get("status") == "已确认"
                        and r.get("隐患描述")
                        and str(r.get("隐患描述", "")) not in ("无", "正常", "")
                    )
                elif key == "rectify":
                    extra["rectify_open"] = sum(
                        1 for r in rows
                        if r.get("status") not in ("已确认", "已撤回")
                    )
                elif key == "milestone":
                    milestone_delayed = 0
                    from datetime import date
                    today = date.today()
                    for r in rows:
                        try:
                            from datetime import datetime as dt
                            planned = dt.strptime(str(r.get("计划日期", ""))[:10], "%Y-%m-%d").date()
                            actual_raw = r.get("实际日期")
                            if actual_raw:
                                actual = dt.strptime(str(actual_raw)[:10], "%Y-%m-%d").date()
                            else:
                                actual = today
                            if actual > planned:
                                milestone_delayed += 1
                        except (ValueError, TypeError):
                            pass
                    extra["milestone_delayed"] = milestone_delayed
                elif key == "material_in":
                    extra["material_kinds"] = len(set(
                        str(r.get("材料名称", ""))
                        for r in rows
                    ))
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        # 施工业务专用卡片
        cards.append({"label": "安全隐患数", "value": extra.get("safety_hazard", 0)})
        cards.append({"label": "未关闭整改", "value": extra.get("rectify_open", 0)})
        cards.append({"label": "延期节点数", "value": extra.get("milestone_delayed", 0)})
        cards.append({"label": "材料种类", "value": extra.get("material_kinds", 0)})
        return {"cards": cards, "modules": modules}


store = Store()
