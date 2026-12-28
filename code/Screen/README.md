# Title and Abstract Screening

[English](#english) | [中文](#中文)

## English

Use Python 3.13.3. From the repository root, install with `python -m pip install -r code/Screen/requirements.txt`. Before model calls, replace the placeholders using [the screening prompts](../../prompts/screen_prompts.xlsx).

This module performs a four-step title/abstract screening workflow for ophthalmic AI literature review projects. The default model is `gpt-5.4`.

## Four-Step Screening Logic

1. `Response1`: determine whether the article matches the target disease area and uses an AI method.
2. `Response2`: exclude ineligible article types or study designs, such as reviews, meta-analyses, conference abstracts, animal studies, basic research, and secondary research.
3. `Response3`: determine whether the primary task is disease diagnosis, disease classification, prognosis prediction, or risk prediction. Excluded tasks include image quality assessment, segmentation-only tasks, quantitative measurement-only studies, isolated sign detection, treatment planning, surgical assistance, image generation, and dataset construction.
4. `Response4`: determine whether the study directly uses original medical images or videos as model input.

The script automatically stops later steps when an earlier step is negative:

- Step 1 `False`: skip Steps 2-4.
- Step 2 `False`: skip Steps 3-4.
- Step 3 `False`: skip Step 4.

## Files

- `title_abstract_screen.py`: main CLI for reading CSV/Excel files, running the four-step screen, and exporting CSV results.
- `../../prompts/screen_prompts.xlsx`: approved prompt table for this workflow.
- `screening_client.py`: optional OpenAI Batch API helper.
- `requirements.txt`: dependencies.

## Input Format

Input can be a single `.csv`, `.xlsx`, or `.xls` file, or a folder containing these files.

Required columns:

- Title: `Title`, `TITLE`, or `title`
- Abstract: `Abstract`, `ABSTRACT`, or `abstract`

The script skips records with an empty title or abstract. Keep a unique identifier for each paper so you can audit decisions later.

## Usage

```powershell
cd code\Screen
python title_abstract_screen.py --input ".\examples\papers.csv" --disease cataract
```

Specify an output directory:

```powershell
python title_abstract_screen.py --input ".\examples\papers.csv" --output-dir ".\outputs" --disease cataract
```

Use `--resume` to skip steps that already have a decision:

```powershell
python title_abstract_screen.py --input ".\outputs\papers_step1and2.csv" --disease cataract --resume
```

Default output suffix is `step3and4`. For example, `papers.csv` becomes `papersstep3and4.csv`.

Custom suffix:

```powershell
python title_abstract_screen.py --input ".\examples\papers.csv" --output-suffix "screened"
```

## Disease Keys

`--disease` supports:

- `cataract`
- `amd`
- `glaucoma`
- `drdme`
- `rop`
- `ocularsurface`
- `oculomics`

Use `--disease-text` to provide a custom disease description for Step 1.

## Step 4 Mode

`--step4-kind` supports:

- `video`: default; allows original medical images or video frames.
- `standard`: original medical images only.
- `anterior`: anterior-segment imaging, such as AS-OCT, UBM, slit-lamp photographs, anterior-segment photographs, or gonioscopy.

## Output Columns

The output CSV keeps all original columns and appends or updates:

- `Response1`, `Response1_decision`, `Response1_confidence`, `Response1_reason`
- `Response2`, `Response2_decision`, `Response2_confidence`, `Response2_reason`
- `Response3`, `Response3_decision`, `Response3_confidence`, `Response3_reason`
- `Disease_type`, `Main_task`
- `Response4`, `Response4_decision`, `Response4_confidence`, `Response4_reason`

## Not Included In This Stage

The title/abstract screen does not judge:

- non-English articles;
- full-text availability.

These criteria should be handled in later workflow stages or manually.

## API Key

The default model is `gpt-5.4`. The script reads `OPENAI_API_KEY` from the environment and also attempts to load `.env` from the repository root. Use [`.env.example`](../.env.example) as the template.

```powershell
python title_abstract_screen.py --input ".\examples\papers.csv" --model "gpt-5.4" --api-key-env "OPENAI_API_KEY"
```

## Dependencies

```powershell
python -m pip install -r requirements.txt
```

## Prompt Handling

The script contains only prompt placeholders. Before production use, insert or connect the approved prompts from `../../prompts/screen_prompts.xlsx`.

## Notes

- Running the script calls model APIs and may incur cost.
- This stage only uses titles and abstracts; it does not read full-text PDFs.
- If JSON parsing fails, the step records `parse_error` and stores the error in the reason column. Review these cases separately rather than counting them as negative decisions.

## 中文

### 安装和输入

使用 Python 3.13.3。从仓库根目录进入 `code/Screen`，执行下方命令。按[配置模板](../.env.example)在仓库根目录的 `.env` 设置 `OPENAI_API_KEY`。调用模型前，先根据[筛选提示词](../../prompts/screen_prompts.xlsx)替换代码占位符。默认模型为 `gpt-5.4`，实际调用可能产生费用。

```powershell
cd code\Screen
python -m pip install -r requirements.txt
python title_abstract_screen.py --input ".\examples\papers.csv" --output-dir ".\outputs" --disease cataract
```

`title_abstract_screen.py` 接受 `.csv`、`.xlsx`、`.xls` 文件或其所在目录。输入需包含标题列 `Title`、`TITLE` 或 `title`，以及摘要列 `Abstract`、`ABSTRACT` 或 `abstract`。标题或摘要为空时跳过。`screening_client.py` 提供可选的批处理辅助功能。

### 四步筛选

1. 判断是否涉及目标病种且使用 AI 方法。
2. 排除综述、荟萃分析、会议摘要、动物研究、基础研究及其他不符合条件的研究设计。
3. 判断主要任务是否为诊断、分类、预后或风险预测。排除仅做质量评估、分割、定量测量、单一体征检测、治疗规划、手术辅助、图像生成或数据集构建的研究。
4. 判断是否直接使用原始医学图像或视频。`--step4-kind video` 为默认模式，`standard` 仅允许图像，`anterior` 用于眼前节影像。

前一步未通过时不再执行后续步骤。本阶段不检查非英语文献或全文可获取性，也不读取 PDF。

### 参数和输出

`--disease` 支持 `cataract`、`amd`、`glaucoma`、`drdme`、`rop`、`ocularsurface`、`oculomics`；可用 `--disease-text` 自定义第一步的病种描述。`--resume` 跳过已有判断的步骤，`--output-suffix` 可更改默认后缀 `step3and4`。

输出 CSV 保留原始列，每步增加 `Response1` 至 `Response4` 及对应的 `_decision`、`_confidence`、`_reason` 列，第三步还记录 `Disease_type`、`Main_task`。解析失败标为 `parse_error`，请单独复核，不能直接计为阴性。按论文保留唯一编号以便后续审计。




