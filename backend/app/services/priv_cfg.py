"""访问控制领域服务：基于角色的权限配置、模块级数据边界、审查权限管理。

核心职责：
- 定义和管理角色对审查模块的访问权限
- 配置角色可访问的模块范围和数据边界
- 保存和维护访问控制配置的状态
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PrivCfgService(BaseModuleService):
    MODULE = "priv_cfg"
    ENTITY = "访问控制"
    OPERATION_TERM = "保存配置"

    LIST_FIELDS = ["角色名称", "模块范围", "数据边界", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["角色名称", "模块范围", "数据边界"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"保存配置": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def role_permissions(self) -> dict[str, dict[str, Any]]:
        """生成完整的角色权限矩阵。"""
        rows = store.rows(self.MODULE)
        roles: dict[str, dict[str, Any]] = {}

        for row in rows:
            role_name = str(row.get("角色名称", ""))
            if role_name not in roles:
                roles[role_name] = {
                    "role": role_name,
                    "modules": [],
                    "data_boundaries": [],
                    "status": row.get("status", ""),
                }
            modules = str(row.get("模块范围", ""))
            boundaries = str(row.get("数据边界", ""))
            roles[role_name]["modules"].append(modules)
            roles[role_name]["data_boundaries"].append(boundaries)

        for role, info in roles.items():
            info["module_count"] = len(set(info["modules"]))
            info["boundary_count"] = len(set(info["data_boundaries"]))

        return roles

    def check_access(self, role_name: str, module: str) -> dict[str, Any]:
        """检查指定角色是否可访问某个模块。"""
        roles = self.role_permissions()
        info = roles.get(role_name)

        if not info:
            return {"role": role_name, "module": module, "access": False, "reason": "角色不存在"}

        all_modules = set(info["modules"])
        can_access = any(module in mods or "全部" in mods or "所有" in mods for mods in all_modules)

        return {
            "role": role_name,
            "module": module,
            "access": can_access,
            "allowed_modules": sorted(all_modules),
            "status": info["status"],
        }

    def access_summary(self) -> dict[str, Any]:
        """访问控制配置摘要。"""
        roles = self.role_permissions()
        return {
            "total_roles": len(roles),
            "active_roles": sum(1 for r in roles.values() if r["status"] == "已确认"),
            "roles_detail": roles,
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["access"] = self.access_summary()
        return base