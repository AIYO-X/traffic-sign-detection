# labelimg 标注指南（YOLO 格式）

标注要求：所有数据必须使用规范标注工具（如 labelimg）处理，并输出 YOLO 格式标签文件。

## 1. 安装与启动

```bash
pip install labelimg
labelimg
```

## 2. 关键设置

1. 打开 labelimg 后，点击左侧 **Open Dir** 选择图片目录（如 `yolo/images/train`）。
2. 点击 **Change Save Dir** 选择标签输出目录（如 `yolo/labels/train`）。
3. **切换保存格式为 YOLO**：左侧按钮默认显示 `PascalVOC`，点击切换到 `YOLO`。
   - 切换后保存的 `.txt` 内容为：`class_id x_center y_center width height`（归一化）。
4. 勾选菜单 **View → Auto Save mode**，避免漏存。
5. 打开 `predefined_classes.txt`，填入与 `training/configs/data.yaml` 一致的类别顺序：
   ```
   speed_limit
   prohibitory
   warning
   mandatory
   traffic_light
   pedestrian_crossing
   stop
   yield
   roundabout
   blank_sign
   error_sign
   other_sign
   ```

## 3. 标注规范

| 项目 | 要求 |
| --- | --- |
| 框的位置 | 紧密贴合交通标识牌外接矩形，不漏牌面、不包多余背景 |
| 类别选择 | 与 data.yaml 类别名严格一致，禁止自行命名 |
| 空白标识 | 牌面空白/严重褪色/完全遮挡 → `blank_sign` |
| 错误标识 | 内容篡改/涂抹/拼贴/反向安装 → `error_sign` |
| 模糊样本 | 无法辨识类别的模糊标识，可归入 `blank_sign` 或剔除 |
| 多标识 | 画面中多个标识牌需逐个标注 |
| 漏标/错框 | 完成后用校验脚本检查，并抽检 ≥10% |

## 4. 快捷键

- `W`：创建矩形框
- `Ctrl + S`：保存
- `D`：下一张图片
- `A`：上一张图片
- `Del`：删除选中框

## 5. 标签校验

标注完成后运行校验脚本，检查坐标越界、空标签、非法类别 ID、重复框与类别分布：

```bash
python validate_labels.py --labels ../dataset/yolo/labels --num-classes 12
```

校验通过后，再执行数据增强与 70/20/10 划分（或先划分后标注，按团队习惯统一即可）。

## 6. 报告中需说明

- 每类数据的来源（公开数据集二次整理 / 自主构造 / 视频截帧 / 自主拍摄）及数量；
- labelimg 标注流程与质量控制措施；
- 数据增强方式及其对模型性能的影响分析（见 experiments 与 visualize_metrics 输出）。
