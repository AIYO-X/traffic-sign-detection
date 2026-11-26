# 基于 YOLO11 的交通信号标识视觉检测系统

完整覆盖数据集构建、模型训练、实验对比、场景评估与可交互 Web 系统。类别扩充与精度提升的架构设计见 `docs/精度提升与类别扩充-架构设计.md`。

> **Windows 独立可执行程序**：无需安装 Python/Node 即可双击运行，详见 `PACKAGING.md`。
> 双击 `build_exe.bat` 一键打包；产物在 `dist/TrafficSignDetector/TrafficSignDetector.exe`。
>
> **实时监测**：系统已集成摄像头实时检测，开启后逐帧识别并显示检测框、帧率与异常告警。
>
> **界面结构**：精简为上下两个面板 ——「实时检测」（在线摄像头 / 离线文件）与「文件检测」（图片 / 视频分段切换）。图片与视频检测已合并为单一面板，共用上传区、结果列表与类别统计；通用组件样式统一由 `frontend/src/theme.css` 提供。

## 技术规格

- 检测类型：**目标检测**；识别目标：交通信号标识（含正常标识与 `blank_sign` / `error_sign`）
- 数据集：公开数据集二次整理 + 自主构造异常样本，labelimg 规范标注，YOLO 格式，共 27149 张（train 19004 / val 5430 / test 2715）
- 模型：**YOLO11**（`yolo11n.pt` / `yolo11s.pt`），完成训练/验证/推理
- 系统：FastAPI + Vue3 可交互 Web 应用，图片上传检测、视频检测、**摄像头实时监测（含离线模式）**、检测框/标签/置信度可视化、类别统计

## 实验结果

训练配置：`yolo11n` + `imgsz 320` + `batch 8` + SGD + 30 epoch + CPU（i5-12500H），数据集 27149 张（train 19004 / val 5430 / test 2715）。全程 19.4 小时。

### 真实数据 vs 合成数据

两个模型在**同一个 TT100K test 集（2715 张）**上评估，类别均为同样的 28 类：

| 模型 | mAP50 | mAP50-95 | Precision | Recall |
| --- | --- | --- | --- | --- |
| 合成数据训练 | 0.0003 | 0.0002 | 0.0023 | 0.0012 |
| **TT100K 真实数据训练** | **0.1054** | **0.0657** | **0.3099** | **0.1979** |

差距约 364 倍（mAP50）。更直观的是类别覆盖：18 个有标注的类别中，合成模型**没有一类** AP50 超过 1%，真实模型有 **15 类**超过 1%。合成图像的纹理与真实街景几乎没有交集，模型学到的是合成画面的特征而非标识本身的判别特征。

### 逐类 AP50（真实数据模型）

| 类别 | AP50 | 类别 | AP50 |
| --- | --- | --- | --- |
| roundabout | 0.524 | speed_limit_100 | 0.130 |
| warning_curve | 0.279 | speed_limit_30 | 0.095 |
| mandatory_direction | 0.171 | speed_limit_120 | 0.069 |
| prohibitory_no_entry | 0.168 | speed_limit_60 | 0.057 |
| other_sign | 0.155 | speed_limit_20 | 0.055 |

形状明确、尺寸较大的标识先被学好（环岛、弯道警告、禁止驶入）；细分限速类因为 320px 下外观高度相似，是最难的一组。`stop`、`blank_sign`、`error_sign` 三类 AP50 低于 1%：前者在 TT100K 中样本极少，后两者是构造类，真实街景中不存在对应视觉模式。

### 训练曲线

mAP50 从第 1 轮 1.22% 升至第 30 轮 10.27%，末段第 27–30 轮在 10.0%–10.3% 区间波动，已收敛。验证集 10.27% 与测试集 10.54% 基本持平，未见明显过拟合。

### 局限性

- **分辨率**：320px 是当前主要瓶颈，细分限速类（20/50/80）在低分辨率下难以区分，改用 640px 预计能显著改善这一组。
- **算力**：CPU 单机 30 轮已完成收敛，但绝对精度受训练预算限制；GPU + 更长训练可能再提升若干百分点。
- **道路元素类**：行人/车辆/自行车/斑马线/四态红绿灯（ID 20–27）在 TT100K 中无实例，本次训练未覆盖，需要 COCO 子集或 BDD100K 补标后才能评估。

## 项目结构

```
traffic-sign-detection/
├── dataset/
│   ├── prepare_dataset.py   # 公开数据集二次整理 -> YOLO 格式，构造异常样本
│   ├── validate_labels.py   # 标签校验（越界/空标签/非法类别/重复框/分布）
│   ├── LABELIMG_GUIDE.md    # labelimg 标注规范指南
│   └── README.md            # 数据集来源与处理说明
├── training/
│   ├── configs/data.yaml    # 数据集配置（28 类）
│   ├── train.py             # YOLO11 训练入口（可调 lr/batch/epochs/imgsz/optimizer）
│   ├── experiments.py       # 多组实验编排
│   ├── visualize_metrics.py # mAP/Precision/Recall/Loss 曲线可视化
│   └── evaluate_scenarios.py# 场景化评估 + 错误案例分析
├── backend/                 # FastAPI 三层架构（config/errors/logging/middleware + detection）
└── frontend/                # Vue3 检测与统计界面
    ├── src/theme.css        # 全局设计令牌 + 共享组件层（面板/按钮/上传区/结果）
    ├── src/App.vue          # 单列双面板布局
    └── src/components/
        ├── CameraDetector.vue  # 实时检测（在线摄像头 / 离线文件）
        ├── FileDetector.vue    # 文件检测（图片 / 视频）
        └── ClassStats.vue      # 类别数量统计
```

## 环境要求

- Python 3.10+，Node.js 18+；GPU 可选（CPU 可训练，较慢）
- 核心依赖：Ultralytics（支持 YOLO11）、FastAPI、Vue3

## 快速开始

### 1. 准备数据集（二次整理 + 自主构造）

```bash
cd dataset
python prepare_dataset.py --source tt100k --raw ./raw/tt100k --out ./yolo
python prepare_dataset.py --source gtsdb  --raw ./raw/gtsdb  --out ./yolo
python validate_labels.py --labels ./yolo/labels --num-classes 28
```

标注规范见 `dataset/LABELIMG_GUIDE.md`，数据来源与处理方式见 `dataset/README.md`。

### 2. YOLO11 训练与实验

```bash
cd ../training
pip install "ultralytics>=8.3.0"
python train.py --data configs/data.yaml --model yolo11n.pt --imgsz 640 \
  --epochs 50 --batch 16 --optimizer SGD --name e1_baseline
python train.py --data configs/data.yaml --model yolo11n.pt --imgsz 640 \
  --epochs 50 --batch 16 --lr0 0.001 --name e2_low_lr

# 一次跑完 5 组实验，或 --only e1_baseline e2_low_lr
python experiments.py

# 指标可视化（mAP/Precision/Recall/Loss）
python visualize_metrics.py --runs runs/detect --out reports/figures

# 场景化评估与错误案例分析
python evaluate_scenarios.py --weights runs/detect/e1_baseline/weights/best.pt \
  --scenarios-root ../dataset/yolo/scenarios --out reports
```

### 3. 启动后端

```bash
cd ../backend
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env：MODEL_PATH 指向选定的最优权重 best.pt
uvicorn app.main:app --reload --port 8000
```

验证：`curl http://localhost:8000/health` → `{"status":"ok"}`；`curl http://localhost:8000/ready` 查看模型是否就绪。
API 文档：`http://localhost:8000/docs`。

### 4. 启动前端

```bash
cd ../frontend
npm install
npm run dev
```

打开 `http://localhost:5173`：「文件检测」面板用顶部分段控件切换图片/视频后上传检测；「实时检测」面板可开启摄像头或切换离线文件。两者均展示检测框、类别标签、置信度与类别统计。布局为单列双面板，窄屏（≤600px）自动将面板头部改为纵向排列，无横向滚动。

## 核心接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 存活检查 |
| GET | `/ready` | YOLO11 模型就绪状态 |
| POST | `/api/v1/detections/image` | 图片检测 |
| POST | `/api/v1/detections/realtime` | 实时摄像头帧检测，返回 frame_id 与检测结果 |
| POST | `/api/v1/detections/video` | 视频异步检测，返回 task_id |
| GET | `/api/v1/detections/tasks/{task_id}` | 查询视频任务结果 |

## 空白 / 错误标识

`blank_sign`（ID 18）与 `error_sign`（ID 19）作为独立类别参与 YOLO11 训练与检测。后端返回中这两类 `is_warning = true`，前端以红色框和 ⚠ 高亮告警，并在类别统计面板中单独计数。

## 摄像头实时监测

主界面顶部的「实时检测」面板提供摄像头实时识别：

1. 选择分辨率（流畅 640×360 / 均衡 960×540 / 高清 1280×720）；
2. 点击「开启摄像头」，浏览器会请求摄像头权限（首次需允许）；
3. 系统自动逐帧抽帧检测，画面上实时叠加检测框、类别与置信度；
4. 面板显示帧率、推理耗时、目标数、告警数与累计帧数，检测到异常标识时闪烁提示；
5. 点击「停止检测」释放摄像头资源。

**实现说明**：摄像头由浏览器 `getUserMedia` 采集（权限由浏览器管理，exe 无需服务端访问摄像头设备），前端按帧间隔抽帧并串行发送，避免请求堆积；后端 `/api/v1/detections/realtime` 复用 YOLO11 推理。CPU 环境下帧率取决于模型推理速度，建议先用「流畅」分辨率体验。

> 摄像头访问要求安全上下文：`localhost` / `127.0.0.1` 可用；通过局域网 IP 访问时需配置 HTTPS，否则浏览器会禁止调用摄像头。

### 离线模式（无摄像头时可用）

「实时检测」面板顶部的模式切换器可在 **在线摄像头 / 离线文件** 之间切换：

| 项目 | 在线模式 | 离线模式 |
| --- | --- | --- |
| 启用条件 | 默认模式，需摄像头可用并经浏览器授权 | 用户主动切换；或摄像头启动失败时点击提示中的「切换到离线模式」 |
| 输入来源 | 摄像头实时画面 | 本地图片（单帧）或本地视频（逐帧） |
| 检测接口 | `/api/v1/detections/realtime` | 图片走 `/api/v1/detections/image`；视频帧走 `/api/v1/detections/realtime` |
| 检测流程 | 抓帧 → 推理 → 画框 → 统计 | 完全相同（视频帧共用同一循环），仅帧来源不同 |
| 帧率显示 | 实时 fps | 视频显示 fps；图片显示「单帧 / 本地」 |

**状态一致性**：切换模式、切换离线输入源、重新选择文件、停止检测时，都会统一清理摄像头流、定时器、检测结果、帧计数与告警状态，避免模式间状态串扰。

**摄像头不可用处理**：权限被拒、无设备、被占用、分辨率不支持等情况会给出具体中文提示，并提供「切换到离线模式」快捷入口，可直接用本地文件继续检测，无需摄像头。
