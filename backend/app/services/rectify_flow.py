"""整改申请与受理回执流程。

业务不变量（对应工序验收修复需求）：

1. 整改申请只按「验收编号」（inspection.登记编号，例如 JY-21）关联工序验收，
   同时持久化验收ID作为兜底；绝不按工序名称匹配，因此同名的 JY-21 / JY-22 不会串单。
2. 一次申请的受理回执只有一个终局结论（已受理 / 已拒绝）。重复送达同一结论幂等返回，
   送达相反结论会被拒绝，回执不可被改写。
3. 质量安全报告（/api/progress/safety-quality）恢复时只能只读查询申请状态，
   报告加载本身不受理任何申请。
4. 已拒绝的申请不能生成整改记录；已受理的申请凭原申请生成（或复用）整改记录，
   整改记录始终保留发起时的验收编号，后续可在整改工作台继续「提交确认 / 确认整改」。
5. 验收被撤回不影响已发起申请的在途状态与回执核对；撤回后的验收编号不能再发起新申请，
   但在途申请仍可完成回执与后续办理。
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from typing import Any

from app.store import store
from app.services.rectify import RectifyService

# 受理结论的标准值与常见别名。
CONCLUSION_ACCEPTED = "已受理"
CONCLUSION_REJECTED = "已拒绝"
CONCLUSION_PENDING = "受理中"
_CONCLUSION_ALIASES = {
    "已受理": CONCLUSION_ACCEPTED,
    "受理": CONCLUSION_ACCEPTED,
    "受理通过": CONCLUSION_ACCEPTED,
    "accepted": CONCLUSION_ACCEPTED,
    "accept": CONCLUSION_ACCEPTED,
    "ok": CONCLUSION_ACCEPTED,
    "已拒绝": CONCLUSION_REJECTED,
    "拒绝": CONCLUSION_REJECTED,
    "不受理": CONCLUSION_REJECTED,
    "已驳回": CONCLUSION_REJECTED,
    "驳回": CONCLUSION_REJECTED,
    "rejected": CONCLUSION_REJECTED,
    "reject": CONCLUSION_REJECTED,
}

_write_lock = threading.Lock()


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalize_conclusion(raw: str | None) -> str | None:
    if raw is None:
        return None
    key = str(raw).strip().casefold()
    return _CONCLUSION_ALIASES.get(key) or _CONCLUSION_ALIASES.get(str(raw).strip())


class RectifyFlowStore:
    """整改申请持久化：复用 Store 的 SQLite 文件，单独建表，不改动 20 个模块种子。"""

    def __init__(self) -> None:
        self.path = store.path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS rectify_applications ("
                "app_no TEXT PRIMARY KEY, 验收编号 TEXT NOT NULL, "
                "payload TEXT NOT NULL, updated_at TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS flow_counters ("
                "name TEXT PRIMARY KEY, next INTEGER NOT NULL)"
            )
            db.commit()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def _next_serial(self, name: str) -> int:
        with _write_lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT next FROM flow_counters WHERE name=?", (name,)).fetchone()
            nxt = (row[0] if row else 1)
            db.execute(
                "INSERT INTO flow_counters(name, next) VALUES(?, ?) "
                "ON CONFLICT(name) DO UPDATE SET next=excluded.next",
                (name, nxt + 1),
            )
            db.commit()
            return nxt

    def _save(self, app: dict[str, Any]) -> None:
        payload = json.dumps(app, ensure_ascii=False)
        with _write_lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO rectify_applications(app_no, 验收编号, payload, updated_at) "
                "VALUES(?, ?, ?, ?) ON CONFLICT(app_no) DO UPDATE SET "
                "验收编号=excluded.验收编号, payload=excluded.payload, updated_at=excluded.updated_at",
                (app["申请编号"], app["验收编号"], payload, app["updated_at"]),
            )
            db.commit()

    def _load_row(self, db: sqlite3.Connection, app_no: str) -> dict[str, Any] | None:
        row = db.execute(
            "SELECT payload FROM rectify_applications WHERE app_no=?", (app_no,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def get(self, app_no: str) -> dict[str, Any] | None:
        with self._connect() as db:
            return self._load_row(db, app_no)

    def get_by_inspection_no(self, inspection_no: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT payload FROM rectify_applications WHERE 验收编号=? "
                "ORDER BY rowid DESC LIMIT 1",
                (str(inspection_no).strip(),),
            ).fetchone()
            return json.loads(row[0]) if row else None

    def list(self, inspection_no: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT payload FROM rectify_applications"
        clauses: list[str] = []
        params: list[Any] = []
        if inspection_no:
            clauses.append("验收编号=?")
            params.append(str(inspection_no).strip())
        if status:
            # 状态保存在 payload 内，按 JSON 文本过滤足够本规模使用。
            clauses.append("json_extract(payload, '$.申请状态')=?")
            params.append(status)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY rowid ASC"
        with self._connect() as db:
            rows = db.execute(sql, params).fetchall()
        return [json.loads(r[0]) for r in rows]

    def all_for_safety(self) -> list[dict[str, Any]]:
        """供质量安全报告只读汇总使用。"""
        return self.list()


flow_store = RectifyFlowStore()
rectify_service = RectifyService()


class RectifyFlowService:
    """整改申请用例：发起、回执、凭原申请继续办理。"""

    # ── 查询 ──────────────────────────────────────────────
    def list_applications(
        self, inspection_no: str | None = None, status: str | None = None
    ) -> list[dict[str, Any]]:
        return flow_store.list(inspection_no=inspection_no, status=status)

    def get_application(self, app_no: str) -> dict[str, Any] | None:
        return flow_store.get(app_no)

    # ── 发起申请 ──────────────────────────────────────────
    def _resolve_inspection(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str | None]:
        """按验收编号（登记编号）或验收ID定位验收记录；编号是首要键。"""
        inspection_no = str(
            values.get("验收编号") or values.get("登记编号") or values.get("inspection_no") or ""
        ).strip()
        inspection_id = values.get("验收ID") or values.get("inspection_id")
        insp: dict[str, Any] | None = None
        if inspection_no:
            insp = next(
                (
                    row for row in store.rows("inspection")
                    if str(row.get("登记编号", "")).strip() == inspection_no
                ),
                None,
            )
            if insp is None:
                return None, f"验收编号 {inspection_no} 不存在，无法发起整改"
        elif inspection_id not in (None, ""):
            try:
                insp = store.find("inspection", int(inspection_id))
            except (TypeError, ValueError):
                return None, f"验收ID {inspection_id} 无效"
            if insp is None:
                return None, f"工序验收 {inspection_id} 不存在"
        else:
            return None, "缺少验收编号，无法按工序验收发起整改"
        return insp, None

    def create_application(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        insp, error = self._resolve_inspection(values)
        if insp is None:
            return None, error or "无法发起整改申请"

        inspection_no = str(insp.get("登记编号", "")).strip()
        result = str(insp.get("验收结果", "") or "")
        insp_status = str(insp.get("status", "") or "")

        # 办理条件：验收结果必须为不通过；已撤回的验收不能再发起新申请
        # （其在途旧申请仍可查询、收回执、继续办理）。
        if "不通过" not in result:
            return None, f"验收编号 {inspection_no} 的验收结果为「{result or '未检'}」，不符合发起整改条件"
        if insp_status == "已撤回":
            return None, f"验收编号 {inspection_no} 已撤回，不能再发起新的整改申请"

        # 同一验收编号只保留一次申请：重复发起直接查回本次申请，避免产生第二条在途申请。
        existing = flow_store.get_by_inspection_no(inspection_no)
        if existing is not None:
            return existing, (
                f"验收编号 {inspection_no} 已存在整改申请 {existing['申请编号']}，"
                f"当前结论：{existing['申请状态']}，请在整改工作台核对本次办理进展"
            )

        seq = flow_store._next_serial("rectify_application")
        app_no = f"ZG-{datetime.now():%Y%m%d}-{seq:03d}"
        process_name = str(insp.get("工序名称", "") or "")
        rectify_item = str(values.get("整改事项") or "").strip() or f"{process_name}验收不通过整改"
        team = str(values.get("责任班组") or "").strip() or "责任班组待指定"
        deadline = str(values.get("整改期限") or "").strip() or datetime.now().strftime("%Y-%m-%d")
        owner = str(values.get("负责人") or insp.get("负责人") or "刘监理").strip()

        now = _now()
        app: dict[str, Any] = {
            "申请编号": app_no,
            "验收编号": inspection_no,
            "验收ID": int(insp["id"]),
            "工序名称": process_name,
            "整改事项": rectify_item,
            "责任班组": team,
            "整改期限": deadline,
            "负责人": owner,
            "申请状态": CONCLUSION_PENDING,
            "受理结论": None,
            "回执编号": None,
            "回执消息": None,
            "rectify_id": None,
            "整改登记编号": None,
            "created_at": now,
            "updated_at": now,
            "history": [
                {"at": now, "event": "整改申请已发起", "state": CONCLUSION_PENDING,
                 "detail": f"关联验收编号 {inspection_no}（验收ID {insp['id']}）"}
            ],
        }
        flow_store._save(app)
        return app, f"整改申请 {app_no} 已提交，关联验收编号 {inspection_no}，等待受理回执"

    # ── 受理回执（外部受理渠道的唯一入口）────────────────────
    def deliver_receipt(
        self, app_no: str, conclusion_raw: str | None, message: str | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        app = flow_store.get(app_no)
        if app is None:
            return None, f"整改申请 {app_no} 不存在"
        conclusion = normalize_conclusion(conclusion_raw)
        if conclusion is None:
            return None, f"回执结论无效：{conclusion_raw!r}，只接受「已受理」或「已拒绝」"

        current = app.get("受理结论")
        if current is not None:
            # 回执只有一个结论：重复送达同一结论幂等；不同结论一律拒绝改写。
            if current == conclusion:
                return app, f"申请 {app_no} 的回执结论已为「{current}」，回执唯一，重复送达不改变结论"
            return None, (
                f"申请 {app_no} 已有唯一回执结论「{current}」，"
                f"不能再登记为「{conclusion}」"
            )

        now = _now()
        receipt_no = f"HS-{app_no.split('-')[-1]}"
        app["受理结论"] = conclusion
        app["申请状态"] = conclusion
        app["回执编号"] = receipt_no
        app["回执消息"] = message or ("受理通过，可凭原申请办理整改" if conclusion == CONCLUSION_ACCEPTED
                                      else "受理未通过，本次申请不可生成整改")
        app["updated_at"] = now
        app.setdefault("history", []).append(
            {"at": now, "event": "受理回执送达", "state": conclusion,
             "detail": app["回执消息"], "回执编号": receipt_no}
        )

        if conclusion == CONCLUSION_ACCEPTED:
            # 受理即凭原申请开立整改记录（幂等），整改记录永久携带发起时的验收编号。
            rectify_row, msg = self._materialize_rectify(app)
            if rectify_row is not None:
                app["rectify_id"] = rectify_row["id"]
                app["整改登记编号"] = rectify_row.get("登记编号")
                app["history"].append(
                    {"at": now, "event": "已凭原申请生成整改记录",
                     "state": "整改已开立", "detail": f"整改记录 id={rectify_row['id']} "
                                                      f"编号={rectify_row.get('登记编号')}"}
                )
        else:
            app["history"].append(
                {"at": now, "event": "申请被拒绝，不生成整改记录", "state": CONCLUSION_REJECTED}
            )

        flow_store._save(app)
        return app, f"申请 {app_no} 回执结论：{conclusion}"

    # ── 凭原申请继续办理 ───────────────────────────────────
    def continue_application(self, app_no: str) -> tuple[dict[str, Any] | None, str]:
        app = flow_store.get(app_no)
        if app is None:
            return None, f"整改申请 {app_no} 不存在"
        if app.get("受理结论") != CONCLUSION_ACCEPTED:
            if app.get("受理结论") == CONCLUSION_REJECTED:
                return None, f"申请 {app_no} 已被拒绝，这一次申请不可再生成整改"
            return None, f"申请 {app_no} 尚在受理中，回执返回后才可凭原申请办理整改"

        rectify_row, msg = self._materialize_rectify(app)
        if rectify_row is None:
            return None, msg
        app["rectify_id"] = rectify_row["id"]
        app["整改登记编号"] = rectify_row.get("登记编号")
        flow_store._save(app)
        return app, f"已凭原申请 {app_no} 继续办理整改记录 {rectify_row.get('登记编号')}"

    def _materialize_rectify(self, app: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        """按原申请生成整改记录；已生成则原样返回，保证一次申请只对应一条整改。"""
        existing_id = app.get("rectify_id")
        if existing_id is not None:
            row = store.find("rectify", int(existing_id))
            if row is not None:
                return row, "整改记录已存在，复用原记录继续办理"
        # 双保险：按来源申请编号查找，避免任何重复开立。
        for row in store.rows("rectify"):
            if str(row.get("来源申请编号", "")) == app["申请编号"]:
                app["rectify_id"] = row["id"]
                app["整改登记编号"] = row.get("登记编号")
                return row, "整改记录已存在，复用原记录继续办理"

        rectify_rows = store.rows("rectify")
        next_rect_no = max(
            (int(str(r.get("登记编号", "RECT-0")).split("-")[-1])
             for r in rectify_rows if str(r.get("登记编号", "")).startswith("RECT-")),
            default=0,
        ) + 1
        values = {
            "验收编号": app["验收编号"],
            "整改事项": app.get("整改事项") or f"{app.get('工序名称', '')}整改",
            "责任班组": app.get("责任班组") or "责任班组待指定",
            "整改期限": app.get("整改期限") or datetime.now().strftime("%Y-%m-%d"),
            "复核结果": "待复核",
            "登记编号": f"RECT-{next_rect_no:04d}",
            "负责人": app.get("负责人") or "刘监理",
            "附注": f"由整改申请 {app['申请编号']} 凭验收编号 {app['验收编号']} 发起",
            "来源申请编号": app["申请编号"],
            "关联验收ID": app.get("验收ID"),
        }
        row, missing = rectify_service.create_entry(values)
        if row is None:
            return None, f"整改记录开立失败：{'、'.join(missing)}"
        return row, "整改记录已开立"

    # ── 质量安全报告只读联动 ───────────────────────────────
    def safety_readonly_summary(self) -> list[dict[str, Any]]:
        """报告恢复时附带的在途申请核对信息；本方法绝不改变申请状态。"""
        result = []
        for app in flow_store.list():
            result.append({
                "申请编号": app["申请编号"],
                "验收编号": app["验收编号"],
                "验收ID": app.get("验收ID"),
                "工序名称": app.get("工序名称", ""),
                "申请状态": app.get("申请状态"),
                "受理结论": app.get("受理结论"),
                "回执编号": app.get("回执编号"),
                "整改登记编号": app.get("整改登记编号"),
                "rectify_id": app.get("rectify_id"),
                "can_continue": app.get("受理结论") == CONCLUSION_ACCEPTED,
            })
        return result


rectify_flow = RectifyFlowService()
