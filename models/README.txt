模型权重目录说明
================================================

本目录用于放置 YOLO11 权重文件 best.pt。

【当前 exe 内置的 best.pt 说明】
当前打包产物内置的是 Ultralytics 官方的 yolo11n.pt（COCO 数据集预训练权重，
80 个通用类别），作用是让程序开箱即可演示完整的"上传图片 -> 检测 -> 可视化"流程。
它并非本项目训练的交通标识检测模型，因此检测结果中的类别是 COCO 类别（如 car、
traffic light、frisbee 等），其中 traffic light 类别可用于体验信号灯检测。

【替换为本项目训练的交通标识模型】
要检测交通标识并识别 blank_sign / error_sign，请用自己训练的最优权重替换：

1. 按项目 README 与设计方案完成数据集构建、labelimg 标注与 YOLO11 训练：
     cd training
     python train.py --data configs/data.yaml --model yolo11n.pt \
       --epochs 50 --name e1_baseline

2. 将最优权重复制为 best.pt：
     training/runs/detect/e1_baseline/weights/best.pt  ->  models/best.pt

3. 重新执行打包：双击 build_exe.bat（或运行 python build_exe.py）。
   重新打包后 exe 即可对交通标识进行检测，含空白/错误标识告警。

【不重新打包的替代方式】
也可以直接把训练好的 best.pt 覆盖到已生成分发目录中：
  dist/TrafficSignDetector/_internal/models/best.pt
覆盖后重启 exe 即可生效，无需重新打包。

说明
------------------------------------------------
- 程序启动时会在此目录自动查找 best.pt；
- /ready 接口会显示当前实际加载的权重路径，便于确认。
