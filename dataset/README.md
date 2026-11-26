# 数据集准备说明

## 1. 获取公开数据集

| 数据集 | 下载地址 | 说明 |
| --- | --- | --- |
| TT100K | 官方 https://cg.cs.tsinghua.edu.cn/traffic-sign/ （19GB，海外较慢） | 清华交通标志数据集，解压到 `raw/tt100k/`，需包含 `annotations.json` 与图像文件 |
| TT100K（国内镜像，推荐） | ModelScope 魔搭 https://www.modelscope.cn/datasets/Genius-Society/tt100k | 去负样本版约 11.7GB，国内下载快（约 4MB/s）。含 `data/train.zip`(6.9GB) / `test.zip`(3.5GB) / `validation.zip`(1.2GB) / `annotations.json`(9.8MB)，解压后统一放入 `raw/tt100k/` |
| GTSDB | https://www.mvwt.de/index.php?id=55 | 德国交通标志检测基准，解压到 `raw/gtsdb/`，包含 `.ppm` 图像与 `gt.txt` 集中标注 |

> 受版权与使用条款限制，本仓库不包含原始数据，请按官方渠道自行获取。

### TT100K 魔搭镜像下载（命令行，无需网盘客户端）

```bash
mkdir -p raw/tt100k && cd raw/tt100k
curl -L -o annotations.json "https://www.modelscope.cn/datasets/Genius-Society/tt100k/resolve/master/data/annotations.json"
curl -L -o train.zip        "https://www.modelscope.cn/datasets/Genius-Society/tt100k/resolve/master/data/train.zip"
curl -L -o test.zip         "https://www.modelscope.cn/datasets/Genius-Society/tt100k/resolve/master/data/test.zip"
curl -L -o validation.zip   "https://www.modelscope.cn/datasets/Genius-Society/tt100k/resolve/master/data/validation.zip"
# 解压（图像按 train/ test/ other/ 子目录还原，annotations.json 的 path 字段会指向它们）
unzip -o train.zip && unzip -o test.zip && unzip -o validation.zip
```

> 魔搭镜像的图片文件通过 Git LFS 托管，直接用 `git clone` 需先安装 `git lfs`；
> 上述 `resolve/master/data/...` 直链可直接 `curl` 下载，无需 git lfs。

## 2. 类别体系（28 类）

类别 id 以 `training/configs/data.yaml`（与后端 `backend/app/detection/categories.py`）为唯一标准。

**交通标识（sign，id 0~19，20 类）：**

| id | 类别名 | 中文名 |
| --- | --- | --- |
| 0 | speed_limit_20 | 限速20标志 |
| 1 | speed_limit_30 | 限速30标志 |
| 2 | speed_limit_50 | 限速50标志 |
| 3 | speed_limit_60 | 限速60标志 |
| 4 | speed_limit_80 | 限速80标志 |
| 5 | speed_limit_100 | 限速100标志 |
| 6 | speed_limit_120 | 限速120标志 |
| 7 | prohibitory_no_entry | 禁止驶入标志 |
| 8 | prohibitory_no_parking | 禁止停车标志 |
| 9 | prohibitory_no_overtaking | 禁止超车标志 |
| 10 | warning_curve | 弯道/危险警告标志 |
| 11 | warning_pedestrian | 注意行人警告标志 |
| 12 | mandatory_direction | 指示方向标志 |
| 13 | pedestrian_crossing | 人行横道标志 |
| 14 | stop | 停车让行标志 |
| 15 | yield | 减速让行标志 |
| 16 | roundabout | 环岛标志 |
| 17 | other_sign | 其他标识 |
| 18 | blank_sign | 空白标识牌（告警） |
| 19 | error_sign | 异常标识牌（告警） |

**道路元素（road，id 20~27，8 类）：**

| id | 类别名 | 中文名 |
| --- | --- | --- |
| 20 | pedestrian | 行人 |
| 21 | vehicle | 车辆 |
| 22 | bicycle | 非机动车 |
| 23 | zebra_crossing | 斑马线 |
| 24 | traffic_light_red | 红灯 |
| 25 | traffic_light_green | 绿灯 |
| 26 | traffic_light_yellow | 黄灯 |
| 27 | traffic_light_off | 熄灭红绿灯 |

> 仅 `blank_sign`、`error_sign` 进入告警体系（`is_warning=True`）。

## 3. 转换与构造

```bash
python prepare_dataset.py --source tt100k --raw ./raw/tt100k --out ./yolo
python prepare_dataset.py --source gtsdb  --raw ./raw/gtsdb  --out ./yolo
```

脚本完成：
1. 原始标注 → 28 类类别映射（限速按具体档位细分，GTSDB 70km/h 并入 `speed_limit_80`，罕见限速值并入 `other_sign`）；
2. TT100K 的 221 类通过「精确映射 + 前缀兜底」归并到 28 类（`pl*`→限速、`pn/pne`→禁止驶入、`po`→禁止超车、`p10~12/26/27`→禁止停车、`w*`→警告、`i*/il*`→指示、`ph*/pw*/pm*`→other_sign），**不丢标**；
3. 构造 `blank_sign` / `error_sign` 样本（默认各最多 400 张）；
4. 按 7:2:1 划分 train / val / test；
5. 输出 YOLO 格式标签到 `yolo/labels/`，图像到 `yolo/images/`。

若只需转换公开集、不构造异常样本，加 `--no-anomaly`。

## 4. 道路元素标注来源（重要）

TT100K / GTSDB **不含**行人、车辆、非机动车、斑马线与红绿灯状态，`prepare_dataset.py` 不构造这些类别。请按以下来源补齐：

| 类别 | 推荐来源 | 说明 |
| --- | --- | --- |
| pedestrian / vehicle / bicycle | COCO 子集（person/car/truck/bus/bicycle/motorcycle） | 演示阶段可直接复用 `yolo11n.pt` 的 COCO 能力，后端经 `NAME_MAP=auto` 运行时重映射为项目类别 |
| zebra_crossing | BDD100K / Cityscapes 语义分割、或人工标注 | 无现成检测框，建议从语义分割 mask 转 bbox |
| traffic_light_red / green / yellow / off | 人工标注红绿灯状态 | COCO 仅有 generic `traffic light`，无红/绿/黄/熄灭状态区分 |

> 斑马线与红绿灯状态建议在数据就绪后单独补充标注；当前 28 类清单已为它们预留 id，无需改动类别体系。

## 5. 输出结构

```
yolo/
├── images/
│   ├── train/  val/  test/
└── labels/
    ├── train/  val/  test/
```

## 6. data.yaml

训练用的 `training/configs/data.yaml` 中的 `path` 需指向上述 `yolo/` 目录（相对路径以训练脚本运行目录为基准，或改成绝对路径）。旧 12 类配置保留在 `training/configs/data_legacy_12.yaml`，用于新旧模型对照实验。

## 7. 注意事项

- 类别映射表 `TT100K_MAP` / `GTSDB_MAP` 在脚本顶部，可按实际使用的数据子集扩展。
- 构造的异常样本请先人工抽检 20~30 张，确认"看起来真实"，避免模型学到明显的合成痕迹。
- 确保 train / val / test 中 `blank_sign` 与 `error_sign` 均有覆盖，否则验证指标不可信。
- 生成标签后可用 `python validate_labels.py --labels ./yolo/labels --num-classes 28` 校验。
