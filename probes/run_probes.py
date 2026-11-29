#!/usr/bin/env python3
"""验收探针：wtforms.form_audit.audit_form"""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
RESULTS = []
def check(name):
    def deco(fn):
        RESULTS.append((name, fn)); return fn
    return deco

def build_form():
    from wtforms import Form, StringField, PasswordField, HiddenField, FileField, validators
    class UserForm(Form):
        name = StringField()
        email = StringField(validators=[validators.DataRequired()])
        note = StringField(validators=[validators.Optional()])
        token = HiddenField(validators=[validators.DataRequired()])
        upload = FileField()
        password = PasswordField(validators=[validators.DataRequired()])
    return UserForm

@check("返回三段结构")
def c1():
    from wtforms.form_audit import audit_form
    out = audit_form(build_form())
    assert set(out) == {"fields", "findings", "stats"}, out.keys()

@check("fields 字段与排序")
def c2():
    from wtforms.form_audit import audit_form
    rows = audit_form(build_form())["fields"]
    assert len(rows) == 6
    assert all(set(r) == {"name", "type", "validators", "required"} for r in rows)
    assert [r["name"] for r in rows] == sorted(r["name"] for r in rows)
    note = [r for r in rows if r["name"] == "note"][0]
    assert note["required"] is False and note["validators"] == ["Optional"]
    hidden = [r for r in rows if r["name"] == "token"][0]
    assert hidden["type"] == "HiddenField" and hidden["required"] is True

@check("四类风险码")
def c3():
    from wtforms.form_audit import audit_form
    out = audit_form(build_form())
    codes = {f["code"] for f in out["findings"]}
    for code in ("no_validator", "required_without_validator", "hidden_required", "file_no_check"):
        assert code in codes, (code, codes)
    assert all({"code", "field"} <= set(f) for f in out["findings"])

@check("stats 自洽")
def c4():
    from wtforms.form_audit import audit_form
    out = audit_form(build_form()); st = out["stats"]
    assert set(st) >= {"fields", "findings", "by_code"}
    assert st["fields"] == len(out["fields"])
    assert sum(st["by_code"].values()) == len(out["findings"])

@check("类型校验与空表单")
def c5():
    from wtforms import Form
    from wtforms.form_audit import audit_form
    class Empty(Form):
        pass
    assert audit_form(Empty) == {"fields": [], "findings": [],
                                 "stats": {"fields": 0, "findings": 0, "by_code": {}}}
    try:
        audit_form(object)
    except TypeError:
        pass
    else:
        raise AssertionError("非 Form 子类未抛 TypeError")

@check("幂等且 50 字段 0.2 秒内")
def c6():
    from wtforms import Form, StringField
    from wtforms.form_audit import audit_form
    assert audit_form(build_form()) == audit_form(build_form())
    attrs = {f"f{i}": StringField() for i in range(50)}
    Big = type("Big", (Form,), attrs)
    t = time.time(); audit_form(Big); dt = time.time() - t
    assert dt < 0.2, dt

@check("导出 JSON Schema")
def c7():
    import json
    from wtforms.form_audit import export_schema
    sch = export_schema(build_form())
    assert sch["type"] == "object" and set(sch) >= {"required", "properties"}
    assert sch["required"] == ["email", "name", "password", "token", "upload"], sch["required"]
    assert set(sch["properties"]) == {"name", "email", "note", "token", "upload", "password"}
    assert all(v["type"] in ("string", "integer", "boolean", "array", "object")
               for v in sch["properties"].values())
    json.dumps(sch, ensure_ascii=False)

@check("Schema 与体检 required 一致")
def c8():
    from wtforms.form_audit import audit_form, export_schema
    out = audit_form(build_form()); sch = export_schema(build_form())
    req = sorted(f["name"] for f in out["fields"] if f["required"])
    assert sch["required"] == req, (sch["required"], req)
    assert sch["properties"]["upload"]["type"] in ("string", "array", "object")

def main():
    ok = 0
    for name, fn in RESULTS:
        try:
            fn(); print(f"  PASS  {name}"); ok += 1
        except Exception as e:
            print(f"  FAIL  {name}: {type(e).__name__}: {e}")
    print(f"\n探针结果：{ok}/{len(RESULTS)}")
    return 0 if ok == len(RESULTS) else 1
if __name__ == "__main__":
    sys.exit(main())
