# WXFY · 文献翻译

把 PDF、扫描件或 DOCX 论文译成中文，生成可编辑的 **Markdown** 和适合阅读的 **单栏 PDF**。正文第一次提到「图 3」时，读者就能在附近看到原图和中文图注，不必翻到文末找图。

![导入原文 → 提取图文 → 翻译排版 → 核对插图 → 归档交付](docs/pipeline.drawio.png)

[快速安装](#快速安装) · [使用示例](#使用示例) · [查看输出](#输出文件) · [可编辑流程图](docs/pipeline.drawio)

WXFY 是给 Codex 和 Claude Code 使用的技能。翻译由当前会话的模型完成，本地脚本负责提取图文、分稿、排版和检查。可以翻译单篇、整批文献，也可以只译摘要。

## 快速安装

准备 Git 和 Python（已在 Windows 11、Python 3.13 上验证）。导出 PDF 还需要 [Pandoc](https://pandoc.org/installing.html) 3.0 或更高版本，以及 Chrome、Edge 或 Chromium。无需安装 Microsoft Word。

### 1. 选择一个客户端

在终端执行对应的一组命令。以下命令适用于 PowerShell 和 Bash，后续步骤在同一个终端中执行。

**Codex**

```sh
git clone https://github.com/obenic/wxfy.git "$HOME/.agents/skills/wxfy"
cd "$HOME/.agents/skills/wxfy"
```

**Claude Code**

```sh
git clone https://github.com/obenic/wxfy.git "$HOME/.claude/skills/wxfy"
cd "$HOME/.claude/skills/wxfy"
```

### 2. 准备图文提取环境

以下两种方式至少需要一种。macOS 和 Linux 请将命令中的 `python` 换成 `python3`。

**本地 RapidOCR** 适合处理扫描件、核对子图标签，也适用于没有 Acrobat Pro 的电脑。下面的命令会下载依赖和识别模型，分别保存在 `ocr/.venv` 和 `ocr/models`。请在同意下载后执行。由助手代装或修复时，助手必须先征得你的同意。

```sh
python setup_ocr.py --install
python preflight.py --json
```

安装成功后，报告中的 `probes.ocr.ok` 应为 `true`。其他 Python 环境中的 OCR 不会被使用。

<details>
<summary>已有 Windows 版 Acrobat Pro，暂不安装 OCR</summary>

在当前 Python 环境中安装基础依赖和 Windows 接口：

```powershell
python -m pip install -r requirements.txt pywin32
python preflight.py --json
```

Acrobat Reader 不支持直接导出。只有 Acrobat Pro 可用时，可以直转并保留整图。若直转失败或需要识别分图标签，需先安装 RapidOCR。

</details>

自检报告中的 `exit` 为 `0` 表示至少一种提取方式可用。导出 PDF 前还要确认 `probes.pandoc.ok` 和 `probes.browser.ok` 都为 `true`。自检不会启动 Acrobat 或转换论文。

> **使用 Acrobat Pro 前请保存并关闭已打开的文档。** 两种方式都可用时，WXFY 默认先尝试 Acrobat。首次安装受信任脚本可能需要 Windows 管理员确认。导出时脚本会重启 Acrobat，临时关闭保护模式，结束后恢复原设置。若不希望使用这条路径，可在请求里明确写「不要使用 Acrobat」。

## 使用示例

安装后新开会话，在 Codex 输入 `$wxfy`，在 Claude Code 输入 `/wxfy`，然后写明文件路径和要求。使用 CCGUI 时也可以输入 `/wx` 选择 `/wxfy`。

**默认会移动原件。** 如果希望原件留在原处，可以像第一条例子那样直接说明。

```text
翻译当前目录的 paper.pdf，保留整图，原件留在原处。
把 articles 文件夹里的论文逐篇译成中文，统一术语，按篇归档。
接着上次的进度翻译，沿用已确认的分图选项。
只翻译 review.docx 的摘要，专业术语首次出现时附上英文。
```

长文按段落分稿，合并时检查缺段、重复、顺序和图片路径。中断后可沿用同一批任务记录，继续处理未完成的部分。

### 哪些步骤需要确认

| 情况 | 处理方式 |
| --- | --- |
| 已有 DOCX 或 Acrobat 直转成功 | 直接检查正文、插图和图注，无需确认转换效果。 |
| OCR 重建了 Word 文档 | 先查看识别预览，明确确认后才继续。请留意双栏顺序、公式、上下标和符号。 |
| 一张图包含多个子图 | 每批询问一次。可保留整图，或切分并核对各子图的标签和边界。**180 秒未选择就保留整图并继续**，续跑不重新计时。 |

180 秒的默认选择只适用于分图。安装 OCR 和采用识别结果都需要明确同意。即使保留整图，也会核对图号、顺序、图注和所在章节。译文重新排版后，页码可能与原文不同。

## 输出文件

默认在原件所在目录下，以论文的中文题目新建文件夹。两份译文核对通过后，再将原件移入，保留原文件名。可以在请求中另行指定归档位置。遇到已有同名文件夹时，WXFY 会先核对并询问，不会直接覆盖。

例如，原文件名为 `paper.pdf`，论文题目为 *Light Emission in Crystals*：

```text
晶体中的光发射/
├── paper.pdf
├── Light Emission in Crystals 中文翻译.md
└── Light Emission in Crystals 中文翻译.pdf
```

两份译文都内嵌图片，默认不另存图集。图注译成中文，图内标注保留原样。转换生成的 Word 文档仅供处理和核对；如果你提供的原件就是 DOCX，则归档该原件。

## 常见问题

- **自检没有通过。** `exit: 1` 表示缺少 PyMuPDF，请检查基础依赖；`exit: 4` 表示两种提取方式都不可用。按上面的安装步骤补齐环境后再运行自检。
- **图号对不上。** 一页可能有多张图，一张图也可能跨页。请对照原文检查是否缺图、图注是否混入正文，以及补充图是否误作主图。子图边界不清时建议保留整图。
- **哪些内容需要人工复核？** 重点检查专业术语、数值、单位、公式和结论。图文检查可以发现漏图或错位，不能判断译文是否准确。参考文献、致谢和声明默认保留原文。

完整操作步骤见 [SKILL.md](SKILL.md)。项目按现状提供，不承诺持续维护或处理 Issue。代码采用 [MIT 许可](LICENSE)。公开分享译文前，请核对原文的许可条款。
