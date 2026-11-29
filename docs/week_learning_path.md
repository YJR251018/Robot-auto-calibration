# 本周学习与10分钟演示

先读本周真实验收报告，不把周计划中的预期趋势当作结果。推荐顺序：

1. PROJECT_SPEC.md与M1 learning_guide：T_A_B、坐标链、AX=XB、OpenCV的绝对位姿输入。
2. M2_sampling_guide：候选ID、共同初始化、独立留出、配对重复。
3. W2_projection_guide：针孔公式、正深度、实际可见与估计预测的区别。
4. W3_W4_learning_guide：像素噪声、平面PnP歧义、有限预算和反馈停止。
5. W3/W4/W5实际报告：失败分母、精度/成本取舍和负结果。

## 一个串起来的例子

板点(0.1,0.2,0)m，经无旋转、平移(0,0,1)m的T_C_T到相机系，使用fx=fy=900、cx=640、cy=480时，落到(730,660)pixel。若观测像素有误差，PnP估计的Q就有误差，再影响手眼X；同一手眼旋转误差对离轴点造成的位置误差也不同，所以要用独立板点RMSE评价。

采样时还不知道未来像素。预测器可以用已有X_hat/Y_hat判断某个G可能看见板，但实际尝试仍可能失败。第一次初始化也要花预算；不能通过免费换种子得到更有利的开始。

## 10分钟演示流程

- 0—2分钟：打开docs/PROJECT_SPEC.md，沿T→C→G→B读一遍矩阵相乘方向，解释内部米/弧度。
- 2—4分钟：看W3实验point_rmse_mm.png和run_status.json，区分27个PnP拒收帧与42个手眼失败试次，说明两方法共享测量。
- 4—6分钟：看W4的accuracy、failures、attempts三图，解释反馈策略较早停止，但成功组精度不如预算30持续采样；平均尝试须结合初始化失败看。
- 6—8分钟：打开一份paths/random_000.jsonl，按attempt读候选ID、观测和accepted_ids；策略评分发生在observer揭示当前测量之前。
- 8—10分钟：运行下面的小测试，或从保存数据核验W3。命令中的报告文件名必须是新的。

```powershell
.\.venv\Scripts\python.exe -W error -m pytest tests/test_pnp.py tests/test_active_sampling.py -q -p no:cacheprovider --basetemp=.venv\learning-demo-temp
.\.venv\Scripts\python.exe scripts\verify_pixels.py --run experiments\W3_pixels_20261123 --report reports\my_W3_replay.json
```

这些命令只验证软件和合成数据，不执行机器人运动。测试专用basetemp不得指向真实实验目录。

## 自测与答案

1. **G X Q乘法最右边先作用在哪个点上？** 先把T系板点经Q变到C，再经X到G，最后经G到B。
2. **为什么X真值不进入PnP或选择器？** 实际待估关系未知，提前使用会泄漏答案；真值只用于生成和事后评价。
3. **固定20帧中一个PnP拒收会影响几个手眼方法？** 本轮PARK/TSAI共用同一测量，可能同时失败，但只算一次唯一帧PnP拒收。
4. **为什么不同预算的检查点不是独立重复？** 来自同一候选、噪声和采样轨迹，前缀重叠；repeat才是独立单位。
5. **为什么较少尝试不一定更好？** 可能是初始化早失败，或提前停止牺牲精度；需同时看成功率、成本和误差。
6. **为什么W5的scene2不能当独立视觉困难场景？** 保持Q/像素不变并按新X/Y变换G属于协变表示检查，视觉信息没有变难。
7. **初始估计有偏时预测视野能保证正确吗？** 不能，余量/估计误差可能错拒或错收；当前结果只约束已测试配置。
8. **下一步哪项最值得做？** 先独立审查信息泄漏与失败契约，再预设粗初值偏差或不同距离/倾角的真实视觉难度分布，而不是直接上硬件。
