# Eye-AI External Review

[English](#english) | [中文](#中文)

## English

Code, prompts and public materials for a systematic review of external validation in ophthalmic AI.

### Study workflow

1. **Search and deduplicate.** Search PubMed, Web of Science and Scopus using the [search strategies](public_information/searching_strategy.xlsx). Assign a stable ID to each paper.
2. **[Screen titles and abstracts](code/Screen/README.md).** GPT-5.4 checks disease and AI relevance, study design, clinical task and original image or video input. Reviewers audit a sample of exclusions.
3. **[Identify external validation](code/external_validation_identification/README.md).** Convert PDFs to Markdown and table images. GPT-5.4 and Qwen2.5-VL-Max each complete three steps independently. Compare their decisions and run one debate round for disagreements or unclear results.
4. **Review and extract manually.** Review positive or unclear cases, including concordant positives. Audit a sample of double negatives. Reconcile the full comparison, debate and human decisions. Match internal and external metrics by disease and evaluation. The debate subset is not the final study list.
5. **[Analyze](code/Analysis/README.md).** Count unique papers within each audit stage. Use curated `include`, `external` and `paired` tables for trends, performance declines, subgroup analyses and sensitivity analyses. Raw model output is not a substitute for these tables.

### Environment and data

Use **Python 3.13.3** for all modules. With that interpreter selected, create a virtual environment from the repository root and activate it before installing dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install -r requirements.txt
python -m pip check
```

For analysis alone, install `code/Analysis/requirements.txt`. Run `python code/Analysis/run_all.py --example --dpi 150 --out outputs/example` without API keys.

**The [example data](code/Analysis/example/README.md) are synthetic and for illustration only.** They cannot reproduce the study results. For your own analysis, follow the example file structure and column definitions, populate the tables with your real data, and use `--data /path/to/your_tables` instead of `--example`.

For model calls, supply the [approved prompts](prompts/README.md) in place of the script placeholders. Use [`.env.example`](code/.env.example) as a template for a private `.env` in the repository root. Never commit keys.

[Public information](public_information/README.md) includes the search strategies, the list of 2,515 included papers, sources for commercial AI internal validation benchmarks, the audit pool counts (`audit_pools.xlsx`), and human reference labels for both stages (600 and 457 papers). Run the [paper-level audit](code/Analysis/README.md#paper-level-audit) directly on `public_information/sensitivity_analysis`.

License: [MIT](LICENSE).

## 中文

本仓库提供眼科 AI 外部验证系统综述的代码、提示词和公开资料。

### 研究流程

1. **文献检索与去重。** 按[检索策略](public_information/searching_strategy.xlsx)检索 PubMed、Web of Science 和 Scopus，为每篇论文分配稳定编号。
2. **[标题与摘要筛选](code/Screen/README.md#中文)。** GPT-5.4 依次判断病种与 AI 相关性、研究设计、临床任务、原始图像或视频输入。人工抽查被排除的论文。
3. **[全文外部验证识别](code/external_validation_identification/README.md#中文)。** 将 PDF 转为 Markdown 和表格图片。GPT-5.4 与 Qwen2.5-VL-Max 各自独立完成三步判断，比较两者结论，对不一致或不明确的结果进行一轮辩论。
4. **人工复核与数据提取。** 复核阳性或不明确的论文，包括两模型一致判为阳性的论文；另抽查双阴性论文。结合完整比较表、辩论结果和人工结论确定最终纳入情况，按病种和评估匹配内外部验证指标。辩论结果只覆盖部分论文。
5. **[统计分析](code/Analysis/README.md#中文)。** 每个审计阶段按论文去重计数。使用人工整理的 `include`、`external` 和 `paired` 三张表分析时间趋势、性能下降、亚组及敏感性。模型原始输出不能直接替代分析表。

### 环境与数据

三个模块统一使用 **Python 3.13.3**。在仓库根目录选用该解释器，按上方命令创建、激活虚拟环境，确认版本后安装并检查依赖。

仅做统计分析时，可单独安装 `code/Analysis/requirements.txt`。运行 `python code/Analysis/run_all.py --example --dpi 150 --out outputs/example` 无需密钥。

**[示例数据](code/Analysis/example/README.md#中文)均为合成数据，仅用于演示。** 示例不能用于复现论文数值。实际分析时，请参照示例的目录结构和字段说明，用自己的真实数据准备表格，并将 `--example` 替换为 `--data /path/to/your_tables`。

调用模型前，按[提示词说明](prompts/README.md#中文)替换代码占位符。以 [`.env.example`](code/.env.example) 为模板，在仓库根目录配置私有 `.env`，禁止提交密钥。

[公开信息](public_information/README.md#中文)包括检索策略、2,515 篇纳入论文、商业 AI 内部验证基准来源、审计总体计数（`audit_pools.xlsx`）及两个阶段的人工金标准（600 篇和 457 篇）。[论文级审计](code/Analysis/README.md#论文级审计)可直接基于 `public_information/sensitivity_analysis` 运行复现。

许可协议：[MIT](LICENSE)。
