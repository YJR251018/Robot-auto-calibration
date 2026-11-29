# 从合成像素到有限预算采样

## W3：相机给的是像素，手眼求解要的是位姿

W2把板点用已知Q=T_C_T投影成像素。W3先给这些像素加独立高斯扰动，再由PnP反求Q_hat，最后把机器人G和Q_hat传给OpenCV手眼求解。

```text
仿真生成：板点、Q_true → 理想像素
测量端：理想像素 + 像素噪声 → PnP → Q_hat
手眼求解：G、Q_hat → X_hat
事后评价：X_hat对X_true；独立留出点空间误差
```

PnP返回板到相机方向，不能把它求逆后直接交给target2cam。求解接口只收板点、像素、内参和规则，不收真值。

平面标定板可能产生多个姿态解释。当前使用IPPE候选，再对每个候选按同一观测做LM精化；负深度、无效旋转、高残差剔除，不同位姿残差太接近则记为歧义。真实答案只能用于最后评价，不能帮算法挑分支。

固定20帧中的一帧PnP拒收会导致该次W3手眼试次拒收。这较保守，但预算和样本数定义清晰。帧拒收数与手眼试次失败数不同：两种手眼方法共用同一批PnP结果，一个坏帧可以使两方法都失败，不能说发生两次独立坏测量。

## W4：每一次尝试都有成本

实际采集前不知道候选是否拍得到板，也不知道噪声后PnP能否稳定。W4把它封装成observer(candidate_id)，只有策略真的选择该ID时，才获得可见性/PnP结果。

策略知道机器人计划位姿；未知的安装X、板位姿Y由已经接收的观测估计。预测用Q_hat=inverse(G X_hat)Y_hat。候选的真实Q、未来像素和真值误差不进入评分接口。

共同初始化是8次实际尝试，包括看不到板和PnP拒收。初始化失败就保留整个repeat的失败，不换一个好看的种子。预算12/20/30是同一条最大30次轨迹的检查点，不是三批独立实验。

| 策略 | 使用的信息 |
| --- | --- |
| random | 固定随机排列与尚未尝试的ID |
| rotation_farthest | 计划旋转与已接收样本的覆盖 |
| visibility_coverage | 训练估计的预测视野，再作覆盖排序 |
| feedback | 相同预测/覆盖，加已观测参数稳定性停止规则 |

预测所有候选花费的是规划计算，不等于机器人已经移动拍摄；planning_evaluations与attempts_used分别统计。实际不可见、歧义和失败都占一次attempt。

稳定不代表准确：一个估计可能稳定地偏离真值。反馈停止是待验证代理，必须同时检查节省的尝试数、最终误差和失败率。不能在停止之后再用剩余预算挑最好结果。

## 实际运行入口

以下命令在项目根目录运行，输出名字须未存在：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf8'
$env:MPLCONFIGDIR="$PWD\.venv\matplotlib-cache"
.\.venv\Scripts\python.exe scripts\run_pixels.py --config configs\w3_pixels_smoke.json --output experiments\W3_my_smoke
.\.venv\Scripts\python.exe scripts\verify_pixels.py --run experiments\W3_my_smoke --report reports\W3_my_verification.json
.\.venv\Scripts\python.exe scripts\run_active.py --config configs\w4_active_smoke.json --output experiments\W4_my_smoke
.\.venv\Scripts\python.exe scripts\verify_active.py --run experiments\W4_my_smoke --report reports\W4_my_verification.json
```

正式配置为w3_pixels_v0_1.json和w4_active_v0_1.json。W3原始像素/基础噪声在raw，逐帧分支在frames；W4每次评分、观测、估计与停止在paths/*.jsonl。核验报告放实验目录之外。

## 理解题与答案

1. **为什么不能用真值误差最小的PnP分支？** 实际相机不知道真实Q；这样选会泄漏仿真答案。
2. **失败拍摄是否占预算？** 占。否则有效样本相同却允许某策略无限重拍，会混淆采样成本。
3. **预测视野正确是否说明姿态可达？** 不能。这里没有机器人关节、逆解或碰撞模型。
4ર્ત. **两个预算共用轨迹，能算两倍独立样本吗？** 不能，检查点相关；独立单位仍是repeat。
5. **反馈参数连续变化很小，能保证毫米级误差吗？** 不能；要在独立留出和失败率上检验这个停止代理。

当前仅为已知内参、零畸变、合成角点加噪声。没有真实图像渲染、角点提取、硬件运动和实际精度证明。正式结果和局限见对应开发报告。
