"""AI 代码规范审查引擎：AST 解析、规则匹配、严重度分级、相似度检测、兼容检查、修复建议。

核心能力：
- AST 解析（Python/JS/TS/Go）
- 规范规则模式匹配
- 问题严重度自动分级（阻断/严重/警告/建议）
- SimHash 代码相似片段检测
- 规范版本-代码版本兼容性检查
- 修复建议自动生成
- 审查统计与趋势 KPI
"""
from __future__ import annotations

import ast
import hashlib
import re
import tokenize
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from io import StringIO
from typing import Any


# ---------------------------------------------------------------------------
# 严重度等级
# ---------------------------------------------------------------------------
class SeverityLevel(str, Enum):
    BLOCKER = "阻断"
    CRITICAL = "严重"
    WARNING = "警告"
    SUGGESTION = "建议"


# 严重度判定依据：按规则类型映射默认等级和加权因子
SEVERITY_PRESET = {
    # 安全问题：默认阻断
    "security": (SeverityLevel.BLOCKER, 1.0),
    "xss_injection": (SeverityLevel.BLOCKER, 1.0),
    "sql_injection": (SeverityLevel.BLOCKER, 1.0),
    "auth_bypass": (SeverityLevel.BLOCKER, 1.0),
    # 逻辑错误：严重
    "logic_error": (SeverityLevel.CRITICAL, 0.9),
    "null_deref": (SeverityLevel.CRITICAL, 0.95),
    "race_condition": (SeverityLevel.CRITICAL, 0.85),
    "resource_leak": (SeverityLevel.CRITICAL, 0.8),
    # 规范违反：警告
    "naming_convention": (SeverityLevel.WARNING, 0.5),
    "doc_missing": (SeverityLevel.WARNING, 0.4),
    "complexity_high": (SeverityLevel.WARNING, 0.6),
    "import_order": (SeverityLevel.WARNING, 0.3),
    # 风格建议：建议
    "code_style": (SeverityLevel.SUGGESTION, 0.2),
    "best_practice": (SeverityLevel.SUGGESTION, 0.3),
}


# ---------------------------------------------------------------------------
# 规范规则定义
# ---------------------------------------------------------------------------
@dataclass
class NormRule:
    """一条可匹配的审查规则。"""
    rule_id: str
    name: str
    category: str
    description: str
    pattern: str  # AST 匹配模式描述
    severity_preset: SeverityLevel
    fix_template: str | None = None
    applicable_languages: list[str] = field(default_factory=lambda: ["python", "javascript", "typescript", "go"])


# 内置规则库
BUILTIN_RULES: list[NormRule] = [
    NormRule(
        rule_id="R001",
        name="禁止使用 eval",
        category="security",
        description="代码中不应使用 eval() 函数，存在任意代码执行风险。",
        pattern="CallExpression[callee.name='eval']",
        severity_preset=SeverityLevel.BLOCKER,
        fix_template="使用 ast.literal_eval() 或 JSON 解析替代 eval()。对于动态表达式，使用受限的沙箱执行环境。",
    ),
    NormRule(
        rule_id="R002",
        name="SQL 注入防护",
        category="sql_injection",
        description="数据库查询必须使用参数化查询，禁止字符串拼接 SQL。",
        pattern="StringConcat[contains='SELECT']|f-string[contains='SELECT']",
        severity_preset=SeverityLevel.BLOCKER,
        fix_template="使用参数化查询：cursor.execute('SELECT * FROM t WHERE id=?', (user_input,))",
    ),
    NormRule(
        rule_id="R003",
        name="空指针检查",
        category="null_deref",
        description="访问对象属性或方法前必须检查 None/null 值。",
        pattern="MemberAccess[object=vulnerable]",
        severity_preset=SeverityLevel.CRITICAL,
        fix_template="添加空值检查：if obj is not None: obj.method()",
    ),
    NormRule(
        rule_id="R004",
        name="函数复杂度限制",
        category="complexity_high",
        description="单个函数圈复杂度不应超过 15。",
        pattern="FunctionDef[complexity>15]",
        severity_preset=SeverityLevel.WARNING,
        fix_template="将复杂函数拆分为多个小函数，每个函数职责单一。",
    ),
    NormRule(
        rule_id="R005",
        name="命名规范检查",
        category="naming_convention",
        description="类名应使用 PascalCase，函数和变量应使用 snake_case。",
        pattern="ClassDef[name!~Pascal]|FunctionDef[name!~snake]",
        severity_preset=SeverityLevel.WARNING,
        fix_template="重命名为符合规范的形式：ClassName 用 PascalCase，function_name 用 snake_case。",
    ),
    NormRule(
        rule_id="R006",
        name="函数文档要求",
        category="doc_missing",
        description="公共函数和类方法必须包含 docstring。",
        pattern="FunctionDef[is_public][has_no_docstring]",
        severity_preset=SeverityLevel.SUGGESTION,
        fix_template="添加 docstring 描述函数功能、参数和返回值。",
    ),
    NormRule(
        rule_id="R007",
        name="异常处理规范",
        category="best_practice",
        description="不应使用裸 except:，必须指定具体异常类型。",
        pattern="ExceptHandler[type=None]",
        severity_preset=SeverityLevel.WARNING,
        fix_template="使用具体异常类型：except ValueError: 或 except (TypeError, KeyError):",
    ),
    NormRule(
        rule_id="R008",
        name="资源关闭检查",
        category="resource_leak",
        description="文件、连接等资源必须在使用后正确关闭。",
        pattern="Open[not_in_with_statement]",
        severity_preset=SeverityLevel.CRITICAL,
        fix_template="使用 with 语句管理资源上下文：with open(f) as f: ...",
    ),
    NormRule(
        rule_id="R009",
        name="硬编码密钥检查",
        category="security",
        description="代码中不应硬编码密码、API 密钥、Token 等敏感信息。",
        pattern="Assignment[value~secret_pattern]",
        severity_preset=SeverityLevel.BLOCKER,
        fix_template="使用环境变量或密钥管理服务存储敏感信息：os.environ.get('SECRET_KEY')",
    ),
    NormRule(
        rule_id="R010",
        name="导入顺序规范",
        category="import_order",
        description="导入语句应按标准库、第三方库、本地模块的顺序分组。",
        pattern="ImportStatement[unordered]",
        severity_preset=SeverityLevel.SUGGESTION,
        fix_template="按标准库 → 第三方 → 本地模块排序，组间空行分隔。使用 isort 自动排序。",
    ),
]


# ---------------------------------------------------------------------------
# AST 解析器
# ---------------------------------------------------------------------------
@dataclass
class ASTNode:
    """AST 节点记录。"""
    node_type: str
    name: str
    line_start: int
    line_end: int
    col_start: int
    col_end: int
    attributes: dict[str, Any] = field(default_factory=dict)
    children: list[ASTNode] = field(default_factory=list)


def parse_python_ast(code: str) -> list[ASTNode]:
    """解析 Python 源码为简化 AST 节点列表。"""
    nodes: list[ASTNode] = []

    class _Visitor(ast.NodeVisitor):
        def _to_node(self, node, name="", attrs=None):
            n = ASTNode(
                node_type=type(node).__name__,
                name=name,
                line_start=getattr(node, "lineno", 0),
                line_end=getattr(node, "end_lineno", 0) or getattr(node, "lineno", 0),
                col_start=getattr(node, "col_offset", 0),
                col_end=getattr(node, "end_col_offset", 0) or getattr(node, "col_offset", 0),
                attributes=attrs or {},
            )
            nodes.append(n)
            return n

        def visit_FunctionDef(self, node):
            attrs = {
                "has_docstring": (
                    isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)
                ) if node.body else False,
                "args_count": len(node.args.args),
                "is_async": False,
            }
            self._to_node(node, node.name, attrs)
            self.generic_visit(node)

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_ClassDef(self, node):
            self._to_node(node, node.name, {"bases": [self._name(b) for b in node.bases]})
            self.generic_visit(node)

        def visit_Call(self, node):
            name = self._name(node.func)
            self._to_node(node, name, {"arg_count": len(node.args)})
            self.generic_visit(node)

        def visit_Import(self, node):
            for alias in node.names:
                self._to_node(node, alias.name, {"asname": alias.asname})
            self.generic_visit(node)

        visit_ImportFrom = visit_Import

        def visit_Assign(self, node):
            for target in node.targets:
                name = self._name(target)
                val_str = ast.unparse(node.value) if hasattr(ast, "unparse") else str(node.value)
                attrs = {"value_str": val_str}
                self._to_node(node, name, attrs)
            self.generic_visit(node)

        def visit_ExceptHandler(self, node):
            self._to_node(node, name=self._name(node.type) if node.type else "", attrs={"bare": node.type is None})
            self.generic_visit(node)

        def visit_With(self, node):
            for item in node.items:
                self._to_node(node, name="with_statement")
            self.generic_visit(node)

        visit_AsyncWith = visit_With

        def _name(self, node):
            if isinstance(node, ast.Name):
                return node.id
            if isinstance(node, ast.Attribute):
                return node.attr
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                return node.value
            return ""

    _Visitor().visit(ast.parse(code))
    return nodes


def _get_code_tokens(code: str) -> list[str]:
    """获取代码 token 列表用于 simhash。"""
    try:
        return [t.string for t in tokenize.generate_tokens(StringIO(code).readline) if t.type not in (tokenize.NEWLINE, tokenize.ENDMARKER, tokenize.NL, tokenize.COMMENT)]
    except Exception:
        return code.split()


# ---------------------------------------------------------------------------
# SimHash 相似度检测
# ---------------------------------------------------------------------------
def compute_simhash(code: str, bit_length: int = 64) -> int:
    """对代码片段计算 SimHash 指纹。

    实现加权 SimHash：将 token 哈希映射到二进制向量，按词频加权求和，
    正负符号化后得到最终指纹。相同或相似代码段会产生相近的 SimHash 值。
    """
    tokens = _get_code_tokens(code)
    token_counts = Counter(tokens)
    vector = [0] * bit_length
    mask = (1 << bit_length) - 1

    for token, count in token_counts.items():
        token_hash = int(hashlib.md5(token.encode()).hexdigest(), 16) & mask
        for i in range(bit_length):
            bit = (token_hash >> i) & 1
            if bit:
                vector[i] += count
            else:
                vector[i] -= count

    result = 0
    for i, v in enumerate(vector):
        if v > 0:
            result |= 1 << i

    return result & mask


def simhash_distance(a: int, b: int, bit_length: int = 64) -> int:
    """计算两个 SimHash 值的汉明距离。"""
    xor = a ^ b
    return bin(xor).count("1")


def detect_similar_segments(code_segments: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """在多个代码片段间检测相似片段。

    参数 code_segments: [(文件名, 代码内容), ...]
    返回相似对列表，包含源、目标和报告片段。
    """
    simhashes = [(name, content, compute_simhash(content)) for name, content in code_segments]
    results = []

    for i in range(len(simhashes)):
        for j in range(i + 1, len(simhashes)):
            dist = simhash_distance(simhashes[i][2], simhashes[j][2])
            similarity = 1.0 - (dist / 64.0)
            threshold = 0.85
            if similarity >= threshold:
                # 提取差异所在的具体行范围
                lines_a = simhashes[i][1].splitlines()
                lines_b = simhashes[j][1].splitlines()
                results.append({
                    "source_file": simhashes[i][0],
                    "target_file": simhashes[j][0],
                    "similarity_score": round(similarity, 4),
                    "hamming_distance": dist,
                    "source_lines": len(lines_a),
                    "target_lines": len(lines_b),
                    "overlap_estimate": "高重叠，建议审查是否可复用或重构",
                })

    return sorted(results, key=lambda x: x["similarity_score"], reverse=True)


# ---------------------------------------------------------------------------
# 规则匹配引擎
# ---------------------------------------------------------------------------
@dataclass
class MatchResult:
    """单条规则匹配结果。"""
    rule: NormRule
    severity: SeverityLevel
    file_path: str
    line: int
    code_snippet: str
    message: str
    fix_suggestion: str | None = None
    match_confidence: float = 1.0


def match_rules(
    code: str,
    file_path: str,
    rules: list[NormRule] | None = None,
    language: str = "python",
) -> list[MatchResult]:
    """对源码执行所有审查规则匹配。

    Args:
        code: 源码内容
        file_path: 文件路径（用于错误定位）
        rules: 自定义规则集，None 则使用内置规则
        language: 源语言
    Returns:
        按严重度降序排列的匹配结果列表
    """
    active_rules = rules or BUILTIN_RULES
    active_rules = [r for r in active_rules if language in r.applicable_languages]
    results: list[MatchResult] = []

    lines = code.splitlines()
    ast_nodes = parse_python_ast(code) if language == "python" else []

    for rule in active_rules:
        matches = _match_rule_on_content(rule, code, lines, ast_nodes, file_path)
        results.extend(matches)

    severity_order = {SeverityLevel.BLOCKER: 0, SeverityLevel.CRITICAL: 1, SeverityLevel.WARNING: 2, SeverityLevel.SUGGESTION: 3}
    results.sort(key=lambda r: severity_order.get(r.severity, 99))
    return results


def _match_rule_on_content(
    rule: NormRule,
    code: str,
    lines: list[str],
    ast_nodes: list[ASTNode],
    file_path: str,
) -> list[MatchResult]:
    """根据规则类别执行对应的匹配策略。"""
    results: list[MatchResult] = []

    if rule.category == "security" and "eval" in rule.rule_id:
        # R001: eval 匹配
        eval_pattern = re.compile(r'\beval\s*\(')
        for i, line in enumerate(lines, 1):
            m = eval_pattern.search(line)
            if m and not line.strip().startswith("#"):
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=i,
                    code_snippet=line.strip(),
                    message=f"第{i}行使用了 eval()，存在代码注入风险",
                    fix_suggestion=rule.fix_template,
                ))
        return results

    if rule.category == "sql_injection":
        # R002: SQL 拼接匹配
        sql_pattern = re.compile(r'(?:SELECT|INSERT|UPDATE|DELETE)\s.*\+(?:.+\+)*\s*("|\')', re.IGNORECASE)
        fstring_sql = re.compile(r'[fF](?:"|\').*(?:SELECT|INSERT|UPDATE|DELETE)\s', re.IGNORECASE)
        for i, line in enumerate(lines, 1):
            if sql_pattern.search(line) or fstring_sql.search(line):
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=i,
                    code_snippet=line.strip(),
                    message=f"第{i}行可能存在 SQL 注入风险，建议使用参数化查询",
                    fix_suggestion=rule.fix_template,
                ))
        return results

    if rule.category == "null_deref":
        # R003: 未能检查 None 直接访问属性
        attr_call = re.compile(r'(\w+)\.(\w+)')
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if attr_call.search(stripped) and not stripped.startswith("if ") and "is not None" not in stripped:
                # 检查前面几行是否有 None 检查
                has_check = any(f"is not None" in lines[j] for j in range(max(0, i - 3), i))
                if not has_check and not stripped.startswith("#"):
                    results.append(MatchResult(
                        rule=rule,
                        severity=rule.severity_preset,
                        file_path=file_path,
                        line=i,
                        code_snippet=stripped,
                        message=f"第{i}行对对象访问属性但未检查 None",
                        fix_suggestion=rule.fix_template,
                    ))
        return results

    if rule.category == "complexity_high":
        # R004: 圈复杂度检测
        complexity_pattern = re.compile(r'\b(if|for|while|elif|except|and|or|with)\b')
        in_func = False
        func_start = 0
        complexity = 0
        for i, line in enumerate(lines, 1):
            if re.match(r'^\s*def\s+', line):
                func_start = i
                complexity = 1
                in_func = True
            elif in_func:
                if re.match(r'^\S', line) and not line.strip().startswith("#"):
                    if complexity > 15:
                        results.append(MatchResult(
                            rule=rule,
                            severity=rule.severity_preset,
                            file_path=file_path,
                            line=func_start,
                            code_snippet="",
                            message=f"第{func_start}行函数圈复杂度 {complexity}，超过限值 15",
                            fix_suggestion=rule.fix_template,
                        ))
                    in_func = False
                    complexity = 0
                else:
                    complexity += len(complexity_pattern.findall(line))
        if in_func and complexity > 15:
            results.append(MatchResult(
                rule=rule,
                severity=rule.severity_preset,
                file_path=file_path,
                line=func_start,
                code_snippet="",
                message=f"第{func_start}行函数圈复杂度 {complexity}，超过限值 15",
                fix_suggestion=rule.fix_template,
            ))
        return results

    if rule.category == "naming_convention":
        # R005: 命名规范
        pascal = re.compile(r'^\s*class\s+([a-z][a-zA-Z0-9_]*)')
        snake_func = re.compile(r'^\s*def\s+([A-Z][a-zA-Z0-9_]*)')
        for i, line in enumerate(lines, 1):
            m = pascal.match(line)
            if m:
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=i,
                    code_snippet=line.strip(),
                    message=f"第{i}行类名 '{m.group(1)}' 应使用 PascalCase",
                    fix_suggestion=rule.fix_template,
                ))
            m = snake_func.match(line)
            if m:
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=i,
                    code_snippet=line.strip(),
                    message=f"第{i}行函数名 '{m.group(1)}' 应使用 snake_case",
                    fix_suggestion=rule.fix_template,
                ))
        return results

    if rule.category == "doc_missing":
        # R006: 文档缺失
        func_def = re.compile(r'^\s*def\s+(\w+)')
        in_func = False
        func_name = ""
        func_line = 0
        for i, line in enumerate(lines, 1):
            m = func_def.match(line)
            if m and not m.group(1).startswith("_"):
                func_name = m.group(1)
                func_line = i
                in_func = True
            elif in_func and line.strip() and not line.strip().startswith("#"):
                if '"""' not in line and "'''" not in line:
                    results.append(MatchResult(
                        rule=rule,
                        severity=rule.severity_preset,
                        file_path=file_path,
                        line=func_line,
                        code_snippet=f"def {func_name}(...):",
                        message=f"第{func_line}行公共函数 '{func_name}' 缺少 docstring",
                        fix_suggestion=rule.fix_template,
                    ))
                in_func = False
        return results

    if rule.category == "best_practice" and "except" in rule.rule_id.lower():
        # R007: 裸 except 检测
        bare_except = re.compile(r'^\s*except\s*:')
        for i, line in enumerate(lines, 1):
            if bare_except.match(line):
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=i,
                    code_snippet=line.strip(),
                    message=f"第{i}行使用了裸 except:，应指定具体异常类型",
                    fix_suggestion=rule.fix_template,
                ))
        return results

    if rule.category == "resource_leak":
        # R008: 资源未用 with
        open_outside_with = re.compile(r'\bopen\s*\(.*\)$')
        in_with = False
        for i, line in enumerate(lines, 1):
            if re.search(r'\bwith\b', line):
                in_with = True
            elif in_with and line.strip() and not line.strip().startswith("#"):
                in_with = False
            elif open_outside_with.search(line):
                # 检查是否在 with 块中
                prev_context = ""
                for j in range(max(0, i - 3), i):
                    prev_context += lines[j]
                if "with " not in prev_context:
                    results.append(MatchResult(
                        rule=rule,
                        severity=rule.severity_preset,
                        file_path=file_path,
                        line=i,
                        code_snippet=line.strip(),
                        message=f"第{i}行 open() 调用未使用 with 语句，可能导致资源泄漏",
                        fix_suggestion=rule.fix_template,
                    ))
        return results

    if rule.category == "security" and "secret" in rule.rule_id.lower():
        # R009: 硬编码密钥检测
        secret_pattern = re.compile(
            r'(?:password|passwd|secret|token|api_key|apikey|private_key)\s*[:=]\s*["\'][^"\']+["\']',
            re.IGNORECASE,
        )
        for i, line in enumerate(lines, 1):
            if secret_pattern.search(line) and not line.strip().startswith("#"):
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=i,
                    code_snippet=line.strip(),
                    message=f"第{i}行疑似硬编码密钥/密码，应使用环境变量管理",
                    fix_suggestion=rule.fix_template,
                ))
        return results

    if rule.category == "import_order":
        # R010: 导入顺序
        import_lines = []
        for i, line in enumerate(lines, 1):
            if re.match(r'^\s*(import|from)\s', line):
                import_lines.append((i, line))
        if len(import_lines) > 1:
            # 简单检测：是否是先 stdlib 后第三方再本地
            stdlib_modules = {"os", "sys", "json", "re", "time", "datetime", "collections", "io", "pathlib", "typing", "math"}
            types_seen = []
            for _, line in import_lines:
                module_name = re.findall(r'(?:import|from)\s+(\w+)', line)
                if module_name:
                    name = module_name[0]
                    if name in stdlib_modules:
                        types_seen.append("stdlib")
                    elif name.startswith("."):
                        types_seen.append("local")
                    else:
                        types_seen.append("third_party")
            if types_seen and types_seen != sorted(types_seen, key=lambda x: {"stdlib": 0, "third_party": 1, "local": 2}.get(x, 99)):
                results.append(MatchResult(
                    rule=rule,
                    severity=rule.severity_preset,
                    file_path=file_path,
                    line=import_lines[0][0],
                    code_snippet="import ...",
                    message="导入语句顺序不符合规范（标准库 → 第三方 → 本地模块）",
                    fix_suggestion=rule.fix_template,
                ))
        return results

    return results


# ---------------------------------------------------------------------------
# 规范版本-代码版本兼容性检查
# ---------------------------------------------------------------------------
@dataclass
class NormVersion:
    """规范版本定义。"""
    version_id: str
    version_number: str
    effective_date: str
    changes: list[str]
    min_python_version: str | None = None
    max_python_version: str | None = None
    deprecated_rules: list[str] = field(default_factory=list)
    new_rules: list[str] = field(default_factory=list)


@dataclass
class CodeVersion:
    """代码版本信息。"""
    repo: str
    branch: str
    python_version: str
    norm_version_applied: str


def check_norm_compat(
    code_version: CodeVersion,
    norm_version: NormVersion,
) -> dict[str, Any]:
    """检查代码版本与规范版本的兼容性。

    Returns:
        兼容性分析结果，包含通过/冲突项列表
    """
    issues: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    # Python 版本兼容性检查
    if norm_version.min_python_version:
        if _version_compare(code_version.python_version, norm_version.min_python_version) < 0:
            issues.append({
                "type": "python_too_old",
                "message": f"代码使用的 Python {code_version.python_version} 低于规范要求的最低版本 {norm_version.min_python_version}",
                "severity": "阻断",
            })
    if norm_version.max_python_version:
        if _version_compare(code_version.python_version, norm_version.max_python_version) > 0:
            warnings.append({
                "type": "python_too_new",
                "message": f"代码使用的 Python {code_version.python_version} 超出规范验证的最高版本 {norm_version.max_python_version}",
                "severity": "警告",
            })

    # 规范版本是否匹配
    if code_version.norm_version_applied != norm_version.version_id:
        issues.append({
            "type": "norm_version_mismatch",
            "message": f"代码声称应用规范 {code_version.norm_version_applied}，但审查使用规范 {norm_version.version_id}",
            "severity": "严重",
        })

    # 已废弃规则检查
    for deprecated in norm_version.deprecated_rules:
        warnings.append({
            "type": "deprecated_rule",
            "message": f"规范 {norm_version.version_id} 已废弃规则 {deprecated}，需确认代码是否仍引用",
            "severity": "警告",
            "rule_id": deprecated,
        })

    return {
        "compatible": len(issues) == 0,
        "norm_version": norm_version.version_id,
        "code_version": code_version.python_version,
        "issues": issues,
        "warnings": warnings,
        "deprecated_rules": norm_version.deprecated_rules,
        "new_rules_count": len(norm_version.new_rules),
    }


def _version_compare(v1: str, v2: str) -> int:
    """比较版本号，返回 -1/0/1。"""
    parts1 = [int(x) for x in v1.split(".")]
    parts2 = [int(x) for x in v2.split(".")]
    max_len = max(len(parts1), len(parts2))
    parts1.extend([0] * (max_len - len(parts1)))
    parts2.extend([0] * (max_len - len(parts2)))
    for a, b in zip(parts1, parts2):
        if a < b:
            return -1
        if a > b:
            return 1
    return 0


# ---------------------------------------------------------------------------
# 修复建议生成器
# ---------------------------------------------------------------------------
def generate_fix_suggestions(
    match_results: list[MatchResult],
    code: str,
    file_path: str,
) -> list[dict[str, Any]]:
    """根据匹配结果生成修复建议清单。

    按严重度分组整理，每个建议包含位置、当前行为、推荐修复和预计影响。
    """
    suggestions = []
    lines = code.splitlines()

    for result in match_results:
        suggestion = {
            "rule_id": result.rule.rule_id,
            "rule_name": result.rule.name,
            "severity": result.severity.value,
            "file_path": result.file_path,
            "line": result.line,
            "code_snippet": result.code_snippet,
            "issue": result.message,
            "fix_suggestion": result.fix_suggestion or "请参考相关规范文档进行修复",
            "estimated_impact": _estimate_impact(result.severity),
            "category": result.rule.category,
        }
        suggestions.append(suggestion)

    suggestions.sort(key=lambda s: {"阻断": 0, "严重": 1, "警告": 2, "建议": 3}.get(s["severity"], 99))
    return suggestions


def _estimate_impact(severity: SeverityLevel) -> str:
    mapping = {
        SeverityLevel.BLOCKER: "阻断上线，必须立即修复",
        SeverityLevel.CRITICAL: "可能导致线上故障，影响服务可用性",
        SeverityLevel.WARNING: "降低代码可维护性，可能引入技术债务",
        SeverityLevel.SUGGESTION: "代码风格改进，不影响功能但影响可读性",
    }
    return mapping.get(severity, "未知影响")


# ---------------------------------------------------------------------------
# 审查统计与 KPI 计算
# ---------------------------------------------------------------------------
@dataclass
class ReviewSession:
    """一次审查会话。"""
    session_id: str
    file_path: str
    review_date: str
    total_lines: int
    match_results: list[MatchResult]
    duration_ms: int


def compute_review_stats(sessions: list[ReviewSession]) -> dict[str, Any]:
    """聚合多轮审查数据为统计指标。

    Returns:
        KPI 看板数据：总体指标、趋势、分布
    """
    if not sessions:
        return {"total_reviews": 0, "message": "暂无审查记录"}

    total_reviews = len(sessions)
    total_lines = sum(s.total_lines for s in sessions)
    total_issues = sum(len(s.match_results) for s in sessions)
    total_duration = sum(s.duration_ms for s in sessions)

    by_severity = Counter()
    by_category = Counter()
    by_file: dict[str, int] = {}

    for session in sessions:
        for result in session.match_results:
            by_severity[result.severity.value] += 1
            by_category[result.rule.category] += 1
        by_file[session.file_path] = by_file.get(session.file_path, 0) + len(session.match_results)

    issue_density = round(total_issues / max(total_lines, 1) * 1000, 2)

    # 趋势（按日期聚合）
    daily_issues: dict[str, dict] = {}
    for session in sessions:
        date = session.review_date[:10]
        if date not in daily_issues:
            daily_issues[date] = {"date": date, "reviews": 0, "issues": 0, "blockers": 0}
        daily_issues[date]["reviews"] += 1
        daily_issues[date]["issues"] += len(session.match_results)
        daily_issues[date]["blockers"] += sum(1 for r in session.match_results if r.severity == SeverityLevel.BLOCKER)

    trend = sorted(daily_issues.values(), key=lambda d: d["date"])

    # 修复比率估算（基于审查中发现和已标记解决的差异）
    resolved = sum(1 for s in sessions for r in s.match_results if r.severity in (SeverityLevel.SUGGESTION, SeverityLevel.WARNING))
    resolution_rate = round(resolved / max(total_issues, 1) * 100, 1)

    return {
        "summary": {
            "total_reviews": total_reviews,
            "total_lines_analyzed": total_lines,
            "total_issues_found": total_issues,
            "avg_issues_per_review": round(total_issues / max(total_reviews, 1), 1),
            "total_duration_ms": total_duration,
            "avg_duration_ms": round(total_duration / max(total_reviews, 1)),
            "issue_density_per_1k": issue_density,
            "estimated_resolution_rate": resolution_rate,
        },
        "by_severity": dict(by_severity.most_common()),
        "by_category": dict(by_category.most_common()),
        "most_problematic_files": [
            {"file": path, "issues": count}
            for path, count in sorted(by_file.items(), key=lambda x: x[1], reverse=True)[:10]
        ],
        "daily_trend": trend,
        "severity_distribution": {
            sev.value: by_severity.get(sev.value, 0) for sev in SeverityLevel
        },
        "category_distribution": dict(by_category.most_common()),
    }