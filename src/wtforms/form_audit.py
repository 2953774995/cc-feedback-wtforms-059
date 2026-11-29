"""表单体检与 JSON Schema 导出。

只读审计工具：不修改 ``Form`` / ``Field`` 的既有行为，也不引入新依赖。
入口：

- :func:`audit_form`：产出 ``fields`` / ``findings`` / ``stats`` 三段式体检报告
- :func:`export_schema`：把同一份字段规约导出为可直接 ``json.dumps`` 的 JSON Schema
"""

from wtforms.fields.choices import SelectMultipleField
from wtforms.fields.form import FormField
from wtforms.fields.list import FieldList
from wtforms.fields.numeric import IntegerField
from wtforms.fields.numeric import IntegerRangeField
from wtforms.fields.simple import BooleanField
from wtforms.fields.simple import FileField
from wtforms.fields.simple import HiddenField
from wtforms.form import Form
from wtforms.validators import Optional

__all__ = ("audit_form", "export_schema")

# 风险码表（顺序即同一字段下 findings 的稳定输出顺序）
_NO_VALIDATOR = "no_validator"
_REQUIRED_WITHOUT_VALIDATOR = "required_without_validator"
_HIDDEN_REQUIRED = "hidden_required"
_FILE_NO_CHECK = "file_no_check"

# 字段类 -> JSON Schema 基础类型的分组（按 MRO 命中）
_INTEGER_FIELDS = (IntegerField, IntegerRangeField)
_BOOLEAN_FIELDS = (BooleanField,)
_ARRAY_FIELDS = (FieldList, SelectMultipleField)
_OBJECT_FIELDS = (FormField,)


def _instantiate(form_class):
    """校验入参必须是 Form 子类，并返回一个无数据绑定的表单实例。"""
    if not isinstance(form_class, type) or not issubclass(form_class, Form):
        raise TypeError(
            "audit expects a Form subclass, got: "
            f"{form_class!r} (type={type(form_class).__name__})"
        )
    return form_class()


def _collect_rows(form):
    """从表单实例提取按字段名排序的字段规约。"""
    rows = []
    for name, field in form._fields.items():
        validator_names = sorted(type(validator).__name__ for validator in field.validators)
        rows.append(
            {
                "name": name,
                "type": type(field).__name__,
                "validators": validator_names,
                # Optional 在校验链里即视为非必填，其余一律必填
                "required": not any(
                    isinstance(validator, Optional) for validator in field.validators
                ),
            }
        )
    rows.sort(key=lambda row: row["name"])
    return rows


def _build_findings(rows):
    """依据字段规约生成风险码，顺序随字段名稳定。"""
    findings = []
    for row in rows:
        name = row["name"]
        has_validator = bool(row["validators"])

        if not has_validator:
            findings.append({"code": _NO_VALIDATOR, "field": name})
        if row["required"] and not has_validator:
            findings.append({"code": _REQUIRED_WITHOUT_VALIDATOR, "field": name})
        if row["type"] == HiddenField.__name__ and row["required"]:
            findings.append({"code": _HIDDEN_REQUIRED, "field": name})
        if row["type"] == FileField.__name__ and not has_validator:
            findings.append({"code": _FILE_NO_CHECK, "field": name})
    return findings


def _schema_type(field):
    field_class = type(field)
    if issubclass(field_class, _OBJECT_FIELDS):
        return "object"
    if issubclass(field_class, _ARRAY_FIELDS):
        return "array"
    if issubclass(field_class, _BOOLEAN_FIELDS):
        return "boolean"
    if issubclass(field_class, _INTEGER_FIELDS):
        return "integer"
    return "string"


def audit_form(form_class):
    """对表单类做静态体检。

    :param form_class: ``wtforms.Form`` 的子类（传类，不传实例）
    :return: ``{"fields": [...], "findings": [...], "stats": {...}}``
    :raises TypeError: 入参不是 ``Form`` 子类时抛出
    """
    form = _instantiate(form_class)
    fields = _collect_rows(form)
    findings = _build_findings(fields)

    by_code = {}
    for finding in findings:
        by_code[finding["code"]] = by_code.get(finding["code"], 0) + 1

    return {
        "fields": fields,
        "findings": findings,
        "stats": {
            "fields": len(fields),
            "findings": len(findings),
            "by_code": by_code,
        },
    }


def export_schema(form_class):
    """把表单类导出为可直接 ``json.dumps`` 的 JSON Schema 对象。

    ``required`` 与 :func:`audit_form` 中 ``required=True`` 的字段集合逐一相等
    （含 hidden/file 字段），并按字段名升序排列。
    """
    form = _instantiate(form_class)
    rows = _collect_rows(form)

    properties = {}
    required = []
    for row in rows:
        name = row["name"]
        properties[name] = {"type": _schema_type(form._fields[name])}
        if row["required"]:
            required.append(name)

    return {
        "type": "object",
        "required": required,
        "properties": properties,
    }
