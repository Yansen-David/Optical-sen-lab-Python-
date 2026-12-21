# Optical Lab（光学实验室）

把原来两个 Visual Studio 单文件程序（双缝干涉、反射定律）拆成**分层、可测试、可扩展**的
Python 工程骨架。两份原始程序保持原样，没有修改、覆盖或搬移。

> 当前状态：**反射与双缝都已完整可运行**（实验桌 + 计算引擎 + 2D/3D 渲染 + 桌面界面）。
> 双缝支持可移动器材、数字输入与 2D 鼠标拖动，位置统一走 `Pose + MoveDevice`。

## 快速开始

```powershell
# 1) 建虚拟环境（给本工程一套独立的 Python 工具链）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2) 可编辑安装（相当于 CMake 的 configure + build）
python -m pip install -U pip
python -m pip install -e ".[dev]"

# 3) 查看/运行实验
optical-lab --list
python -m optical_lab
python -m optical_lab --gui                  # 统一实验台（默认反射）
python -m optical_lab --gui double-slit      # 统一实验台，进入双缝
python -m optical_lab --gui fringe-analysis  # 条纹图像分析页（AI 测量条纹间距）
python -m optical_lab double-slit            # 双缝终端路径

# 4) 测试与静态检查
pytest
ruff check .
```

> PowerShell 提示"禁止运行脚本"时，先执行一次：
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

> 数据目录：优先读环境变量 `OPTILAB_DATA`，未设置时默认当前用户桌面的
> `OptiLab_Data`；仓库不包含数据集和模型。下文用 `<DATA_ROOT>` 表示该目录。

## 目录结构

```text
.
├── pyproject.toml          # ★ Python 的"CMakeLists.txt"（元数据+依赖+入口+工具配置）
├── README.md
├── .editorconfig
├── .gitignore
├── .vscode/                # 运行/调试/测试配置（相当于 CMakePresets + CTest 面板）
├── docs/
│   ├── 01-业务逻辑划分.md          # 业务域拆分、数据流、源码行号对照、TODO 清单
│   ├── 02-Python工程化与CMake对照.md
│   ├── 03-目录结构与开发约定.md
│   └── 04-条纹分析任务定义.md
├── src/
│   └── optical_lab/        # 真正的产品代码（src 布局）
│       ├── config.py       # 全局默认值，集中管理"魔法数字"
│       ├── scene/          # 实验桌、Pose、Device、世界坐标
│       ├── rendering/      # 通用图元层：2D/3D backend，不认识具体实验
│       ├── analysis/       # 1D 条纹分析：信号、合成数据、传统基线（纯 numpy）
│       ├── domain/         # 领域层：纯物理/数学，禁止 import matplotlib
│       ├── application/    # 应用层：注册表、双缝 rig、MoveDevice、纯计算
│       └── presentation/   # 表现层：CLI / 终端交互 / matplotlib / 桌面界面
├── tools/                  # 数据审计、基线报告（不参与产品运行时）
└── tests/                  # pytest 用例（含待实现的"契约测试"）
```

## 分层规则（七条硬约束）

1. `domain` 只依赖标准库与 numpy，**不 import matplotlib**。
2. `application` 里不出现 `input()`、`print()`、`plt.*`，只负责"先做什么、后做什么"。
3. `presentation` 里不出现物理公式，只负责"怎么问、怎么画"。
4. 依赖只能 `presentation → application → domain` 单向流动。
5. `scene` 只放世界数据（实验桌、Pose、Device），不含物理、渲染或界面。
6. `rendering` 只认识 `RenderScene` / 图元 / 实验桌，不认识"反射"或"双缝"。
7. 器材位置只能通过 `MoveDevice` 修改，UI 变量不能作为位置的事实来源。

## 给 GUI 用的计算入口

```python
from optical_lab.application.reflection_engine import compute_reflection, compute_reflection_3d

scene = compute_reflection(30.0)   # 0 ≤ 30 < 90
scene.result.reflected_deg         # 30.0
scene.incident_ray.start, scene.incident_ray.end
scene.mirror.start, scene.mirror.end

scene3 = compute_reflection_3d(30.0, azimuth_deg=35.0)
scene3.mirror_corners              # 镜面四角（3D）
scene3.incident_ray.start          # (x, y, z)
```

引擎不依赖终端和 matplotlib，GUI 的滑块每次变化直接调用即可，不需要重新实现任何物理公式。

## 统一实验台（反射 / 双缝，2D / 3D）

![统一实验台](docs/images/reflection_gui_3d.png)

```powershell
python -m optical_lab --gui
```

- 右上角 **「☰ 菜单」** 从右侧滑出实验列表，可在 **反射定律 / 双缝干涉 / 条纹分析** 之间切换（列表下方留了「登录（待开发）」入口）；再点一次图标或右上角 ✕ 收回；
- 右上角 **「⛭ 实验数据」** 从右侧滑出当前实验的参数面板；面板可滚动，画布占满窗口；
- 两个抽屉不会同时打开，切实验时菜单自动收回；
- 三个实验共用同一个窗口、状态栏、保存和重置；
- 启动时默认反射；加 `double-slit` 则直接进入双缝：

```powershell
python -m optical_lab --gui double-slit
```

### 反射页

- 「⛭ 实验数据」抽屉里用滑杆调入射角、光线长度、镜面半高；
- 2D / 3D 切换，3D 下还有方位角滑杆；
- 底部实时显示入射角、反射角与两条光线的方向向量；
- 保存 PNG / PDF / SVG。

### 双缝页

![统一实验台 · 双缝](docs/images/double_slit_gui_2d.png)

- 波长、缝距、预设（标准 / 近距 / 红光）；
- 光源、双缝板、光屏的 x/z 数字输入；
- **2D 画布里可直接拖动器材**，每次移动都走 `MoveDevice`；
- 位置变化后自动重算光程差与光屏条纹；
- 2D / 3D 切换，3D 下同一张纹理贴到光屏；
- 保存 PNG / PDF / SVG。

## 已经可用的部分

| 能力 | 位置 | 状态 |
|---|---|---|
| 长度单位与 SI 换算 | `domain/units.py` | ✅ |
| 角度/弧度转换 | `domain/angles.py` | ✅ |
| 参数与结果的 dataclass（构造即校验） | `domain/models.py` | ✅ |
| 终端输入、单位菜单、物理防呆 | `presentation/console.py` | ✅ |
| 中文字体回退与全局样式 | `presentation/plotting/style.py` | ✅ |
| 实验注册表 | `application/registry.py` | ✅ |
| 命令行入口 / 菜单 / 错误提示 | `presentation/cli.py`、`cli_experiments.py` | ✅ |
| 统一实验台（菜单抽屉切实验 + 数据抽屉调参数） | `presentation/gui/lab_app.py` | ✅ |
| 共享窗口壳 | `presentation/gui/shell.py` | ✅ |
| 反射定律、方向向量、光路几何 | `domain/reflection/` | ✅ |
| 反射计算引擎（GUI/CLI 共用） | `application/reflection_engine.py` | ✅ |
| 通用图元渲染层（2D/3D） | `rendering/` | ✅ |
| 反射光路图（matplotlib 2D） | `presentation/plotting/ray.py` | ✅ |
| 反射 3D 光路（mplot3d） | `presentation/plotting/ray3d.py` | ✅ |
| 反射页面 | `presentation/gui/reflection_app.py` | ✅ |
| 实验桌 / 世界坐标（桌面 y=0、光轴高度） | `scene/world.py` | ✅ |
| 器材位姿 `Pose` / `Device` / `MoveDevice` | `scene/` + `application/move_device.py` | ✅ |
| 双缝远场光强公式 | `domain/interference.py` | ✅ |
| 可移动双缝几何 + 二维光屏采样 | `domain/interference.py` | ✅ |
| 双缝装置 rig（光源/缝板/光屏 → 几何） | `application/double_slit_rig.py` | ✅ |
| 通用光屏纹理 `ScreenTexture` | `rendering/` | ✅ |
| 双缝 2D/3D 图（光路 + 光屏纹理） | `presentation/plotting/fringe.py` | ✅ |
| 双缝页面（参数/位置/拖动/2D/3D） | `presentation/gui/double_slit_app.py` | ✅ |
| 器材预设 / 增删原语 | `application/presets.py`、`assembly.py` | ✅ |
| 1D 条纹间距基线（peaks / 自相关 / FFT） | `analysis/signal.py`、`baseline.py` | ✅ |
| 合成条纹数据生成器 | `analysis/synthetic.py` | ✅ |
| 真实扫描 CSV 读取与指标 | `analysis/io.py`、`baseline.py` | ✅ |
| 第 5 步 CNN 热力图回归 | `analysis/cnn.py`、`tools/run_cnn.py` | ✅ |
| 条纹推理入口（CNN 失败自动回退自相关） | `analysis/inference.py` | ✅ |
| 条纹图像分析页（打开图片 → 量间距） | `presentation/gui/fringe_analysis_app.py` | ✅ |

## 双缝 2D / 3D

![双缝 2D 光路与光屏](docs/images/double_slit_2d.png)

![双缝 3D 光路](docs/images/double_slit_3d.png)

- 2D：光路示意 + 右下角光屏纹理；
- 3D：把同一张纹理贴到光屏四边形；
- 光路是示意布局，标题里的 λ / d / L 才是真实物理参数；
- 反射和双缝现在共用同一个 `rendering` 层。

## 条纹分析（第 2–4 步，已验证）

目标不是“让模型看图片猜参数”，而是先从图片/扫描里提取 1D 强度剖面，
估计相邻亮纹间距 `Δy`；已知 `λ`、`L` 时再反推缝距 `d = λL/Δy`。

- `analysis/synthetic.py`：600 个参数组 × 10 条 = 6000 条合成数据，按参数组切 70/15/15；
- `analysis/signal.py`：`peaks` / `autocorrelation` / `fft` 三个不训练基线；
- `analysis/io.py`：读取真实 `Micrometer + Voltage` 扫描 CSV；
- `tools/run_baseline.py`：导出指标 JSON、散点图、示例图。

当前合成 test split（900 条）结果：

| 方法 | MAE | MAPE | 5% 内 |
|---|---:|---:|---:|
| peaks | 0.5069 mm | 18.35% | 57.11% |
| autocorrelation | 0.0220 mm | 1.234% | 98.33% |
| fft | 0.0358 mm | 1.761% | 99.22% |

FFT 的自适应去基线已修复两类误判：宽条纹不能被当成背景减掉，
窄条纹也不能让单缝 sinc² 包络压过载波。真实 `double slit.tif` 现在给出约 49.6 px。
真实扫描 `14slit.csv` / `18slit.csv`
给出约 0.90 / 0.71 mm，与文件名推断的 0.9 / 0.7 mm 一致；自相关给出 0.879 / 0.696 mm。
这两个 mm 值仍是推断标签，不是 Zenodo 官方标注，只能算一致性检查。

> 审计说明：FFT 的去基线窗口是在开发过程中选的，上表 1.76% 应标为“开发测试”，
> 不是无偏留出成绩；同配置验证集为 1.52%，按验证集选择窗口时 test 会变差。
> 对外汇报以 **autocorrelation 的 1.23%** 为主基线。

已另建一份**封存测试集** `sealed_test.npz`：90 个参数组 × 10 条 = 900 条，新种子，
与旧数据无参数组重叠，SHA256 已记录在 `sealed_test.lock.json`。它不参与调参和开发，
只在 CNN 冻结后开封一次；规则见 [封存测试集协议](docs/05-封存测试集协议.md)。
**封存集已在模型冻结后开封一次（2026-12-03）**，最终成绩见下表。

**第 5 步（CNN）已完成**：双通道输入（归一化剖面 + 归一化自相关）→
5 层膨胀 1D 卷积 → 单通道热力图（在真实间距处放高斯峰，MSE 训练），
推理取峰值 + 抛物线插值。三版实验与最终指标见
[条纹分析任务定义](docs/04-条纹分析任务定义.md) 5.3。

封存测试集最终成绩（唯一一次、900 条）：

| 方法 | MAE | MAPE | 5% 内 |
|---|---:|---:|---:|
| peaks | 0.4651 mm | 16.67% | 62.78% |
| autocorrelation | 0.0200 mm | 0.92% | 99.78% |
| fft | 0.0296 mm | 1.10% | 99.11% |
| **cnn** | **0.0108 mm** | **0.52%** | **100.00%** |

复现：装可选依赖 `pip install -e ".[ai]"`（或从 PyTorch CPU 源装
`torch==2.15.0+cpu`）后运行 `python tools/run_cnn.py` 与
`python tools/evaluate_sealed_test.py --model "<DATA_ROOT>\audit\cnn\cnn_model.pt"`。

### 条纹分析页（第 6 步 GUI）

![条纹分析页](docs/images/fringe_analysis_gui.png)

统一实验台右上角「☰ 菜单」选「条纹分析」，或直接
`python -m optical_lab --gui fringe-analysis`：

- 打开条纹照片（png / jpg / tif / bmp）后自动分析；
- 上图显示原图，黄色虚线框是取平均的中央横带；下图是 1D 剖面，
  红点 = 检出的亮纹峰，蓝箭头 = 量出来的间距；
- 优先用 CNN（`audit/cnn/cnn_model.pt`），模型位置先看环境变量
  `OPTILAB_DATA`，没设置就自动去桌面的 `OptiLab_Data` 找；
  没装 PyTorch 或找不到模型时自动退回自相关基线；
- 没有周期性条纹的图（单缝、圆孔等）直接报“未检出条纹”，
  不会硬给数字；CNN 结果和峰位/自相关差太多时自动退回传统方法，
  原因都会写进结果卡；
- 真实照片大多没有 mm/px 标定，只报像素间距；在「⛭ 实验数据」抽屉的「标定」里填
  “每像素多少毫米”（照片带标尺时才准）后才会换算成毫米。

### 自己检查第 4 步

双击 [check_step4.cmd](tools/check_step4.cmd)，或在项目根运行：

```powershell
.\.venv\Scripts\python.exe tools\check_step4.py --open
```

它会**重新读取** `<DATA_ROOT>\synthetic\double_slit.npz`、真实 CSV 和 TIF，重新计算指标，
不依赖 `baseline_metrics.json` 里写死的数字；然后生成：

- `<DATA_ROOT>\audit\step4_verification.html`
- `step4_verification.json`
- `step4_verification.png`

报告里每项都是 `PASS / WARN / FAIL / INFO`；核心门槛是 `autocorrelation` 和 `fft`，
`peaks` 只做参考。看到 FAIL 再查说明列，不用读代码。

## 文档

- [业务逻辑划分](docs/01-业务逻辑划分.md) —— 先看这篇
- [Python 工程化与 CMake 对照](docs/02-Python工程化与CMake对照.md)
- [目录结构与开发约定](docs/03-目录结构与开发约定.md)
- [条纹分析任务定义](docs/04-条纹分析任务定义.md)
- [封存测试集协议](docs/05-封存测试集协议.md)

## 下一步

1. **第 5 步已完成**：CNN 热力图回归，封存集 MAPE 0.52%（超过自相关 0.92% 与 FFT 1.10%）。
2. **第 6 步已接 GUI**：条纹图像分析页可打开图片自动测量；剩下报告撰写与打包，等用户决定。
3. 角色槽位式器材菜单：光源 / 缝板 / 光屏可替换，而不是只有预设。
4. 器材保存/加载与更多预设。
5. 3D 拖动与更多器材类型（透镜、单缝、反射镜）。
6. 每完成一块就跑一次 `pytest`，保持“随时可运行”。
