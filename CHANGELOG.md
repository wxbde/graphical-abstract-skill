# 变更记录

## v1.3.0 (2026-12-15)

补「source-preserving edit」红线 + own16rubric 映射证据：

- **修 edit_abstract 白名单 bug**：`entities`/`relations` 容器键此前在 FACT_FIELDS，
  导致改一个实体的 label（合法视觉编辑）被整个回退。移除后视觉编辑生效、事实编辑
  （type/direction/source.quote）仍被拒、增删实体由列表长度变化兜底。
- **negative_controls_test 5→12 项**：新增编辑红线反例（视觉 label 应用 / type 回退 /
  direction 回退 / 增实体回退）+ own16rubric 反例（16 点 → 11 机检 pass / 5 判定 review）。

## v1.2.0 (2026-12-15)

补齐「可靠体验-异常处理 3 分」：题面列了 6 类异常（材料缺关键数值 / 实体歧义 /
文字溢出 / 字体缺失 / 画布超限 / 导出失败），但此前只有 stability 测试、无异常反例。

- **新增 `exception_test.py`（6/6）**：逐类触发 6 类异常并断言「优雅降级」——
  缺关键数值→lint 点名；实体全同型→`entity_types_distinguished` warn；超长标签→
  逐字折行不溢出；字体缺失→`find_cjk_font` 回退不崩溃；6 面板→画布扩展；导出失败→
  `verify_rendered_outputs` 诚实报 `png/pdf/svg_exists` 缺失。每类都是「诊断/降级」
  而非崩溃或假 success。

## v1.1.0 (2026-12-15)

补齐「关键证据缺失：图中数字在来源材料里找不到对应记录」这一题面点名的失败模式，
把 `source.quote` 从「存在性检查」升级为「逐字核验」：

- **`run_case.py` 新增 `quotes_verbatim_in_source` 硬闸**：收集所有
  entity/relation/panel 的 `source.quote`，读源文件全文（PDF→pdftotext/
  pdf-text-tool，文本→多编码直读），去引注标记/全角半角/空白后逐字比对。
  可读但 quote 不命中 → **fail**（编造/张冠李戴）；源为 URL/引用名无本地文件
  → **warn**（不可核验，不误伤）；全部命中 → pass。fail 降 partial。
- **新增 `negative_controls_test.py`（5/5）**：逐字 pass / 捏造 quote fail /
  引注空白归一化 pass / 无 quote warn / 非本地源 warn——每个闸门都有反例。
- SKILL.md / README.md / docs/innovation_evidence.md 同步记录该闸门与反例证据。

## v1.0.0 (基线)

单页图形摘要（question→method→result→conclusion）+ 分层 SVG/嵌入字体 PDF/高 DPI
PNG + provenance/panel_plan/encoding_map + 28–31 项自检 + 确定性/顺序无关 +
baseline_compare 增益对照 + 色觉无障碍校验。
