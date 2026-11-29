# 机器人自动手眼标定系统学习手册

版本：2026-11-28  
对象：机械专业大三本科生  
项目：`D:\Research\Robot-auto-calibration`

## 使用说明与证据边界

这不是“聊天记录摘要”，而是一条从工程问题、数学模型、代码到实验可信性的学习路径。文中的“已完成”表示仓库中有代码、测试或保存实验支持，不表示学生本人已经独立掌握；只有亲自手算、运行和口头解释后，才能把相应条目标为个人已掌握。

当前可确认状态：

- 软件仿真已覆盖 M1 位姿级手眼、M2 离线采样、W2 投影/可见性、W3 合成像素/PnP、W4 有限预算采样、W5 基础消融，以及 W6/W7 复现和学习交付。
- 2026-11-28 当前工作区完整测试为 327 passed。测试是软件契约检查，不是真实机器人实验。
- W3 验证器修复已由 Claude Code 独立审查接受；之后的 R2/R3 和可信基线开发仍需按各报告边界理解，不能把局部审查扩大成全仓库无缺陷证明。
- 没有真实图像角点检测、机器人运动控制、关节可达性、碰撞、时间同步或实机精度验证。

---

# 第一章 项目全景：究竟要解决什么

## 1.1 工程问题

相机测得的点在相机坐标系 C 中，机器人执行动作通常要在基座 B 或末端 G 中描述。若相机刚性安装在机器人末端，安装关系 \(X=T_{G\_C}\) 固定但未知。手眼标定就是估计这个固定变换，使视觉测量能够进入机器人坐标链。

例如相机估计目标点为 \(p_C\)，若已知当前末端位姿 \(G=T_{B\_G}\) 和手眼关系 \(X=T_{G\_C}\)，则：

\[
p_B=GX p_C.
\]

没有正确的 \(X\)，相机“看见”的位置无法被机器人正确解释。

## 1.2 Eye-in-Hand 与 Eye-to-Hand

| 布置 | 相机位置 | 手眼未知量示例 | 特点 |
| --- | --- | --- | --- |
| Eye-in-Hand | 相机固定在末端，随机器人运动 | \(T_{G\_C}\) | 视角灵活，线缆和运动规划更复杂 |
| Eye-to-Hand | 相机固定在外部环境 | 常求 \(T_{B\_C}\) 或相关外参 | 视野稳定，可能有遮挡，模型链不同 |

本项目当前只实现 Eye-in-Hand。不能把 Eye-in-Hand 的矩阵命名直接套到 Eye-to-Hand；必须重新画坐标链再推导。

## 1.3 传统标定流程

1. 标定相机内参 \(K\) 及畸变。
2. 在机器人多个不同姿态下拍摄固定标定板。
3. 检测板角点，建立三维板点—二维像素对应。
4. 逐帧用 PnP 求 \(Q_i=T_{C\_T,i}\)。
5. 从机器人控制器读取 \(G_i=T_{B\_G,i}\)，严格配对时间和帧 ID。
6. 用多组 \(G_i,Q_i\) 求固定 \(X=T_{G\_C}\)。
7. 用未参与求解的姿态/点进行独立空间验证，而不是只看训练重投影误差。

## 1.4 本项目技术路线

```mermaid
flowchart LR
  A[坐标与刚体变换 M1] --> B[位姿级仿真]
  B --> C[OpenCV手眼求解]
  C --> D[误差与无噪声关卡]
  D --> E[M2候选池/公平采样/独立留出]
  E --> F[W2针孔投影与可见性]
  F --> G[W3合成像素与平面PnP]
  G --> H[W4有限预算顺序采样]
  H --> I[W5基础消融]
  I --> J[重放验证/独立审计/故障挑战]
  J -.尚未完成.-> K[真实角点与相机]
  K -.尚未完成.-> L[机器人可达性/碰撞/同步]
  L -.尚未完成.-> M[实机独立精度验证]
```

先仿真的原因不是“仿真等于真实”，而是先把坐标方向、单位、随机种子、失败语义和统计分母固定。若这些基础错误带到硬件，容易浪费实验时间，甚至产生不安全动作。

## 1.5 模块依赖

```mermaid
flowchart TD
  T[transforms.py] --> S[simulation.py]
  T --> C[camera.py]
  T --> P[pnp.py]
  S --> H[calibration.py]
  P --> PX[pixel_experiments.py]
  C --> PX
  H --> PX
  PX --> PV[pixel_verification.py]
  H --> AS[active_sampling.py]
  C --> AS
  AS --> AE[active_experiments.py]
  AE --> AV[active_verification.py]
  AE --> RR[run_records.py]
  AE --> RA[run_audit.py]
```

### 本章重点

项目当前是可信的合成数据研究平台，不是完成的机器人产品。手眼、PnP、相机内参和机器人本体标定是不同问题。

### 理解题与答案

**题：相机内参标定完成后，为什么还需要手眼标定？**  
答：内参描述三维相机点如何投到二维像素；手眼描述相机坐标如何变到末端/基座。未知量和用途不同。

---

# 第二章 坐标系与空间变换

## 2.1 四个坐标系

| 符号 | 坐标系 | 是否运动 |
| --- | --- | --- |
| B | 机器人基座 | 固定参考 |
| G | 末端/法兰 | 随姿态变化 |
| C | 相机光学系，x右、y下、z前 | 与 G 刚性一起运动 |
| T | 标定板 | 当前仿真中相对 B 固定 |

代码约定在 `src/handeye/transforms.py:1-5` 和 `docs/PROJECT_SPEC.md`：右手系、列向量、内部米/弧度。

## 2.2 旋转矩阵

旋转矩阵 \(R\in SO(3)\) 满足：

\[
R^TR=I,\qquad \det R=+1.
\]

正交只保证轴互相垂直且单位长度；\(\det=-1\) 是反射。代码 `is_rotation_matrix()` 位于 `transforms.py:60`。

绕 z 轴旋转 \(90^\circ\)：

\[
R_z=\begin{bmatrix}0&-1&0\\1&0&0\\0&0&1\end{bmatrix},
\quad
R_z[1,0,0]^T=[0,1,0]^T.
\]

## 2.3 平移与齐次变换

`T_A_B` 把 B 系坐标变到 A 系：

\[
p_A=R_{A\_B}p_B+t_{A\_B},
\quad
T_{A\_B}=\begin{bmatrix}R_{A\_B}&t_{A\_B}\\0&1\end{bmatrix}.
\]

\(t_{A\_B}\) 的物理含义是“B 系原点在 A 系中的坐标”，不是一条机器人运动指令。构造代码为 `make_transform()`，位于 `transforms.py:79`。

### 数值例题

若 \(R=R_z(90^\circ)\)，\(t=[1,2,0]^T\)，B 系点 \(p_B=[1,0,0]^T\)，则：

\[
p_A=Rp_B+t=[0,1,0]^T+[1,2,0]^T=[1,3,0]^T.
\]

## 2.4 求逆

从 \(p_A=Rp_B+t\) 解出 \(p_B\)：

\[
p_B=R^T(p_A-t)=R^Tp_A-R^Tt.
\]

所以：

\[
T^{-1}=\begin{bmatrix}R^T&-R^Tt\\0&1\end{bmatrix}.
\]

逆平移不是简单的 \(-t\)，因为平移向量也要换坐标系。实现见 `invert_transform()`：`transforms.py:114-120`。

用上例 \(R_z(90^\circ),t=[1,2,0]^T\)，逆平移为 \(-R^Tt=[-2,1,0]^T\)。

## 2.5 组合与顺序

\[
T_{A\_C}=T_{A\_B}T_{B\_C}.
\]

右边先作用，中间下标 B 消掉。旋转和平移通常不可交换；`T_A_B @ T_C_B` 的中间坐标不匹配，即使两个 4×4 数值矩阵能相乘，物理意义也错误。实现见 `compose_transforms()`：`transforms.py:123`。

### 最小运行例子

```python
import numpy as np
from handeye.transforms import rotation_matrix, make_transform, invert_transform, transform_points

r = rotation_matrix("z", 90, degrees=True)
t_a_b = make_transform(r, np.array([1.0, 2.0, 0.0]))
p_a = transform_points(t_a_b, np.array([1.0, 0.0, 0.0]))
p_b = transform_points(invert_transform(t_a_b), p_a)
print(p_a)  # [1. 3. 0.]
print(p_b)  # 回到 [1. 0. 0.]
```

从项目根目录可运行：

```powershell
$env:PYTHONPATH="$PWD/src"
.\.venv\Scripts\python.exe examples/basic_transforms.py
```

### 本章重点

先看下标，再乘矩阵；刚体逆变换中的平移必须旋转；数值合法不代表方向和单位正确。

### 理解题与答案

**题：为什么代码无法自动发现 `T_A_B` 被误当成 `T_B_A`？**  
答：4×4 矩阵本身不携带坐标系标签。它可能仍是合法 SE(3)，但物理方向已经错了，只能靠命名、推导和闭环测试发现。

---

# 第三章 Eye-in-Hand 与 AX=XB

## 3.1 固定板约束

定义：

\[
G_i=T_{B\_G,i},\quad X=T_{G\_C},\quad Q_i=T_{C\_T,i},\quad Y=T_{B\_T}.
\]

板上一点沿 T→C→G→B 变换：

\[
G_iXQ_i=Y.
\]

因为 Y 固定，任意 i、j 有：

\[
G_iXQ_i=G_jXQ_j.
\]

左乘 \(G_j^{-1}\)，右乘 \(Q_i^{-1}\)：

\[
\underbrace{G_j^{-1}G_i}_{A_{ij}}X
=X\underbrace{Q_jQ_i^{-1}}_{B_{ij}}.
\]

即 \(AX=XB\)。这里 \(B_{ij}\) 是相对运动名字，不是基座坐标系 B。

## 3.2 为什么需要多个姿态

一个姿态只给出一条闭环关系，不能充分约束 X 和 Y。若所有姿态只有平移，则旋转信息不足；若全绕同一轴，某些自由度会病态。把 AX=XB 分为旋转和平移：

\[
R_AR_X=R_XR_B,
\]

\[
(R_A-I)t_X=R_Xt_B-t_A.
\]

当 \(R_A=I\) 时，左侧为零，无法从这条式子约束 \(t_X\)。这就是“样本多不等于激励充分”。项目用 `motion_diagnostics()` 检查旋转轴和堆叠平移设计矩阵的奇异值比，位置为 `calibration.py:27`；1e-3 是工程防线，不是普适理论界限。

## 3.3 仿真怎样生成观测

已知真值 X、Y 和计划姿态 G 时：

\[
Q_i=(G_iX)^{-1}Y.
\]

`generate_dataset()` 在 `simulation.py:53` 按固定种子生成 G，再用上式生成 Q。`closure_error()` 检查 \(G_iXQ_i-Y\) 最大元素残差是否小于 \(10^{-12}\)。真值只属于生成器和事后评价器。

## 3.4 OpenCV 映射

`calibrate_hand_eye()` 位于 `calibration.py:58`，接收绝对位姿，不接收手工构造的 A/B 相对运动：

| OpenCV 参数 | 本项目 | 方向 |
| --- | --- | --- |
| `gripper2base` | G | G→B |
| `target2cam` | Q | T→C |
| 返回 `cam2gripper` | X | C→G |

关键边界：函数签名只有 `t_b_g, t_c_t, method`，没有 X 真值。若把真实 X 传给求解器作初始化或结果替换，仿真实验就泄漏答案。

### 最小运行例子

```python
from handeye.simulation import generate_dataset, closure_error
from handeye.calibration import calibrate_hand_eye
from handeye.metrics import pose_error

data = generate_dataset(n_samples=20, seed=20261118)
x_hat = calibrate_hand_eye(data.t_b_g, data.t_c_t, method="PARK")
err = pose_error(x_hat, data.t_g_c_true)
print("closure:", closure_error(data))
print("rotation deg:", err.rotation_deg)
print("translation mm:", err.translation_mm)
```

## 3.5 误差定义

旋转误差：

\[
R_\Delta=\hat R_XR_X^T,
\qquad e_R=\|\log(R_\Delta)^\vee\|\in[0,\pi].
\]

平移误差：

\[
e_t=\|\hat t_X-t_X\|_2.
\]

实现见 `metrics.py:11` 和 `:19`。内部使用弧度/米，报告时变成度/毫米。无噪声门槛为 \(e_R<10^{-6}\) rad、\(e_t<10^{-6}\) m；0.001 mm 等于 \(10^{-6}\) m。

### 本章重点

AX=XB 来自同一固定板在不同姿态下的闭环相等；多个姿态的价值在于提供不同方向的运动激励；OpenCV 输入是绝对 G/Q，输出 C→G 的 X。

### 理解题与答案

**题：为什么不能把真实 X 提供给选择器或求解器？**  
答：真实任务中 X 未知。仿真真值只能用于生成题目和事后评分；提前使用会得到无法在实机复现的乐观结果。

---

# 第四章 相机、投影与平面 PnP

## 4.1 针孔模型与内参

相机坐标点 \((X,Y,Z)\)，\(Z>0\)，零畸变针孔投影为：

\[
u=f_xX/Z+c_x,\qquad v=f_yY/Z+c_y.
\]

内参矩阵：

\[
K=\begin{bmatrix}f_x&0&c_x\\0&f_y&c_y\\0&0&1\end{bmatrix}.
\]

项目默认 1280×960，\(f_x=f_y=900\)，\(c_x=640,c_y=480\)，代码见 `camera.py:19-44`。标定板由 `board_grid()` 生成 9×7=63 个点，间距 0.025 m，见 `camera.py:47`。

### 数值例题

板点经 Q 后位于相机系 \((0.1,0.2,1.0)\) m：

\[
u=900(0.1/1)+640=730,
\quad
v=900(0.2/1)+480=660.
\]

## 4.2 PnP 是什么

已知板上三维点 \(P_T^k\)、其像素 \(p^k\) 和相机内参 K，PnP 求使重投影最匹配的 \(Q=T_{C\_T}\)。它解决“板相对相机的位姿”，不是手眼 X。

项目实现 `solve_planar_pnp()`：`pnp.py:40`。平面点可能产生多个姿态候选，当前流程为：

1. 用 IPPE 获取候选；
2. 每个候选用同一观测做 LM 精化；
3. 剔除非法矩阵、非正深度等候选；
4. 计算二维欧氏重投影 RMSE；
5. 最佳 RMSE 大于 3 pixel 则拒收；
6. 不同位姿候选残差差不超过 0.01 pixel 则判为歧义。

最后两项是当前工程阈值，不是数学定理。算法不得用真实 Q 选择分支。

## 4.3 像素噪声如何传递

像素误差首先影响 PnP 的 Q，再影响手眼 X。影响大小与板在图像中的占比、倾角、点分布、焦距和姿态激励相关，不是简单“1 pixel 等于固定毫米”。

W3 数据链：

```text
Q_true + 63个板点 --投影--> ideal_pixels
ideal_pixels + sigma*z --PnP--> Q_hat
G + Q_hat --手眼--> X_hat
X_hat --独立留出--> 空间板点RMSE
```

`make_pixel_data()` 位于 `pixel_experiments.py:61`；`pnp_observations()` 位于 `:80`。同一 repeat 的不同 sigma 共享基础标准噪声再缩放，便于配对比较。

## 4.4 PnP 失败与手眼失败

- PnP 失败：某一帧无法可靠得到 Q，原因可以是歧义、非正深度或残差过大。
- 手眼失败：整组 G/Q 退化、输入不足或 OpenCV 返回非法结果。
- W3 协议：固定 20 帧，只要一帧 PnP 失败，该次手眼试次在 `pnp` 阶段拒收，不补帧。

PARK/TSAI 共用 PnP 结果，所以一个坏帧可让两个方法的手眼试次都失败，但只算一个唯一 PnP 帧失败。

### 最小运行例子

```powershell
.\.venv\Scripts\python.exe -W error -m pytest tests/test_camera.py tests/test_pnp.py -q -p no:cacheprovider --basetemp=.venv/pnp-learning
.\.venv\Scripts\python.exe scripts/run_pixels.py --config configs/w3_pixels_smoke.json --output experiments/W3_my_learning_smoke
.\.venv\Scripts\python.exe scripts/verify_pixels.py --run experiments/W3_my_learning_smoke --report reports/W3_my_learning_replay.json
```

输出目录和报告名必须不存在。

### 本章重点

PnP 连接像素与 Q，手眼连接多帧 G/Q 与 X；二维残差小不自动等于三维手眼准确；平面 PnP 必须处理多解。

### 理解题与答案

**题：为什么 PnP 返回的 `T_C_T` 不能先求逆再传给 `target2cam`？**  
答：OpenCV `target2cam` 要求 T→C，正是 `T_C_T`。求逆会变成 C→T，方向错误但矩阵仍可能数值合法。

---

# 第五章 数值计算、实验与统计

## 5.1 浮点误差

计算机浮点数不能精确表示多数实数。矩阵正交、闭环和零误差应使用预设容差，而不是 `==`。无噪声下约 \(10^{-14}\) 度的差异常是舍入层级，不应宣称某方法在这个量级“更优”。

## 5.2 随机噪声和随机种子

项目通过固定种子实现可复现。种子不等于“没有随机性”，而是让同一伪随机序列可重建。公平比较时，相同候选 ID 应获得相同基础噪声；不能按某策略的选择顺序重新抽噪声，否则策略比较变成不同题目。

## 5.3 repeat、帧和试次

- `repeat`：独立生成的一组候选/噪声/留出，是统计重复单位。
- 帧：同一 repeat 内共享场景和估计，不是独立重复。
- 方法：PARK/TSAI 可共享观测，也不是新的独立数据。
- 预算前缀：N=12/20/30 来自同一路径前缀，彼此相关。
- 重放：重复计算保存数据，只验证一致性，不增加样本量。

## 5.4 均值、样本标准差和失败率

对成功误差 \(x_1,\dots,x_n\)：

\[
\bar x=\frac1n\sum x_i,
\qquad
s=\sqrt{\frac{1}{n-1}\sum(x_i-\bar x)^2}.
\]

样本 SD 描述重复结果离散度，不是均值置信区间。失败试次误差为空，统计成功组分布，同时必须报告：

\[
\text{失败率}=\frac{n_{failed}}{n_{planned}}.
\]

只报告成功均值会产生条件化偏差：困难样本可能已经被失败机制排除。

## 5.5 退化与数值稳定性

典型退化：姿态重复、角度太小、全部绕近似同轴、只有平移。`motion_diagnostics()` 用旋转轴奇异值和 \((R_A-I)\) 堆叠矩阵检查近退化。这个检查只覆盖当前数值规则，不等于机器人可达性或理论充分必要条件。

## 5.6 为什么需要独立验证

三层检查职责不同：

| 检查 | 回答什么 | 不能回答什么 |
| --- | --- | --- |
| 哈希 | 文件是否与清单字节一致 | 清单和文件一起被错误修改时，语义是否正确 |
| 重放 | 保存观测是否能重新得到路径/状态/估计 | 若重放复用同一错误函数，是否共享 Bug |
| 独立审计 | 用不同实现重算分母、前缀和关键指标 | 是否覆盖所有未知错误、是否有实机真实性 |

项目后续新增 `run_audit.py`，避免直接调用原评价/汇总函数，但仍共享底层手眼求解器，边界见可信基线报告。

### 本章重点

报告误差必须带分母、失败率和独立单位；重放不增加样本；稳定、可重复和真实准确是三个不同概念。

### 理解题与答案

**题：把 30 个 repeat、20 帧、63 个角点相乘，能否声称有 37800 个独立样本？**  
答：不能。帧和点共享同一个 repeat 的场景、噪声结构和估计，统计独立单位仍是 30 个 repeat。

---

# 第六章 代码学习地图

## 6.1 主要模块

| 文件 | 输入→输出 | 关键库/原理 | 独立运行或测试 | 常见错误 |
| --- | --- | --- | --- | --- |
| `src/handeye/transforms.py` | R/t/点→合法变换、逆、组合、变换点 | NumPy，SE(3) | `tests/test_transforms.py` | 方向、乘法次序、米/毫米 |
| `simulation.py` | n/seed/scene→G、Q、X真值、Y真值 | NumPy/SciPy，闭环生成 | `tests/test_m1.py` | 真值泄漏、退化姿态 |
| `calibration.py` | 绝对G/Q→X_hat | OpenCV，AX=XB | `tests/test_m1.py` | 把相对A/B传入、把Q求逆 |
| `metrics.py` | X_hat/X_true→旋转/平移误差 | SciPy SO(3) 主角 | `tests/test_m1.py` | 度/弧度、米/毫米混用 |
| `evaluation.py` | X_hat+留出G/Q/Y→三维点误差 | 齐次闭环、RMSE | `tests/test_m2_math.py` | 把帧/点当独立重复 |
| `sampling.py` | 计划G和ID→离线选择序列 | SO(3) 距离 | `tests/test_m2_math.py` | 读取Q/真值/留出；初始样本不计预算 |
| `camera.py` | Q+板点→像素/可见性 | 针孔模型 | `tests/test_camera.py` | Z≤0仍投影；边界/余量混淆 |
| `pnp.py` | 三维点+像素+K→Q_hat | IPPE/LM/重投影 | `tests/test_pnp.py` | 用真值选分支；反转Q |
| `pixel_experiments.py` | 配置→W3完整产物 | 合成像素、PnP、手眼 | `run_pixels.py` | 失败吞掉；无噪声门槛后置 |
| `pixel_verification.py` | 保存W3→重放判定 | 计划独立展开 | `verify_pixels.py` | 依据CSV标签决定是否重算 |
| `active_sampling.py` | 计划G+已见观测→下一ID/路径 | 覆盖、预测可见、反馈停止 | `tests/test_active_sampling.py` | 偷看未来观测；失败尝试不计成本 |
| `active_experiments.py` | 配置→W4/W5运行产物 | 顺序实验、逐试次提交 | `run_active.py` | 批次异常导致已算结果未落盘 |
| `run_records.py` | 试次/估计→持久化记录 | CSV 提交边界 | `tests/test_active_persistence.py` | 重复trial_id、悬空估计引用 |
| `run_audit.py` | 保存运行→独立审计 | 独立统计/齐次点运算 | `audit_active.py` | 把审计PASS说成实机准确 |

## 6.2 七个核心函数精读

### 1. `invert_transform()`：刚体逆

位置：`transforms.py:114-120`。先验证输入，再用 `R.T` 和 `-R.T @ t` 构造逆。重点不是代码短，而是逆平移必须换坐标系。

### 2. `generate_dataset()`：生成一套闭环题目

位置：`simulation.py:53-84`。

- `scene.truth()` 只在生成端创建 X/Y 真值；
- 固定 RNG 抽取旋转轴、角度和平移；
- `Q = invert(G @ X) @ Y`；
- 检查运动非退化和理想闭环；
- 不暗中换种子救失败。

### 3. `calibrate_hand_eye()`：OpenCV 边界适配

位置：`calibration.py:58-84`。

- 严格检查 method；
- 检查 G/Q 数量和刚体合法性；
- 分别诊断 G 与 Q 的运动；
- 把每帧 R/t 整理为 OpenCV 所需列表；
- 输出重新包装为合法 4×4 变换；
- 只把 OpenCV/结果非法转成 `CalibrationError`。

### 4. `solve_planar_pnp()`：平面多解管理

位置：`pnp.py:40`。学习时重点跟踪四个量：三维板点、像素、K、候选重投影 RMSE。检查候选被拒的原因是否来自可观测数据，而非真实 Q。

### 5. `heldout_metrics()`：独立三维评价

位置：`evaluation.py:15-41`。

对留出帧和板点计算：

\[
\hat p_B=G_h\hat XQ_hp_T,\qquad p_B^*=Yp_T.
\]

所有距离平方取均值再开方。帧点明细用于诊断，不扩大独立 repeat 数。

### 6. `choose_next()`：信息隔离的策略接口

位置：`active_sampling.py:12-42`。函数只收计划 G、剩余/已接收 ID、策略、种子、相机和已有估计；签名没有真实 Q、真实 X/Y 或未来像素。`visibility_coverage` 和 `feedback` 只能用 \(\hat X,\hat Y\) 预测。

### 7. `verify_pixels()`：不要相信结果标签

位置：`pixel_verification.py:11`。修复后的核心思想不是“再算一次”这么简单，而是：计划从配置独立建立，观测无条件重放，期望状态由计算推导，CSV 只作为待检查对象。

## 6.3 最小学习运行序列

```powershell
Set-Location D:\Research\Robot-auto-calibration
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"

# 1. 数学基础
.\.venv\Scripts\python.exe -W error -m pytest tests/test_transforms.py tests/test_m1.py -q -p no:cacheprovider --basetemp=.venv/manual-math

# 2. 相机与PnP
.\.venv\Scripts\python.exe -W error -m pytest tests/test_camera.py tests/test_pnp.py -q -p no:cacheprovider --basetemp=.venv/manual-pnp

# 3. 运行小型W3实验（输出名必须是新的）
.\.venv\Scripts\python.exe scripts/run_pixels.py --config configs/w3_pixels_smoke.json --output experiments/manual_W3_smoke

# 4. 独立重放
.\.venv\Scripts\python.exe scripts/verify_pixels.py --run experiments/manual_W3_smoke --report reports/manual_W3_replay.json
```

### 本章重点

读代码先跟“数据方向和信息权限”，再看语法。一个函数最重要的契约包括：输入、输出、单位、允许知道的信息、失败如何保存。

### 理解题与答案

**题：为什么 `choose_next()` 的窄接口是一种科研可信性设计？**  
答：它让未来 Q、真值和留出数据在类型/参数层面无法直接进入策略，降低信息泄漏风险，也便于测试。

---

# 第七章 现有实验复盘

## 7.1 M1：位姿级手眼基线

目的：验证坐标方向、仿真闭环、OpenCV 接口、噪声和误差统计。数据是理想 G/Q 位姿，不含像素或真实图像。无噪声关卡先通过，再比较噪声/样本数/方法。证据入口：`reports/M1_development_report.md`、`experiments/M1_v0_1/`。

能证明：当前坐标链和接口在合成真值下可恢复 X。  
不能证明：真实相机、机器人、角点和系统偏差下的精度。

## 7.2 M2：离线采样与独立留出

目的：在相同候选池和预算下比较 ordered、random、rotation_farthest。初始样本计入预算；短 N 是长 N 的前缀；相同候选 ID 共享噪声；留出集不参与选择/求解。

正式主实验和三个扩展共 8640 次求解，W2 另有 60 次；此数字来自 README 的当前验证范围，不能叫 8640 个独立 repeat。入口：`reports/M2_development_report_20261123.md`、`docs/M2_sampling_guide.md`。

能证明：当前场景、种子和协议下的策略差异。  
不能证明：rotation_farthest 理论最优或实机采样收益。

## 7.3 W2：投影与可见性

30 个固定种子、每种子 120 候选，共 3600 候选；1941 个满足当前可见性规则。理想训练下，对剩余 3000 候选的预测无错判。这个结果主要验证坐标方向和边界实现，不保证噪声或粗初值下仍正确。入口：`reports/W2_development_report_20261123.md`。

## 7.4 W3：合成像素与 PnP

30 repeat × 5 sigma × 2 方法 = 300 手眼评价试次；258 成功、42 拒收。3000 唯一帧中 27 个平面 PnP 歧义拒收。成功组留出 RMSE 随噪声总体上升；sigma=1.0 时两方法均 13/30 成功。详细表见本期周报和 W3 报告。

能证明：合成像素→PnP→手眼链能运行并保留失败。  
不能证明：真实角点检测性能、畸变影响或全局最优 PnP。

## 7.5 W4：有限预算顺序采样

正式计划 720 个评价试次，624 成功、96 失败；120 条轨迹、2830 次实际尝试。共同初始化失败为每策略 4/30 repeat。预算 12/20/30 是同一路径检查点。PARK、预算30的成功组留出 RMSE 均值：random 1.186 mm、coverage 1.048 mm、visibility_coverage 0.901 mm、feedback 1.190 mm；feedback 减少尝试但付出精度代价。入口：`reports/W4_development_report_20261123.md`。

能证明：当前预算协议下的精度—成本权衡。  
不能证明：启发式策略最优、姿态可达或停止即准确。

## 7.6 W5：基础消融

四个变体共 1440 评价试次，1248 成功、192 失败。预测余量 48 pixel 对持续可见性策略在当前配置下反而平均变差约 0.154 mm；像素 sigma=0.5 时策略明显变差；scene2 保持 Q/像素不变，只是坐标协变检查，不是新的视觉困难场景。入口：`reports/W5_development_report_20261123.md`。

## 7.7 W3 的 302 测试、300 试次、3000 帧分别是什么

- 302：Claude 审查时的全量软件测试数量；后来当前工作区为 327。它检查代码行为。
- 300：W3 正式手眼评价行，来自 30 repeat × 5 sigma × 2 方法。
- 3000：唯一 PnP 帧，来自 30 repeat × 5 sigma × 20 帧；两种手眼方法共享它们。

三者绝不能互相替代，也都不是“3000 次真实机器人采集”。

### 本章重点

每个实验都要回答：目的、数据如何生成、独立单位、失败分母、结果和不能证明什么。

### 理解题与答案

**题：W4 的预算 12、20、30 能否算三组完全独立实验？**  
答：不能。它们来自同一条最大预算轨迹的前缀，彼此相关；repeat 才是独立单位。

---

# 第八章 审查与缺陷复盘

## 8.1 M1 独立审查

Claude 的 M1 审查与复核位于 `reviews/M1_independent_review.md`、`reviews/second_review.md`。历史修复涉及异常分类、前缀闭环、绘图和测试缺口；某个空 reshape 问题经核验为误报。旧 `motion_diagnostics` 两侧轴组关系仍有理论争议，项目选择保留双检查，而不是无证明删除。

## 8.2 R1：W3 失败标签控制重放

**原因**：旧 `verify_pixels` 先读取 CSV `status`；只有 `ok` 才重算手眼，`error` 只检查误差为空。  
**影响**：成功观测可被误标失败并绕过验证，失败率这一科研结论失去语义保障。  
**复现**：把成功行改成 `error`，清空误差，同步更新汇总和哈希，旧验证器仍可能 PASS。  
**修复**：从配置独立展开计划，无条件重放 PnP；能进入求解就真实求解；由重放推导状态，再比较 CSV。  
**测试**：修复前最终定向用例 17 failed/6 passed；修复后定向 30 passed；当时完整 280 passed；Claude 独立审查时 302 passed。  
**独立证据**：Claude 重算 258 ok、42 error，四类标签篡改均被拒绝。

### 一个直观例子

学生答题本来正确，但登记表把他标成“不及格”。审核员若看到“不及格”就不重新阅卷，只检查分数栏为空，那么错误标签永远不会被发现。正确做法是先独立阅卷得到应有结果，再检查登记表是否一致。

## 8.3 R2：规划异常事件与采集成本

**问题**：`choose_next` 抛异常时，运行会失败并保存 traceback，但当前失败决策未进入路径日志。  
**风险**：诊断缺少“在哪次决策、已有何种样本、候选集合是什么”。  
**修复**：`active_sampling.py:62-72` 记录 `planning_failed/v1` 事件，并标记 `acquisition_attempted=False`。8 次采集后规划失败可以有 9 行事件，但实际尝试仍是 8，不能按日志行数计成本。  
**证据**：`reports/M2_DEVELOPMENT_REPORT_R2_20261126.md`。

## 8.4 R3：W4 状态计数漏验

**问题**：旧验证器只检查 `completed`、`failed`，漏掉 `planned`、`success`、`trajectories`。  
**风险**：把这些字段改成 999999 并刷新副本哈希，仍可能 PASS。  
**修复**：从配置与重放分别推导计划行、轨迹、成功/失败并逐项检查，且验证整数类型。  
**证据**：`reports/TRUSTED_BASELINE_20261126/README.md`。

## 8.5 评价中途异常未及时落盘

**问题**：旧 `evaluate_path` 整批计算完成后才交给 runner 写 CSV；若第二个方法出错，第一个已算结果仍停在内存中。  
**修复**：增加试次开始、阶段和结果回调；成功估计先写文件，再提交 CSV 完整行并 flush，最后更新状态。已提交后状态更新失败记 `post_commit_error`，未提交异常记 `failed_trial`。  
**边界**：这仍不是数据库事务；硬断电、半行写入等需要拒绝并保留证据。

## 8.6 当前遗留问题

- `motion_diagnostics` 对 G/Q 两侧运动轴集合的理论关系仍需推导。
- W3 验证仍复用底层 PnP/手眼实现，可能共享底层算法错误。
- PnP 阈值、粗初值偏差、真实视觉困难和补采机制尚未形成完整研究结论。
- 可信基线的新改动需按其审查请求继续做独立代码审查，不能用 R1 的审查代替。

### 本章重点

科研软件的缺陷不仅是“算错数”，还包括失败被隐藏、标签自证、分母错误和异常前结果未保存。

### 理解题与答案

**题：为什么刷新哈希后篡改仍可能通过哈希检查？**  
答：哈希只能说明文件与当前清单一致；若文件和清单一起被更新，哈希不判断内容语义。需要重放和独立审计。

---

# 第九章 从当前仿真到完整自动标定系统

## 9.1 仍缺的系统模块

1. 真实相机内参/畸变标定及版本管理。
2. 真实图像采集、角点检测、质量评分和失败可视化。
3. 机器人位姿读取、时间同步、法兰/TCP 定义和单位转换。
4. 候选姿态的逆运动学、关节限位、奇异位形、碰撞和工作空间检查。
5. 相机—机器人触发和采集安全状态机。
6. 实机 PnP/手眼求解与独立空间精度基准。
7. 温漂、安装松动、机器人重复定位误差和系统偏差研究。
8. 操作界面、日志、可恢复运行和人工确认流程。

## 9.2 建议的后续顺序

```text
先掌握当前坐标链和W3重放
→ 冻结真实图像/PnP小实验协议
→ 离线采集少量图像与机器人位姿（不自动运动）
→ 检查帧配对、方向、单位和角点质量
→ 做独立空间验证
→ 再加入可达性/碰撞后的候选规划
→ 最后考虑自动运动与GUI
```

在任何机器人自动运动前，必须由设备负责人确认安全区、速度、急停、碰撞和人工接管流程。本项目当前不包含这部分授权或实现。

## 9.3 前置知识补充建议

- 线性代数：矩阵乘法、逆、秩、SVD、最小二乘。
- 三维几何：SO(3)、SE(3)、轴角、指数/对数映射。
- 机器视觉：针孔模型、内参、畸变、PnP、重投影误差。
- 统计：独立重复、配对实验、样本 SD、失败率、置信区间。
- Python 工程：NumPy 数组形状、异常、pytest、JSON/CSV、随机种子。

不需要一次学完全部理论。优先目标是：能沿坐标链解释当前代码，能运行一次 smoke 和重放，能说明实验分母与结论边界。

### 全书验收题

1. 写出 G、X、Q、Y 的方向并推导 AX=XB。
2. 手算一个齐次变换的正向、求逆和组合。
3. 解释 PnP 失败与手眼失败的区别。
4. 解释为什么 W3 的 300 试次对应 3000 唯一帧而不是 6000。
5. 解释测试、哈希、重放、独立审计和实机验证的差别。
6. 不看文档指出当前系统距离实机自动标定还缺五项什么。

能独立完成以上六题，并成功运行一个新名称的 W3 smoke 与重放，才算完成本手册的第一轮学习。
