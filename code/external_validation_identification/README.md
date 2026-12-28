# External Validation Identification: PDF-to-Markdown, Dual-Model Judgement, and Debate

[English](#english) | [中文](#中文)

## English

Use Python 3.13.3. From the repository root run `python -m pip install -r code/external_validation_identification/requirements.txt`. Replace the [prompt placeholders](../../prompts/README.md) before model calls.

This module determines whether full-text articles have external validation evidence.

## Workflow

1. Convert PDF articles to Markdown and export available table images.
2. Run GPT and Qwen separately through Step 1, Step 2, and Step 3. Each model produces one `external_validation` judgement.
3. Compare GPT and Qwen judgements.
4. If the judgements disagree, or if either judgement is unclear/empty/failed to parse, run one debate/adjudication round using both models' decisions and reasoning.
5. If GPT, Qwen, or the debate result is positive or unclear, route the article to manual review.

## Files

- `markdown_converter.py`: converts PDFs to Markdown and table images using Docling.
- `pdf_to_markdown.py`: standalone PDF conversion CLI.
- `external_validation_screen.py`: single-model Step 1/2/3 judgement CLI for GPT and Qwen.
- `compare_results.py`: compares GPT/Qwen judgement CSVs and routes disagreement/manual-review cases.
- `debate_judgement.py`: debates only inconsistent or unclear cases and exports the final judgement plus manual-review list.
- `model_defaults.py`: model defaults shared by initial assessment and debate.
- `../../prompts/external_prompts.xlsx`: approved prompt table for Step 1, Step 2, and Step 3.
- `json_utils.py`: parses JSON and expands datasets into CSV rows. One paper may span multiple rows.
- `requirements.txt`: dependencies.

## Input Format

`external_validation_screen.py` supports:

1. A single PDF file.
2. A folder containing PDF files.
3. A CSV/Excel file containing PDF paths. Supported path columns: `PDF_Path`, `pdf_path`, `PDF`, `pdf`, `file_path`, `FilePath`.
4. An existing Markdown article root with `--input-type markdown`.

Use the same paper identifiers for both models. Each converted PDF has its own directory containing Markdown, available table images and `table_images.json`:

```text
mkd_root\paper_id\paper_id.md
mkd_root\paper_id\table_1.png
mkd_root\paper_id\table_images.json
```

## Convert PDFs To Markdown

```powershell
cd code\external_validation_identification
python pdf_to_markdown.py --input ".\examples\pdfs" --output-root ".\outputs\mkd"
```

OCR is disabled by default. Enable it with:

```powershell
python pdf_to_markdown.py --input ".\examples\pdfs" --output-root ".\outputs\mkd" --ocr
```

## GPT-5.4 Step 1/2/3 Judgement

PDF input is converted to Markdown first:

```powershell
python external_validation_screen.py --input ".\examples\pdfs" --provider openai --model gpt-5.4 --task-name cataract --mkd-root ".\outputs\mkd" --output-dir ".\outputs"
```

Existing Markdown input:

```powershell
python external_validation_screen.py --input ".\outputs\mkd" --input-type markdown --provider openai --model gpt-5.4 --task-name cataract --output-dir ".\outputs"
```

The script reads `OPENAI_API_KEY` from the environment or from a repository-root `.env` file. Use [`.env.example`](../.env.example) as the template. Output:

```text
outputs\cataract_openai_judgement.jsonl
outputs\cataract_openai_judgement.csv
```

## Qwen2.5-VL-Max Step 1/2/3 Judgement

```powershell
python external_validation_screen.py --input ".\examples\pdfs" --provider qwen --model qwen2.5-vl-max --task-name cataract --mkd-root ".\outputs\mkd" --output-dir ".\outputs"
```

The script reads `QWEN_API_KEY` from the environment or from a repository-root `.env` file. Use [`.env.example`](../.env.example) as the template. Qwen Step 2 image input uses DashScope multimodal calls and temporary file upload.

Output:

```text
outputs\cataract_qwen_judgement.jsonl
outputs\cataract_qwen_judgement.csv
```

## Local Smoke Test

Validate PDF conversion, Markdown loading, image discovery, and output paths without API calls:

```powershell
python external_validation_screen.py --input ".\examples\one.pdf" --provider openai --model gpt-5.4 --task-name test_one --mkd-root ".\outputs\mkd" --limit 1 --dry-run
```

To skip Step 3 temporarily:

```powershell
python external_validation_screen.py --input ".\outputs\mkd" --input-type markdown --provider openai --task-name test_one --skip-judgement
```

## Compare GPT And Qwen Judgements

```powershell
python compare_results.py --left ".\outputs\cataract_openai_judgement.csv" --right ".\outputs\cataract_qwen_judgement.csv" --left-name GPT --right-name Qwen --output-dir ".\comparison_results"
```

Outputs:

- `*_comparison.csv`: all studies with side-by-side model decisions.
- `*_needs_debate.csv`: inconsistent or unclear studies.
- `*_manual_review.csv`: studies where either model is positive or unclear.

## Debate / Adjudication

By default, both `No/No` and `Yes/Yes` records skip debate. Keep the full comparison for manual review and sampling. One invocation calls one provider; use separate output directories for different providers.

Without `--model`, both initial assessment and debate use `gpt-5.4` for `--provider openai` and `qwen2.5-vl-max` for `--provider qwen`. An explicit `--model` overrides this default.

```powershell
python debate_judgement.py --left ".\outputs\cataract_openai_judgement.jsonl" --right ".\outputs\cataract_qwen_judgement.jsonl" --left-name GPT --right-name Qwen --task-name cataract --provider openai --model gpt-5.4 --source-dir ".\outputs\mkd" --output-dir ".\debate_results"
```

Outputs:

```text
debate_results\cataract_debate_judgement.jsonl
debate_results\cataract_debate_judgement.csv
debate_results\cataract_manual_review_after_debate.csv
```

`cataract_manual_review_after_debate.csv` includes only debated papers for which either initial judgement or the debate result was positive or unclear. Concordant positives still require manual review. Concordant negatives form the pool for audit sampling. Combine the full comparison, debate results and human decisions to prepare the final analysis tables.

## Prompt Handling

The script contains only prompt placeholders. Before production use, insert or connect the approved prompts from `../../prompts/external_prompts.xlsx`. Debate/adjudication prompt text is stored in `../../prompts/debate_prompts.xlsx`.

## Notes

- PDF conversion depends on `docling`.
- Qwen image input depends on `dashscope` and `requests`.
- Running this workflow calls model APIs and may incur cost.
- Consistent `external_validation=No` from GPT and Qwen does not enter debate or manual-review lists.

## 中文

### 安装与准备

使用 Python 3.13.3。从仓库根目录进入本模块，按下方命令安装。用[配置模板](../.env.example)在仓库根目录的 `.env` 设置 `OPENAI_API_KEY`、`QWEN_API_KEY`。调用模型前，按照[全文识别](../../prompts/external_prompts.xlsx)和[辩论](../../prompts/debate_prompts.xlsx)表格替换脚本中的提示词占位符。模型调用可能产生费用。

```powershell
cd code\external_validation_identification
python -m pip install -r requirements.txt
python pdf_to_markdown.py --input ".\examples\pdfs" --output-root ".\outputs\mkd"
```

`markdown_converter.py` 使用 Docling 将每篇 PDF 转为 Markdown 和可提取的表格图片，写入独立目录并生成 `table_images.json`。默认关闭 OCR，使用 `--ocr` 开启。`external_validation_screen.py` 也可直接读取单篇 PDF、PDF 目录、包含 PDF 路径的 CSV 或 Excel，或用 `--input-type markdown` 读取已转换的目录。路径列支持 `PDF_Path`、`pdf_path`、`PDF`、`pdf`、`file_path`、`FilePath`。不同模型应使用相同的论文编号。

### 两模型独立判断与比较

```powershell
python external_validation_screen.py --input ".\outputs\mkd" --input-type markdown --provider openai --model gpt-5.4 --task-name cataract --output-dir ".\outputs"
python external_validation_screen.py --input ".\outputs\mkd" --input-type markdown --provider qwen --model qwen2.5-vl-max --task-name cataract --output-dir ".\outputs"
python compare_results.py --left ".\outputs\cataract_openai_judgement.csv" --right ".\outputs\cataract_qwen_judgement.csv" --output-dir ".\comparison_results"
```

每个模型独立执行三步并输出 JSONL 和 CSV。`--dry-run` 仅检查本地输入和输出路径，不调用模型；`--skip-judgement` 跳过第三步。Qwen 的图片输入使用 DashScope 临时上传。`json_utils.py` 负责解析 JSON 和展开数据集，单篇论文可对应多行。

比较脚本按论文生成 `*_comparison.csv`（全部论文）、`*_needs_debate.csv`（不一致或不明确）及 `*_manual_review.csv`（任一模型阳性或不明确）。

### 辩论与人工复核

```powershell
python debate_judgement.py --left ".\outputs\cataract_openai_judgement.jsonl" --right ".\outputs\cataract_qwen_judgement.jsonl" --task-name cataract --provider openai --model gpt-5.4 --source-dir ".\outputs\mkd" --output-dir ".\debate_results"
```

辩论脚本读取两份初判 JSONL 和原文，默认仅处理不一致、空值、解析失败或不明确的结果。每次调用一个提供方；分别运行两个提供方时，请指定不同输出目录，避免覆盖。

初判和辩论共用 `model_defaults.py` 中的默认设置。未指定 `--model` 时，`--provider openai` 使用 `gpt-5.4`，`--provider qwen` 使用 `qwen2.5-vl-max`。显式指定 `--model` 时优先使用指定模型。

`*_debate_judgement.jsonl` 和 `*_debate_judgement.csv` 记录辩论结果。`*_manual_review_after_debate.csv` 仅覆盖进入辩论且任一初判或辩论结果阳性或不明确的论文。默认 `Yes/Yes` 和 `No/No` 均跳过辩论。前者仍须人工复核，后者构成双阴性抽查池。必须结合完整比较表、辩论结果和人工结论整理最终分析数据。



