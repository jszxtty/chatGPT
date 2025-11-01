# OMNeT++ Result Visualiser

This repository contains a small command line utility that reads OMNeT++ `.sca`
and `.vec` result files, turns them into pandas `DataFrame` objects, and produces
publication-ready plots with Matplotlib. Use it to quickly inspect simulation
outcomes or to generate figures that can be embedded into reports.

## Features

- Parse OMNeT++ scalar (`.sca`) and vector (`.vec`) result files without any
  external tooling.
- Filter results by module path, statistic name, or vector identifier.
- Render bar charts for scalars and line/scatter/step plots for vectors.
- Save plots as PNG files or display them interactively.
- Print compact summaries with descriptive statistics when you only need a
  quick overview.

## Requirements

- Python 3.9+
- [pandas](https://pandas.pydata.org/)
- [Matplotlib](https://matplotlib.org/)

Install the dependencies with:

```bash
python3 -m pip install -r requirements.txt
```

或直接通过 `pip` 安装：

```bash
python3 -m pip install pandas matplotlib
```

## Quick start (快速上手)

1. **准备环境**：确保已经安装 Python 3.9 及以上版本，随后在项目根目录执行：

   ```bash
   python3 -m pip install -r requirements.txt
   ```

2. **执行脚本**：传入一个或多个 `.sca`/`.vec` 文件，或包含这些文件的目录。例如只查看标量结果并输出到 `results.png`：

   ```bash
   python3 analyzer/omnet_plotter.py results.sca --output results.png
   ```

3. **根据需要筛选/呈现数据**：

   - 查看某个模块下所有带有 `throughput` 关键字的指标：

     ```bash
     python3 analyzer/omnet_plotter.py run/ --filter-module "Router" --filter-name throughput --summary
     ```

     该命令不会生成图像，而是在终端打印统计摘要。

   - 绘制多个向量曲线（如 ID 为 3 和 5），保存到 `plots/` 目录：

     ```bash
     python3 analyzer/omnet_plotter.py simulations/ --vectors 3 5 --kind line --output plots/
     ```

4. **交互式查看**：在具有图形界面的环境中添加 `--show` 参数即可直接弹出 Matplotlib 窗口：

   ```bash
   python3 analyzer/omnet_plotter.py results.vec --show
   ```

如需了解所有可用选项，可执行 `python3 analyzer/omnet_plotter.py --help` 查看详细说明。

## Usage

```bash
python3 analyzer/omnet_plotter.py <path> [<path> ...] [options]
```

Each `<path>` can either be a `.sca`/`.vec` file or a directory. When a
directory is supplied, the script searches it recursively for result files.

### Common options

| Option | Description |
| ------ | ----------- |
| `--filter-module REGEX` | Only keep records whose module path matches the regular expression. |
| `--filter-name REGEX` | Only keep records whose statistic/vector name matches the regular expression. |
| `--vectors ID [ID ...]` | Restrict vector plots to the specified vector identifiers. |
| `--kind {line,scatter,step}` | Choose how vector samples are drawn (default: `line`). |
| `--color HEX` | Bar colour for scalar plots (default: `#4472C4`). |
| `--output PATH` | Output file or directory for the generated figures. When multiple inputs are provided this should be a directory. |
| `--dpi DPI` | Resolution for saved figures (default: `120`). |
| `--show` | Display the Matplotlib window instead of saving the figure. |
| `--summary` | Print a textual summary instead of creating a plot. |

### Examples

Create a bar chart for all scalar results in `results.sca` and save it as
`results.png`:

```bash
python3 analyzer/omnet_plotter.py results.sca --output results.png
```

Plot the vectors with IDs `2` and `4` from a directory of simulation runs and
store the generated charts inside the `plots/` folder:

```bash
python3 analyzer/omnet_plotter.py simulations/run1 --vectors 2 4 --output plots/
```

Get a quick overview of all statistics whose name contains `throughput`:

```bash
python3 analyzer/omnet_plotter.py results --filter-name throughput --summary
```

## Development

Run the script with the `--help` flag to see all available options:

```bash
python3 analyzer/omnet_plotter.py --help
```

Pull requests and issue reports are welcome. Feel free to adapt the tool to fit
your workflow.
