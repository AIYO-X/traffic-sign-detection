# Windows 独立可执行程序打包说明

本文档说明如何将本项目封装为 Windows 上**双击即可运行、无需预装 Python/Node/依赖**的独立程序。

---

## 1. 打包方式

### 1.1 技术选型

| 项目 | 方案 | 说明 |
| --- | --- | --- |
| 打包工具 | **PyInstaller（onedir 单文件夹模式）** | 相比 onefile，启动快、不需每次解压 torch/ultralytics 大依赖，稳定可靠 |
| 后端 | FastAPI + uvicorn，由 `launcher.py` 启动 | exe 内嵌 Python 解释器与全部依赖 |
| 前端 | Vue3 构建产物 `frontend/dist` 作为数据文件打入 | exe 内置静态资源，由后端直接托管，无需 Node |
| 模型推理 | YOLO11（ultralytics + torch）作为隐式导入打入 | 无需用户安装 torch |
| 资源路径 | `sys._MEIPASS` 自动解析（见 `config.py`） | 源码/打包两种模式共用一套代码 |

### 1.2 打包产物结构

```
dist/TrafficSignDetector/
├── TrafficSignDetector.exe      <- 双击运行的主程序
├── _internal/                   <- Python 解释器、依赖库、torch/ultralytics
├── frontend/dist/               <- Vue3 前端构建产物（内置）
└── models/                      <- 模型权重目录
```

### 1.3 一键打包（Windows 图形操作）

直接双击 `build_exe.bat`，脚本会自动完成：
1. 安装 PyInstaller / ultralytics 依赖；
2. 安装前端依赖并 `npm run build`；
3. 调用 PyInstaller 按 `TrafficSignDetector.spec` 打包；
4. 输出可执行文件位置。

### 1.4 命令行打包

```bash
# 1) 后端依赖
pip install pyinstaller ultralytics==8.3.55

# 2) 前端构建产物
cd frontend && npm install && npm run build && cd ..

# 3) 执行打包
python build_exe.py
```

---

## 2. 可执行文件位置

```
traffic-sign-detection/dist/TrafficSignDetector/TrafficSignDetector.exe
```

**分发方式**：将整个 `dist/TrafficSignDetector/` 文件夹复制到目标 Windows 电脑（无需安装任何环境），双击其中的 `TrafficSignDetector.exe` 即可。

> 注意：必须保留整个文件夹（exe 依赖同目录的 `_internal/` 和 `frontend/`），不能只复制 exe 单独文件。

---

## 3. 运行行为

双击 exe 后：
1. 在控制台打印访问地址（默认 `http://127.0.0.1:8000`，端口被占用时自动顺延）；
2. 自动打开默认浏览器进入检测界面；
3. 关闭方式：按 `Ctrl+C` 或关闭控制台窗口。

程序启动时自检：
- `GET /health`：返回 `{"status":"ok"}` 即服务正常；
- `GET /ready`：返回模型就绪状态与当前使用的权重。

---

## 4. 关于模型权重（重要）

当前 exe **内置了 Ultralytics 官方 yolo11n.pt（COCO 80 类预训练权重）作为演示权重**，
放置在 `_internal/models/best.pt`。因此 exe 开箱即可演示完整的
"上传图片 → 检测 → 画框/标签/置信度 → 类别统计"流程（其中 `traffic light` 类别可体验信号灯检测）。

- **该权重不是本项目训练的交通标识模型**，检测结果中的类别为 COCO 通用类别，
  不含 `blank_sign` / `error_sign`。
- **替换为训练模型**：将自己训练的最优权重覆盖到
  `dist/TrafficSignDetector/_internal/models/best.pt` 后重启 exe 即可生效（无需重新打包）；
  或覆盖项目根目录 `models/best.pt` 后重新打包。详见 `models/README.txt`。

---

## 5. 验证清单

打包完成后建议逐项验证：

| 检查项 | 方法 | 预期 |
| --- | --- | --- |
| exe 可启动 | 双击 exe | 控制台打印地址，浏览器自动打开 |
| 前端可访问 | 浏览器访问根路径 | 显示检测系统界面 |
| 健康检查 | `curl http://127.0.0.1:8000/health` | `{"status":"ok"}` |
| 静态资源 | 访问 `/assets/*.js` | HTTP 200 |
| 检测接口 | 上传图片 | 有/无权重分别返回检测结果或 MODEL_NOT_READY |

---

## 6. 常见问题

**Q：打包体积很大（数百 MB）？**
A：YOLO11 依赖 torch，属正常现象。onedir 模式已避免重复解压，启动速度不受影响。

**Q：双击后浏览器没自动打开？**
A：手动访问控制台打印的地址即可。部分安全软件会拦截自动打开浏览器。

**Q：提示端口被占用？**
A：启动器会自动尝试 8001~8020 端口，以控制台打印的地址为准。

**Q：杀毒软件误报？**
A：PyInstaller 打包程序常被误报，添加信任即可；或从源码用 `python launcher.py` 运行。

**Q：打包后放到别的电脑启动报 `No module named 'matplotlib'` / `'pandas'`？**
A：`TrafficSignDetector.spec` 的 `excludes` 中**不能**排除 `matplotlib`、`pandas`、`scipy`，
因为 `ultralytics.utils` 在导入时会强制加载它们。若修改过 spec，请恢复这三项后重新打包。

**Q：应安装 CUDA 版还是 CPU 版 torch？**
A：本项目推荐使用 CPU 版（体积小、无需显卡），安装命令：
`pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`
