模型权重目录说明
================================================

本目录用于放置 YOLO11 权重文件 best.pt。

【当前 best.pt 说明】
当前 best.pt 是本项目训练的 28 类交通标识模型：yolo11n + imgsz 320 + 30 epoch，
训练数据为 TT100K 二次整理后的 27149 张（train 19004 / val 5430 / test 2715）。

在同一 test 集上的实测指标：
  mAP50     0.1054
  mAP50-95  0.0657
  Precision 0.3099
  Recall    0.1979

类别顺序与后端的 categories.py 完全一致，可直接被服务加载。
逐类指标与真实/合成数据对比见项目 README 的「实验结果」一节。

【重新训练后替换权重】
1. 训练：
     cd training
     python train.py --data configs/data.yaml --model ../yolo11n.pt --imgsz 320 \
       --epochs 30 --batch 8 --device cpu --name e1_tt100k_baseline

2. 复制最优权重：
     training/runs/e1_tt100k_baseline/weights/best.pt  ->  models/best.pt

3. 重新打包：双击 build_exe.bat（或运行 python build_exe.py）。
   重新打包后 exe 即使用新权重，含空白/错误标识告警。

【不重新打包的替代方式】
也可以直接把训练好的 best.pt 覆盖到已生成分发目录中：
  dist/TrafficSignDetector/_internal/models/best.pt
覆盖后重启 exe 即可生效，无需重新打包。

说明
------------------------------------------------
- 程序启动时会在此目录自动查找 best.pt；
- /ready 接口会显示当前实际加载的权重路径，便于确认。
