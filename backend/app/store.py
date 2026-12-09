"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS

# 审查受理记录的缺省规则版本：与种子数据中已确认发布的规则集一致。
DEFAULT_RULE_VERSION = "v2.1.0"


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
            # 审查受理回执与规则版本状态独立于业务模块表，刷新/重启后仍可回查。
            db.execute(
                "CREATE TABLE IF NOT EXISTS review_intake (review_no TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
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

    # ------------------------------------------------------------------
    # 键值状态（当前生效规则版本、审查编号计数器）
    # ------------------------------------------------------------------
    def get_kv(self, key, default=None):
        active = self.active.get()
        if active:
            row = active[0].execute(
                "SELECT value FROM kv WHERE key=?", (key,)
            ).fetchone()
        else:
            with closing(self.connect()) as db:
                row = db.execute(
                    "SELECT value FROM kv WHERE key=?", (key,)
                ).fetchone()
        return row[0] if row else default

    def set_kv(self, key, value):
        active = self.active.get()
        if active:
            # 处于模块写事务内时复用同一连接，随事务一起提交。
            active[0].execute(
                "INSERT OR REPLACE INTO kv VALUES (?,?)", (key, str(value))
            )
            return
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO kv VALUES (?,?)", (key, str(value))
            )

    def current_rule_version(self):
        """审查实际使用的规则版本：发布确认时更新，缺省为种子中的现行版本。"""
        return self.get_kv("current_rule_version", DEFAULT_RULE_VERSION)

    # ------------------------------------------------------------------
    # 审查受理回执：审查编号 → 受理时的完整结果快照
    # ------------------------------------------------------------------
    def save_intake(self, record):
        """受理一笔审查：分配审查编号并持久化完整回执，返回审查编号。"""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            seq = self._next_intake_seq(db)
            review_no = f"CR_R-{seq:04d}"
            db.execute(
                "INSERT OR REPLACE INTO kv VALUES ('review_intake_seq', ?)", (str(seq),)
            )
            payload = dict(record)
            payload["review_no"] = review_no
            payload.setdefault(
                "accepted_at", datetime.now(timezone.utc).isoformat(timespec="seconds")
            )
            db.execute(
                "INSERT INTO review_intake VALUES (?,?)",
                (review_no, json.dumps(payload, ensure_ascii=False)),
            )
            return review_no

    @staticmethod
    def _next_intake_seq(db):
        row = db.execute(
            "SELECT value FROM kv WHERE key='review_intake_seq'"
        ).fetchone()
        if row:
            return int(row[0]) + 1
        # 首次受理：跳过种子审查记录已占用的编号，避免与历史回执冲突。
        used = {
            int(str(r.get("审查编号", "")).removeprefix("CR_R-"))
            for r in Store.read(db, "cr_review_log")
            if str(r.get("审查编号", "")).removeprefix("CR_R-").isdigit()
        }
        return max(used, default=0) + 1

    def get_intake(self, review_no):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT payload FROM review_intake WHERE review_no=?", (review_no,)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def list_intakes(self):
        with closing(self.connect()) as db:
            return [
                json.loads(payload)
                for (payload,) in db.execute(
                    "SELECT payload FROM review_intake ORDER BY review_no"
                )
            ]

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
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
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
