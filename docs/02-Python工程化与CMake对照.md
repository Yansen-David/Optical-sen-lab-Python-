# Python 工程化：`pyproject.toml` 与 CMakeLists.txt 的对照

## 0. 一句话结论

**有，而且这个工程里已经放了：`pyproject.toml` 就是 Python 项目事实上的 `CMakeLists.txt`。**
但它不是"一一对应"的翻译——Python 没有编译期，构建产物是 wheel/sdist 而不是 `.exe/.dll`，
所以"找依赖、定目标、装产物、跑测试"这些事的**表达方式**和 CMake 不同。

---

## 1. `pyproject.toml` 到底是什么

它是 [PEP 518](https://peps.python.org/pep-0518/) / [PEP 621](https://peps.python.org/pep-0621/)
定义的标准工程描述文件。一个文件里同时声明：

| 区块 | 作用 | CMake 里最接近的东西 |
|---|---|---|
| `[build-system]` | 用哪个构建后端、需要哪些构建期依赖 | `cmake_minimum_required` + `find_package` + toolchain |
| `[project]` | 包名、版本、描述、Python 版本、依赖 | `project()` + `add_library` + `target_link_libraries` |
| `[project.optional-dependencies]` | 可选功能组（如 `dev`） | `option()` + 条件 `target_link_libraries` |
| `[project.scripts]` | 安装后生成的可执行命令 | `add_executable` |
| `[tool.setuptools]` | 源码在哪个目录、如何发现包 | `add_subdirectory` + `target_include_directories` |
| `[tool.pytest.ini_options]` | 测试发现与参数 | `enable_testing()` + `add_test` |
| `[tool.ruff]` | 静态检查与格式规则 | `target_compile_options(-Wall -Wextra)` + clang-format |

---

## 2. CMake ↔ Python 对照总表

| 概念 | C/C++（CMake） | Python（本工程） | 说明 |
|---|---|---|---|
| 工程声明 | `CMakeLists.txt` | `pyproject.toml` | 都要有，且都在仓库根目录 |
| 最低工具链 | `cmake_minimum_required(VERSION 3.20)` | `requires-python = ">=3.10"` | Python 3.10 才支持 `X \| None` 和 `slots=True` |
| 构建期依赖 | `find_package(Python3)` | `[build-system].requires` | 装包时临时下载，不进运行时 |
| 运行时依赖 | `target_link_libraries(app PRIVATE fmt)` | `[project].dependencies = ["numpy", ...]` | 由 pip 解析版本 |
| 可选依赖 | `option(WITH_TEST ...)` | `[project.optional-dependencies].dev` | `pip install -e ".[dev]"` |
| 库目标 | `add_library(optical_lab ...)` | `src/optical_lab/` 包目录 | 一个 Python 包 ≈ 一个库目标 |
| 可执行目标 | `add_executable(optical-lab main.cpp)` | `[project.scripts] optical-lab = "..."` | 安装后生成同名命令 |
| 源码根 | `target_include_directories(... include/)` | `package-dir = {"" = "src"}` | 本工程用 `src` 布局 |
| 子目录 | `add_subdirectory(domain)` | 子包 + `__init__.py` | 目录即命名空间，不需要额外声明 |
| 构建目录 | `cmake -S . -B build` | `python -m venv .venv` | 都是"把工程环境隔离出来" |
| 编译/构建 | `cmake --build build` | `pip install -e .` | Python 无编译步骤，见第 3 节 |
| 安装 | `cmake --install build --prefix ...` | `pip install` 到 site-packages | wheel 自动决定装什么 |
| 测试 | `enable_testing()` + `add_test(...)` | `pytest`（`tests/test_*.py` 自动发现） | 都支持过滤、详细输出 |
| 测试预设 | CTest 的 `CTestTestfile.cmake` | `[tool.pytest.ini_options]` | |
| 构建预设 | `CMakePresets.json` | `.vscode/launch.json` + `tasks.json` | 把常用命令固化下来 |
| 编译选项 | `-O2 -Wall -Werror` | 无（解释执行） | 用 ruff / pyright 做静态检查 |
| Debug / Release | `CMAKE_BUILD_TYPE` | 无 | 只有"带不带调试信息跑"，用 `--traceback` |
| 依赖锁定 | Conan / vcpkg 的 lock 文件 | `uv.lock` / `requirements.txt` | 可选；本工程暂未引入 |
| 打包分发 | CPack / NSIS | `python -m build` → wheel + sdist | |
| 生成物目录 | `build/`、`install/` | `dist/`、`build/`、`*.egg-info/` | 都已在 `.gitignore` 里 |

---

## 3. 为什么 Python 没有"编译"这一步

| 阶段 | C++ | Python |
|---|---|---|
| 源代码 | `.cpp/.h` | `.py` |
| 编译 | 必须，产出 `.o/.obj` | 隐式：首次 import 时生成 `__pycache__/*.pyc`（可删，自动重建） |
| 链接 | 必须，产出 `.exe/.dll/.so` | 不需要；`import` 在运行时按路径找模块 |
| 分发包 | 二进制或源码 | wheel（含 .py，可能含二进制扩展）或 sdist |
| "构建"命令 | `cmake --build` | `python -m build`（仅打 wheel 时需要） |
| 日常开发 | 改代码 → 重编译 → 运行 | 改代码 → 直接运行 |

所以 `pyproject.toml` 里没有"源文件列表"这种字段：**包里的 `.py` 文件就是源码，目录就是目标。**
`[tool.setuptools.packages.find]` 只告诉打包工具"去 `src/` 下找包"，不需要逐个列文件。

> 例外：如果以后用 Cython / pybind11 写 C 扩展，才会真的需要 `CMakeLists.txt`，
> 并通过 `scikit-build-core` 把它接进 `pyproject.toml` 的 `[build-system]`。
> 纯 Python 项目不需要。

---

## 4. 本工程的常用命令（PowerShell）

```powershell
cd "C:\path\to\optical_lab"   # 换成你 clone 下来的项目根目录

# 1) 建虚拟环境（≈ 为工程单独准备一套 toolchain）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2) 可编辑安装（≈ cmake -S . -B build && cmake --build build）
python -m pip install -U pip
python -m pip install -e ".[dev]"

# 3) 运行
optical-lab --list
python -m optical_lab

# 4) 测试与静态检查
pytest
ruff check .
ruff format .
```

如果 PowerShell 报"无法加载文件……因为在此系统上禁止运行脚本"：

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 可编辑安装（`-e`）到底做了什么

`pip install -e .` 会在 site-packages 里放一个指向 `src/` 的链接/寻址文件，
于是 `import optical_lab` 永远读到你正在改的源码，**不用每次重装**。
它相当于 CMake 的 out-of-source build：源码目录不动，构建系统知道去哪找。

---

## 5. `.vscode/` 三件套 = CMakePresets + CTest + 工具链

| 文件 | 作用 | CMake 类比 |
|---|---|---|
| `settings.json` | 指定解释器、`src` 路径、pytest、保存时格式化 | toolchain + 编辑器统一配置 |
| `launch.json` | F5 启动菜单/当前文件，带 `PYTHONPATH` 与集成终端 | `CMakePresets.json` 的 configure/build 预设 |
| `tasks.json` | 一键"安装/测试/检查/列出实验" | `add_custom_target(...)` |

注意：`launch.json` 里用 `"console": "integratedTerminal"`，因为程序有 `input()`；
调试控制台不接受键盘输入，这是从 VS 迁到 VS Code 时最容易踩的坑之一。

---

## 6. 从 Visual Studio 工程文件迁移的对照

| VS 里的东西 | 本项目里的替代 | 说明 |
|---|---|---|
| `*.slnx`（解决方案） | 单个 `pyproject.toml`（或 `.code-workspace` 多根） | 只有一个包时不需要解决方案 |
| `*.pyproj` + `StartupFile` | `[project.scripts]` + `.vscode/launch.json` | 启动入口从"设一个文件"变成"注册一个命令" |
| `*.pyproj` 的 `<Compile Include="...">` | `[tool.setuptools.packages.find]` | 自动发现，不逐个列文件 |
| `<WorkingDirectory>` | `launch.json` 的 `"cwd"` | |
| `<SearchPath>` | `python.analysis.extraPaths` | 让 Pylance 找到 `src` |
| Debug / Release 配置 | 无 | Python 没有构建配置；用环境变量/命令行开关区分行为 |
| `Microsoft.PythonTools.targets` | VS Code Python 扩展 | |
| 输出目录 `OutputPath` | `dist/`（wheel）/ `output/`（图片） | 两者别混 |

---

## 7. 常见误解

| 误解 | 事实 |
|---|---|
| "`requirements.txt` 就是 CMakeLists" | 它只是依赖清单，不含构建后端、入口、包发现、工具配置；`pyproject.toml` 才是工程声明 |
| "`setup.py` 是 CMakeLists" | 它是旧式构建脚本；现代项目把元数据放 `pyproject.toml`，`setup.py` 只在特殊场景保留 |
| "Python 不需要工程文件，能跑就行" | 单文件能跑，但依赖、入口、测试、检查、打包都会退回手工，正是"屎山"的起点 |
| "`pip install` 等于编译" | 安装纯 Python 包不编译；只有带 C 扩展的包在本机没有 wheel 时才现场编译 |
| "虚拟环境等于 build 目录" | 虚拟环境是隔离的运行时 + 依赖；构建产物在 `dist/`/`build/` |

---

## 8. 其他可选工具（现在不必上，知道有就行）

| 需求 | 工具 | 与 CMake 世界的类比 |
|---|---|---|
| 更快的依赖安装与锁文件 | `uv` | vcpkg + 超快包管理器 |
| 依赖与打包一体 | `poetry` / `pdm` | 自带 lock 的 CMake+Conan |
| 多 Python 版本矩阵测试 | `tox` / `nox` | CTest 的多配置矩阵 |
| 提交前自动检查 | `pre-commit` | git hook + clang-format |
| 打独立 exe | `PyInstaller` / `Nuitka` | CPack / 静态链接 |
| C 扩展构建 | `scikit-build-core` + `CMakeLists.txt` | 这才是真正的 CMake 场景 |

---

## 9. 本工程的选择与理由

- **setuptools 而不是 poetry**：零额外概念，`pyproject.toml` 通用性最好，课程作业足够。
- **src 布局**：逼着代码通过"安装后的包"被 import，避免"在当前目录能跑、换个目录就崩"。
- **pytest 而不是 unittest**：断言直接写 `assert`，失败信息更友好，生态更常用。
- **ruff 而不是 flake8 + isort + black**：一个工具同时做检查和格式化，配置只写一处。
- **不引入 `requirements.txt`**：依赖已经写在 `pyproject.toml`，两处维护必然不同步。
